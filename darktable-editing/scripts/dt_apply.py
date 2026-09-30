"""Inject modules into a darktable-generated sidecar and export with darktable-cli.

darktable-cli exits 0 for a wrong modversion, an unknown operation, and even a
wrong parameter length (which renders garbage), so the return code proves nothing.
Every export is therefore checked against the no-edit render produced alongside
the base sidecar: if a non-empty module stack leaves the pixels unchanged, the
stack did not apply and that is an error, not a success.
"""
import re, subprocess, os, shutil
from xml.sax.saxutils import quoteattr

BLEND_V = 14
BLEND_P = 'gz10eJxjYIAACQYYOOHEgAZY0QUYGBgYsYgxMDTYQ/BI5VMX/P///z+IBgBqch0F'
ANCHOR  = '    </rdf:Seq>\n   </darktable:history>'
BAD_STDERR = ('cannot get iop-order', 'legacy', 'corrupt', 'not supported')

def _cv2():
    try:
        import cv2; return cv2
    except ImportError:
        raise RuntimeError('opencv is required to verify that an export actually changed; '
                           'pip install --user opencv-python-headless')

def base_sidecar(img, workdir, cfgdir, force=False):
    """Return (image_path, pristine_base_xmp, no_edit_render).

    The base is snapshotted to <name>.base.xmp. A plain <image>.xmp is NEVER trusted:
    darktable's GUI convention puts an EDITED history there, and reusing that as a
    base silently carries every one of its modules into the next stack.
    """
    os.makedirs(workdir, exist_ok=True)
    dst = os.path.join(workdir, os.path.basename(img))
    if os.path.abspath(dst) == os.path.abspath(img):
        raise ValueError(
            f'workdir must not be the image\'s own directory ({workdir}).\n'
            f"darktable's GUI convention keeps an EDITED history at <image>.xmp; generating a base "
            f'there would both read that edited stack as if it were pristine and delete the file. '
            f'Pass a scratch workdir.')
    shutil.copy2(img, dst)
    stem  = os.path.splitext(os.path.basename(img))[0]
    base  = os.path.join(workdir, stem + '.base.xmp')
    probe = os.path.join(workdir, stem + '.probe.jpg')
    gen   = dst + '.xmp'
    if force or not (os.path.exists(base) and os.path.exists(probe)):
        if os.path.exists(gen): os.remove(gen)
        r = subprocess.run(['darktable-cli', dst, probe,
                            '--core','--configdir',cfgdir,'--library',os.path.join(cfgdir,'lib.db'),
                            '--conf','write_sidecar_files=TRUE'],
                           capture_output=True, text=True, timeout=900)
        if not os.path.exists(gen):
            raise RuntimeError('darktable did not write a sidecar:\n'+r.stdout[-2000:]+r.stderr[-2000:])
        if not os.path.exists(probe):
            raise RuntimeError('darktable did not write the no-edit render:\n'+r.stderr[-2000:])
        # Pristine by construction: a fresh copy in a scratch dir has no sidecar beside it,
        # so what darktable just wrote is its own default stack. Snapshot it before anything
        # can append to it.
        shutil.move(gen, base)
    return dst, base, probe

def write_sidecar(base_xmp, mods, out_xmp):
    if os.path.abspath(base_xmp) == os.path.abspath(out_xmp):
        raise ValueError('refusing to overwrite the pristine base sidecar')
    s = open(base_xmp).read()
    m = re.search(r'darktable:history_end="(\d+)"', s)
    if not m: raise RuntimeError(f'no history_end in {base_xmp}')
    n = int(m.group(1))
    if s.count(ANCHOR) != 1:
        raise RuntimeError(f'history anchor found {s.count(ANCHOR)} times in {base_xmp} '
                           f'(expected exactly 1). Formatting or line endings changed; '
                           f'a silent zero-match here would export an UNEDITED image.')
    items = []
    for i, mod in enumerate(mods):
        items.append(f'''     <rdf:li
      darktable:num="{n+i}"
      darktable:operation="{mod['op']}"
      darktable:enabled="{mod['en']}"
      darktable:modversion="{mod['v']}"
      darktable:params="{mod['p']}"
      darktable:multi_name={quoteattr(mod.get('name',''))}
      darktable:multi_name_hand_edited="0"
      darktable:multi_priority="0"
      darktable:blendop_version="{BLEND_V}"
      darktable:blendop_params="{BLEND_P}"/>''')
    out = s.replace(ANCHOR, '\n'.join(items) + '\n' + ANCHOR, 1)
    if out == s and mods:
        raise RuntimeError('history injection matched zero times')
    out = re.sub(r'darktable:history_end="\d+"', f'darktable:history_end="{n+len(mods)}"', out)
    out = re.sub(r'\s*darktable:history_(basic|current)_hash="[^"]*"', '', out)
    with open(out_xmp,'w') as fh: fh.write(out)
    got = len(re.findall(r'darktable:operation="', out))
    want = len(re.findall(r'darktable:operation="', s)) + len(mods)
    if got != want:
        raise RuntimeError(f'sidecar has {got} operations, expected {want}')
    have = set(re.findall(r'darktable:operation="([a-z0-9]+)"', s))
    dup = have & {m['op'] for m in mods}
    if dup:
        print(f'WARNING: base already contains {sorted(dup)}; the injected copy overrides it. '
              f'If the base was meant to be pristine, it is not.')
    return out_xmp

def export(img, xmp, out, cfgdir, quality=95, probe=None, mods_applied=True):
    cv2 = _cv2()
    if os.path.exists(out): os.remove(out)
    r = subprocess.run(['darktable-cli', img, xmp, out,
                        '--core','--configdir',cfgdir,'--library',':memory:',
                        '--conf',f'plugins/imageio/format/jpeg/quality={quality}'],
                       capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(f'darktable-cli exited {r.returncode}:\n{r.stdout[-2000:]}{r.stderr[-2000:]}')
    if not os.path.exists(out):
        raise RuntimeError('export produced no file:\n'+r.stdout[-2000:]+r.stderr[-2000:])
    low = (r.stderr or '').lower()
    for bad in BAD_STDERR:
        if bad in low:
            raise RuntimeError(f'darktable reported "{bad}" while exiting 0:\n{r.stderr[-1500:]}')
    a = cv2.imread(out)
    if a is None: raise RuntimeError(f'{out} is not a decodable image')
    if probe and mods_applied:
        b = cv2.imread(probe)
        if b is not None and b.shape == a.shape:
            import numpy as np
            d = float(np.abs(a.astype(np.int16)-b.astype(np.int16)).mean())
            if d < 0.5:
                raise RuntimeError(f'export is pixel-identical to the no-edit render '
                                   f'(mean diff {d:.3f}); the module stack did NOT apply. '
                                   f'Check modversion and parameter length.')
    return out
