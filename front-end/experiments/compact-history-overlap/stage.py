#!/usr/bin/env python3
"""Stage the explicit, fixed-profile Compact history-overlap RTL. Defaults never use it."""
from argparse import ArgumentParser
from hashlib import sha1, sha256
from pathlib import Path
import json
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
FE = ROOT / 'front-end'
STAND = FE / 'standalone'
PROFILE = 'compact-history-overlap'
INPUT_REVISION = 'ba8a9f4588066363c75e1fbb8246efca2264319a'
RTL_BASE = '508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb'
PATCHES = (
    ('research/compact-samegroup-ab-pilot/candidate.patch',
     '78db5cf1d676ecec29dfac1abe70b41b80b2a0793f7cff1ed499326b35ac8599',
     '295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897'),
    ('research/compact-samegroup-ab-history/history.patch',
     '9ac362a17901ef100ee16764c0a9628032a5565a4f6757903f99fcdf58d4c562',
     'af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f'),
)
CORE = 'rtl/compact/r4_core.sv'
SOC = 'rtl/soc/r4_soc.sv'
FABRIC = 'rtl/soc/fabric/r4_fabric.sv'
ORIG_HEADER = (
    'module r4_soc #(\n'
    '    parameter bit A_ONLY = 0,\n'
    '    parameter bit RETAIN_A = 0,\n'
    '    parameter bit DMA_E1 = A_ONLY\n'
    ') ('
)
INSTANCE = 'r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A)) core ('
SELECT = 'r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A), .SAMEGROUP_AB(1)) core ('


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(b):
    return sha256(b).hexdigest()


def git_blob(b):
    return sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()


def replace_once(data, before, after):
    need(data.count(before) == 1, f'expected one RTL context: {before!r}')
    return data.replace(before, after)


def source_lock():
    result = {}
    for mf, count, expected_blob, base in (
        (STAND / 'BASE.sha256', 38, '8ca8ed0e9fd13e058f91a97124fa59f50971169e', ROOT),
        (STAND / 'SHA256SUMS', 35, '4e333807f85bf6d9e743a9c22266663e06f55be1', STAND),
    ):
        raw = mf.read_bytes()
        need(git_blob(raw) == expected_blob, f'upstream source manifest changed: {mf.name}')
        result[mf.relative_to(ROOT).as_posix()] = sha(raw)
        rows = raw.decode().splitlines()
        need(len(rows) == count, f'unexpected inventory: {mf.name}')
        have = set()
        for row in rows:
            h, name = row.split()
            p = Path(name)
            need(not p.is_absolute() and '..' not in p.parts and len(h) == 64,
                 f'invalid manifest record: {name}')
            f = base / p
            need(f.resolve().is_relative_to(ROOT) and not f.is_symlink(),
                 f'source path is not a regular project input: {name}')
            need(sha(f.read_bytes()) == h, f'locked input changed: {name}')
            need(name not in have, f'duplicate source manifest input: {name}')
            have.add(name)
            result[f.relative_to(ROOT).as_posix()] = h
    return result


def apply_exact(data, unified):
    lines = unified.splitlines(keepends=True)
    need(lines[0].startswith('--- ') and lines[1].startswith('+++ '), 'patch headers')
    hunks = []
    for ln in lines[2:]:
        if ln.startswith('@@ '):
            a = re.match(r'@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@', ln)
            need(a is not None, 'bad patch header')
            hunks.append((int(a[1] or 1), int(a[2] or 1), [], []))
        else:
            need(hunks and ln[0] in ' +-','bad patch row')
            _, _, old, new = hunks[-1]
            if ln[0] != '+':
                old.append(ln[1:])
            if ln[0] != '-':
                new.append(ln[1:])
    need(bool(hunks), 'empty patch')
    for co, cn, old, new in hunks:
        a, b = ''.join(old), ''.join(new)
        need(len(old) == co and len(new) == cn, 'bad patch counts')
        data = replace_once(data, a, b)
    return data


