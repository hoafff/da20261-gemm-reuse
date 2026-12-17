// Retain the Op6/Op7 boundary on the host, not on the target MCU.
// Inference and the two independent reference paths use the locked TFLite sources.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include "tensorflow/lite/c/builtin_op_data.h"
#include "tensorflow/lite/interpreter.h"
#include "tensorflow/lite/kernels/internal/quantization_util.h"
#include "tensorflow/lite/kernels/internal/reference/integer_ops/conv.h"
#include "tensorflow/lite/kernels/register.h"
#include "tensorflow/lite/model.h"

#if !defined(NDEBUG) || !defined(TFLITE_WITHOUT_XNNPACK) || \
    defined(__FAST_MATH__) || defined(USE_NEON) || defined(TFLITE_SINGLE_ROUNDING)
#error Unexpected TFLite mode
#endif

namespace tflite { namespace ops { namespace builtin {
TfLiteRegistration* Register_ADD_REF();
TfLiteRegistration* Register_CONVOLUTION_REF();
}}}

using namespace tflite;
using I8Buffer = std::vector<int8_t>;
using Data = std::map<int, I8Buffer>;
using Shape = std::vector<int>;
using Resolver = ops::builtin::BuiltinOpResolver;
enum Mode { Normal, KeepTaps, ReferenceKernels };

#define VERIFY(e) do { if (!(e)) throw std::runtime_error( \
    std::string("line ") + std::to_string(__LINE__) + " failed: " + #e); } while (false)
#define PASS(e) VERIFY((e) == kTfLiteOk)

static Shape shape(const TfLiteIntArray* d) {
    VERIFY(d);
    return Shape(d->data, d->data + d->size);
}

static void tensor(Interpreter& t, int id, Shape dims, float scale, int zp) {
    const auto p = t.tensor(id);
    VERIFY(p && p->type == kTfLiteInt8 && !p->delegate);
    VERIFY(shape(p->dims) == dims);
    VERIFY(p->params.scale == scale && p->params.zero_point == zp);
    size_t bytes = 1;
    for (int d : dims) bytes *= d;
    VERIFY(p->bytes == bytes);
}

static void check(Interpreter& t, Resolver& resolver, bool taps) {
    const Shape codes =    {3,3,3,0,3,3,3,0,3,3,3,0,1,22,9,25};
    const Shape versions = {3,3,3,2,3,3,3,2,3,3,3,2,2,1,4,2};
    const std::vector<Shape> inputs = {
        {0,8,3}, {22,9,4}, {23,10,17}, {22,24}, {25,11,5}, {26,12,18},
        {25,13,19}, {28,27}, {29,14,6}, {30,15,20}, {29,16,21}, {32,31},
        {33}, {34,2}, {35,7,1}, {36}
    };
    VERIFY(t.inputs() == Shape({0}));
    VERIFY(t.outputs() == (taps ? Shape({37,25,27,28,29}) : Shape({37})));
    VERIFY(t.execution_plan().size() == 16);
    for (int i = 0; i < 16; ++i) {
        VERIFY(t.execution_plan().at(i) == i);
        auto node = t.node_and_registration(i);
        VERIFY(node && !node->first.delegate && !node->second.custom_name);
        const auto& reg = node->second;
        VERIFY(reg.builtin_code == codes.at(i) && reg.version == versions.at(i));
        auto op = static_cast<BuiltinOperator>(codes.at(i));
        auto want = resolver.FindOp(op, versions.at(i));
        VERIFY(want && reg.invoke == want->invoke && reg.prepare == want->prepare);
        VERIFY(shape(node->first.inputs) == inputs.at(i));
        VERIFY(shape(node->first.outputs) == Shape({i + 22}));
    }
    auto c = static_cast<const TfLiteConvParams*>(t.node_and_registration(6)->first.builtin_data);
    VERIFY(c && c->stride_height == 2 && c->stride_width == 2);
    VERIFY(c->dilation_height_factor == 1 && c->dilation_width_factor == 1);
    VERIFY(c->activation == kTfLiteActNone && c->padding == kTfLitePaddingSame);
    for (int k : {3, 7}) {
        auto a = static_cast<const TfLiteAddParams*>(t.node_and_registration(k)->first.builtin_data);
        VERIFY(a && a->activation == kTfLiteActRelu);
    }
    tensor(t,  0, {1,32,32,3},  1.f, -128);
    tensor(t, 25, {1,32,32,16}, 0.050945673137903214f, -128);
    tensor(t, 27, {1,16,16,32}, 0.11311884224414825f, 4);
    tensor(t, 28, {1,16,16,32}, 0.044761426746845245f, -17);
    tensor(t, 29, {1,16,16,32}, 0.0532362163066864f, -128);
    tensor(t, 37, {1,10},       0.00390625f, -128);

    // Check retained outputs are disjoint, not sequential views of a reused arena.
    std::vector<std::pair<uintptr_t, uintptr_t>> ranges;
    for (int id : t.outputs()) {
        const auto p = t.tensor(id);
        auto first = reinterpret_cast<uintptr_t>(p->data.raw);
        VERIFY(first);
        ranges.emplace_back(first, first + p->bytes);
    }
    std::sort(ranges.begin(), ranges.end());
    for (size_t i = 1; i < ranges.size(); ++i)
        VERIFY(ranges[i-1].second <= ranges[i].first);
}

