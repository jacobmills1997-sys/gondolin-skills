#!/usr/bin/env python3
"""Write the Filmgrain_1 stack as a darktable style (.dtstyle) for the GUI.

Usage: make_dtstyle.py OUT.dtstyle [--short-side 6140] [--name Filmgrain_1] [--params '{...}']

The style carries every module of filmgrain1.stack() except:
- colorin: it also holds the input profile, which differs per camera and for JPEGs. In the GUI,
  set "input color profile > working profile" to ProPhoto RGB by hand (the headless path does it).
- exposure: set per photo, as in the Lightroom originals.
Grain size and strength depend on the export's short side (filmgrain1.grain_for), so a style
is made for one export size; the name records it.
The custom module order (rgbcurve after sigmoid) travels in <iop_list>.
"""
import os, sys, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dt56, filmgrain1

SKIP = {'colorin', 'exposure'}

def build(short_side, params=None):
    p = dict(params or {}); p['short_side'] = short_side; p.setdefault('full_short_side', short_side)
    mods, order = filmgrain1.stack(None, p)
    return [m for m in mods if m['op'] not in SKIP], order

def to_xml(name, description, mods, order):
    from xml.sax.saxutils import escape
    items = []
    for i, m in enumerate(mods):
        items.append(
            f"<plugin><num>{i}</num><module>{m['v']}</module><operation>{m['op']}</operation>"
            f"<op_params>{m['p']}</op_params><enabled>{m['en']}</enabled>"
            f"<blendop_params>{m.get('blend', dt56.BLEND_P)}</blendop_params>"
            f"<blendop_version>{dt56.BLEND_V}</blendop_version><multi_priority>{m.get('prio', 0)}</multi_priority>"
            f"<multi_name>{escape(m.get('name', ''))}</multi_name>"
            f"<multi_name_hand_edited>{1 if m.get('name') else 0}</multi_name_hand_edited></plugin>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<darktable_style version="1.0"><info>'
            f'<name>{escape(name)}</name><description>{escape(description)}</description>'
            f'<iop_list>{order}</iop_list></info><style>' + ''.join(items) + '</style></darktable_style>\n')

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('out'); ap.add_argument('--short-side', type=int, default=6140)
    ap.add_argument('--name', default=''); ap.add_argument('--params', default='{}')
    a = ap.parse_args()
    mods, order = build(a.short_side, json.loads(a.params))
    name = a.name or f'Filmgrain_1 ({a.short_side} px short side)'
    desc = ('Lightroom preset Filmgrain_1 rebuilt for darktable 5.6.1. Set input color profile > '
            'working profile to ProPhoto RGB first; set exposure per photo. Grain is sized for a '
            f'{a.short_side} px short-side export.')
    open(a.out, 'w').write(to_xml(name, desc, mods, order))
    print(f'wrote {a.out}: {len(mods)} modules ({", ".join(m["op"] for m in mods)})')
