#!/usr/bin/env python3
"""Source-anchored reset/step scheduler relation (not whole-core RTL LEC)."""
from pathlib import Path
from hashlib import sha256
import itertools,re,sys
C,D=(Path(x).read_bytes() for x in sys.argv[1:3])
assert sha256(C).hexdigest()=='295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897'
assert sha256(D).hexdigest()=='af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f'
c,d=C.decode(),D.decode()
states=('IDLE','CLEAR_C','LOAD_A','LOAD_B','PLAN','READ_WORDS','ISSUE','RETIRE','PACK','WAIT_LAST','DONE_PULSE','FAILED','RESERVE')
enums=list(re.search(r'typedef enum logic \[3:0\] \{([^}]+)\} state_t;',c)[1].replace(' ','').replace('\n','').split(','))
assert tuple(enums)==states
assert re.findall(r'\bstate\s*<=\s*([^;]+);',c)==re.findall(r'\bstate\s*<=\s*([^;]+);',d)
assert c.count('state<=LOAD_B;')==2 and c.count('state <= strip_a_retained ? LOAD_B : LOAD_A;')==1
assert all(s in c for s in (
'localparam bit AB_OVERLAP = A_ONLY && TK==64 && SAMEGROUP_AB;',
'wire ab_group = AB_OVERLAP && state==LOAD_B;',
'wire ab_prep = ab_group && !a_started;',
'wire ab_join = ab_group && a_started && ab_a_done && ab_b_done;',
'if(!ab_group || ab_join) a_started<=0;\n            if(ab_prep) begin\n                a_started<=1;',
'if(ab_join) state<=ISSUE;',
'if(!ab_group) state<=PLAN;',
'if(!rst_n) begin\n            state<=IDLE;',
'end else if(fatal_now) begin\n            state<=FAILED;',
'end else if(state!=FAILED) begin',
'slab_valid<=0; a_started<=0; slab_tag',
'slab_valid<=0; a_started<=0; response_valid'))
assert 'wire a_started = ab_group && ab_group_q;' in d and 'if(!rst_n) ab_group_q<=0;\n        else ab_group_q<=ab_group;' in d
assert re.findall(r'\bslab_valid\s*<=\s*[^;]+;',c)==re.findall(r'\bslab_valid\s*<=\s*[^;]+;',d)
targets={
 'IDLE':('IDLE','CLEAR_C'),
 'CLEAR_C':('LOAD_A','LOAD_B'),
 'RESERVE':('LOAD_A','LOAD_B'),
 'LOAD_A':('LOAD_A','LOAD_B'),
 'PLAN':('READ_WORDS',),
 'READ_WORDS':('READ_WORDS','ISSUE'),
 'ISSUE':('ISSUE','RETIRE'),
 'RETIRE':('RETIRE','LOAD_B','PLAN','RESERVE','PACK'),
 'PACK':('PACK','WAIT_LAST','CLEAR_C'),
 'WAIT_LAST':('WAIT_LAST','DONE_PULSE'),
 'DONE_PULSE':('IDLE',),
 'FAILED':('FAILED',)}
for active in (False,True):
    counts={k:0 for k in ('reset','ordinary_other','first_load_b','repeat_load_b','join','guard_exit_symbolic','failed_hold')}
    neg=None
    for s,prior,reset,guard,finished in itertools.product(states,(False,True),(False,True),(False,True),(False,True)):
        g=active and s=='LOAD_B'
        old=g and prior # inductive cutpoint assumption at current edge, not FF numerical identity
        prep=g and not old
        join=g and old and finished
        if reset:branches=(('IDLE','reset'),)
        elif s=='FAILED':branches=(('FAILED','failed_hold'),)
        elif guard:branches=(('FAILED','guard_exit_symbolic'),)
        elif s=='LOAD_B':
            branches=((('ISSUE','join'),) if join else
                ((('LOAD_B','repeat_load_b'),) if g else ((('LOAD_B','ordinary_other'),('PLAN','ordinary_other')))))
        else:branches=tuple((p,'first_load_b' if p=='LOAD_B' and active else 'ordinary_other') for p in targets[s])
        for t,k in branches:
            counts[k]+=1
            # Exact prioritized D assignments in C; late prep write overrides default clear.
            oldn=(False if reset or guard and s!='FAILED' else
                 old if s=='FAILED' else True if prep else False if (not g or join) else old)
            his=False if reset else g
            newn=(active and t=='LOAD_B') and his
            assert oldn==newn,(active,s,t,prior,reset,guard,finished,oldn,newn)
            if k=='join' and active and his!=oldn and neg is None:
                neg=dict(state=s,next=t,mutant_unqualified_history=int(his),required=int(oldn))
    assert not active or neg
    print('AB_OVERLAP',int(active),'checked',sum(counts.values()),'branches',counts,'negative relation control',neg)
print('BASE reset active forces state=IDLE, old_a_started=0, ab_group_q=0')
print('STEP supported on two-valued resolved states; abstract shared guards and outcomes; no SRAM assumptions beyond same valid responses for paired trace. No whole-core RTL/mapped LEC.')
