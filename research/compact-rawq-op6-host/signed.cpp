// Compare a signed high-product identity with the pinned TFLite helper.
// This is a host arithmetic check; it does not time or execute RISC-V instructions.
#include <algorithm>
#include <bit>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

#include "tensorflow/lite/kernels/internal/common.h"
#include "tensorflow/lite/kernels/internal/quantization_util.h"
#include "tensorflow/lite/schema/schema_generated.h"

#define VERIFY(e) do { if (!(e)) throw std::runtime_error( \
    std::string("line ") + std::to_string(__LINE__) + " failed: " + #e); } while (false)

using namespace tflite;
static_assert(std::endian::native == std::endian::little);

static int32_t stock(int32_t z, int32_t m, int s) {
    return MultiplyByQuantizedMultiplier(z, m, -s);
}

static int32_t candidate(int32_t z, int32_t m, int s, bool always_plus = false) {
    VERIFY(z >= -536870912 && z <= 536870911 && m > 0 && s >= 1 && s <= 29);
    int32_t t = int32_t((int64_t(z * 4) * m) >> 32);
    return (t + (1 << s) + ((z < 0 && !always_plus) ? -1 : 1)) >> (s + 1);
}

static int32_t clip(int32_t q) {
    return std::clamp(q - 17, -128, 127);
}

static int32_t magnitude(int32_t z, int32_t m, int s) {
    VERIFY(z >= -536870911 && z <= 536870911);
    return (z < 0 ? -1 : 1) * candidate(std::abs(z), m, s);
}

static std::vector<char> read(const std::string& path) {
    std::ifstream f(path, std::ios::binary);
    VERIFY(f);
    return std::vector<char>(std::istreambuf_iterator<char>(f), {});
}

int main() {
    auto raw = read("data/pretrainedResnet_quant.tflite");
    flatbuffers::Verifier verifier(reinterpret_cast<uint8_t*>(raw.data()), raw.size());
    VERIFY(VerifyModelBuffer(verifier));
    auto graph = GetModel(raw.data());
    auto sg = graph->subgraphs()->Get(0);
    auto ts = sg->tensors();
    auto op = sg->operators()->Get(6);
    VERIFY(op->inputs()->Get(0) == 25 && op->inputs()->Get(1) == 13);
    VERIFY(op->inputs()->Get(2) == 19 && op->outputs()->Get(0) == 28);
    auto si = ts->Get(25)->quantization(), so = ts->Get(28)->quantization();
    VERIFY(si->zero_point()->Get(0) == -128 && so->zero_point()->Get(0) == -17);
    auto tensor = [&](int n) { return graph->buffers()->Get(ts->Get(n)->buffer())->data(); };
    auto weights = tensor(13), biases = tensor(19);
    VERIFY(weights->size() == 512 && biases->size() == 128);

    int32_t m[32], s[32], corr[32];
    uint64_t total = 0, wrong_plus = 0, wrong_plus_after = 0, neg = 0, ties = 0, zero = 0;
    int lo = INT32_MAX, hi = INT32_MIN;
    for (int j = 0; j < 32; ++j) {
        double q = double(si->scale()->Get(0)) * ts->Get(13)->quantization()->scale()->Get(j)
                   / so->scale()->Get(0);
        QuantizeMultiplier(q, &m[j], &s[j]);
        s[j] = -s[j];
        VERIFY(s[j] >= 7 && s[j] <= 9 && m[j] > 0);
        int32_t bias;
        std::memcpy(&bias, biases->data() + 4*j, 4);
        int l = bias, h = bias, c = bias;
        for (int k = 0; k < 16; ++k) {
            int w = int8_t(weights->Get(16*j + k));
            l += std::min(0, 255*w);
            h += std::max(0, 255*w);
            c += 128*w;
        }
        corr[j] = c;
        lo = std::min(lo, l);
        hi = std::max(hi, h);
        // This interval may contain integers that no possible activation vector realizes.
        for (int z = l; z <= h; ++z) {
            int32_t a = stock(z, m[j], s[j]);
            int32_t p = candidate(z, m[j], s[j], true);
            VERIFY(a == candidate(z, m[j], s[j]));
            VERIFY(a == magnitude(z, m[j], s[j]));
            wrong_plus += a != p;
            wrong_plus_after += clip(a) != clip(p);
            neg += z < 0;
            zero += z == 0;
            ++total;
            ties += z < 0 && ((int64_t(z)*m[j]) & 0x7fffffff) == 0x40000000;
        }
    }
    VERIFY(neg > 0 && wrong_plus_after > 0 && zero > 0 && ties == 0);
    std::cout << "32 channels z=[" << lo << "," << hi << "] total=" << total
              << " negatives=" << neg << " zero=" << zero << " negative_first_half_ties=" << ties
              << " mismatch_before_clip=0 always_plus_errors=" << wrong_plus
              << " always_plus_after_clip=" << wrong_plus_after << "\n";

    for (std::string name : {"chelsea", "coffee"}) {
        auto x = read("out/" + name + "-t25.i8"), q = read("out/" + name + "-t28.i8");
        VERIFY(x.size() == 16384 && q.size() == 8192);
        int negatives = 0, errors = 0;
        for (int y = 0; y < 16; ++y) {
            for (int u = 0; u < 16; ++u) {
                for (int j = 0; j < 32; ++j) {
                    int z = corr[j];
                    for (int k = 0; k < 16; ++k) {
                        const int at = (y*2*32 + u*2)*16 + k;
                        z += int8_t(x[at]) * int8_t(weights->Get(16*j + k));
                    }
                    const int result = candidate(z, m[j], s[j]);
                    VERIFY(result == stock(z, m[j], s[j]));
                    VERIFY(clip(result) == int8_t(q[(y*16 + u)*32 + j]));
                    negatives += z < 0;
                    errors += clip(candidate(z, m[j], s[j], true)) != clip(result);
                }
            }
        }
        std::cout << name << " real T28=8192/8192 negative_z=" << negatives
                  << " always_plus_after_clip=" << errors << "\n";
    }

    const int z0 = -127, m0 = 1 << 30, s0 = 7;
    VERIFY(stock(z0, m0, s0) == 0 && candidate(z0, m0, s0) == 0 && magnitude(z0, m0, s0) == -1);
    std::cout << "outside profile (z=-127,M=1073741824,s=7) stock_q=" << clip(stock(z0, m0, s0))
              << " signed_q=" << clip(candidate(z0, m0, s0))
              << " abs_q=" << clip(magnitude(z0, m0, s0)) << "\n";

    // Additional checks, not distinct-domain counts: boundary cases can overlap the ties.
    int64_t extra = 0;
    for (int shift = 1; shift <= 29; ++shift) {
        for (int z = -262143; z < 0; z += 2) {
            VERIFY(candidate(z, m0, shift) == stock(z, m0, shift));
            ++extra;
        }
        for (int z : {-536870912, -536870911, -1, 0, 1, 536870910, 536870911}) {
            for (int mult : {1, 1073741823, 1073741824, 1073741825, 2147483647}) {
                VERIFY(candidate(z, mult, shift) == stock(z, mult, shift));
                ++extra;
            }
        }
    }
    std::cout << "additional controlled ties and boundaries=" << extra
              << " mismatch=0 (not exhaustive general domain)\n";
}