static I8Buffer read_tensor(Interpreter& t, int id) {
    const auto p = t.typed_tensor<int8_t>(id);
    VERIFY(p);
    return I8Buffer(p, p + t.tensor(id)->bytes);
}

static void check_projection(Interpreter& t, const Data& d) {
    auto w = t.tensor(13), b = t.tensor(19);
    VERIFY(w->type == kTfLiteInt8 && w->bytes == 512 && shape(w->dims) == Shape({32,1,1,16}));
    VERIFY(b->type == kTfLiteInt32 && b->bytes == 128 && shape(b->dims) == Shape({32}));
    for (auto p : {w, b}) {
        VERIFY(p->quantization.type == kTfLiteAffineQuantization);
        auto aq = static_cast<const TfLiteAffineQuantization*>(p->quantization.params);
        VERIFY(aq && aq->scale && aq->zero_point && aq->quantized_dimension == 0);
        VERIFY(aq->scale->size == 32 && aq->zero_point->size == 32);
        for (int j = 0; j < 32; ++j) {
            VERIFY(aq->zero_point->data[j] == 0);
            VERIFY(std::isfinite(aq->scale->data[j]) && aq->scale->data[j] > 0);
        }
    }
    auto sw = static_cast<const TfLiteAffineQuantization*>(w->quantization.params)->scale->data;
    auto sb = static_cast<const TfLiteAffineQuantization*>(b->quantization.params)->scale->data;
    ConvParams p = {};
    p.input_offset = 128;
    p.output_offset = -17;
    p.weights_offset = 0;
    p.stride_height = p.stride_width = 2;
    p.dilation_height_factor = p.dilation_width_factor = 1;
    p.padding_values.height = p.padding_values.width = 0;
    p.quantized_activation_min = -128;
    p.quantized_activation_max = 127;
    int32_t m[32], s[32];
    for (int j = 0; j < 32; ++j) {
        double scale = static_cast<double>(t.tensor(25)->params.scale) * sw[j];
        VERIFY(std::abs(scale - sb[j]) <= scale * 2e-7);
        QuantizeMultiplier(scale / t.tensor(28)->params.scale, m + j, s + j);
        VERIFY(m[j] > 0 && s[j] >= -9 && s[j] <= -7);
    }
    I8Buffer y(8192);
    reference_integer_ops::ConvPerChannel(
        p, m, s, RuntimeShape({1,32,32,16}), d.at(25).data(),
        RuntimeShape({32,1,1,16}), t.typed_tensor<int8_t>(13),
        RuntimeShape({32}), t.typed_tensor<int32_t>(19),
        RuntimeShape({1,16,16,32}), y.data());
    VERIFY(y == d.at(28));
}

