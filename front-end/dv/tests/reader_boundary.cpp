#include "Vcompact_reader_boundary.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using Word = std::uint32_t;
using Count = std::uint64_t;

struct Job {
    int m, n, k;
    Word a, b, c;
};

struct Beat {
    Word value;
    unsigned keep, panel, chunk, quota;
    bool b, last;
};

struct Read {
    Word address;
    unsigned panel, chunk;
    bool b;
};

struct Coverage {
    Count jobs = 0, cycles = 0, reads = 0, beats = 0, writes = 0;
    Count held = 0, output_stalls = 0, simultaneous = 0, last_ram = 0, competing_writes = 0;
    Count crossing_banks = 0, saved_frames = 0, reload_frames = 0, panel15 = 0, chunk1 = 0;
    std::array<Count, 4> final_keeps{};
};

static Word padded(Word bytes) { return (bytes + 3u) & ~3u; }
static Word slot(Word bytes) { return (bytes + 7u) & ~7u; }

class Oracle {
  public:
    std::array<std::uint8_t, 16384> ram;
    std::vector<Beat> beats;
    std::vector<Read> reads;
    unsigned retained = 0, reloaded = 0;

    static std::uint8_t element(bool b, unsigned i) {
        const Word value = i * 137u + (i >> 2) * 29u + (i >> 7) * 97u + (b ? 83 : 19);
        return static_cast<std::uint8_t>(value ^ (value >> 9));
    }

    Oracle(const Job &j, unsigned poison) {
        ram.fill(static_cast<std::uint8_t>(poison));
        for (int i = 0; i < j.m * j.k; ++i)
            ram.at(j.a + i) = element(false, i);
        for (int i = 0; i < j.k * j.n; ++i)
            ram.at(j.b + i) = element(true, i);
        unsigned panel = 0;
        for (int r = 0; r < j.m; r += 8) {
            const int rows = std::min(8, j.m - r);
            for (int c = 0; c < j.n; c += 8, ++panel) {
                const int cols = std::min(8, j.n - c);
                for (int t = 0; t < j.k; t += 64) {
                    const int depth = std::min(64, j.k - t);
                    const unsigned chunk = static_cast<unsigned>(t / 64);
                    // Each new column panel may reuse the complete compact A row strip.
                    if (c == 0 || rows * j.k > 512) {
                        std::vector<Word> offsets;
                        for (int i = r; i < r + rows; ++i)
                            for (int k = t; k < t + depth; ++k)
                                offsets.push_back(i * j.k + k);
                        frame(false, j.a, offsets, panel, chunk, false, 0);
                        if (c)
                            ++reloaded;
                    } else {
                        ++retained;
                    }
                    std::vector<Word> offsets;
                    for (int k = t; k < t + depth; ++k)
                        for (int x = c; x < c + cols; ++x)
                            offsets.push_back(k * j.n + x);
                    const bool end_k = t + depth == j.k;
                    frame(true, j.b, offsets, panel, chunk, end_k && r + rows == j.m && c + cols == j.n,
                          end_k ? rows * cols : 0);
                }
            }
        }
    }

    Word response(Word address) const {
        Word value = 0;
        for (unsigned i = 0; i < 4; ++i)
            value |= Word(ram.at(address + i)) << (8 * i);
        return value;
    }

  private:
    void frame(bool b, Word base, const std::vector<Word> &offsets, unsigned panel, unsigned chunk, bool last,
               unsigned quota) {
        std::optional<Word> previous;
        for (unsigned i = 0; i < offsets.size(); i += 4) {
            Word value = 0;
            unsigned keep = 0;
            for (unsigned k = i; k < std::min<std::size_t>(i + 4, offsets.size()); ++k) {
                const Word word = (base + offsets[k]) & ~Word(3);
                if (previous != word)
                    reads.push_back({word, panel, chunk, b});
                previous = word;
                value |= Word(element(b, offsets[k])) << (8 * (k - i));
                keep |= 1u << (k - i);
            }
            const bool final = i + 4 >= offsets.size();
            beats.push_back({value, keep, panel, chunk, final ? quota : 0, b, last && final});
        }
    }
};

struct Tx {
    Word address, value;
    bool write;
};

class Simulation {
    Vcompact_reader_boundary d;
    void step() {
        d.clk = 1;
        d.eval();
        d.clk = 0;
        d.eval();
    }

    static std::string where(const Job &j, Word cycle) {
        std::ostringstream s;
        s << " m=" << j.m << " n=" << j.n << " k=" << j.k << " cycle=" << cycle;
        return s.str();
    }

