// Exercise the APB admission contract on the Verilated production controller.
#include "Vr4_control.h"
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>

using Word = std::uint32_t;
using Wide = std::uint64_t;
using Triple = std::array<Word, 3>;

struct Job {
  Word m = 1, n = 1, k = 1;
  Triple base{0x1000, 0x2000, 0x3000};
  Word watchdog = 0;
};

struct Expect {
  Word code = 0, address = 0, panels = 0;
  std::array<Wide, 3> end{};
};

Expect oracle(const Job &j) {
  Expect e;
  if (j.m < 1 || j.m > 32 || j.n < 1 || j.n > 32 || j.k < 1 || j.k > 128)
    return {1};
  auto padded = [](Wide size) { return 4 * ((size + 3) / 4); };
  std::array<Wide, 3> size{padded(Wide(j.m) * j.k), padded(Wide(j.k) * j.n),
                           4ULL * j.m * j.n};
  for (unsigned i = 0; i < 3; ++i) {
    if (j.base[i] % 8 != 0)
      return {2, j.base[i]};
    e.end[i] = Wide(j.base[i]) + size[i];
  }
  for (unsigned i = 0; i < 3; ++i)
    if (e.end[i] > 16384)
      return {3, j.base[i]};
  for (unsigned i = 0; i < 3; ++i)
    for (unsigned k = i + 1; k < 3; ++k)
      if (std::max<Wide>(j.base[i], j.base[k]) < std::min(e.end[i], e.end[k]))
        return {4, j.base[k]};
  if (j.watchdog > 0 && j.watchdog < 4096)
    return {5};
  e.panels = ((j.m - 1) / 8 + 1) * ((j.n - 1) / 8 + 1);
  return e;
}

class Bench {
  Vr4_control dut;
  std::array<unsigned, 6> counts{};
  unsigned shape_count = 0, boundary_count = 0;

  void tick() {
    dut.clk = 1;
    dut.eval();
    dut.clk = 0;
    dut.eval();
  }

  void equal(const std::string &label, Wide actual, Wide expected) const {
    if (actual != expected)
      throw std::runtime_error(label + " expected=" + std::to_string(expected) +
                               " observed=" + std::to_string(actual));
  }

  void write(Word offset, Word value, bool bad, bool launch) {
    dut.sel = 1;
    dut.enable = 0;
    dut.wr = 1;
    dut.addr = offset;
    dut.wd = value;
    dut.strb = 15;
    dut.eval();
    equal("SETUP ready", dut.ready, 1);
    equal("SETUP side effects", dut.err | dut.launch, 0);
    tick();
    dut.enable = 1;
    dut.eval();
    equal("ACCESS ready", dut.ready, 1);
    equal("ACCESS err", dut.err, bad);
    equal("ACCESS launch", dut.launch, launch);
    tick();
    dut.sel = 0;
    dut.enable = 0;
  }

  Word read(Word offset) {
    dut.sel = 1;
    dut.enable = 0;
    dut.wr = 0;
    dut.addr = offset;
    dut.strb = 0;
    dut.eval();
    tick();
    dut.enable = 1;
    dut.eval();
    equal("CSR read ready", dut.ready, 1);
    equal("CSR read err", dut.err, 0);
    Word value = dut.rd;
    tick();
    dut.sel = 0;
    dut.enable = 0;
    return value;
  }

public:
  Bench() {
    dut.clk = dut.rst_n = dut.sel = dut.enable = dut.wr = 0;
    dut.cmd_ready = dut.quiet = dut.dready = dut.dma_quiet_next = 1;
    dut.core_busy = dut.native_done = dut.native_err = dut.native_code = 0;
    dut.cpu_debt = dut.slot_full = dut.reader_end = dut.reader_b = 0;
    dut.in_panel = dut.in_chunk = dut.infire = dut.outfire = dut.olast = 0;
    dut.in_stall = dut.out_stall = dut.ikeep = dut.okeep = dut.dreq = dut.dwr = dut.drv = 0;
    dut.data_fault = dut.fault_write = dut.fault_addr = dut.meta_bad = dut.last_ack = dut.panel_ack = 0;
    dut.committed = dut.dma_held = dut.dma_debt = dut.dma_orphan = dut.dma_agu_bad = 0;
    dut.dma_diag_valid = dut.dma_diag_write = dut.dma_diag_accepted = dut.dma_diag_addr = 0;
    dut.dma_diag_panel = dut.dma_diag_chunk = dut.stream_panel = dut.native_tag_valid = 0;
    dut.native_panel = dut.native_chunk = 0;
  }

