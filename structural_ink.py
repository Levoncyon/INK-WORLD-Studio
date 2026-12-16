"""Image-guided carrier waves. Work on the cached preview grid, sample per output strip."""
import cv2
import numpy as np
from structure_view import boundaries


def geometry(part, p):
    key = (p.angle,p.spacing,p.protect)
    hit = part.cache.get(key)
    if hit is not None:
        return hit
    f, ids = part.maps, part.labels
    h,w = ids.shape
    scale = max(.73,max(h,w)/1200)
    table = np.zeros((int(ids.max())+1,4),'f')
    for i,r in part.regions.items():
        confidence = r.crop(f.confidence)[r.mask].mean()
        rough = np.clip(r.texture_map[r.mask].mean()/17,0,1)
        # Adjacent bands of a smooth gradient should share one carrier.
        # Quantize weak axial evidence, retaining strong object tangents.
        angle = r.main_angle
        if r.edge_strength<.85 and rough<.06:
            angle = round(angle/30)*30 if confidence>.015 else -32
            if abs(angle)==90:
                angle = 90
        elif confidence<.08:
            angle = -32
        table[i] = (np.deg2rad(angle+p.angle+32),rough,confidence,
                    np.clip(r.edge_strength/14,0,1))
    angle, rough, coherent, edge = table[ids].transpose(2,0,1)
    barrier = cv2.dilate(boundaries(ids).astype('uint8'),np.ones((3,3),'uint8'))
    barrier = cv2.GaussianBlur(barrier*f.protection.astype('f')/150,(5,5),1).clip(0,1)
    # Blend axial angles without rotating through 90 degrees at the wrap.
    t = f.direction + np.deg2rad(p.angle+32).astype('f')
    if f.profile=="paint":
        # Follow existing strokes in textured paint, broader forms elsewhere.
        t += .5*np.arctan2(np.sin(2*(f.texture_direction-f.direction)),
                          np.cos(2*(f.texture_direction-f.direction)))*np.clip(f.energy/12,0,.75)
    delta = 2*(t-angle)
    local = angle + .5*np.arctan2(np.sin(delta),np.cos(delta))*f.confidence
    y,x = np.indices(ids.shape,dtype='f')
    u = (x*np.cos(angle)+y*np.sin(angle))/scale
    v = (y*np.cos(angle)-x*np.sin(angle))/scale
    pitch = p.spacing
    displacement = f.global_light*(5/255)
    if f.profile=="paint":
        displacement += cv2.GaussianBlur(f.brightness,(0,0),4)*(8/255)
        displacement += cv2.GaussianBlur(f.brightness,(0,0),1.8)*(3/255)
    phase = (v+displacement)*np.float32(2*np.pi/pitch)
    wave = cv2.merge([np.cos(phase),np.sin(phase)])
    # Transport phase along local tangents. Stop propagation on protected ridges.
    tx,ty = np.cos(local),np.sin(local)
    stop = np.maximum(barrier,f.protection/np.float32(280))*np.float32(p.protect/100)
    stop = np.maximum(stop,.35*rough*(1-coherent))
    for distance in (1.5,3.0,5.0):
        dx,dy = tx*distance*scale,ty*distance*scale
        total = wave.copy()
        for sign in (-1,1):
            mx,my = x+sign*dx,y+sign*dy
            neighbor = cv2.remap(wave,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
            same = cv2.remap(ids,mx,my,cv2.INTER_NEAREST,borderMode=cv2.BORDER_REFLECT)==ids
            weight = (1-stop)*np.where(same,1.,1-stop)
            total += neighbor*weight[...,None]
        wave = total/np.maximum(.001,cv2.magnitude(total[:,:,0],total[:,:,1]))[...,None]
    secondary = (.84*u+.54*v+f.global_light*(7/255))*(2*np.pi/(pitch*1.34))
    # All channels interpolate continuously even at carrier phase wraps.
    params = (wave,np.stack((np.cos(secondary),np.sin(secondary)),axis=2),
              np.stack((barrier,rough,coherent,edge),axis=2))
    if len(part.cache)>=2:
        part.cache.pop(next(iter(part.cache)),None)
    part.cache[key] = params
    return params


def carriers(a, rows, params):
    h,w = a.darkness.shape
    sh,sw = params[0].shape[:2]
    if (h,w)==(sh,sw):
        primary,cross,controls = (m[rows] for m in params)
    else:
        yy = (np.arange(rows.start,rows.stop,dtype='f')+.5)*(sh/h)-.5
        xx = (np.arange(w,dtype='f')+.5)*(sw/w)-.5
        mx,my = np.meshgrid(xx,yy)
        primary,cross,controls = (
            cv2.remap(m,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE) for m in params)
    return primary,cross,controls


def ink(a, p, rows, scale, params):
    primary,cross,controls = carriers(a, rows, params)
    border,rough,coherence,edge = controls.transpose(2,0,1)
    detail = p.detail/100
    guard = np.minimum(1,a.protection[rows].astype('f')/145+border*.7)*(p.protect/100)
    residual = a.detail[rows].astype('f')/255
    micro = a.micro[rows].astype('f')/255
    mid = (a.relief[rows].astype('f')-a.middle[rows])/255
    tone = np.clip((.5-a.gray[rows].astype('f')/255)*p.contrast/100+.5
                   +residual*(.35+detail)+mid*.13,0,1)
    paint = a.profile=="paint"
    if paint:
        light = a.gray[rows].astype('f')/255
        # Compress the darkest values, keep the middle-scale brush modelling.
        tone = np.clip((.5-light)*p.contrast/100+.5+mid*.19+
                       residual*(.18+.54*detail),0,1)
        tone -= .085*tone**4
        # Expand differences among very dark brush strokes without filling the cuts.
        tone -= np.clip(.22-light,0,.22)*np.clip(light*7,0,1)*.36
    # Reserve paper in lights. Break up strokes in rough, incoherent regions.
    base = np.clip((tone-.055)/.945,0,1)
    amount = base*(.91+.0015*(p.density-100))*p.width/100*(6/p.spacing)**.55
    amount = np.clip(amount*(1-.08*rough+.04*coherence),0,.97)
    split = np.clip((base-.52+.0015*(p.density-100))*1.6,0,1)
    ratio = split*(.36-.22*coherence+.06*edge)
    if paint:
        ratio *= .26
        amount *= .94
    a1 = 1-(1-amount)**(1-ratio)
    a2 = 1-(1-amount)**ratio
    def line(wave, width, period):
        dist = np.abs(np.arctan2(wave[:,:,1],wave[:,:,0]))/np.pi
        return np.minimum(width*period,np.clip(.5+(width-dist)*period*.5,0,1))
    main = line(primary,a1,p.spacing*scale)
    extra = line(cross,a2,1.34*p.spacing*scale)
    strokes = main+extra-main*extra
    # Prioritize actual fine marks over competing carrier strokes. The signed
    # response protects white cuts as well as dark ridges, without a black outline.
    fine = np.clip(np.abs(residual)*7+a.texture[rows].astype('f')*.037,0,1)
    preserve = np.minimum(.97,detail*np.maximum(fine,.82*micro)+.78*guard)
    if paint:
        shadow = np.clip((base-.58)*3,0,1)
        brush = np.clip(np.abs(residual)*12+np.abs(mid)*4,0,1)
        preserve = np.minimum(.95,.28+.44*shadow+detail*(.35*fine+.42*micro+.21*brush)+.37*guard)
        # Taper paper cuts in deep paint according to the local brush relief.
        # The oblique carrier staggers their ends across adjacent strokes.
        taper = np.clip(.28+mid*5+residual*7+cross[:,:,0]*.55,0,1)
        preserve += (1-preserve)*shadow*(1-taper)*.93
    return np.clip(strokes*(1-preserve)+tone*preserve,0,1)


def protect_explicit(a,p,rows,coverage,border):
    """Keep the chosen absolute direction and style on manually assigned regions."""
    if p.mode=="legacy":
        return coverage
    residual = a.detail[rows].astype('f')/255
    tone = np.clip((.5-a.gray[rows].astype('f')/255)*p.contrast/100+.5+
                   residual*(.35+p.detail/100),0,1)
    guard = np.minimum(1,a.protection[rows].astype('f')/145+border*.7)
    keep = np.minimum(.97,np.maximum(np.minimum(1,np.abs(residual)*7),
                      a.micro[rows].astype('f')/320)*p.detail/100+
                      guard*(p.protect*.0078))
    return coverage*(1-keep)+keep*tone


def pixel_ink(a,p,rows,scale,angle_map=None):
    """Screen flat interiors on an integer lattice, stop at color transitions."""
    y = np.arange(rows.start,rows.stop,dtype='f')[:,None]
    x = np.arange(a.gray.shape[1],dtype='f')[None,:]
    angle = np.deg2rad(np.float32(p.angle))
    if angle_map is not None:
        angle = angle+angle_map
    pitch = max(3,round(p.spacing*scale*.65))
    lane = np.rint(y*np.cos(angle)-x*np.sin(angle))+.5*(pitch%2==0)
    d = np.abs(lane-np.rint(lane/pitch)*pitch)
    light = a.gray[rows].astype('f')/255
    residual = a.detail[rows].astype('f')/255
    micro = a.micro[rows].astype('f')/255
    guard = np.maximum(micro,a.protection[rows].astype('f')/255)
    # Keep small enclosed cuts luminous. Quantization only acts in flat areas.
    local = (a.relief[rows].astype('f')-a.middle[rows])/255
    tone = np.clip((.5-light)*p.contrast/100+.5+residual*.23+.22*local,0,1)
    amount = np.clip(tone*p.width/100*(p.density/100)**.48*(6/p.spacing)**.38,0,1)
    line = np.clip(.5+.5*amount*pitch-d,0,1)
    line = np.minimum(line,amount*pitch)
    keep = np.clip(.21+.85*micro*p.detail/100+.36*guard*p.protect/100+
                   .34*np.clip((.64-tone)*3,0,1),0,1)
    return line*(1-keep)+tone*keep
