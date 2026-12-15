#!/usr/bin/env python3
"""Independent monitor-state census from already recorded qualified events."""
import re,sys
from collections import Counter
from pathlib import Path
ROOT=Path(sys.argv[1])
STATE='IDLE CLEAR_C LOAD_A LOAD_B PLAN READ_WORDS ISSUE RETIRE PACK WAIT_LAST DONE_PULSE FAILED RESERVE'.split()
EXPECTED_HOLD={'PACK': 868,'LOAD_A':99,'WAIT_LAST':42,'LOAD_B':15,'CLEAR_C':8}
EXPECTED_COMMIT={'ISSUE':2156,'RETIRE':476}
for arm in ('dual','shared'):
    hold=Counter()
    commit=Counter()
    for label in ('reboot','mixed','wide'):
        t=ROOT/arm/label
        phases=[]
        for row in (t/'phase.trace').read_text().splitlines():
            f=row.split()
            if f[0]=='START':phases.append({})
            if f[0].isdigit():
                phases[-1][int(f[0])]=STATE[int(f[1])]
        j=-1
        for row in (t/'events.trace').read_text().splitlines():
            f=row.split()
            if f[0]=='START':j+=1
            # Observed offset +1 independently checked with issue/commit in verify.py.
            if f[0]=='OUT' and f[2]=='0':hold[phases[j][int(f[1])-1]]+=1
            if f[0]=='COMMIT':commit[phases[j][int(f[1])-1]]+=1
        if j+1!=len(phases):raise ValueError('batch alignment')
    if hold!=EXPECTED_HOLD or commit!=EXPECTED_COMMIT:raise ValueError('observed phase totals differ')
    print(arm,'hold',dict(sorted(hold.items())),'commit',dict(sorted(commit.items())))

