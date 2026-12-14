// Compare the complete compact stream, including tail keep and packet LAST.
// The reference is generated from logical matrix rows, never observed C.
function void check_core(sample_t s);
  int grant;
  grant=0;
  if (s.done_pulse!==expect_done)
    `uvm_fatal("CORE_DONE_TIMING",$sformatf("job=%0d expected done=%b",jobs,expect_done))
  expect_done=s.ov && s.ordy && s.olast;
  if (s.iv && s.ir) begin
    if (idx_in>=ninputs || s.ikeep!==4'(keep[idx_in]) ||
        s.ilast!==(idx_in==ninputs-1) || s.idata!==frames[idx_in])
      `uvm_fatal("CORE_INPUT",$sformatf("job=%0d beat=%0d data=%08x/%08x keep=%x/%x last=%b",
        jobs,idx_in,s.idata,frames[idx_in],s.ikeep,keep[idx_in],s.ilast))
    grant=credit[idx_in];
    idx_in++;
  end
  if (s.ov && s.ordy) begin
    if (idx_out>=size || idx_out>=quota || idx_out!=replies ||
        s.okeep!=15 || s.olast!==(idx_out==size-1))
      `uvm_fatal("CORE_ORDER",$sformatf("job=%0d slot=%0d budget=%0d",jobs,idx_out,quota))
    if (s.odata!==result[ix[idx_out]])
      `uvm_fatal("CORE_VALUE",$sformatf("job=%0d C[%0d] got=%08x expected=%08x",
                 jobs,ix[idx_out],s.odata,result[ix[idx_out]]))
    idx_out++;
  end
  if (s.quota!==7'(grant))
    `uvm_fatal("CORE_QUOTA",$sformatf("job=%0d input=%0d quota=%0d/%0d",jobs,idx_in,s.quota,grant))
  quota+=grant;
  if (s.done_pulse) begin
    if (idx_in!=ninputs || idx_out!=size || ndone!=0)
      `uvm_fatal("CORE_DONE","premature or duplicate native completion")
    ndone++;
  end
endfunction
