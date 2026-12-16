module a0_fork(
 input wire raw_v,writer_ready,u_ready,meta_ready,q_pending,monitor_live,pending,over_budget,
 output wire raw_ready,writer_v,u_v,excess
);
 wire side=meta_ready&&!q_pending;
 assign raw_ready=writer_ready&&u_ready&&side;
 assign writer_v=raw_v&&u_ready&&side;
 assign u_v=raw_v&&writer_ready&&side;
 assign excess=monitor_live&&raw_v&&(pending||over_budget);
endmodule
