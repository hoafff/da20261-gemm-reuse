// The runner generates csr_table.svh from report/vplan/compact-csr.csv.
// Only defined fields participate in prediction. Reserved holes are checked
// separately by the transfer scoreboard, including strobes that mask them.
class csr_word extends uvm_reg;
  `uvm_object_utils(csr_word)
  function new(string name="csr"); super.new(name,32,UVM_NO_COVERAGE); endfunction
  function void fields(int i);
    int j,lo;
    uvm_reg_field f;
    j=0;
    while (j<32) begin
      if (!FIELD_MASK[i][j]) begin j++; continue; end
      lo=j;
      while (j<32 && FIELD_MASK[i][j]) j++;
      f=new($sformatf("bits_%0d_%0d",j-1,lo));
      f.configure(this,j-lo,lo,CSR_ACCESS[i], i==7 || i==15 || i==16 || i==6 || i>=18,
                  (64'(RESET[i])>>lo) & ((64'd1<<(j-lo))-1),1,0,0);
    end
  endfunction
endclass

class ctrl_regs extends uvm_reg_block;
  `uvm_object_utils(ctrl_regs)
  csr_word regs[25];
  function new(string name="registers"); super.new(name,UVM_NO_COVERAGE); endfunction
  function void build();
    default_map=create_map("apb",0,4,UVM_LITTLE_ENDIAN,1);
    for(int i=0;i<25;i++) begin
      regs[i]=new(CSR_NAME[i]);
      regs[i].configure(this);
      regs[i].fields(i);
      default_map.add_reg(regs[i],64'(4*i),CSR_ACCESS[i]=="W1C" ? "RW" : CSR_ACCESS[i]);
    end
    default_map.set_auto_predict(0);
    lock_model();
    reset();
  endfunction
endclass

class apb_adapter extends uvm_reg_adapter;
  `uvm_object_utils(apb_adapter)
  int tx,rx;
  function new(string name="apb_adapter");
    super.new(name); supports_byte_enable=1; provides_responses=0;
  endfunction
  virtual function uvm_sequence_item reg2bus(const ref uvm_reg_bus_op rw);
    apb_item b=new("frontdoor");
    b.wr=(rw.kind==UVM_WRITE);
    b.addr=rw.addr[11:0]; b.data=rw.data[31:0];
    b.strb=b.wr ? rw.byte_en[3:0] : 0;
    tx++;
    return b;
  endfunction
  virtual function void bus2reg(uvm_sequence_item bus_item,ref uvm_reg_bus_op rw);
    apb_item b;
    if (!$cast(b,bus_item)) `uvm_fatal("RAL_TYPE","not an APB transaction")
    rw.addr=64'(b.addr); rw.data=64'(b.data); rw.kind=b.wr ? UVM_WRITE : UVM_READ;
    rw.status=b.err ? UVM_NOT_OK : UVM_IS_OK;
    rw.byte_en=b.wr ? uvm_reg_byte_en_t'(b.strb) : '1;
    rx++;
  endfunction
endclass
