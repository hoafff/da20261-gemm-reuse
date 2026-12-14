// Consume the old debt *before* replacing it with any E1 acceptance.
function void check_dma(sample_t s);
  bit accepted;
  accepted=s.req && s.rdy;
  if (s.held!==held || s.debt!==debt || s.rv!==debt ||
      s.rdok!==(debt && !owed_write) || s.wrok!==(debt && owed_write))
    `uvm_fatal("DMA_DEBT","lost, duplicate or misrouted response")
  if (s.pack!==(s.wrok && last[replies]==1) || s.last_ack!==(s.wrok && replies==size-1))
    `uvm_fatal("DMA_ACK",$sformatf("job=%0d write=%0d incorrect panel boundary",jobs,replies))
  if (held && (!s.req || s.addr!==prev_addr || s.data!==prev_data || s.wr!==held_write))
    `uvm_fatal("DMA_HOLD","request changed under backpressure")
  if (s.wrok) begin
    if (s.pack) acks++;
    replies++;
  end
  if (s.rdok && (nread==0 || s.reply!==rdata[nread-1]))
    `uvm_fatal("DMA_READ_DATA",$sformatf("job=%0d read=%0d",jobs,nread))
  if (s.ram!==accepted || (accepted && (s.p0wr!==s.wr || s.addr!=int'(s.p0idx)*4 ||
       s.p0mask!==(s.wr ? 4'hf:4'h0))))
    `uvm_fatal("DMA_P0","physical address, direction, grant or mask mismatch")
  if (accepted) begin
    if (s.wr) begin
      if (nwrite>=size || nwrite>=idx_out || s.addr!='h3400+4*ix[nwrite])
        `uvm_fatal("DMA_ORDER",$sformatf("job=%0d write=%0d address=%08x",jobs,nwrite,s.addr))
      if (s.data!==result[ix[nwrite]] || s.p0data!==s.data)
        `uvm_fatal("DMA_WRITE_DATA",$sformatf("job=%0d write=%0d",jobs,nwrite))
      nwrite++;
    end else begin
      if (nread>=nreads || s.addr!==raddr[nread])
        `uvm_fatal("DMA_READ_ORDER",$sformatf("job=%0d read=%0d address=%08x expected=%08x",
                   jobs,nread,s.addr,raddr[nread]))
      nread++;
    end
  end
  held=s.req && !s.rdy; held_write=s.wr;
  debt=accepted; owed_write=s.wr;
  prev_addr=s.addr; prev_data=s.data;
  if (held) begin
    if (s.wr) stalls_w++; else stalls_r++;
  end
endfunction