static void check_add(Interpreter& t, const Data& d) {
    // An actual single-node ADD v2: Prepare and reference Eval with the original scales.
    Interpreter add;
    add.SetNumThreads(1);
    PASS(add.AddTensors(3));
    PASS(add.SetInputs({0,1}));
    PASS(add.SetOutputs({2}));
    const int ids[3] = {28,27,29};
    const char* names[3] = {"projection", "residual", "sum"};
    for (int j = 0; j < 3; j++)
        PASS(add.SetTensorParametersReadWrite(j, kTfLiteInt8, names[j], Shape({1,16,16,32}),
                                              t.tensor(ids[j])->params));
    auto a = static_cast<TfLiteAddParams*>(std::calloc(1, sizeof(TfLiteAddParams)));
    VERIFY(a);
    a->activation = kTfLiteActRelu;
    MutableOpResolver resolver;
    resolver.AddBuiltin(BuiltinOperator_ADD, ops::builtin::Register_ADD_REF(), 2);
    auto reg = resolver.FindOp(BuiltinOperator_ADD, 2);
    VERIFY(reg && reg->version == 2);
    PASS(add.AddNodeWithParameters({0,1}, {2}, nullptr, 0, a, reg));
    PASS(add.AllocateTensors());
    for (int j = 0; j < 2; ++j) {
        VERIFY(add.tensor(j)->bytes == 8192);
        std::memcpy(add.typed_tensor<int8_t>(j), d.at(ids[j]).data(), 8192);
    }
    PASS(add.Invoke());
    VERIFY(read_tensor(add, 2) == d.at(29));
}

static Data run(const FlatBufferModel& model, const I8Buffer& x, Mode mode) {
    const bool taps = mode != Normal;
    Resolver resolver;
    if (mode == ReferenceKernels) {
        resolver.AddBuiltin(BuiltinOperator_ADD, ops::builtin::Register_ADD_REF(), 2);
        resolver.AddBuiltin(BuiltinOperator_CONV_2D, ops::builtin::Register_CONVOLUTION_REF(), 3);
    }
    std::unique_ptr<Interpreter> interpreter;
    PASS(InterpreterBuilder(model, resolver)(&interpreter, 1));
    VERIFY(interpreter);
    auto& t = *interpreter;
    VERIFY(t.outputs() == Shape({37}));
    if (taps) PASS(t.SetOutputs({37,25,27,28,29}));
    PASS(t.AllocateTensors());
    check(t, resolver, taps);
    Data d;
    auto input = t.typed_tensor<int8_t>(0);
    VERIFY(input && x.size() == 3072);
    std::memcpy(input, x.data(), x.size());
    d[0] = read_tensor(t, 0);
    VERIFY(d.at(0) == x);
    PASS(t.Invoke());
    check(t, resolver, taps);
    for (int id : t.outputs()) d[id] = read_tensor(t, id);
    if (mode == KeepTaps) {
        check_projection(t, d);
        check_add(t, d);
    }
    std::cout << " mode=" << mode << " plan=16 delegates=0 threads=1 outputs="
              << t.outputs().size() << " passed\n";
    return d;
}

static void save(const std::string& file, const I8Buffer& x) {
    VERIFY(!std::ifstream(file).good());
    std::ofstream out(file, std::ios::binary);
    out.write(reinterpret_cast<const char*>(x.data()), x.size());
    out.close();
    VERIFY(out.good());
}

int main(int argc, char** argv) {
    try {
        VERIFY(argc == 3);
        const std::string base = argv[1], out = argv[2];
        auto model = FlatBufferModel::BuildFromFile((base + "/pretrainedResnet_quant.tflite").c_str());
        VERIFY(model);
        for (std::string name : {"chelsea", "coffee"}) {
            std::ifstream f(base + "/work/" + name + "-input.i8", std::ios::binary);
            I8Buffer x(3072);
            VERIFY(f.read(reinterpret_cast<char*>(x.data()), 3072) && f.peek() == EOF);
            std::cout << name << '\n';
            const auto normal = run(*model, x, Normal);
            const auto data = run(*model, x, KeepTaps);
            const auto ref = run(*model, x, ReferenceKernels);
            VERIFY(normal.at(37) == data.at(37) && ref == data);
            save(out + "/" + name + "-t37-normal.i8", normal.at(37));
            for (auto& item : data)
                save(out + "/" + name + "-t" + std::to_string(item.first) + ".i8", item.second);
            std::cout << " T37=10/10; all taps match; ConvPerChannel=8192/8192; ADD_REF=8192/8192\n";
        }
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