  public:
    void run(const Job &j, bool stress, unsigned poison, Coverage &cover) {
        Oracle ref(j, poison);
        d.rst_n = 0;
        d.clk = 0;
        d.start = 0;
        d.ready = d.ir = d.rv = d.want_w = 0;
        d.m = j.m;
        d.n = j.n;
        d.k = j.k;
        d.a = j.a;
        d.b = j.b;
        d.c = j.c;
        d.end_a = j.a + padded(j.m * j.k);
        d.end_b = j.b + padded(j.k * j.n);
        d.end_c = j.c + 4 * j.m * j.n;
        d.rdata = d.wa = d.wd = 0;
        if (d.end_a > 0x4000 || d.end_b > 0x4000 || d.end_c > 0x4000 || ((j.a | j.b | j.c) & 7) ||
            (j.a < d.end_b && j.b < d.end_a) || (j.a < d.end_c && j.c < d.end_a) ||
            (j.b < d.end_c && j.c < d.end_b))
            throw std::runtime_error("invalid input object placement");
        d.eval();
        step();
        d.rst_n = 1;
        d.start = 1;
        d.eval();
        step();
        d.start = 0;
        std::optional<Tx> reserved, owed;
        std::optional<Beat> held_beat;
        unsigned due = 0, issued = 0, streamed = 0, writes = 0, accepted_reads = 0;
        for (unsigned cycle = 0; cycle < 1000000; ++cycle) {
            d.ready = !stress || cycle % 13 >= 4;
            d.ir = !stress || cycle % 17 >= 7;
            d.rv = owed.has_value() && cycle == due;
            d.rdata = owed && !owed->write ? ref.response(owed->address) : 0x96ab5c17;
            d.want_w = stress && !d.done && cycle % 11 <= 2;
            d.wa = j.c + 4 * (writes % (j.m * j.n));
            d.wd = 0xa53b0000u + writes;
            d.eval();
            const auto fail = [&](const char *reason) {
                throw std::runtime_error(std::string(reason) + where(j, cycle));
            };
            if (d.agu) {
                if (d.req || d.take_r || d.take_w)
                    fail("invalid AGU candidate reached the bus");
                std::ostringstream e;
                e << "AGU_BAD" << where(j, cycle) << " object=" << (d.is_b ? 'B' : 'A') << " address=0x"
                  << std::hex << d.ra << std::dec << " accepted_reads=" << accepted_reads;
                throw std::runtime_error(e.str());
            }
            if (d.orphan || bool(d.debt) != owed.has_value() || bool(d.held) != reserved.has_value())
                fail("bad response ownership or held request");
            if (bool(d.read_ok) != bool(d.rv && !owed->write) ||
                bool(d.write_ok) != bool(d.rv && owed->write))
                fail("response kind changed");
            if (d.rv)
                owed.reset();
            if (d.take_r) {
                if (!d.want_r || d.want_w)
                    fail("read reserved without priority");
                if (issued >= ref.reads.size())
                    fail("unexpected extra read");
                const auto &read = ref.reads[issued++];
                if (d.overflow || d.ra != read.address || d.panel != read.panel || d.chunk != read.chunk ||
                    bool(d.is_b) != read.b)
                    fail("read trace address, tag or kind");
                if (reserved)
                    fail("double reservation");
                reserved = Tx{d.ra, 0, false};
            }
            if (d.take_w) {
                if (!d.want_w)
                    fail("write reserved without an offer");
                if (reserved)
                    fail("double write reservation");
                reserved = Tx{d.wa, d.wd, true};
                ++writes;
                ++cover.writes;
                if (d.want_r)
                    ++cover.competing_writes;
            }
            if (bool(d.req) != reserved.has_value())
                fail("visible offer differs from saved producer");
            if (reserved) {
                if (d.addr != reserved->address || d.wr != reserved->write || d.data != reserved->value)
                    fail("bus payload differs from reservation");
                if (d.ready) {
                    if (owed)
                        fail("two outstanding requests");
                    owed = reserved;
                    reserved.reset();
                    due = cycle + 1 + (stress ? (cycle % 5) : 0);
                    if (!d.wr) {
                        ++accepted_reads;
                        ++cover.reads;
                    }
                    if (d.addr == 0x3ffc)
                        ++cover.last_ram;
                    if (d.rv)
                        ++cover.simultaneous;
                } else
                    ++cover.held;
            }
            if (held_beat && (!d.iv || d.idata != held_beat->value || d.keep != held_beat->keep ||
                              bool(d.last) != held_beat->last || bool(d.is_b) != held_beat->b ||
                              d.panel != held_beat->panel || d.chunk != held_beat->chunk))
                fail("stall changed stream payload");
            if (d.iv) {
                if (streamed >= ref.beats.size())
                    fail("unexpected extra beat");
                const auto &beat = ref.beats[streamed];
                if (beat.value != d.idata || beat.keep != d.keep || beat.last != bool(d.last) ||
                    beat.b != bool(d.is_b) || beat.panel != d.panel || beat.chunk != d.chunk ||
                    (d.ir ? beat.quota : 0) != d.quota)
                    fail("stream, tail, quota or panel differs");
                if (d.ir) {
                    held_beat.reset();
                    ++streamed;
                    ++cover.beats;
                    if (beat.panel == 15)
                        ++cover.panel15;
                    if (beat.chunk == 1)
                        ++cover.chunk1;
                    if (beat.last) {
                        ++cover.final_keeps[__builtin_popcount(beat.keep) - 1];
                    }
                } else {
                    held_beat = beat;
                    ++cover.output_stalls;
                }
            } else if (d.quota || d.keep || d.last)
                fail("inactive beat has live metadata");
            ++cover.cycles;
            if (d.done && !owed && !reserved) {
                if (issued != ref.reads.size() || accepted_reads != issued || streamed != ref.beats.size())
                    fail("incomplete stream");
                ++cover.jobs;
                cover.saved_frames += ref.retained;
                cover.reload_frames += ref.reloaded;
                if (j.a / 2048 != (d.end_a - 1) / 2048 || j.b / 2048 != (d.end_b - 1) / 2048)
                    ++cover.crossing_banks;
                return;
            }
            step();
        }
        throw std::runtime_error("reader timeout");
    }
};

