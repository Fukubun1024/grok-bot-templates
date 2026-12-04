#!/usr/bin/env python3
"""Draw a 脳内メーカー-style brain image from theme shares in meta.json.

Expected meta.json keys:
  username, basis, basis2, total,
  themes: [{label, name, count, color}, ...]

Region area is proportional to each theme's count / total.
Output: <username>-brain.png (1080x1350).

Optional: set BRAIN_MAKER_FONT_DIR to a directory that contains
M PLUS Rounded 1c (or another rounded CJK family).
"""
import json, math, os, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
from scipy import ndimage as ndi

def _font_candidates():
    names = {
        "black": [
            "MPLUSRounded1c-Black.ttf",
            "MplusRounded1c-Black.ttf",
            "NotoSansCJKjp-Black.otf",
            "NotoSansCJK-Black.ttc",
            "NotoSansJP-Black.ttf",
        ],
        "bold": [
            "MPLUSRounded1c-Bold.ttf",
            "MplusRounded1c-Bold.ttf",
            "NotoSansCJKjp-Bold.otf",
            "NotoSansCJK-Bold.ttc",
            "NotoSansJP-Bold.ttf",
        ],
        "medium": [
            "MPLUSRounded1c-Medium.ttf",
            "MplusRounded1c-Medium.ttf",
            "NotoSansCJKjp-Medium.otf",
            "NotoSansCJK-Medium.ttc",
            "NotoSansJP-Medium.ttf",
            "NotoSansCJKjp-Regular.otf",
            "NotoSansJP-Regular.ttf",
        ],
    }
    roots = []
    env = os.environ.get("BRAIN_MAKER_FONT_DIR")
    if env:
        roots.append(Path(env))
    roots += [
        Path.home() / ".fonts",
        Path("/usr/share/fonts"),
        Path("/usr/share/fonts/truetype"),
        Path("/usr/share/fonts/opentype"),
        Path("/usr/local/share/fonts"),
    ]
    files = {k: [] for k in names}
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            for key, wanted in names.items():
                if p.name in wanted:
                    files[key].append(p)
    def pick(key):
        if files[key]:
            return str(files[key][0])
        # last resort: any unicode-capable TTF/OTF
        for root in roots:
            if not root.exists():
                continue
            for p in root.rglob("*"):
                if p.suffix.lower() in {".ttf", ".otf", ".ttc"}:
                    return str(p)
        raise FileNotFoundError(
            "No CJK font found. Install M PLUS Rounded 1c or set BRAIN_MAKER_FONT_DIR."
        )
    return pick("black"), pick("bold"), pick("medium")

rng=np.random.default_rng(7)
W,H=1080,1350
CREAM=(255,246,229)
F_BLACK,F_BOLD,F_MED=_font_candidates()
META=json.load(open("meta.json", encoding="utf-8"))
themes=META['themes']  # list of dict label,name,count,color
total=META['total']
for t in themes: t['share']=t['count']/total
# ---------- brain mask ----------
BW,BH=980,640
OX,OY=50,215
def ell(m,cx,cy,rx,ry,ang=0):
    im=Image.new('L',(BW,BH),0); d=ImageDraw.Draw(im)
    pts=[]
    for k in range(180):
        a=2*math.pi*k/180
        x=rx*math.cos(a); y=ry*math.sin(a)
        c,s=math.cos(ang),math.sin(ang)
        pts.append((cx+x*c-y*s, cy+x*s+y*c))
    d.polygon(pts,fill=255)
    return np.maximum(m,np.array(im))
m=np.zeros((BH,BW),np.uint8)
parts=[(470,250,400,215,0),(235,285,215,185,0.1),(520,165,300,120,0),(745,285,185,160,-0.2),
       (400,400,290,120,0.05),(640,205,230,150,0)]
for p in parts: m=ell(m,*p)
# cerebellum bump & stem
m=ell(m,700,500,130,66,0.12)
m=ell(m,560,540,36,62,-0.2)
mi=Image.fromarray(m).filter(ImageFilter.GaussianBlur(14))
mm=np.array(mi)>128
# add organic bumps along the boundary: subtract/add noise via blurred noise
noise=ndi.gaussian_filter(rng.normal(size=(BH,BW)),9)
noise=noise/np.abs(noise).max()
sd=ndi.distance_transform_edt(mm)-ndi.distance_transform_edt(~mm)
mm=(sd+noise*9)>0
mm=ndi.binary_opening(mm,iterations=2)
lab,n=ndi.label(mm); 
if n>1:
    sizes=ndi.sum(mm,lab,range(1,n+1)); mm=lab==(1+int(np.argmax(sizes)))
