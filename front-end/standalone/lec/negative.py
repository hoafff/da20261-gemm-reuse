"""Invert just one compared output at a time and require that exact counterexample."""
import hashlib
from pathlib import Path
import re
import subprocess


def main():
    raw=Path('gate.blif').read_text()
    for i,name in enumerate(('pin_boot_run_0','pin_result_data_0',
                              'u_soc.fabric.u_sysram.banks[0].ram_csb0_0','ff0C_0','ff0D_0','ff0R_0')):
        changed,count=re.subn(r'(\.names n\d+ '+re.escape(name)+r'\n)1 1\n',r'\g<1>0 1\n',raw)
        if count!=1 or changed==raw:
            raise ValueError(name)
        path=Path(f'changed{i}.blif')
        path.write_text(changed)
        log=subprocess.run(['yosys-abc','-c',f'cec -T 10 gold.blif {path}'],text=True,check=True,
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60).stdout
        (Path(f'neg{i}.log')).write_text(log)
        mismatches=re.findall(r'^Output (\S+): Value in Network1 = ([01])\. Value in Network2 = ([01])\.',log,re.M)
        if ('Networks are NOT EQUIVALENT' not in log or 'Error:' in log or len(mismatches)!=1 or
            mismatches[0][0]!=name or mismatches[0][1]==mismatches[0][2]):
            raise ValueError(f'{name}: no exact negative evidence')
        print('NEGATIVE_OK',*mismatches[0],hashlib.sha256(changed.encode()).hexdigest(),flush=True)


if __name__=='__main__':
    main()