static Job position(int m, int n, int k, unsigned mode) {
    const Word a_bytes = slot(m * k), b_bytes = slot(k * n), c_bytes = slot(4 * m * n);
    // Put a different operand near the physical end; rotate the neighboring bank boundary too.
    switch (mode % 3) {
    case 0:
        return {m, n, k, 0x4000 - a_bytes, 0x7f8, 0x7f8 + b_bytes};
    case 1:
        return {m, n, k, 0x7f8, 0x4000 - b_bytes, 0x7f8 + a_bytes};
    default:
        return {m, n, k, 0x7f8, 0x7f8 + a_bytes, 0x4000 - c_bytes};
    }
}

static void summary(const char *name, const Coverage &c) {
    std::cout << name << " jobs=" << c.jobs << " cycles=" << c.cycles << " reads=" << c.reads
              << " beats=" << c.beats << " writes=" << c.writes << " held=" << c.held
              << " competing_writes=" << c.competing_writes << " output_stalls=" << c.output_stalls
              << " replacement=" << c.simultaneous << " final_word=" << c.last_ram
              << " bank_crossings=" << c.crossing_banks << " retained_frames=" << c.saved_frames
              << " reloaded_frames=" << c.reload_frames << " panel15=" << c.panel15 << " chunk1=" << c.chunk1;
    for (unsigned i = 0; i < 4; ++i)
        std::cout << " last_keep" << i + 1 << "=" << c.final_keeps[i];
    std::cout << '\n';
}

int main(int argc, char **argv) {
    try {
        Simulation sim;
        Coverage coverage;
        if (argc == 2 && std::string(argv[1]) == "--directed") {
            sim.run({1, 1, 8, 0x1ff8, 0x2000, 0x3ff8}, false, 0xa5, coverage);
            for (auto m : {1, 5, 8, 9, 17, 32})
                for (auto n : {1, 2, 3, 7, 9, 17, 32})
                    for (auto k : {1, 3, 4, 7, 63, 64, 65, 73, 74, 127, 128})
                        for (unsigned p : {0xa5u, 0x5au})
                            sim.run(position(m, n, k, m + 2 * n + k), true, p, coverage);
            summary("STRESS", coverage);
        } else if (argc == 3 && std::string(argv[1]) == "--row") {
            const int m = std::stoi(argv[2]);
            if (m < 1 || m > 32 || std::to_string(m) != argv[2])
                throw std::runtime_error("invalid M");
            for (int n = 1; n <= 32; ++n)
                for (int k = 1; k <= 128; ++k)
                    sim.run(position(m, n, k, m + n + k), false, 0xa5, coverage);
            std::cout << "M=" << m << " ";
            summary("SWEEP", coverage);
        } else
            throw std::runtime_error("use --directed or --row M");
        return 0;
    } catch (const std::exception &e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