mm=ndi.binary_fill_holes(mm)
# fit mask into BW x BH box (scale to fill)
ys,xs=np.where(mm)
print('mask bbox',xs.min(),xs.max(),ys.min(),ys.max(),'area',mm.sum())
# ---------- weighted voronoi ----------
Y,X=np.mgrid[0:BH,0:BW]
P=np.stack([X[mm],Y[mm]],1).astype(float)   # pixel coords inside
n=len(themes); target=np.array([t['share'] for t in themes])*len(P)
# seeds: initial layout (front=left, big in centre-front)
cx0,cy0=xs.mean(),ys.mean()
init=[(330,300),(620,200),(470,400),(250,420),(720,300),(150,300),(700,470),(560,150),(430,160)]
seeds=np.array(init[:n],float)
wts=np.zeros(n)
for it in range(260):
    d=((P[:,None,:]-seeds[None,:,:])**2).sum(2)-wts[None,:]
    a=d.argmin(1)
    areas=np.bincount(a,minlength=n).astype(float)
    # lloyd (damped) after warmup
    if it%2==0:
        for i in range(n):
            if areas[i]>0:
                c=P[a==i].mean(0); seeds[i]+=0.25*(c-seeds[i])
    err=(target-areas)/len(P)
    wts+=err*3.0e5*0.5
print('area err pts',np.round((areas/len(P)-target/len(P))*100,2))
lab_img=np.full((BH,BW),-1,int); lab_img[mm]=a
# ---------- draw ----------
img=Image.new('RGB',(W,H),CREAM)
dr=ImageDraw.Draw(img)
# soft background dots (cute)
for _ in range(60):
    x,y=rng.integers(0,W),rng.integers(0,H); r=int(rng.integers(3,9))
    col=(255,236,208)
    dr.ellipse((x-r,y-r,x+r,y+r),fill=col)
def hexrgb(h): h=h.lstrip('#'); return tuple(int(h[i:i+2],16) for i in (0,2,4))
brain=Image.new('RGB',(BW,BH),CREAM); bd=np.array(brain)
for i,t in enumerate(themes):
    bd[lab_img==i]=hexrgb(t['color'])
brain=Image.fromarray(bd)
maskimg=Image.fromarray((mm*255).astype(np.uint8))
# borders between regions (white)
border=np.zeros((BH,BW),bool)
for dx,dy in [(1,0),(0,1),(1,1),(-1,1)]:
    sh=np.roll(np.roll(lab_img,dy,0),dx,1)
    border|=(sh!=lab_img)&(sh>=0)&(lab_img>=0)
border=ndi.binary_dilation(border,iterations=2)&mm
bd=np.array(brain); bd[border]=(255,252,246); brain=Image.fromarray(bd)
# gyri lines
gy=Image.new('L',(BW,BH),0); gd=ImageDraw.Draw(gy)
for _ in range(14):
    x0=rng.uniform(100,880); y0=rng.uniform(80,480); pts=[]; ang=rng.uniform(0,6.28)
    for k in range(40):
        ang+=rng.normal(0,0.35); x0+=math.cos(ang)*7; y0+=math.sin(ang)*7; pts.append((x0,y0))
    gd.line(pts,fill=70,width=4,joint='curve')
