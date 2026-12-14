// Independent, edge-based model for the driven peer contract. A valid job
// either has one C word, is interrupted, or is used to inspect admission.
// No state, config_error, interrupt flags or counters are taken from DUT internals.
class ctrl_predictor extends uvm_subscriber #(ctrl_obs);
  `uvm_component_utils(ctrl_predictor)
  ctrl_regs model;
  localparam int IDLE=0, PENDING=1, ACTIVE=2, SUCCESS=3, REJECT=4, DRAIN=5, HALT=6;
  int state, transfers, rejects, errors, launches, completions, collisions, timeouts;
  int invalid_starts, snapshots, unknown_offsets, denied, reserved, aborts;
  bit [31:0] v[25], frozen[7], wd_count;
  bit [63:0] perf[8], snap;
  bit snap_valid, seen_reset, cmd_pending, debt, received_done;
  int panels, committed, job_cycles, reads, observed_delay;
  bit [8:0] collision_id;
  bit checking_irq;
  int unique_cells, unique_irq;
  bit cells[5600], combinations[512];
  bit [5:0] rej_seen;
  bit [5:0] fatal_seen;
  bit [7:0] perf_seen;
  bit [5:0] wd_cases;
  bit [1:0] internal_cases;
  covergroup permissions with function sample(int st, int ix, bit wr, bit [3:0] mask);
    s: coverpoint st { bins states[]={[0:6]}; }
    r: coverpoint ix { bins offset[]={[0:24]}; }
    w: coverpoint wr { bins rw[]={[0:1]}; }
    m: coverpoint mask { bins strobes[]={[0:15]}; }
    cx_permission: cross s,r,w,m;
  endgroup
  covergroup interrupts with function sample(bit fault,bit [1:0] en, bit [1:0] ack,bit [3:0] lanes);
    f: coverpoint fault {bins event_kind[]={[0:1]};}
    e: coverpoint en {bins enables[]={[0:3]};}
    a: coverpoint ack {bins clears[]={[0:3]};}
    b: coverpoint lanes {bins strb[]={[0:15]};}
    cx_terminal: cross f,e,a,b;
  endgroup
  function new(string name,uvm_component parent);
    super.new(name,parent); permissions=new(); interrupts=new();
  endfunction
  function void reset_model();
    if (checking_irq) `uvm_fatal("IRQ_MISSING_READ","reset before all three reads")
    if (state inside {PENDING,ACTIVE,DRAIN}) aborts++;
    foreach(v[i]) v[i]=RESET[i];
    foreach(perf[i]) perf[i]=0;
    snap_valid=0; snap=0; wd_count=0; state=IDLE; panels=0; committed=0;
    cmd_pending=0; received_done=0; debt=0; observed_delay=0;
    model.reset();
  endfunction
  function automatic longint unsigned extent(int i);
    case(i)
      0:return (64'(v[8])*v[10]+3)/4*4;
      1:return (64'(v[10])*v[9]+3)/4*4;
      default:return 4*64'(v[8])*v[9];
    endcase
  endfunction
  function automatic int preflight(output bit [31:0] bad_addr);
    bad_addr=0;
    if (!(v[8] inside {[1:32]}) || !(v[9] inside {[1:32]}) || !(v[10] inside {[1:128]})) return 1;
    for (int i=0;i<3;i++) if (v[11+i]%8!=0) begin bad_addr=v[11+i]; return 2; end
    for (int i=0;i<3;i++) if (64'(v[11+i])+extent(i)>16384) begin bad_addr=v[11+i]; return 3; end
    for (int i=0;i<3;i++) for (int j=i+1;j<3;j++)
      if (64'(v[11+i])<64'(v[11+j])+extent(j) && 64'(v[11+j])<64'(v[11+i])+extent(i)) begin
        bad_addr=v[11+j]; return 4;
      end
    return v[14]!=0 && v[14]<4096 ? 5 : 0;
  endfunction

  function void mirror(int ix);
    uvm_predict_e kind;
    if (ix<0 || ix>=25 || ix==6) return;
    kind=model.regs[ix].is_busy() ? UVM_PREDICT_READ : UVM_PREDICT_DIRECT;
    if (!model.regs[ix].predict(64'(v[ix]),'1,kind,UVM_FRONTDOOR))
      `uvm_fatal("MIRROR","prediction failed")
  endfunction

  function void write(ctrl_obs t);
    bit fire, valid_ix, bad, quiet, locked, admissible, start_cmd, launch, reject_cfg;
    bit cmd_fire, progress, success, measure, is_irq, alarm;
    bit [31:0] mask, eff, bad_addr, rd, expected_info;
    bit [1:0] ack;
    int ix, code, fault, phase, pos, expected_panel;
    if (!t.rst_n) begin
      if (!seen_reset) reset_model();
      seen_reset=1;
      if ({t.ready,t.err,t.cmd,t.irq,t.live,t.launch,t.fatal,t.complete,t.locked,t.rd}!=='0)
        `uvm_fatal("RESET","outputs during reset")
      return;
    end
    seen_reset=0;
    fire=t.sel && t.enable;
    ix=int'(t.addr)/4; valid_ix=(t.addr%4==0 && ix<25);
    mask=0;
    for (int i=0;i<4;i++) if (t.strb[i]) mask[i*8+:8]='1;
    eff=t.wd & mask;
    quiet=!debt && !t.req;
    locked=state inside {PENDING,ACTIVE,DRAIN,HALT};
    measure=state inside {PENDING,ACTIVE};
    admissible=!locked && v[16]==0 && quiet && !t.hold_input && !t.in_fire && !t.cpu_debt && !t.block_cmd && !t.done;
    cmd_fire=cmd_pending && !t.block_cmd && !t.done;
    phase=0;
    if (state==ACTIVE) phase=t.reader_end ? 4 : 1;
    if (t.debt!==debt || (t.rsp && !debt && !t.orphan)) `uvm_fatal("PEER_DEBT","inconsistent peer")
    if ({t.locked,t.halt,t.live,t.cmd,t.irq}!==
        {locked,(state==DRAIN || state==HALT),state==ACTIVE,cmd_pending,|(v[16]&v[17])})
      `uvm_fatal("CTRL_STATE",$sformatf("state=%0d pending=%x",state,v[16]))
    if (locked && {t.m,t.n,t.k,t.a,t.b,t.c}!=={frozen[0][15:0],frozen[1][15:0],frozen[2][15:0],frozen[3],frozen[4],frozen[5]})
      `uvm_fatal("DESCRIPTOR","descriptor changed")
    if (locked && (t.ea!==v[11]+32'(extent(0)) || t.eb!==v[12]+32'(extent(1)) || t.ec!==v[13]+32'(extent(2))))
      `uvm_fatal("RANGES","exclusive bounds")
    v[7]=(phase<<12)|(state<<8)|(int'(quiet)<<5)|(int'(state>=DRAIN)<<4)|
         (int'(admissible)<<3)|(int'(v[18]!=0)<<2)|(int'(state==SUCCESS)<<1)|int'(locked);
    expected_panel=locked && committed<panels ? committed : 255;
    v[15]=(expected_panel<<24)|(((committed==0)?255:committed-1)<<16)|(panels<<8)|committed;
    v[22]=perf[v[21][2:0]][31:0]; v[23]=snap[63:32]; v[24]=wd_count;
    code=preflight(bad_addr);
    start_cmd=fire && t.wr && t.addr==24 && eff==1;
    launch=start_cmd && admissible && code==0;
    reject_cfg=start_cmd && admissible && code!=0;
    if (start_cmd && !admissible) invalid_starts++;
    bad=fire && !valid_ix;
    if (bad) unknown_offsets++;
    if (fire && valid_ix) begin
      if (t.wr) begin
        bad=(CSR_ACCESS[ix]=="RO") || ((eff & ~WRITE_MASK[ix])!=0) ||
          (ix>=8 && ix<=14 && locked) || (start_cmd && !launch);
        if (CSR_ACCESS[ix]!="RO" && (eff & ~WRITE_MASK[ix])!=0) reserved++;
      end else bad=t.strb!=0 || ix==6 || (ix==23 && !snap_valid);
    end
    rd=0;
    if (fire && !t.wr && !bad) rd=v[ix];
    if (t.ready!==1'b1 || t.err!==bad || t.launch!==launch || (fire && t.rd!==rd))
      `uvm_fatal("APB_COMPARE",$sformatf("st=%0d addr=%h wr=%b strb=%x err=%b/%b data=%08x/%08x",state,t.addr,t.wr,t.strb,t.err,bad,t.rd,rd))
    if (fire) begin
      transfers++;
      if (bad) denied++;
      if (valid_ix) begin
        pos=((state*25+ix)*2+int'(t.wr))*16+int'(t.strb);
        if (!cells[pos]) begin cells[pos]=1; unique_cells++; end
        permissions.sample(state,ix,t.wr,t.strb);
      end
    end
    if (fire && !bad && !t.wr && ix==16 && checking_irq) begin
      reads++;
      if (reads==3) begin
        if (v[16]!=0 || combinations[collision_id]) `uvm_fatal("ACK","duplicate or uncleared")
        combinations[collision_id]=1; unique_irq++; checking_irq=0;
        $display("IRQ_BIN id=%0d delay=%0d",collision_id,observed_delay);
      end
    end
    if (fire && !bad && !t.wr) mirror(ix);
    ack=(fire && !bad && t.wr && ix==16) ? eff[1:0] : 0;
    if (fire && !bad && t.wr && (ix inside {[8:14],17,21})) begin
      v[ix]=(v[ix] & ~mask) | eff;
      if (ix==21 && t.strb[0]) snap_valid=0;
      mirror(ix);
    end
    if (fire && !bad && !t.wr && ix==22) begin
      snap=perf[v[21][2:0]]; snap_valid=1; snapshots++; perf_seen[v[21][2:0]]=1;
    end
    progress=cmd_fire || t.in_fire || t.req || t.rsp || t.done || t.last_out;
    alarm=measure && frozen[6]!=0 && !progress && wd_count+1==frozen[6];
    if (state==ACTIVE && debt && frozen[6]!=0 && wd_count==frozen[6]-1)
      wd_cases[(frozen[6]==8192 ? 3 : 0)+(t.rsp ? (t.fail ? 1:0) : 2)]=1;
    fault=0;
    if (measure) begin
      if (t.rsp && t.fail && !t.orphan) fault=t.write_op ? 17 : 16;
      else if (t.native_err) fault=18;
      else if (t.meta) fault=19;
      else if (t.agu || t.orphan) fault=20;
      else if (alarm) fault=21;
    end
    success=state==ACTIVE && t.rsp && t.write_op && fault==0 && received_done && t.reader_end;
    if (t.fatal!==(fault!=0) || t.complete!==success)
      `uvm_fatal("TERMINAL",$sformatf("code=%0d state=%0d progress=%b wd=%0d",fault,state,progress,wd_count))
    is_irq=(success || fault==17) && fire && !bad && t.wr && ix==16 && !t.meta;
    if (is_irq) begin
      collision_id={t.fail,v[17][1:0],t.wd[1:0],t.strb};
      interrupts.sample(t.fail,v[17][1:0],t.wd[1:0],t.strb);
      checking_irq=1; reads=0; collisions++;
    end
    v[16]=(v[16]&~32'(ack)) | (success ? 1 : (fault!=0 || reject_cfg) ? 2 : 0);
    if (ack!=0 || success || fault!=0 || reject_cfg) mirror(16);
    if (cmd_fire) begin state=ACTIVE; cmd_pending=0; end
    if (launch) begin
      launches++; state=PENDING; cmd_pending=1; received_done=0;
      foreach(frozen[i]) frozen[i]=v[8+i];
      panels=((v[8]+7)/8)*((v[9]+7)/8); committed=0;
      v[18]=0; v[19]=0; v[20]=0; snap_valid=0;
      foreach(perf[i]) perf[i]=0;
      perf[0]=1; wd_count=0; observed_delay=0;
    end else if (reject_cfg) begin
      rejects++; rej_seen[code]=1; state=REJECT;
      if (v[18]==0) begin
        v[18]=code; v[19]=bad_addr;
        v[20]=(code inside {[2:4]}) ? 'hffff0101 : 'hffff0001;
      end
    end else if (measure) begin
      if (!progress) observed_delay++;
      perf[0]++;
      if (t.req) perf[t.write_op ? 2:1]+=4;
      if (t.in_fire) perf[3]+=4;
      if (t.last_out) perf[4]+=4;
      if (debt && !t.rsp) perf[5]++;
      if (t.hold_input) perf[6]++;
      wd_count=(frozen[6]==0 || progress || success) ? 0 : wd_count+1;
      if (t.done) received_done=1;
      if (fault!=0) begin
        fatal_seen[fault-16]=1; errors++;
        state=(t.req || (debt && !t.rsp)) ? DRAIN : HALT;
        v[18]=fault; v[19]=0;
        case(fault)
          16:begin v[19]='h1000; v[20]='h00001502; end
          17:begin v[19]='h3000; v[20]='hff004702; end
          18:v[20]='hff001023;
          19:v[20]='hff001004;
          20:begin
            internal_cases[t.orphan]=1;
            v[20]=t.orphan ? 'hff001004 : 'h00001104;
            if (!t.orphan) v[19]='h1000;
          end
          21:begin
            v[20]=debt ? 'h00001505 : 'hff001005;
            if (debt) v[19]='h1000;
            timeouts++;
          end
          default:`uvm_fatal("UNMODELED","fault code")
        endcase
      end else if (success) begin
        completions++; committed++; state=SUCCESS;
      end
    end else if (state==DRAIN && t.rsp) state=HALT;
    debt=t.req || (debt && !t.rsp);
  endfunction
  function void check_phase(uvm_phase phase);
    if (unique_cells!=5600 || unique_irq!=512 || checking_irq || collisions!=512 ||
        rejects<6 || rej_seen!=6'h3e || fatal_seen!=6'h3f || perf_seen!=255 ||
        invalid_starts<4 || unknown_offsets<3 || reserved<4 || timeouts!=3 || wd_cases!=63 || internal_cases!=3 || aborts<2 ||
        debt || cmd_pending || state!=IDLE || v[16]!=0)
      `uvm_fatal("CTRL_TOTALS",$sformatf("cells=%0d irq=%0d rej=%x faults=%x aborts=%0d",unique_cells,unique_irq,rej_seen,fatal_seen,aborts))
    $display("CTRL_BOUNDARY fatal=%02x internal=%x wd_cases=%02x perf=%02x",fatal_seen,internal_cases,wd_cases,perf_seen);
    $display("CTRL_PASS cells=%0d irq=%0d transfers=%0d launches=%0d done=%0d errors=%0d reject=%0d denied=%0d snapshots=%0d wd=%0d aborts=%0d",
              unique_cells,unique_irq,transfers,launches,completions,errors,rejects,denied,snapshots,timeouts,aborts);
  endfunction
endclass
