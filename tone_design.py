"""Non-destructive tone design, using only the cached P1 analysis."""
from dataclasses import dataclass
import cv2
import numpy as np
from structure_view import boundaries

# Each mode uses the same controls. The coefficients specify background
# simplification, shadow join, highlight lift, focal contrast and exposure.
@dataclass(frozen=True)
class Style:
    simplify: float
    join: float
    lift: float
    contrast: float
    exposure: float
    black_point: float
    white_point: float
    cut: float


STYLES = {
    "faithful": Style(.07,.14,.05,.08,.12,.78,.115,.66),
    "bold": Style(.22,.29,.135,.28,.22,.57,.255,1.14),
    "art": Style(.94,.49,.17,.45,.78,.64,.205,.91),
}


def ease(x):
    x = np.clip(x,0,1)
    return x*x*(3-2*x)


def basis(part):
    """Compute once for a partition. Editing visibility/focus reuses these maps."""
    hit = part.plate_cache.get("basis")
    if hit is not None:
        return hit
    f, ids = part.maps,part.labels
    h,w = ids.shape
    y,x = np.ogrid[-1:1:complex(h),-1:1:complex(w)]
    center = np.exp(-1.6*(x*x+y*y)).astype('f')
    local = cv2.absdiff(f.brightness,f.global_light).astype('f')
    density = cv2.blur(np.minimum(f.edge/16,1),(17,17))
    interest = np.minimum(.45*local/70+.48*density+.23*center,1)
    interest = cv2.GaussianBlur(interest,(0,0),2.5)
    means = np.bincount(ids.ravel(),f.brightness.ravel())/np.maximum(1,np.bincount(ids.ravel()))
    mean = (1-means/255).astype('f')
    # An interior distance of zero forbids cuts on either side of a label seam.
    rim = boundaries(ids).astype('uint8')
    distance = cv2.distanceTransform(1-rim,cv2.DIST_L2,3).clip(0,24)
    lo,hi = np.percentile(f.brightness[::3,::3],(4,96))/255
    values = (np.dstack((interest,mean[ids],distance,f.curvature)).astype('f'),
              float(1-(lo+hi)*.5),float(max(.4,hi-lo)))
    return part.plate_cache.setdefault("basis",values)


class Design:
    def __init__(self,part,shape):
        self.part = part
        self.shape = shape
        self.maps,self.pivot,self.span = basis(part)
        self.flags = np.zeros(int(part.labels.max())+1,'f')
        for idx,r in part.regions.items():
            self.flags[idx] = float(r.focus)

    def sample(self,rows):
        h,w = self.shape
        sh,sw = self.part.labels.shape
        if (sh,sw)==(h,w):
            control = self.maps[rows]
            labels = self.part.labels[rows]
            interior = control[:,:,2]>0
        else:
            # Match the existing nearest-neighbor export convention exactly.
            y = np.arange(rows.start,rows.stop)
            xx = np.arange(w)*sw//w
            yy = np.arange(max(0,rows.start-1),min(h,rows.stop+1))*sh//h
            offset = int(rows.start>0)
            padded = self.part.labels[yy[:,None],xx]
            labels = padded[offset:offset+len(y)]
            control = self.maps[(y*sh//h)[:,None],xx]
            interior = control[:,:,2]>0
            interior &= ~boundaries(padded)[offset:offset+len(y)]
        return control,self.flags[labels],interior

    def reconstruct(self,a,p,rows,sample):
        style = STYLES[p.edition]
        controls,manual,_ = sample
        salience,region,_,_ = controls.transpose(2,0,1)
        micro = a.micro[rows].astype('f')/255
        focus = np.maximum(manual,np.minimum(1,salience+.36*micro*p.detail/100))
        raw = 1-a.gray[rows].astype('f')/255
        middle = 1-a.middle[rows].astype('f')/255
        broad = 1-a.relief[rows].astype('f')/255
        amount = p.rebuild/60
        simplify = np.minimum(.92,style.simplify*amount)*(1-focus)**2
        form = raw+(.45*middle+.35*region+.2*broad-raw)*simplify
        # Retain dim atmospheres even when normalizing a low-key scene.
        balance = np.clip(.5-self.pivot,-.075,.16)
        gain = min(1.55,.8/self.span)
        form += np.float32(style.exposure*amount)*(balance+(form-self.pivot)*(gain-1)*.52)
        form = .5+(form-.5)*(p.contrast/105)
        form += (raw-.55*middle-.45*broad)*style.contrast*amount*focus*p.subject/50
        if p.edition=="art":
            # Compress quiet background values into broad tonal steps.
            steps = np.round(form*5)/5
            form += (steps-form)*np.minimum(1,.55*amount)*(1-focus)
        shadow = ease((form-.45)*2.4)
        join = np.minimum(.88,style.join*amount*(p.join/50))*(1-focus)
        form += (.55*middle+.22*broad+.23*region-raw)*shadow*join
        form -= style.lift*amount*ease((.48-form)*2.4)*(.35+.65*focus)*p.lights/50
        return form.clip(0,1),focus,manual
