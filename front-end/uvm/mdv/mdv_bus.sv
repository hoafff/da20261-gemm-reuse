`timescale 1ns/1ps
package mdv_types;
  typedef struct packed {
    logic rst;
    logic launch;
    logic start;
    logic stop_job;
    logic fatal;
    logic lock;
    logic halt;
    logic [2:0] state;
    logic [31:0] err_info;
    logic [15:0] m;
    logic [15:0] n;
    logic [15:0] k;
    logic [31:0] a;
    logic [31:0] b;
    logic [31:0] c;
    logic [1:0] pending;
    logic [1:0] irqen;
    logic irq;
    logic isr;
    logic pbad;
    logic w1c;
    logic [7:0] code;
    logic [31:0] err_addr;
    logic iv;
    logic ir;
    logic [31:0] idata;
    logic [3:0] ikeep;
    logic ilast;
    logic ov;
    logic ordy;
    logic [31:0] odata;
    logic [3:0] okeep;
    logic olast;
    logic done_pulse;
    logic [6:0] quota;
    logic req;
    logic rdy;
    logic wr;
    logic [31:0] addr;
    logic [31:0] data;
    logic held;
    logic debt;
    logic rv;
    logic err;
    logic rdok;
    logic wrok;
    logic [31:0] reply;
    logic pack;
    logic last_ack;
    logic ram;
    logic [11:0] p0idx;
    logic [31:0] p0data;
    logic p0wr;
    logic [3:0] p0mask;
    logic cpu;
    logic contention;
    logic [31:0] cpuaddr;
    logic [31:0] cpurd;
    logic cpurv;
    logic cpuerr;
  } sample_t;

  // Pre-edge sample, SPEC sections 5-7. In these positive firmware sequences
  // there are no configuration rejects. A fault takes a separate path.
  // Track START -> native command -> complete without using DUT state
  // as an oracle. Completion becomes visible in pending on the next edge.
  typedef enum logic [2:0] {
    PHASE_OK, EARLY_PENDING, WRONG_STATE, BAD_COMMAND, NO_OWNER
  } phase_check_t;

  function automatic phase_check_t check_job_phase(
      input sample_t s, input bit has_jobs, active, stream_open, waiting_cpu);
    localparam logic [2:0] IDLE=0, PENDING=1, ACTIVE=2, SUCCESS=3;
    logic [2:0] expected;
    expected = active ? (stream_open ? ACTIVE : PENDING) : (has_jobs ? SUCCESS : IDLE);
    if (!waiting_cpu && s.pending!==2'b00) return EARLY_PENDING;
    if (s.state!==expected) return WRONG_STATE;
    if (s.start && (!active || stream_open)) return BAD_COMMAND;
    if (!stream_open && {s.req,s.rv,s.ram,s.held,s.debt,s.rdok,s.wrok,s.pack,s.last_ack,
                         s.iv,s.ov,s.quota,s.done_pulse,s.stop_job}!=='0) return NO_OWNER;
    return PHASE_OK;
  endfunction
endpackage

interface mdv_bus(input bit clk);
  wire mdv_types::sample_t s;
  bit stall;
endinterface
