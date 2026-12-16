from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class Settings:
    density: int = 100
    width: int = 100
    spacing: int = 6
    angle: int = -32
    contrast: int = 105
    paper: tuple = (249, 246, 235)
    ink: tuple = (12, 12, 12)
    mode: str = "auto"
    weights: tuple = (35, 25, 20, 5, 15)
    grain: int = 0
    detail: int = 82
    protect: int = 80
    pigment: bool = True
    edition: str = "faithful"
    black: int = 55
    white: int = 50
    positive: int = 90
    negative: int = 65
    midtones: int = 65
    rebuild: int = 60
    join: int = 50
    lights: int = 50
    subject: int = 50
    language: str = "custom"
    pattern: str = "auto"
    compression: int = 0
    origin: tuple = (.5,.32)
    local: bool = False


def stroke(distance, width):
    # Integral of a strip over a one-pixel footprint, including thin tips.
    return np.minimum(width, np.clip(.5 + width*.5 - distance, 0, 1))


def legacy(analysis, p, rows, scale):
    y = np.arange(rows.start, rows.stop, dtype='f')[:, None] / scale
    x = np.arange(analysis.darkness.shape[1], dtype='f')[None, :] / scale
    a = math.radians(p.angle)
    u = x*math.cos(a) + y*math.sin(a)
    v = y*math.cos(a) - x*math.sin(a)
    # Continuous displacement keeps the same phase across tile boundaries.
    v += 4*np.sin(.024*u + .018*v) + 1.6*np.sin(.061*u - .032*v)
    v += .34*np.sin(.145*u + .11*v) + analysis.relief[rows]*(5/255)
    pitch = p.spacing
    n = np.rint(v/pitch)
    d = np.abs(v - n*pitch)
    tone = np.clip((analysis.darkness[rows] - .5)*(p.contrast/100) + .5, 0, 1)
    # Adjacent strokes taper at different levels, with an interleaved set in shadows.
    lane = v/pitch
    variation = np.sin(lane*2.4 + .012*u)*.067 + .024*np.sin(.093*u + lane)
    tone = np.clip(tone + variation*4*tone*(1-tone), 0, 1)
    knee = .41 - .003*(p.density-100)
    tone *= .92 + .0009*(p.density-100)
    extra = np.maximum(tone-knee, 0) * .44/(1-knee)
    primary = tone - extra
    size = scale * 6 * p.width / 100
    # Compress very heavy settings smoothly to retain slivers of paper.
    weight = tone * size / (scale*pitch)
    excess = np.maximum(weight-.86, 0)
    size = size * (.86 + .12*np.tanh(excess/.12)) / (.86 + excess)
    main = stroke(d*scale, primary*size)
    fine = stroke((pitch*.5-d)*scale, extra*size)
    return np.minimum(1, main+fine)


STYLES = ("直线", "曲线", "交叉", "短线", "轮廓")


def regional_weights(a, rows, tone):
    """Return soft regional masks in STYLES order."""
    form = a.relief[rows].astype('f') / 255
    detail = a.texture[rows].astype('f')
    contour = 0 if a.distance is None else np.clip(1-a.distance[rows]/6, 0, 1)
    rough = np.clip((detail-3)/10, 0, 1)
    # Separate broad tonal modelling from fine textured areas.
    bend = np.clip(np.abs(1-form-tone)*4 + 1.12*form*(1-form), 0, 1)
    shade = np.clip((tone-.54)*2.6, 0, 1)
    scores = [(1-bend)**2, bend**2, (.78+.6*rough)*shade**2,
              1.1*rough**2, .84*contour**2]
    total = sum(scores)
    return tuple(s/total for s in scores)


def bands(phase, pitch, scale, amount, split=0):
    d = np.abs(phase - np.rint(phase/pitch)*pitch)
    main = stroke(d*scale, (amount-split)*(pitch*scale))
    if np.isscalar(split) and split == 0:
        return main
    return np.minimum(1, main + stroke((pitch*.5-d)*scale, split*(pitch*scale)))


def hatch(analysis, p, rows, scale):
    if p.mode == "legacy":
        return legacy(analysis,p,rows,scale)
    y = np.arange(rows.start, rows.stop, dtype='f')[:, None]/scale
    x = np.arange(analysis.darkness.shape[1], dtype='f')[None, :]/scale
    angle = math.radians(p.angle)
    u = x*math.cos(angle) + y*math.sin(angle)
    v = y*math.cos(angle) - x*math.sin(angle)
    pitch = p.spacing
    tone = np.clip((analysis.darkness[rows]-.5)*(p.contrast/100)+.5, 0, 1)
    if p.mode == "manual":
        total = sum(p.weights)
        weights = tuple(w/total for w in p.weights) if total else (1,0,0,0,0)
    else:
        weights = regional_weights(analysis, rows, tone)

    knee = .41 - .003*(p.density-100)
    amount = tone * ((.92+.0009*(p.density-100))*6*p.width/(100*pitch))
    amount = np.minimum(amount,.86) + .12*np.tanh(np.maximum(amount-.86,0)/.12)
    split = np.minimum(amount*.45, np.maximum(tone-knee,0)*.44/(1-knee))
    # Broad local luminance displaces a continuous family of level curves.
    relief = analysis.relief[rows].astype('f')/255
    bent = v + 20*(relief-.5) + 3.5*np.sin(.013*u+.009*v)
    result = np.zeros_like(tone)
    for i, weight in enumerate(weights):
        if not np.any(weight):
            continue
        if i == 0:
            layer = bands(v,pitch,scale,amount,split)
        elif i == 1:
            layer = bands(bent,pitch,scale,amount,split)
        elif i == 2:
            # Two oblique families. Allocate ink by union area, not addition.
            second = .79*u + .61*v + 12*relief + 2*np.sin(.048*v+.017*u)
            second += .48*np.sin(.23*second+.025*v)
            ratio = .27+.09*np.sin(.35*second+.017*u)
            fine = 1-np.power(1-amount,ratio)
            main = 1-np.power(1-amount,1-ratio)
            a = bands(v+4*relief,pitch,scale,main)
            b = bands(second,pitch*1.27,scale,fine)
            layer = a+b-a*b
        elif i == 3:
            # Deterministic per-lane offsets and per-segment tapered gaps.
            lane = np.rint(v/pitch)
            offset = np.mod(np.sin(lane*12.9898)*4375.85,1)
            t = u/(pitch*(2.6+1.8*offset)) + offset
            seed = np.sin(np.floor(t)*43.19 + lane*17.37)
            span = .34+.065*seed+.12*amount
            gate = np.clip((span-np.abs(t-np.floor(t)-.5))*10+.5,0,1)
            width = np.minimum(.98, amount/(.68+.24*amount))
            layer = bands(v+.09*pitch*seed,pitch,scale,width*gate)
        else:
            if analysis.distance is None:
                phase = bent
            else:
                phase = analysis.distance[rows] - .65
            layer = bands(phase,pitch,scale,amount,split)
        result += weight*layer
    return result.clip(0,1)

