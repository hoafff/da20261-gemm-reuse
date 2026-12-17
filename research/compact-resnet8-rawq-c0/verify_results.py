"""Check only the cross-field arithmetic of the published C0 measurement."""
from pathlib import Path
import json

if not __debug__:
    raise RuntimeError("Run with assertions enabled.")

def check(j):
    assert j['workload']=={'image':'Chelsea','layer':'ResNet8 Conv0',
                            'output_y':[15,16],'output_x_inclusive':[8,23],
                            'jobs':2,'M':16,'N':16,'K_valid':27,'K_stored':28}
    assert j['attempts']=={'A_observer_abort':1,'A_complete':1,'B_complete':1}
    q=j['pair']
    for tag in 'AB':
        p=q[tag]
        v,e,pin,io=p['windows'],p['edge_offsets'],p['packet'],p['transport']
        assert (io['frame_bits'],io['payload_words'],io['sram_word_writes'],io['sram_word_reads'])==(131104,4096,4096,4096)
        assert io['frame_bits']==io['payload_words']*32+32
        assert e['first_accepted']==0 and e['crc_trailer_last']==io['frame_bits']-1
        assert e['delimiter']==e['crc_trailer_last']+1
        assert e['verified_run']==e['delimiter']+34*io['sram_word_reads']
        assert e['local_ready']==e['verified_run']+2
        assert e['first_fetch']==e['local_ready']+1
        assert e['verified_run']<e['begin']<e['value']<e['end']<e['exit']
        assert e['result_first']==e['exit']+1
        assert e['result_last']-e['result_first']+1==pin['bits']==65
        assert v=={'first_accepted_through_run_inclusive':e['verified_run']+1,
                   'run_to_begin':e['begin']-e['verified_run'],
                   'begin_to_end':e['end']-e['begin'],
                   'end_to_exit':e['exit']-e['end'],
                   'exit_to_last_pin':e['result_last']-e['exit']}
        assert p['cold_total_inclusive']==e['result_last']+1==sum(v.values())
        assert (pin['exit'],pin['digest_Q'],pin['seen_value'])==(0,'29873398',1)
        assert sum(p['warm_phases'].values())==v['begin_to_end']
        assert p['retained_evidence']['ordered_CPU_Q_word_reads']==128
        assert p['retained_evidence']['final_checked_SRAM_words']==4096
        assert p['retained_evidence']['checked_signed_C_words']==512
        assert p['retained_evidence']['checked_Q_bytes']==512
        assert p['retained_evidence']['DMA_physical_total']==sum(p['DMA_each_job'].values())*2
    a,b=q['A'],q['B']
    common=('first_accepted_through_run_inclusive','run_to_begin','end_to_exit','exit_to_last_pin')
    assert all(a['windows'][k]==b['windows'][k] for k in common)
    for k,ma,mb in (('cold',a['cold_total_inclusive'],b['cold_total_inclusive']),
                    ('warm',a['windows']['begin_to_end'],b['windows']['begin_to_end'])):
        r=j['comparison'][k]
        assert (r['A'],r['B'],r['saved'])==(ma,mb,ma-mb)
        assert r['reduction_pct']==round(100*(ma-mb)/ma,6)
    assert j['comparison']['cold']['saved']==j['comparison']['warm']['saved']==6368

if __name__=='__main__':
    j=json.loads(Path(__file__).with_name('results.json').read_text())
    check(j)
    print('C0 normalized arithmetic holds; this does not replay a hardware trace.')
