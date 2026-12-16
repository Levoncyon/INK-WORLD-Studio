"""Offline image adaptation. Only small image statistics are used for detection."""
import cv2
import numpy as np

MODES = {"auto":"自动识别", "pixel":"像素艺术", "photo":"写实摄影", "paint":"油画 / 插画"}


def detect(rgb):
    # Sample native pixels, not an interpolated thumbnail that erases block edges.
    h,w = rgb.shape[:2]
    if min(h,w)<4:
        return "photo"
    samples = []
    for cy,cx in ((.25,.25),(.5,.5),(.75,.75)):
        y,x = max(0,int(cy*h)-160),max(0,int(cx*w)-160)
        samples.append(rgb[y:y+320,x:x+320])
    flat = sharp = axis = muted = 0.
    for sample in samples:
        g = cv2.cvtColor(sample,cv2.COLOR_RGB2GRAY)
        dx = cv2.absdiff(g[1:,1:],g[1:,:-1])
        dy = cv2.absdiff(g[1:,1:],g[:-1,1:])
        peak = np.maximum(dx,dy)
        flat += (peak<=3).mean()/3
        sharp += (peak>16).mean()/3
        axis += ((np.minimum(dx,dy)<=3)&(peak>16)).sum()/max(1,(peak>16).sum())/3
        muted += cv2.cvtColor(sample,cv2.COLOR_RGB2HSV)[:,:,1].mean()/765
    if flat>.55 and sharp>.016 and axis>.61:
        return "pixel"
    # A textured, muted image with relatively smooth brush interiors is a
    # painting candidate. Ambiguous scenes fall back to photographic analysis.
    if muted<.405 and .09<sharp<.235 and .20<flat<.53 and axis<.6:
        return "paint"
    return "photo"


def adapt(gray,rgb,mode):
    if mode=="photo":
        return gray
    if mode=="pixel":
        # Lift emissive saturated colors without letting a single channel clip.
        peak = cv2.max(cv2.max(rgb[:,:,0],rgb[:,:,1]),rgb[:,:,2])
        light = cv2.addWeighted(gray,.74,peak,.26,0)
        # Separate equal-luminance warm and cool blocks in monochrome.
        chroma = cv2.subtract(rgb[:,:,0],rgb[:,:,2],dtype=cv2.CV_16S)
        light = cv2.addWeighted(light,1,chroma,.054,0,dtype=cv2.CV_8U)
        return cv2.LUT(light,np.rint(255*(np.arange(256)/255)**.84).astype('uint8'))
    # Work in perceptual lightness. Limit local equalization to the shadows.
    light = cv2.cvtColor(rgb,cv2.COLOR_RGB2LAB)[:,:,0]
    adjusted = cv2.createCLAHE(clipLimit=1.65,tileGridSize=(6,6)).apply(light)
    lut = np.rint(255*(np.arange(256)/255)**.81).astype('uint8')
    return cv2.addWeighted(cv2.LUT(light,lut),.65,adjusted,.35,0)


def micro_map(rgb, gray, residual, mode):
    """Native-grid color jumps, enclosed marks and bright/dark microstructures."""
    h,w = gray.shape
    out = np.empty_like(gray)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT if mode=="pixel" else cv2.MORPH_ELLIPSE,(7,7))
    # Process strips with overlap so a large export never needs a full RGB gradient.
    for start in range(0,h,384):
        lo,hi = max(0,start-10), min(h,start+394)
        g = gray[lo:hi]
        color = cv2.morphologyEx(rgb[lo:hi],cv2.MORPH_GRADIENT,np.ones((3,3),'uint8'))
        jump = cv2.max(color[:,:,0],cv2.max(color[:,:,1],color[:,:,2]))
        bright = cv2.morphologyEx(g,cv2.MORPH_TOPHAT,kernel)
        dark = cv2.morphologyEx(g,cv2.MORPH_BLACKHAT,kernel)
        peaks = cv2.max(bright,dark)
        fine = cv2.convertScaleAbs(residual[lo:hi],alpha=6)
        threshold = 12 if mode=="pixel" else 25
        border = np.maximum(jump,threshold)-threshold
        strength = cv2.max(fine,cv2.convertScaleAbs(border,alpha=3))
        strength = cv2.max(strength,cv2.convertScaleAbs(peaks,alpha=4))
        out[start:start+384] = strength[start-lo:start-lo+384]
    # Holes surrounded by strong edges include the interiors of small glyphs.
    # Use a bounded analysis grid for very large exports.
    factor = min(1,1920/max(h,w))
    grid = cv2.resize(out,(max(1,round(w*factor)),max(1,round(h*factor))),
                      interpolation=cv2.INTER_AREA)
    _,labels,stats,_ = cv2.connectedComponentsWithStats((grid<130).astype('uint8'),connectivity=4)
    x,y,bw,bh,area = stats.T
    inside = (area<=(1800 if mode=="pixel" else 256))&(x>0)&(y>0)&(x+bw<grid.shape[1])&(y+bh<grid.shape[0])
    inside[0] = False
    enclosed = cv2.resize(inside[labels].astype('uint8'),(w,h),interpolation=cv2.INTER_NEAREST)
    out[enclosed>0] = 255
    if mode=="pixel":
        # Propagate protection into the interiors of luminous panels and
        # narrow plateaus, including strokes wider than the fine detector.
        local = cv2.boxFilter(out,-1,(21,21))
        plateau = cv2.morphologyEx(gray,cv2.MORPH_BLACKHAT,np.ones((23,23),'uint8'))
        out = cv2.max(out,cv2.max(cv2.convertScaleAbs(local,alpha=1.8),
                                   cv2.convertScaleAbs(plateau,alpha=3)))
        # A dark window on a dark facade can have a strong *relative* edge.
        # Protect the window and its immediate rim, not the entire facade.
        narrow = cv2.morphologyEx(gray,cv2.MORPH_BLACKHAT,np.ones((11,11),'uint8'))
        relative = cv2.divide(narrow,cv2.add(gray,np.full_like(gray,28)),scale=310)
        out = cv2.max(out,cv2.dilate(relative,np.ones((3,3),'uint8')))
    return out
