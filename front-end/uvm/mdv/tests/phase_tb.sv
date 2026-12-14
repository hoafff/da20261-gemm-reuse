`timescale 1ns/1ps
// Unit test of the observer contract shared by the smoke and VT-WRITE.
// Inputs are pre-edge samples and independent, explicitly chosen history.
// This does not drive the DUT, run firmware, or simulate UVM phases.
module phase_tb;
  import mdv_types::*;
  sample_t s;
  bit has_jobs, active, stream_open, waiting_cpu;
  int accepted, rejected;

  task automatic check(input phase_check_t want, input string label);
    phase_check_t got;
    got = check_job_phase(s,has_jobs,active,stream_open,waiting_cpu);
    if (got!==want) $fatal(1,"%s: expected=%0d got=%0d",label,want,got);
    if (want==PHASE_OK) accepted++;
    else rejected++;
  endtask

  initial begin
    // First APB START. Ownership of the streams does not change yet.
    s='0; s.rst=1; s.launch=1;
    check(PHASE_OK,"launch in IDLE");
    s.req=1; s.rdy=1; s.ram=1;
    check(NO_OWNER,"DMA accepted on launch");
    s.req=0; s.rdy=0; s.ram=0;
    s.ov=1; s.ordy=1;
    check(NO_OWNER,"output accepted on launch");
    s.ov=0; s.ordy=0;
    s.last_ack=1; check(NO_OWNER,"last ACK on launch"); s.last_ack=0;
    s.stop_job=1; check(NO_OWNER,"completion on launch"); s.stop_job=0;

    // Isolate phase order from latency: the artificial waiting sample is
    // NOT a legal delay under the unforced E1 bound in SPEC section 8.
    s.launch=0; s.state=1; s.lock=1; has_jobs=1; active=1;
    check(PHASE_OK,"abstract peer: command waiting");
    s.state=2; check(WRONG_STATE,"entry to ACTIVE without command"); s.state=1;
    s.start=1;
    check(PHASE_OK,"native handshake");
    s.iv=1; check(NO_OWNER,"input before ACTIVE"); s.iv=0;

    // A masked pulse would not be visible on the IRQ pin.
    s.start=0; s.state=2; stream_open=1;
    check(PHASE_OK,"active computation");
    s.pending=1; check(EARLY_PENDING,"masked DONE before completion");
    s.pending=2; check(EARLY_PENDING,"masked ERROR without fault"); s.pending=0;
    s.start=1; check(BAD_COMMAND,"second command"); s.start=0;
    s.state=1; check(WRONG_STATE,"lost ACTIVE"); s.state=2;
    s.stop_job=1; s.last_ack=1;
    check(PHASE_OK,"last ACK and completion before NBA");
    s.pending=1; check(EARLY_PENDING,"DONE already high at completion");

    // The separate CPU checker validates IRQ, the clear and readback.
    s='0; s.rst=1; s.state=3; s.pending=1;
    active=0; stream_open=0; waiting_cpu=1;
    check(PHASE_OK,"DONE visible after completion");
    s.state=0; check(WRONG_STATE,"lost SUCCESS"); s.state=3;
    s.start=1; check(BAD_COMMAND,"command after completion"); s.start=0;
    s.pending=0;
    check(PHASE_OK,"pending cleared after W1C");
    s.rdok=1; check(NO_OWNER,"late read response"); s.rdok=0;
    waiting_cpu=0; s.launch=1;
    check(PHASE_OK,"next launch from SUCCESS");
    if (accepted!=8 || rejected!=14) $fatal(1,"phase test inventory");
    $display("PHASE_CHECK_PASS accepted=%0d rejected=%0d",accepted,rejected);
    $finish;
  end
endmodule
