"""Independent offline checker: python3 -B check_images.py RESULT_DIR FOUR_STATE_DIR.
No import of implementation RTL generators, firmware generator or its oracle.
Required: the two demos (.mem and .log) and negative logs; compact.log.
Optional: compact.mem (when a locally licensed executable is provided).
"""
from pathlib import Path
from hashlib import sha256
from functools import reduce
from operator import xor
import sys, re

def require(cond, desc):
    if not cond: raise ValueError(desc)

def checksum(data):
    # Independent normal-polynomial CRC-32, left shift and reflect OUT.
    r = 0xffffffff
    for x in data:
        for bit in range(8):
            feedback = (r >> 31) ^ ((x >> bit) & 1)
            r = ((r << 1) & 0xffffffff) ^ (0x04c11db7 if feedback else 0)
    return int(format(r ^ 0xffffffff,'032b')[::-1],2)

def unpack(fn):
    lines = fn.read_text().splitlines()
    require(len(lines)==4097 and all(re.fullmatch('[0-9a-fA-F]{8}',s) for s in lines),'bad input format')
    data = b''.join(int(w,16).to_bytes(4,'little') for w in lines[:-1])
    require(checksum(data)==int(lines[-1],16),'CRC mismatch')
    print(fn.name, 'image_sha256='+sha256(data).hexdigest(),'crc='+lines[-1])
    return data

def i32(n):
    return n-(1<<32) if n>=1<<31 else n

def multiply(a,b,m,n,k):
    require(len(a)==m*k and len(b)==k*n, 'sizes')
    return [sum(x*y for x,y in zip(a[r*k:r*k+k],b[c::n])) for r in range(m) for c in range(n)]

def demo(data):
    # Decode only the tiny demo's instruction subset, never execute input.
    # Check successful control flow with 1 busy poll and then DONE.
    # This is a static fixture consistency check, not an MCU simulator.
    regs = {0:0}
    pc, writes, reads, polls, cells, descriptor, packet = 0, [], [], 0, [], [], []
    def reg(n):
        require(n in regs,'read of uninitialized GPR')
        return regs[n]
    for count in range(96):
        require(0<=pc<0xb00 and pc%4==0,'PC range or alignment')
        inst = int.from_bytes(data[pc:pc+4],'little')
        pc += 4
        if inst==0x6f: break
        op,fun,d,a,b = inst&127,(inst>>12)&7,(inst>>7)&31,(inst>>15)&31,(inst>>20)&31
        imm = i32(inst)>>20
        if op==0x37: regs[d] = inst & ~4095
        elif op==0x13 and fun==0: regs[d] = (reg(a)+imm)&0xffffffff
        elif op==0x13 and fun==7: regs[d] = reg(a)&imm
        elif op==0x33 and fun==4 and inst>>25==0: regs[d] = reg(a)^reg(b)
        elif op==0x63 and fun==0:
            off = ((i32(inst)>>31)<<12) | ((inst>>7 & 1)<<11) | ((inst>>25 & 63)<<5) | ((inst>>8 & 15)<<1)
            if reg(a)==reg(b): pc += off-4
        elif op==3 and fun==2:
            addr = reg(a)+imm
            if addr==0x4000101c:
                require(len(writes)==7,'bad poll')
                polls+=1
                regs[d] = 1 if polls==1 else 2
            else:
                require(len(writes)==8 and addr==0x3000+4*len(reads) and len(reads)<len(cells),'unexpected C load')
                regs[d] = cells[len(reads)] & 0xffffffff
                reads.append(addr)
        elif op==0x23 and fun==2:
            addr = reg(a) + ((i32(inst)>>25)<<5 | d)
            v = reg(b)
            if len(writes)<8:
                sequence=[0x20,0x24,0x28,0x2c,0x30,0x34,0x18,0x40]
                require(addr==0x40001000+sequence[len(writes)], 'unexpected descriptor or command')
                writes.append(v)
                if len(writes)==7:
                    m,n,k = writes[:3]
                    descriptor=[m,n,k]
                    require(descriptor in ([2,3,5],[1,1,73]) and writes[3:]==[4096,8192,12288,1], 'fixture shape/addresses')
                    va = memoryview(data[4096:4096+m*k]).cast('b')
                    vb = memoryview(data[8192:8192+k*n]).cast('b')
                    cells = multiply(va,vb,m,n,k)
                if len(writes)==8: require(polls==2 and v==1,'ack/poll')
            else: packet.append((addr,v))
        else: raise ValueError('not a supported fixture instruction')
        require(reg(0)==0,'x0')
    else: raise ValueError('no halt loop')
    value = reduce(xor,cells)&0xffffffff
    require(len(reads)==len(cells) and packet==[(0xffc,value),(0xff8,0)], 'expected CPU mailbox')
    return descriptor, cells, value, data[:pc]

def line(log,key):
    rows = [s for s in log.splitlines() if s.startswith(key+' ')]
    require(len(rows)==1, 'expected a single '+key)
    return rows[0][len(key)+1:]

