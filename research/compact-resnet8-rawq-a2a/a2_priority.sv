module a2_priority (
 input wire rq_mode, matched_rsp, data_fault, fault_write,
 input wire native_err, input wire [3:0] native_code,
 input wire meta_bad, wrong_done, orphan, dma_agu_bad, timeout_event,
 input wire p_invalid, q_invalid,
 output reg [7:0] fault_code, output reg [1:0] meta_source
);
 always @* begin
  meta_source=0;
  if (matched_rsp && data_fault)         fault_code = fault_write ? 8'h11 : 8'h10;
  else if (native_err || native_code>=4) fault_code = 8'h12;
  else if (meta_bad || wrong_done) begin  fault_code = 8'h13; meta_source=1; end
  else if (rq_mode && p_invalid) begin   fault_code = 8'h13; meta_source=2; end
  else if (rq_mode && q_invalid) begin   fault_code = 8'h13; meta_source=3; end
  else if (orphan || dma_agu_bad)        fault_code = 8'h14;
  else if (timeout_event)                fault_code = 8'h15;
  else                                   fault_code = 0;
 end
endmodule
