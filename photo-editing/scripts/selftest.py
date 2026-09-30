#!/usr/bin/env python3
"""Deterministic self-test for the GIMP and darktable tooling. No photographs needed.

Run after ANY change to the scripts:
    python3 selftest.py            # geometry + guards (fast, needs GIMP for the round trip)
    python3 selftest.py --no-gimp  # guards only

The round trip is the important one: it warps a synthetic image by a KNOWN affine and
checks the composite puts it back. verify_edit.py cannot catch a wrong-direction
matrix, because a backwards transform is just as localized as a correct one.
"""
import os, sys, json, subprocess, tempfile, math, argparse
import numpy as np, cv2

SKILLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
G = os.path.join(SKILLS, 'gimp-image-editing', 'scripts')
D = os.path.join(SKILLS, 'darktable-editing', 'scripts')
sys.path.insert(0, D)
PASS, FAIL = [], []

def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(f'  {"PASS" if cond else "FAIL"}  {name}{("  :: "+detail) if detail and not cond else ""}')

def must_fail(name, argv, expect=''):
    r = subprocess.run(argv, capture_output=True, text=True, timeout=300)
    blob = r.stdout + r.stderr
    check(name, r.returncode != 0 and (expect.lower() in blob.lower() if expect else True),
          f'rc={r.returncode} out={blob[-200:]}')

