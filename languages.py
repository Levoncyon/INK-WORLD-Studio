"""Shared screens and ink choices for global and regional printing."""
from dataclasses import dataclass, replace
import numpy as np
from hatching_engine import Settings, bands, stroke
from structural_ink import carriers
from tone_design import ease

@dataclass(frozen=True)
class StyleLabel:
    zh: str
    en: str
    category: str
    description: str
    previous: str = ""

    @property
    def title(self):
        return f"{self.zh}  {self.en}"


# Keys are stable across preset files, render branches and command-line options.
STYLE_LABELS = {
    "custom": StyleLabel("自定义","Custom","","自行调整排线、明暗和纸张。","自定义 · P1.5"),
    "dore": StyleLabel("多雷式雕刻","Doré-inspired","艺术风格",
                       "顺形交叉线，突出戏剧性光影。","多雷式"),
    "copper": StyleLabel("铜版雕刻","Copper Engraving","版画技法",
                         "细密交叉线，表现柔和渐变。","铜版画"),
    "wood": StyleLabel("木刻版画","Woodcut","版画技法",
                       "粗线与黑白块面，突出剪影。"),
    "impression": StyleLabel("印象派版画","Impressionist Print","艺术风格",
                             "松散短线，保留色彩与光感。","印象派"),
    "mist": StyleLabel("氛围表现","Atmospheric","画面表现",
                       "淡化排线，保留雾气与暗部层次。","氛围型"),
}
LANGUAGES = {key:style.zh for key,style in STYLE_LABELS.items()}
STYLE_IDS = {alias.casefold():key for key,style in STYLE_LABELS.items()
             for alias in (key,style.zh,style.en,style.previous,style.title) if alias}

PATTERNS = {"auto":"跟随风格","straight":"平行直线","curve":"曲线排线",
            "radial":"放射状排线","cross":"交叉排线","short":"短线排线",
            "flow":"顺形排线","dots":"点刻"}
# Global and local controls use the same immutable settings object.
PRESETS = {
    "dore":dict(edition="bold",spacing=5,width=104,density=120,contrast=116,
                positive=98,negative=82,midtones=56,black=57,white=40,detail=83),
    "copper":dict(spacing=4,width=85,density=104,contrast=99,positive=96,
                  negative=44,black=22,white=28,midtones=84,detail=70),
    "wood":dict(edition="bold",spacing=11,width=137,density=92,contrast=145,
                black=84,white=77,negative=45,midtones=18,positive=99,detail=40,
                protect=89,join=74,subject=78),
    "impression":dict(spacing=7,width=98,density=82,contrast=94,positive=85,
                      black=16,white=22,midtones=79,negative=20,compression=12),
    "mist":dict(spacing=10,width=82,density=57,contrast=97,black=29,white=20,
                positive=52,negative=25,midtones=91,lights=84,compression=31),
}
DEFAULT_MARK = {"dore":"cross","copper":"cross","wood":"flow",
                "impression":"short","mist":"curve"}


def preset(key,base):
    if key=="custom":
        return base
    return replace(Settings(),language=key,paper=base.paper,grain=base.grain,
                   origin=base.origin,**PRESETS[key])