def stage(top, requested):
    output = requested.resolve()
    need(not requested.is_symlink() and not output.exists() and not output.is_relative_to(ROOT),
         'use a new output directory outside the repository (not a symlink)')
    need(output.parent.is_dir(), 'output parent directory must already exist')
    need(re.fullmatch(r'[A-Za-z0-9+/_.-]+', output.as_posix()) is not None,
         'use an output path without spaces or filelist metacharacters')
    sources = source_lock()
    core = (FE / CORE).read_text()
    for n, expected, result in PATCHES:
        p = ROOT / n
        need(not p.is_symlink() and p.resolve().is_relative_to(ROOT), 'patch path must be in project')
        b = p.read_bytes()
        need(sha(b) == expected, f'candidate patch changed: {n}')
        sources[n] = expected
        core = apply_exact(core, b.decode())
        need(sha(core.encode()) == result, f'unexpected candidate bytes after {n}')
    files = {'r4_core.sv': core}
    canon = (FE / 'rtl/compact.f').read_text()
    for entry in (CORE, SOC, FABRIC):
        need(canon.splitlines().count(entry) == 1, f'Compact filelist context: {entry}')
    if top == 'raw':
        # New fixed-profile boundary. The original r4_soc is NOT in this filelist.
        module = 'r4_soc_history_overlap'
        soc = replace_once((FE / SOC).read_text(), ORIG_HEADER, 'module ' + module + ' (')
        soc = replace_once(soc, ');\n    (* async_reg',
            ');\n    localparam bit A_ONLY=1, RETAIN_A=1, DMA_E1=1;\n    (* async_reg')
        files[module + '.sv'] = replace_once(soc, INSTANCE, SELECT)
        swaps = {CORE:'r4_core.sv', SOC:module+'.sv'}
        append = []
    else:
        module = 'r4_standalone'
        host_top = (STAND / 'rtl/r4_standalone.sv').read_text()
        need(host_top.count('r4_boot_soc #(.A_ONLY(1), .RETAIN_A(1), .DMA_E1(1)) u_soc (') == 1,
             'standalone top must pin the Compact profile')
        # Sole helper: use the existing published, byte-locked boot generator unchanged.
        # Its temporary output never changes the default boot flow or tracked HDL.
        with TemporaryDirectory(prefix='.history-boot-', dir=output.parent) as wd:
            subprocess.run([sys.executable,'-B',str(STAND/'stage.py'),wd],cwd=FE,
                           check=True,stdout=subprocess.DEVNULL,timeout=30)
            soc, fabric = ((Path(wd)/n).read_bytes() for n in ('r4_boot_soc.sv','r4_boot_fabric.sv'))
        need(sha(soc) == 'e68f4fb22b432fe6a79c3ed8eb87fee34f23de135ca6597ef2083e0cf69413e2' and
             sha(fabric) == '0625e51e8aea518f7a09a682232bf4004caefe02268d6732d006eb18f6ba2723',
             'unexpected standalone staging inputs')
        files.update({'r4_boot_soc.sv':replace_once(soc.decode(), INSTANCE, SELECT),
                      'r4_boot_fabric.sv':fabric.decode()})
        swaps = {CORE:'r4_core.sv', SOC:'r4_boot_soc.sv', FABRIC:'r4_boot_fabric.sv'}
        append = ['standalone/rtl/r4_serial_boot.sv','standalone/rtl/r4_standalone.sv']
    selected = [str(output / swaps[l]) if l in swaps else l for l in canon.splitlines()] + append
    need(len(selected) == len(set(selected)), 'duplicate selected filelist entry')
    files['compact-history-overlap.f'] = '\n'.join(selected) + '\n'
    receipt = {
        'profile': PROFILE, 'top': module, 'boundary': top, 'default_selected': False, 'explicit_opt_in': True,
        'compile_cwd': 'front-end', 'filelist': 'compact-history-overlap.f', 'top_parameters_overridable': False,
        'compact_config': {'A_ONLY':1,'RETAIN_A':1,'DMA_E1':1,'TK':64,'SAMEGROUP_AB':1,'accumulator_bits':32},
        'reviewed_input_revision': INPUT_REVISION, 'rtl_baseline_revision': RTL_BASE,
        'treatment_core_sha256': sha(core.encode()), 'inputs_sha256': sources,
        'generated_sha256': {n: sha(body.encode()) for n,body in sorted(files.items())},
        'extra_sim_argv_from_front_end':['standalone/sim/vendor_fix.vlt', '-DR4_MACRO_SIM',
            '../vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
            '../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v'],
        'scope': 'explicit experimental RTL only; no selection into the release or physical signoff',
    }
    # Inputs, profile and all outputs are checked in memory before creating the fresh directory.
    # Existing files are never overwritten. The receipt is written last.
    output.mkdir()
    for n, body in files.items():
        with (output / n).open('x') as f:
            f.write(body)
    with (output / 'profile.json').open('x') as f:
        f.write(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
    print(PROFILE, module, receipt['treatment_core_sha256'], output/'profile.json')


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('--profile', required=True, choices=[PROFILE])
    p.add_argument('--top', required=True, choices=['raw','standalone'])
    p.add_argument('--out', required=True, type=Path)
    ns = p.parse_args()
    try:
        stage(ns.top, ns.out)
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        p.exit(1, f'not staged: {exc}\n')


if __name__ == '__main__':
    main()
