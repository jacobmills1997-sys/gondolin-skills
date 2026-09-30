#!/usr/bin/env python3
"""Grading metrics. Usage: dt_measure.py IMG [IMG...] [--faces x,y[;x,y]] [--neutral x,y[;x,y]]

Sample windows must lie wholly inside the frame. A point near an edge would
otherwise yield a truncated or empty slice, and a sufficiently negative one would
wrap to the opposite side of the array and report plausible numbers from the
wrong part of the picture."""
import sys, argparse, cv2, numpy as np

NEUTRAL_R, FACE_R = 25, 14
ap = argparse.ArgumentParser()
ap.add_argument('images', nargs='+')
ap.add_argument('--faces', default='', help='skin sample centres "x,y;x,y"')
ap.add_argument('--neutral', default='', help='should-be-neutral patch centres "x,y;x,y"')
a = ap.parse_args()
pts = lambda s: [tuple(int(v) for v in p.split(',')) for p in s.split(';') if p.strip()]
faces, neutral = pts(a.faces), pts(a.neutral)

def window(im, x, y, rad, label):
    h, w = im.shape[:2]
    if x-rad < 0 or y-rad < 0 or x+rad > w or y+rad > h:
        sys.exit(f'FAIL {label} sample at {x},{y} needs a {2*rad}x{2*rad} window '
                 f'wholly inside {w}x{h}; move it inward')
    return im[y-rad:y+rad, x-rad:x+rad]

for p in a.images:
    im = cv2.imread(p, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if im is None: sys.exit(f'cannot read {p}')
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    L = cv2.cvtColor(im, cv2.COLOR_BGR2LAB)[:, :, 0].astype(float) * 100 / 255
    out = (f'{p.split("/")[-1]:<20} {im.shape[1]}x{im.shape[0]} '
           f'L*p5={np.percentile(L,5):5.1f} p50={np.percentile(L,50):5.1f} p95={np.percentile(L,95):5.1f} '
           f'| clipR={(im[:,:,2]>=254).mean()*100:4.2f}% crushR={(im[:,:,2]<=1).mean()*100:4.2f}%')
    if neutral:
        rb = [float(window(im,x,y,NEUTRAL_R,'--neutral')[:,:,2].mean()
                    - window(im,x,y,NEUTRAL_R,'--neutral')[:,:,0].mean()) for x, y in neutral]
        out += ' | R-B ' + ' '.join(f'{v:+5.1f}' for v in rb)   # <0 cool, >0 warm, 0 neutral
    if faces:
        skin = np.concatenate([window(im,x,y,FACE_R,'--faces').reshape(-1,3) for x, y in faces])
        out += f' | skinBlown={(skin[:,2]>=250).mean()*100:4.1f}%'
    out += f' | acutance={cv2.Laplacian(g, cv2.CV_64F).var():6.1f}'
    print(out)