def screen(a,p,rows,scale,params,sample):
    """Widths follow darkness; phase transport and bend follow the shared fields."""
    kind = DEFAULT_MARK.get(p.language,"flow") if p.pattern=="auto" else p.pattern
    first,second,controls = carriers(a,rows,params)
    border = controls[:,:,0]
    curve = np.minimum(1,sample[0][:,:,3]*9)
    phi = np.arctan2(first[:,:,1],first[:,:,0])
    psi = np.arctan2(second[:,:,1],second[:,:,0])
    pitch = p.spacing
    h,w = a.gray.shape
    y = np.arange(rows.start,rows.stop,dtype='f')[:,None]/scale
    x = np.arange(w,dtype='f')[None,:]/scale
    angle = np.deg2rad(np.float32(p.angle))
    u = x*np.cos(angle)+y*np.sin(angle)
    v = y*np.cos(angle)-x*np.sin(angle)
    raw = 1-a.gray[rows].astype('f')/255
    relief = a.relief[rows].astype('f')/255
    signed = a.detail[rows].astype('f')/255
    tone = np.clip((raw-.5)*(p.contrast/100)+.5+signed*p.detail/120,0,1)
    amount = np.clip(tone*(p.width/100)*(p.density/100)**.42,.0,.985)
    amount *= ease(tone/.16)
    period = pitch*scale
    def stripe(phase,width,spacing=period):
        d = np.arccos(np.clip(np.cos(phase),-1,1))*np.float32(spacing/(2*np.pi))
        return stroke(d,width*spacing)

    bend = curve*.65*np.sin(psi)
    if kind=="straight":
        marks = bands(v,pitch,scale,amount)
    elif kind=="curve":
        phase = v+relief*19+4*np.sin(.033*u+relief*5)+bend
        marks = bands(phase,pitch,scale,amount)
    elif kind=="radial":
        dx,dy = x-p.origin[0]*w/scale,y-p.origin[1]*h/scale
        r = np.hypot(dx,dy)
        # An integer ray count closes the seam at +/- pi. Successively
        # double the count away from the vanishing point to avoid a dark hub.
        theta = np.arctan2(dy,dx)-angle
        n = max(12,round(2*np.pi*90/pitch))
        phase = theta*n+curve*.17
        level = np.maximum(0,np.log2(np.maximum(1,r/90)))
        factor = np.exp2(np.floor(level))
        step = np.maximum(1,2*np.pi*r*scale/(factor*n))
        mix = ease(level-np.floor(level))
        def ray(k):
            return stroke(np.arccos(np.cos(phase*factor*k))*step/(2*np.pi*k),amount*step/k)
        marks = ((1-mix)*ray(1)+mix*ray(2))*ease(r/18)
    elif kind=="cross":
        # Allocate coverage by union area for two or three layers.
        fine = ease((tone-.13)/.62)*(.38 if p.language=="copper" else .45)
        third = ease((tone-.49)/.43)*.21
        first_phase = phi+bend if p.language!="copper" else (v+relief*3)*(2*np.pi/pitch)
        one = stripe(first_phase,1-(1-amount)**(1-fine-third))
        two = stripe(psi,1-(1-amount)**fine,period*1.34)
        three = bands((.86*u-.51*v)+relief*6,pitch*1.17,scale,1-(1-amount)**third)
        marks = 1-(1-one)*(1-two)*(1-three)
    elif kind=="short":
        # Use a second, oblique phase to stagger breaks in transported strokes.
        lane = np.floor((v+pitch*.5)/pitch)
        seed = np.sin(lane*13.49)
        t = u/(pitch*(2.7+.8*seed))+seed*5+.13*np.sin(psi)
        jitter = np.sin(np.floor(t)*5.73+lane*2.47)
        gate = ease((.39+.09*jitter-np.abs(t-np.floor(t)-.5))*7)
        marks = stripe(phi+.58*jitter+bend,np.minimum(.95,amount*1.22)*gate)
    elif kind=="dots":
        ix,iy = np.floor(u/pitch),np.floor(v/pitch)
        sx = .5+.14*np.sin(ix*23.71+iy*38.1)
        sy = .5+.14*np.sin(ix*71.3-iy*43.7)
        radius = np.sqrt(amount/np.pi)
        dist = np.hypot(u/pitch-ix-sx,v/pitch-iy-sy)
        marks = stroke(dist*period,2*radius*period)
    else:
        marks = stripe(phi+bend,amount)
    guard = np.minimum(1,a.protection[rows].astype('f')/174+.55*border)
    keep = np.minimum(.94,guard*(p.protect/120)+a.micro[rows].astype('f')*(p.detail/46000))
    return marks+(tone-marks)*keep


def finish(a,p,rows,pixels,coverage,paper):
    """Local tone compression plus optional source pigment on the shared paper."""
    if p.language=="custom" and not p.compression:
        return pixels
    compression = p.compression/100
    if p.language in ("impression","mist"):
        original = a.source[rows].astype('f')
        value = a.gray[rows].astype('f')/255
        if p.language=="impression":
            # A transparent, colored underprint with broken marks and paper gaps.
            tint = original*(paper/255)
            lift = (1-coverage)*.19
            wash = tint+(paper-tint)*lift[...,None]
            pixels = wash*.77+pixels*.23
        else:
            detail = ease((a.texture[rows].astype('f')-2)/12)
            light = ease((value-.53)/.4)
            base = original*(paper/255)
            base *= (.97+.10*light[...,None])
            # Let the source carry thin mist. Reserve the stronger printed
            # texture for ridges and explicitly assigned local marks.
            floor = .024 if p.pattern=="auto" else .15
            alpha = (floor+.36*detail)*(1-.72*light)
            pixels = base+(pixels-base)*alpha[...,None]
    if compression:
        # Compress mist about its broad local tone to preserve low-key lighting.
        pivot = a.relief[rows,...,None] if p.language=="mist" else 127.5
        pixels = pixels+(pivot-pixels)*(compression*.68)
    return np.clip(pixels,0,255)
