module fork_proof(input raw_v,writer_ready,u_ready,meta_ready,q_pending,monitor_live,pending,over_budget,
 output ok,mut_writer,mut_excess);
 wire rr,wv,uv,ex;
 a0_fork uut(raw_v,writer_ready,u_ready,meta_ready,q_pending,monitor_live,pending,over_budget,rr,wv,uv,ex);
 wire fire=raw_v && rr;
 wire wf=wv&&writer_ready,uf=uv&&u_ready;
 assign ok=(fire==wf)&&(wf==uf)&&
  (fire==(raw_v&&writer_ready&&u_ready&&meta_ready&&!q_pending))&&
  (ex==(monitor_live&&raw_v&&(pending||over_budget)));
 assign mut_writer=(fire==(raw_v&&writer_ready));
 assign mut_excess=(ex==(monitor_live&&uv&&(pending||over_budget)));
endmodule