gy=ImageChops.multiply(gy,maskimg)
gy=gy.filter(ImageFilter.GaussianBlur(1))
brain=Image.composite(Image.new('RGB',(BW,BH),(255,255,255)),brain,gy)
# shadow + outline
sh=Image.new('L',(W,H),0); sh.paste(maskimg.filter(ImageFilter.GaussianBlur(10)),(OX+6,OY+14))
shadow=Image.new('RGB',(W,H),(214,190,160))
img=Image.composite(shadow,img,sh.point(lambda v:int(v*0.45)))
outline=ndi.binary_dilation(mm,iterations=5)&~ndi.binary_erosion(mm,iterations=0)
big=Image.new('L',(W,H),0); big.paste(Image.fromarray((ndi.binary_dilation(mm,iterations=5)*255).astype(np.uint8)),(OX,OY))
img=Image.composite(Image.new('RGB',(W,H),(143,111,128)),img,big)
bigm=Image.new('L',(W,H),0); bigm.paste(maskimg,(OX,OY))
canvas=img.copy(); canvas.paste(brain,(OX,OY),maskimg); img=canvas
dr=ImageDraw.Draw(img)
# ---------- labels ----------
INK=(78,56,84)
placements=[]
for i,t in enumerate(themes):
    reg=(lab_img==i)
    inner=ndi.binary_erosion(reg,iterations=7)
    if inner.sum()==0: inner=reg
    dist=ndi.distance_transform_edt(inner)
    cy,cx=np.unravel_index(dist.argmax(),dist.shape)
    txt=t['label']
    lo,hi=20,int(2*dist.max()*1.5)
    best=None
    while lo<=hi:
        mid=(lo+hi)//2
        f=ImageFont.truetype(F_BLACK,mid)
        bb=f.getbbox(txt)
        tw,th=bb[2]-bb[0],bb[3]-bb[1]
        # test mask
        tm=Image.new('L',(BW,BH),0); td=ImageDraw.Draw(tm)
        td.text((cx-tw/2-bb[0],cy-th/2-bb[1]),txt,font=f,fill=255)
        tma=np.array(tm)>0
        ok=(tma&~inner).sum()==0
        if ok: best=(mid,tw,th,bb); lo=mid+1
        else: hi=mid-1
    mid,tw,th,bb=best
    t['font']=mid; t['pos']=(cx,cy)
    f=ImageFont.truetype(F_BLACK,mid)
    # recentre by true centroid of text bbox
    x=OX+cx-tw/2-bb[0]; y=OY+cy-th/2-bb[1]
    dr.text((x+3,y+4),txt,font=f,fill=(255,255,255))
    dr.text((x,y),txt,font=f,fill=INK)
    print(t['label'],'font',mid,'center',(cx,cy),'area%',round((lab_img==i).sum()/mm.sum()*100,1),'target',round(t['share']*100,1))
# ---------- header ----------
def centered(text,y,font,fill):
    bb=dr.textbbox((0,0),text,font=font); dr.text(((W-(bb[2]-bb[0]))/2-bb[0],y),text,font=font,fill=fill)
fH=ImageFont.truetype(F_BLACK,66)
centered(f"@{META['username']} の脳内",48,fH,INK)
fS=ImageFont.truetype(F_BOLD,30)
centered(META['basis'],138,fS,(140,108,122))
fS2=ImageFont.truetype(F_MED,24)
centered(META['basis2'],178,fS2,(166,134,146))
# ---------- legend ----------
top=905
fL=ImageFont.truetype(F_BLACK,40); fN=ImageFont.truetype(F_BOLD,29); fP=ImageFont.truetype(F_BOLD,29); fC=ImageFont.truetype(F_MED,22)
col_w=500; x0=[50,50+col_w+30]
rows=5
# panel
panel=Image.new('RGBA',(W,H),(0,0,0,0)); pd=ImageDraw.Draw(panel)
pd.rounded_rectangle((34,top-22,W-34,top-22+5*68+34),radius=34,fill=(255,252,246,255),outline=(240,222,196,255),width=3)
img.paste(panel,(0,0),panel); dr=ImageDraw.Draw(img)
for k,t in enumerate(themes):
    c=k//rows; r=k%rows
    x=x0[c]+10; y=top+r*68
    col=hexrgb(t['color'])
    dr.rounded_rectangle((x,y,x+58,y+54),radius=16,fill=col,outline=(143,111,128),width=2)
    lf=ImageFont.truetype(F_BLACK,34 if len(t['label'])==1 else 28)
    bb=dr.textbbox((0,0),t['label'],font=lf); dr.text((x+29-(bb[2]-bb[0])/2-bb[0],y+27-(bb[3]-bb[1])/2-bb[1]),t['label'],font=lf,fill=INK)
    dr.text((x+72,y+1),t['name'],font=fN,fill=INK)
    dr.text((x+72,y+34),f"{t['count']}件  {t['share']*100:.1f}%",font=fC,fill=(150,120,132))
# footer
fF=ImageFont.truetype(F_MED,24)
centered("X公開ポストから自動集計・非公式（脳内メーカー風のファンメイド画像です）",1318,fF,(166,134,146))
out_name=f"{META['username']}-brain.png"
img.save(out_name)
print('saved', out_name)