def synth(w=700, h=700, seed=7):
    rng = np.random.default_rng(seed)
    im = rng.integers(120, 210, (h, w, 3), dtype=np.uint8)
    im = cv2.GaussianBlur(im, (0, 0), 3)
    for i in range(40):                      # structure for ECC to lock onto
        c = (int(rng.integers(60, w-60)), int(rng.integers(60, h-60)))
        cv2.circle(im, c, int(rng.integers(12, 40)),
                   tuple(int(v) for v in rng.integers(130, 240, 3)), -1)
    return cv2.GaussianBlur(im, (0, 0), 1.2)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--no-gimp', action='store_true')
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix='phototest_')
    tgt, src = os.path.join(tmp,'target.png'), os.path.join(tmp,'source.png')
    T = synth(); cv2.imwrite(tgt, T)

    # known affine mapping TARGET coords -> SOURCE coords
    S_, ROT, TXT, TYT = 1.07, 0.4, 40.0, 25.0
    th = math.radians(ROT)
    A = np.array([[S_*math.cos(th), -S_*math.sin(th), TXT],
                  [S_*math.sin(th),  S_*math.cos(th), TYT]], float)
    Ai = np.linalg.inv(np.vstack([A, [0,0,1]]))[:2]
    cv2.imwrite(src, cv2.warpAffine(T, Ai.astype(np.float32), (T.shape[1], T.shape[0]),
                                    flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP))

    print('\n== geometry: known-affine round trip ==')
    cfg = os.path.join(tmp,'cfg.json'); out = os.path.join(tmp,'out.jpg')
    r = subprocess.run([sys.executable, f'{G}/align_faces.py', '--target', tgt, '--source', src,
        '--patch','150','150','400','400','--guess','60','45',
        '--ellipse','260','260','180','180','--feather','12',
        '--out', out, '--cfg', cfg], capture_output=True, text=True, timeout=600)
    check('align_faces runs on synthetic pair', r.returncode == 0, r.stdout+r.stderr)
    if r.returncode == 0:
        c = json.load(open(cfg))
        inv = np.array(c['matrix']).reshape(3,3)          # source -> target
        rec = np.linalg.inv(inv)[:2]                      # back to target -> source
        ds = abs(math.hypot(rec[0,0], rec[1,0]) - S_)
        dr = abs(math.degrees(math.atan2(rec[1,0], rec[0,0])) - ROT)
        check(f'recovered scale within 0.01 (got {math.hypot(rec[0,0],rec[1,0]):.4f}, true {S_})', ds < 0.01)
        check(f'recovered rotation within 0.2deg (got {math.degrees(math.atan2(rec[1,0],rec[0,0])):.3f}, true {ROT})', dr < 0.2)
        check('config JSON has no NaN', 'NaN' not in open(cfg).read())

        if not a.no_gimp:
            env = dict(os.environ, SWAP_CFG=cfg)
            rr = subprocess.run(['gimp-console','-idfs','-c','--batch-interpreter','python-fu-eval',
                 '-b', f"exec(open('{G}/gimp_composite.py').read())", '--quit'],
                 capture_output=True, text=True, env=env, timeout=900)
            check('gimp_composite exports', os.path.exists(out), rr.stdout[-400:]+rr.stderr[-400:])
            if os.path.exists(out):
                O = cv2.imread(out); ell = np.zeros(T.shape[:2], np.uint8)
                cv2.ellipse(ell,(260+90,260+90),(70,70),0,0,360,255,-1)   # inside the feather
                good = float(np.abs(O[ell>0].astype(int)-T[ell>0].astype(int)).mean())
                ctl  = float(np.abs(cv2.imread(src)[ell>0].astype(int)-T[ell>0].astype(int)).mean())
                check(f'composite reconstructs target inside ellipse (diff {good:.2f} vs unaligned {ctl:.2f})',
                      good < 6.0 and good < ctl/2)

    print('\n== align_faces guards ==')
    base = [sys.executable, f'{G}/align_faces.py','--target',tgt,'--source',src,
            '--out',out,'--cfg',os.path.join(tmp,'x.json')]
    must_fail('rejects negative patch origin',
              base+['--patch','-200','100','100','100','--ellipse','260','260','180','180'],'non-negative')
    must_fail('rejects zero-size ellipse',
              base+['--patch','150','150','400','400','--ellipse','260','260','0','0'],'positive')
    must_fail('rejects off-canvas ellipse',
              base+['--patch','150','150','400','400','--ellipse','650','650','400','400'],'outside')
    must_fail('rejects fully-excluded patch',
              base+['--patch','150','150','400','400','--ellipse','260','260','180','180',
                    '--exclude','0','0','400','400'],'')
    must_fail('rejects out-of-range quality',
              base+['--patch','150','150','400','400','--ellipse','260','260','180','180',
                    '--quality','95'],'quality')

    print('\n== dt_apply.write_sidecar guards ==')
    import dt_apply as A2, dt_iop as I
    good_xmp = os.path.join(tmp,'base.xmp')
    open(good_xmp,'w').write(
        '<x:xmpmeta><rdf:RDF><rdf:Description darktable:history_end="4">\n'
        '   <darktable:history>\n    <rdf:Seq>\n'
        '     <rdf:li darktable:operation="colorin"/>\n'
        + A2.ANCHOR + '\n  </rdf:Description></rdf:RDF></x:xmpmeta>')
    o1 = os.path.join(tmp,'o1.xmp')
    A2.write_sidecar(good_xmp, [I.exposure(black=-0.004)], o1)
    check('injects into a well-formed sidecar', open(o1).read().count('darktable:operation="') == 2)
    check('bumps history_end to 5', 'history_end="5"' in open(o1).read())

    # CRLF is NOT a hazard: Python text mode does universal-newline translation on read,
    # so the anchor still matches. The real hazards are re-indentation and a collapsed
    # self-closing <rdf:Seq/>, both of which must RAISE rather than silently no-op.
    crlf = os.path.join(tmp,'crlf.xmp')
    open(crlf,'wb').write(open(good_xmp,'rb').read().replace(b'\n', b'\r\n'))
    try:
        A2.write_sidecar(crlf, [I.exposure()], os.path.join(tmp,'o2.xmp'))
        check('CRLF sidecar still injects (universal newlines)', True)
    except RuntimeError as e:
        check('CRLF sidecar still injects (universal newlines)', False, str(e))

    for label, mutate in [
        ('re-indented sidecar', lambda t: t.replace(A2.ANCHOR, A2.ANCHOR.replace('    <', '   <'))),
        ('collapsed <rdf:Seq/>', lambda t: t.replace('    <rdf:Seq>', '    <rdf:Seq/>')
                                            .replace(A2.ANCHOR, '   </darktable:history>')),
    ]:
        bad = os.path.join(tmp, label.split()[0]+'.xmp')
        open(bad,'w').write(mutate(open(good_xmp).read()))
        try:
            A2.write_sidecar(bad, [I.exposure()], os.path.join(tmp,'bad_out.xmp'))
            check(f'RAISES on {label} instead of silently no-op', False, 'no exception raised')
        except RuntimeError as e:
            check(f'RAISES on {label} instead of silently no-op', 'anchor' in str(e).lower(), str(e))

    try:
        A2.write_sidecar(good_xmp, [I.exposure()], good_xmp)
        check('refuses to overwrite the pristine base', False)
    except ValueError:
        check('refuses to overwrite the pristine base', True)

    print('\n== dt_iop guards ==')
    for nm, fn in [('NaN param', lambda: I.colorbalancergb(vibrance=float('nan'))),
                   ('out-of-range contrast', lambda: I.colorbalancergb(contrast=5.0)),
                   ('unknown field', lambda: I.colorbalancergb(nope=1)),
                   ('bad bilat mode', lambda: I.bilat(mode=9))]:
        try: fn(); check(f'rejects {nm}', False)
        except (ValueError, KeyError): check(f'rejects {nm}', True)
    for op, ver, size in [('exposure',6,24), ('sharpen',1,12), ('bilat',3,20), ('colorbalancergb',5,132)]:
        check(f'{op} v{ver} packs {size} bytes', len(I._dec(getattr(I, op)()['p'])) == size)

    print(f'\n{len(PASS)} passed, {len(FAIL)} failed')
    if FAIL:
        print('FAILED: ' + ', '.join(FAIL)); sys.exit(1)

main()
