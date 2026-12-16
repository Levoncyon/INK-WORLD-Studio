"""Cut light marks only on the interior of a dark, visible label."""
import cv2
import numpy as np
from tone_design import STYLES,ease


def carve(a,p,rows,scale,params,sample,tone,focus,blocks):
    controls,manual,interior = sample
    allowed = interior & (blocks.black>.08)
    if not p.negative or not allowed.any():
        return np.zeros_like(tone)
    h,w = a.gray.shape
    wave = params[0]
    sh,sw = wave.shape[:2]
    if (h,w)==(sh,sw):
        carrier = wave[rows]
    else:
        x = (np.arange(w,dtype='f')+.5)*(sw/w)-.5
        y = (np.arange(rows.start,rows.stop,dtype='f')+.5)*(sh/h)-.5
        carrier = cv2.remap(wave,*np.meshgrid(x,y),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    distance,curvature = controls[:,:,2],controls[:,:,3]
    # Phase is transported along the local structure tensor by geometry().
    # Bend the cuts toward the inner contour in areas of high axial curvature.
    bend = np.minimum(curvature*8,.9)*np.minimum(distance/4,1)
    phase = np.arctan2(carrier[:,:,1],carrier[:,:,0]) + bend
    lift = (a.middle[rows].astype('f')-a.gray[rows])/255
    ridge = np.maximum(-a.detail[rows].astype('f')/255,0)
    energy = a.texture[rows].astype('f')/255
    strength = STYLES[p.edition].cut*p.negative/65
    light = ease((1-tone)*2.9)
    gate = ease((light*.45+focus*.44+energy*2+lift*2-.22)*1.8)
    period = p.spacing*scale
    width = strength*(.28+.68*light+.36*focus)*scale*(p.width/100)
    def line(d,width):
        return np.minimum(width,np.clip(.5+width*.5-d,0,1))
    # Two nested sets of structural lines appear as the shadow lightens.
    center = np.arccos(np.cos(phase))/np.pi
    structure = line(center*period*.5,width)*gate
    texture = line((1-center)*period*.5,width*.57)*ease((energy*6+light-.76)*2)
    # Pick only illuminated portions of the inside rim and native fine ridges.
    rim = line(np.abs(distance-1.55)*scale,width*.78)*ease((lift+.02)*8)*focus
    highlight = ease((ridge-.018)*8)*np.minimum(1,energy*10+.3)*strength
    # Give existing engraved highlights priority over fresh rows of cuts.
    legacy_detail = ease((energy-.045)*15)*p.detail/100
    fresh = np.maximum(structure,texture)*(1-.74*legacy_detail)
    cuts = np.maximum.reduce((fresh,rim,highlight))*ease(distance*.65)
    return np.where(allowed,np.clip(cuts*min(1,strength*1.6),0,1),0).astype('f')