  void check(const Job &j, bool shape = false) {
    Expect e = oracle(j);
    try {
      dut.rst_n = dut.sel = dut.enable = 0;
      dut.cmd_ready = 1;
      dut.eval();
      tick();
      dut.rst_n = 1;
      std::array<Word, 7> staging{j.m, j.n, j.k, j.base[0], j.base[1], j.base[2], j.watchdog};
      for (unsigned i = 0; i < staging.size(); ++i)
        write(0x20 + 4 * i, staging[i], false, false);
      write(0x18, 1, e.code != 0, e.code == 0);
      // Hold the command at the consumer so diagnostics can be read through normal APB cycles.
      dut.cmd_ready = 0;
      dut.eval();
      equal("cmd", dut.cmd, e.code == 0);
      std::array<Word, 9> latched{dut.m, dut.n, dut.k, dut.a, dut.b, dut.c, dut.end_a, dut.end_b, dut.end_c};
      for (unsigned i = 0; i < latched.size(); ++i) {
        Wide wanted = i < 6 ? staging[i] : e.end[i - 6];
        equal("descriptor[" + std::to_string(i) + "]", latched[i], e.code ? 0 : wanted);
      }
      Word status = read(0x1c);
      equal("state", (status >> 8) & 7, e.code ? 4 : 1);
      equal("busy/error/done", status & 7, e.code ? 4 : 1);
      equal("panel count", (read(0x3c) >> 8) & 31, e.panels);
      equal("pending", read(0x40), e.code ? 2 : 0);
      equal("error code", read(0x48), e.code);
      equal("error address", read(0x4c), e.address);
      Word info = e.code == 0 ? 0 : (e.code >= 2 && e.code <= 4 ? 0xffff0101 : 0xffff0001);
      equal("error info", read(0x50), info);
    } catch (const std::exception &error) {
      std::cerr << "PREFLIGHT_MISMATCH m=" << j.m << " n=" << j.n << " k=" << j.k << std::hex
                << " a=0x" << j.base[0] << " b=0x" << j.base[1] << " c=0x" << j.base[2]
                << std::dec << " wd=" << j.watchdog << " code=" << e.code << " " << error.what() << "\n";
      throw;
    }
    ++counts[e.code];
    shape ? ++shape_count : ++boundary_count;
  }

  void sweep() {
    constexpr Word max = std::numeric_limits<Word>::max();
    // First vector is also the predeclared mutation witness. A ends at exactly 2^32.
    check({2, 1, 4, {0xfffffff8, 0x2000, 0x3000}, 0});
    for (Word m = 1; m <= 32; ++m)
      for (Word n = 1; n <= 32; ++n)
        for (Word k = 1; k <= 128; ++k)
          check({m, n, k}, true);
    for (unsigned pos = 0; pos < 3; ++pos) {
      for (Word base : {0u, 0xff8u, 0x1000u, 0x1ff8u, 0x2000u, 0x2008u, 0x3ff0u, 0x3ff8u,
                        0x3ffcu, 0x4000u, 0x4008u, 0x80000000u, max - 7, max}) {
        for (Word k : {1u, 7u, 8u, 9u, 127u, 128u}) {
          Job j{2, 2, k};
          j.base[pos] = base;
          check(j);
        }
      }
      for (Word dim : {0u, 33u, 129u, 0x10001u, 0x80000001u, max}) {
        Job j;
        if (pos == 0) j.m = dim;
        if (pos == 1) j.n = dim;
        if (pos == 2) j.k = dim;
        check(j);
        j.base = {1, 0x4000, 0x4000};
        j.watchdog = 1;
        check(j);
      }
    }
    for (Word a : {0xff8u, 0x1000u, 0x1008u, 0x1010u})
      for (Word b : {0xff8u, 0x1000u, 0x1008u, 0x1010u})
        for (Word c : {0xfe8u, 0x1000u, 0x1008u, 0x1010u})
          for (Word wd : {0u, 1u, 4095u, 4096u, max})
            check({2, 1, 4, {a, b, c}, wd});
    for (Word base : {0x3ff0u, 0x3ff8u, 0x4000u})
      for (unsigned pos = 0; pos < 3; ++pos) {
        Job j{2, 2, 4};
        j.base[pos] = base;
        check(j);
      }
    dut.final();
    std::cout << "PREFLIGHT_PASS shapes=" << shape_count << " boundary=" << boundary_count;
    for (unsigned c = 0; c < counts.size(); ++c)
      std::cout << " code" << c << "=" << counts[c];
    std::cout << "\n";
  }
};

int main() {
  try {
    Bench bench;
    bench.sweep();
    return EXIT_SUCCESS;
  } catch (const std::exception &) {
    return EXIT_FAILURE;
  }
}