def probe(log,case,exit_value,seen,first,ord_cells,irq,reads,cycle):
    require('BOOT_REJECT' not in log and 'FATAL' not in log and 'WARNING:' not in log,'unexpected failure')
    stream = line(log,'PIN_BITS')
    require(re.fullmatch('[01]{65}',stream),'packet length/bits')
    code = int(stream[:32][::-1],2)
    value = int(stream[32:64][::-1],2)
    require(code==0 and value==exit_value and int(stream[64])==seen,'packet semantics')
    require(line(log,'BOOT_PASS')==f'case={case}', 'case')
    require(line(log,'RESULT_AT')==f'active_edges={cycle}', 'cycle')
    require(line(log,'FIRST_FETCH')==f'addr=00000000 data={first:08x} writes=4096 reads=4096', 'first fetch')
    # Side observers are additional checks, not host-visible pins.
    jobs=len(ord_cells)
    total=sum(map(len,ord_cells))
    require(line(log,'MILESTONE')==f'starts={jobs} dones={jobs} C={total} irq={irq} dma_reads={reads}','job counts')
    actual={}
    for s in log.splitlines():
        if not s.startswith('C_WRITE'): continue
        m = re.fullmatch(r'C_WRITE job=([0-9]+) addr=([a-f0-9]{8}) data=([a-f0-9]{8})',s)
        require(m,'bad C_WRITE format')
        key = (int(m[1]),int(m[2],16))
        require(key not in actual,'duplicate C_WRITE')
        actual[key]=i32(int(m[3],16))
    expected = {(j,0x3000+i*4):x for j,v in enumerate(ord_cells,1) for i,x in enumerate(v)}
    require(actual==expected,'C address/data mismatch')
    return stream

def sdk():
    all_c=[]
    def s8(num):
        return ((num+128)&255)-128
    for seed,(m,n,k) in enumerate([(6,32,80),(7,32,73),(7,32,74),(6,8,80),(6,32,88),(28,24,72),(29,16,85),(32,32,128)]):
        a = [s8(29*i+17*(i//4)+seed) for i in range(m*k)]
        b = [s8(53*i+11*(i//8)+seed+3) for i in range(n*k)]
        c = multiply(a,b,m,n,k)
        all_c.extend([c,c])
    return all_c

def main(path,four):
    require(checksum(b'123456789')==0xcbf43926,'CRC sanity')
    code=[]
    for idx,shape,reads,edges in ((0,[2,3,5],7,146),(1,[1,1,73],38,273)):
        name=f'demo{idx}'
        data = unpack(path/(name+'.mem'))
        dims,c,value,boot=demo(data)
        require(dims==shape and data==unpack(four/(name+'.mem')), 'demo consistency')
        code.append(boot)
        print(name,'MxNxK',dims,'INT32',c,'XOR=0x%08x'%value)
        args = (value,1,int.from_bytes(data[:4],'little'),[c],0,reads,edges)
        for folder,case in [(path,0),(four,0)]+([(path,7)] if idx==0 else [(path,5),(path,9)]):
            f = folder/f'{name}-case{case}.log'
            if idx==0 and case==0 and not f.exists(): f=folder/'demo0.log'
            log=f.read_text()
            bits=probe(log,case,*args)
            if folder==path and case==0:
                bad=[bits[:-1],bits+'0',bits[::-1],bits[:32]+bits[32:64][::-1]+bits[64:]]
                bad += [bits[:n]+str(1-int(bits[n]))+bits[n+1:] for n in range(65)]
                for broken in bad:
                    try: probe(log.replace('PIN_BITS '+bits,'PIN_BITS '+broken),case,*args)
                    except ValueError: continue
                    raise AssertionError('corrupted packet accepted')
                print('Rejected all',len(bad),'offline packet mutations')
                if idx==0:
                    swapped=log.replace('addr=00003000','addr=SWAP').replace('addr=00003004','addr=00003000').replace('addr=SWAP','addr=00003004')
                    try: probe(swapped,case,*args)
                    except ValueError as err: require(str(err)=='C address/data mismatch','unexpected reject')
                    else: raise AssertionError('C addresses silently swapped')
                    print('Equal-XOR C permutation caught by passive observer, not distinguishable by pins alone')
    require(code[0]!=code[1],'demo code unexpectedly identical')
    for case in (1,2,3,4,6):
        log=(path/f'demo0-case{case}.log').read_text()
        require(line(log,'BOOT_REJECT')==f'case={case} timeout={int(case==6)}','reject')
        require(not any(k in log for k in ['PIN_BITS','FIRST_FETCH','C_WRITE','MILESTONE','BOOT_PASS','FATAL']),'bad reject')
    print('Integrated nominal, reset+reload, host activity and negative cases PASS')
    if (path/'compact.mem').is_file():
        require(unpack(path/'compact.mem')[:4]==bytes.fromhex('17110000'),'SDK entry')
    probe((path/'compact.log').read_text(),0,0,0,0x1117,sdk(),8,35966,18524350)
    print('SDK 16 jobs, 6080 signed words, EXIT=0, no VALUE write PASS')

if __name__=='__main__':
    main(*(Path(p) for p in sys.argv[1:]))
