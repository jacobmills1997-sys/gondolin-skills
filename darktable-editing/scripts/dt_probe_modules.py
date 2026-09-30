#!/usr/bin/env python3
"""Dump operation, modversion and a sample param blob from the INSTALLED darktable's
shipped styles. These modversions are authoritative for this build; GitHub master may differ.

Reports EVERY distinct modversion per operation rather than keeping whichever the
filesystem happened to yield first, and exits non-zero on an empty corpus or a
version conflict, so it cannot quietly claim authority it does not have."""
import re, glob, collections, sys
d = sys.argv[1] if len(sys.argv) > 1 else '/usr/share/darktable/styles'
files = sorted(glob.glob(d + '/*.dtstyle'))
if not files:
    sys.exit(f'no .dtstyle files under {d}; nothing to establish')
seen = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, '']))
for f in files:
    s = open(f, errors='ignore').read()
    for m in re.finditer(r'<plugin>(.*?)</plugin>', s, re.S):
        b = m.group(1)
        g = lambda t: (re.search(rf'<{t}>(.*?)</{t}>', b, re.S) or [None, ''])[1]
        op, ver = g('operation'), g('module')
        if op:
            e = seen[op][ver]; e[0] += 1
            if not e[1]: e[1] = g('op_params')[:70]
print(f'{len(seen)} operations across {len(files)} style files in {d}\n')
conflicts = 0
for op in sorted(seen):
    vers = seen[op]
    for ver, (n, sample) in sorted(vers.items()):
        print(f'{op:<22} modversion={ver:<3} seen={n:<4} sample={sample}')
    if len(vers) > 1:
        conflicts += 1
        print(f'{"":<22} CONFLICT: {op} appears with modversions {sorted(vers)}')
if conflicts:
    sys.exit(f'\n{conflicts} operation(s) carry more than one modversion; pick per-style, '
             f'do not assume a single authoritative value')
