    wire shell = !dut.control.measuring || (
        dut.m>=1 && dut.m<=32 && dut.n>=1 && dut.n<=32 && dut.k>=1 && dut.k<=128 &&
        dut.control.total==dut.writer.panels && dut.control.total>0 && dut.control.total<=16 &&
        (dut.control.watch_limit==0 || dut.control.watch_limit>=4096) && (!dut.live || (!dut.cmd && dut.control.streams_started)) &&
        (!dut.live || dut.fatal_edge || (
          !(dut.dma_debt && dut.dma_held) && dut.dma_debt==dut.drv &&
          (!dut.dma_held || (dut.dreq && dut.dready)) &&
          (dut.reader.waiting || dut.writer.pending)==token &&
          !(dut.reader.waiting && dut.writer.pending) && (!dut.rd_ok || dut.reader.waiting) &&
          !dut.dma_orphan && !dut.derr && (!dut.reader.waiting ||
            (!dut.reader.ra_overflow && dut.reader.tag==dut.reader.read_addr)) &&
          (!dut.wr_ok || dut.writer.pending) && (!dut.wr_take || dut.wr_want) &&
          (dut.control.progress || (!token &&
             (!(dut.rd_want || dut.slot_full) || (dut.dreq && !dut.dready)))))));
