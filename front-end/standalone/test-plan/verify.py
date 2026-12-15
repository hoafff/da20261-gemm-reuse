"""Offline pin-stream oracle. Does not import the DUT model, image generator or zlib."""
import hashlib,re,sys
from pathlib import Path

def need(ok,msg):
    if not ok:raise ValueError(msg)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def bits_lsb(s):
    return sum((ch=='1')<<i for i,ch in enumerate(s))

def crc_matches(sequence):
    # MSB shift register over physical bit order. Complement at the end, and
    # compare with the trailer as sent, rather than forming a little-endian word.
    v=0xffffffff
    for bit in sequence[:131072]:
        feedback=(v>>31)^int(bit)
        v=(v<<1)&0xffffffff
        if feedback:v^=0x04c11db7
    return (v^0xffffffff)==int(sequence[131072:],2)

def verify(out):
    raw=(out/'ingress.bits').read_bytes()
    lines=raw.decode('ascii').splitlines()
    need(len(lines)==3 and all(re.fullmatch('[01]{131104}',s) for s in lines),'frame lengths')
    need(lines[0]==lines[2] and lines[0]!=lines[1],'reload sequence')
    raw_log=(out/'run.log').read_text()
    tail='THREE_FRAMES_COMPLETE\n'
    need(raw_log.count(tail)==1 and 'Error' not in raw_log and 'fatal' not in raw_log,'run termination')
    seq=raw_log.split(tail)[0].splitlines()
    need(len(seq)==15,'record count')
    plain=(out/'demo1.bin').read_bytes()
    need(sha(plain)=='c6710417ff2d48f663ca1484bd4b4596f96116de8b2b889b0848fa76444060e8','base demo')
    need(sha(plain[:104])=='f2a1e0303abfb5fa6a7f02687656315a70893d47b79712f3941dfcaf18aded71','firmware')
    need(sha((out/'tb_pins.sv').read_bytes())=='d764a0df59d993dd00436ede95d7cce321017ea891583480514afc2effc0af7e','bench')
    print('SOURCE 78052111dd0b23635c515db0ab738fb2ef0bf2a8; one Verilator process; seed=73; host simulation only')
    print('TOOL',(out/'version.txt').read_text().strip())
    print('INGRESS samples=393312 file_sha256='+sha(raw))
    # Byte offsets: 64..447 or 64..191 relative word index, each bank 512 words.
    selected={j for j in range(4096) if 64<=j%512<(192 if j//512==1 else 448)}
    spans=[(0,104),(0xb00,0x1000),(0x1000,0x104c),(0x2000,0x204c),(0x3000,0x3004)]
    need(len(selected)==2816 and all(not (4*j<v and 4*j+4>u)
        for j in selected for u,v in spans),'live object overlap')
    need(all(plain[4*j:4*j+4]==bytes(4) for j in selected),'nonzero filler')
    counts=[sum(j//512==bank for j in selected) for bank in range(8)]
    need(counts==[384,128]+6*[384],'banks')
    print('PADDING words_by_bank='+','.join(map(str,counts))+' words=2816; firmware/stack/mailbox/A/B/C overlaps=0')
    previous=None
    for phase,serial in enumerate(lines):
        begin,time,packet,ok,end=seq[5*phase:5*phase+5]
        need(begin==f'BEGIN phase={phase}' and time=='RESULT_AT active_edges=273'
             and ok=='BOOT_PASS case=0' and
             end==f'END phase={phase} reset_low=4 tx=131104 run=270369 first=270642 rx=65 ingress_to_end=270786','phase or timing')
        need(crc_matches(serial),'input CRC')
        trailer=bits_lsb(serial[131072:])
        need(trailer==(0x5e2d0e83 if phase==1 else 0x65f75fa4),'trailer regression')
        frame=bytes(bits_lsb(serial[j:j+8]) for j in range(0,131072,8))
        expected=('e2a8fb146ccbab932ab730a39143c539f0066b48a538a71052b76faa775695d1' if phase==1 else
                  '9da1dc8fe3fecac8f4108bfb3e877fb4b3630e26ba49e1aa5a8ab3bcbcac4f99')
        need(sha(frame)==expected,'observed payload hash')
        for j in range(4096):
            f=frame[4*j:4*j+4]
            if j in selected:
                lo=int.from_bytes(f[:2],'little');hi=int.from_bytes(f[2:],'little')
                need(hi+lo==65535 and (lo if phase==1 else hi)==j,'complemented word')
            elif j==1024 and phase==1:
                need(plain[4096]==42 and f[0]==214 and f[1:]==plain[4097:4100],'one signed operand')
            else:need(f==plain[4*j:4*j+4],'non-pattern byte changed')
        if previous is not None:
            flips=sum((frame[4*j+n]^previous[4*j+n]).bit_count() for j in selected for n in range(4))
            need(flips==90112,'background transitions')
            print(f'CHANGE {phase-1}->{phase} corresponding padding bit differences={flips} (host images only)')
        previous=frame
        def signed(v):return v if v<128 else v-256
        scalar=sum(signed(frame[4096+j])*signed(frame[8192+j]) for j in range(73))
        need(scalar==(-26484 if phase==1 else -32196),'signed arithmetic')
        need(re.fullmatch('PIN_BITS [01]{65}',packet),'result width')
        s=packet.split()[1]
        exitcode=bits_lsb(s[:32]);value=bits_lsb(s[32:64]);seen=int(s[64])
        need((exitcode,value,seen)==(0,scalar&0xffffffff,1),'returned tuple')
        print(f'PHASE {phase} {"ABA"[phase]} image_sha256={sha(frame)} crc32={trailer:08x} C={scalar} EXIT={exitcode} VALUE={value:08x} seen={seen}')
        print(end)
        print(packet)
    print('PASS 3/3 frames. No ASIC memory-cell, scan, ATPG, physical timing or board claim.')
if __name__=='__main__':verify(Path(sys.argv[1]))
