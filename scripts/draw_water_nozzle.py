"""Redraws the water nozzle (Gfx member 125, 10x19, reg point 5,5) for the HD graphics.

The original is a tiny pixel-art piece keyed against white; upscaled it came out blurry with
a light rim. This draws it as shaded metal with its own alpha, at 8x, into both games
(the bitmap is the same in RescueBlade and Bermuda) and marks it in hd.json with
"alpha": true, so the renderer draws it as is instead of keying white out of it.
The swivel stays centred on the reg point, which is where the nozzle turns.

    python scripts/draw_water_nozzle.py [--style torretta|classica|pompiere]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MEMBER = "bitmaps/3_125__unnamed.png"
OUT = "bitmaps_hd/3_125__nozzle.webp"
SCALE = 8
SS=32; W,H=10,19; PX,PY=5,5
ys,xs=np.mgrid[0:H*SS,0:W*SS]; X=(xs+0.5)/SS; Y=(ys+0.5)/SS
L=np.array([-0.55,-0.45,0.70]); L/=np.linalg.norm(L)
def shade(base,n,spec=0.6,shin=30,amb=0.35):
    d=np.clip(n@L,0,1); h=L+np.array([0,0,1.0]); h/=np.linalg.norm(h)
    s=np.clip(n@h,0,1)**shin*spec
    c=np.array(base)[None,None,:]/255*(amb+(1-amb)*d[...,None])+s[...,None]
    return np.clip(c,0,1)
class Canvas:
    def __init__(s): s.rgb=np.zeros((H*SS,W*SS,3)); s.a=np.zeros((H*SS,W*SS))
    def put(s,mask,col):
        s.rgb[mask]=col[mask]; s.a[mask]=1
    def profile(s,y0,y1,hw,base,cx=PX,**k):
        """surface of revolution along y: hw(t) half width, t in 0..1"""
        t=np.clip((Y-y0)/(y1-y0),0,1); r=hw(t)
        m=(Y>=y0)&(Y<y1)&(np.abs(X-cx)<r)
        u=np.where(m,(X-cx)/np.maximum(r,1e-6),0)
        n=np.stack([u,np.zeros_like(u),np.sqrt(np.clip(1-u*u,0,1))],-1)
        s.put(m,shade(base,n,**k))
    def sphere(s,cx,cy,r,base,sy=1.0,**k):
        dx=(X-cx)/r; dy=(Y-cy)/(r*sy); rr=dx*dx+dy*dy; m=rr<1
        n=np.stack([dx,dy,np.sqrt(np.clip(1-rr,0,1))],-1)
        s.put(m,shade(base,n,**k))
    def disc(s,cx,cy,r,base,rim=None,**k):
        # flat face-on flange with bevelled rim
        dx=(X-cx)/r; dy=(Y-cy)/r; rr=np.sqrt(dx*dx+dy*dy); m=rr<1
        bev=np.clip((rr-0.78)/0.22,0,1)
        n=np.stack([dx/np.maximum(rr,1e-6)*bev,dy/np.maximum(rr,1e-6)*bev,np.sqrt(1-bev**2)],-1)
        s.put(m,shade(base,n,**k))
    def rect(s,x0,x1,y0,y1,col):
        m=(X>=x0)&(X<x1)&(Y>=y0)&(Y<y1); c=np.zeros_like(s.rgb); c[:]=np.array(col)/255; s.put(m,c)
    def out(s,scale=8):
        img=np.dstack([s.rgb*s.a[...,None],s.a])  # premultiplied for resize
        im=Image.fromarray((img*255).astype(np.uint8),'RGBA')
        im=im.resize((W*scale,H*scale),Image.LANCZOS)
        a=np.array(im).astype(float); al=a[...,3:]/255
        a[...,:3]=np.where(al>0,a[...,:3]/np.maximum(al,1e-6),0)
        a=np.clip(a,0,255).astype(np.uint8)
        # avoid pure white (ink 36 keys white): cap channels at 250 where all >245
        w=(a[...,:3]>245).all(-1); a[w,:3]=246
        return Image.fromarray(a,'RGBA')

STEEL=(170,176,184); DARK=(58,62,68); BRASS=(200,150,60); RED=(190,28,24); YEL=(236,176,24); BLACK=(22,22,24)
def classic():
    c=Canvas()
    c.profile(8.0,15.6,lambda t:1.35+0*t,STEEL,spec=0.8,shin=40)
    c.profile(15.4,16.4,lambda t:2.6+0*t,STEEL,spec=0.7)
    c.profile(16.4,18.6,lambda t:2.3-0.9*t,DARK,spec=0.5)
    c.rect(4.0,6.0,18.3,18.9,BLACK)
    c.disc(PX,PY,4.1,YEL,spec=0.5)
    c.disc(PX,PY,1.9,STEEL,spec=0.8)
    c.sphere(PX,PY,0.7,DARK)
    return c
def turret():
    c=Canvas()
    c.profile(6.5,16.0,lambda t:1.05+0*t,(200,205,212),spec=0.9,shin=60)
    c.profile(12.6,14.2,lambda t:1.25+0*t,RED,spec=0.5)
    c.profile(15.8,18.8,lambda t:1.5-0.5*t,BRASS,spec=0.8,shin=40)
    c.rect(4.4,5.6,18.5,18.9,BLACK)
    # yoke + dome
    c.profile(1.6,5.4,lambda t:3.4+0*t,DARK,spec=0.3)
    c.sphere(PX,PY+0.6,2.4,(90,96,104),spec=0.9,shin=50)
    c.profile(1.0,1.9,lambda t:4.4+0*t,(40,42,46),spec=0.3)
    return c
def firehose():
    c=Canvas()
    c.profile(8.5,17.6,lambda t:2.05-0.95*t,BRASS,spec=0.9,shin=40)
    c.profile(10.2,12.8,lambda t:1.95-0.2*t,BLACK,spec=0.4,shin=20)
    c.profile(17.4,18.8,lambda t:1.2+0*t,BRASS,spec=0.8)
    c.rect(4.5,5.5,18.5,18.9,BLACK)
    c.profile(7.0,8.8,lambda t:2.4+0*t,BRASS,spec=0.7)
    c.disc(PX,PY,3.6,RED,spec=0.5)
    c.disc(PX,PY,1.7,BRASS,spec=0.8)
    return c

STYLES = {"torretta": turret, "classica": classic, "pompiere": firehose}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", choices=sorted(STYLES), default="pompiere")
    args = ap.parse_args()
    img = STYLES[args.style]().out(SCALE)
    for game in ("rescueblade", "bermuda"):
        assets = ROOT / "extracted" / game / "assets"
        img.save(assets / OUT, "WEBP", lossless=True, exact=True)
        index = json.loads((assets / "hd.json").read_text())
        old = index.get(MEMBER)
        if old and old["file"] != OUT and (assets / old["file"]).exists():
            (assets / old["file"]).unlink()
        index[MEMBER] = {"alpha": True, "file": OUT, "scale": SCALE}
        (assets / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
        print(f"{game}: {OUT} ({args.style})")


if __name__ == "__main__":
    main()
