"""Generate a second SoC integration only; never change the published base."""
import hashlib
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
root = here.parent.parent
out = Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True, parents=True)
for line in (here / 'BASE.sha256').read_text().splitlines():
    digest, name = line.split(maxsplit=1)
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
        raise SystemExit('unexpected base file: ' + name)

def sub(src, key, replacement):
    if src.count(key) != 1:
        raise SystemExit('unexpected source context: ' + key)
    return src.replace(key, replacement)

boot_ports = """    input wire boot_ce, boot_we,
    input wire [11:0] boot_addr, input wire [31:0] boot_wdata,
    output wire [31:0] boot_rdata, report_word,
    output wire value_fire, exit_fire,"""
soc = (here.parent / 'rtl/soc/r4_soc.sv').read_text()
soc = sub(soc, 'module r4_soc #', 'module r4_boot_soc #')
soc = sub(soc, '    input  wire sys_rst_n,', '    input wire rst_n,\n' + boot_ports)
# The one common reset synchronizer moves to the standalone top.
soc = soc[:soc.index('    (* async_reg')] + soc[soc.index('    wire fetch_req_valid'):]
soc = sub(soc, '    r4_fabric #', '    r4_boot_fabric #')
soc = sub(soc, ' fabric (', ''' fabric (
        .boot_ce, .boot_we, .boot_addr, .boot_wdata, .boot_rdata,
        .value_fire, .exit_fire, .report_word,''')
fabric = (here.parent / 'rtl/soc/fabric/r4_fabric.sv').read_text()
fabric = sub(fabric, 'module r4_fabric #', 'module r4_boot_fabric #')
fabric = sub(fabric, '    input logic clk, rst_n, lock,',
             boot_ports + '\n    input logic clk, rst_n, lock,')
begin = fabric.index('    r4_system_sram u_sysram')
end = fabric.index('    always_ff', begin)
fabric = fabric[:begin] + '''    // CPU accepted + physical SRAM access, not a DMA write or a guard response.
    wire publish = cpu_access && c_write && c_strb == 4'hf;
    assign value_fire = publish && c_addr == 32'h00000ffc;
    assign exit_fire  = publish && c_addr == 32'h00000ff8;
    assign report_word = c_wdata;
    assign boot_rdata = p0_q;
    // No loader access to P0 after release, even if the host keeps driving.
    r4_system_sram u_sysram (
        .clk, .ce0(rst_n ? ce0 : boot_ce), .we0(rst_n ? wr : boot_we),
        .addr0(rst_n ? word_index : boot_addr), .wmask0(rst_n ? mask : 4'hf),
        .wdata0(rst_n ? wd : boot_wdata), .rdata0(p0_q),
        .ce1(rst_n && ce1), .addr1(fetch_req_addr[13:2]), .rdata1(p1_q)
    );

''' + fabric[end:]
(out / 'r4_boot_fabric.sv').write_text(fabric)
(out / 'r4_boot_soc.sv').write_text(soc)
print('Standalone integration: 38 baseline files matched; staged r4_boot_soc/r4_boot_fabric.')
