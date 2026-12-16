from dataclasses import dataclass
import cv2
import numpy as np
from image_modes import adapt, micro_map


@dataclass
class Analysis:
    darkness: np.ndarray
    relief: np.ndarray
    direction: np.ndarray | None = None
    curvature: np.ndarray | None = None
    distance: np.ndarray | None = None
    texture: np.ndarray | None = None
    gray: np.ndarray | None = None
    detail: np.ndarray | None = None
    protection: np.ndarray | None = None
    profile: str = "photo"
    micro: np.ndarray | None = None
    middle: np.ndarray | None = None
    pigment: np.ndarray | None = None
    source: np.ndarray | None = None


def analyze(rgb,profile="photo"):
    gray = adapt(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY),rgb,profile)
    soft = cv2.GaussianBlur(gray, (3, 3), 0.65)
    h, w = gray.shape
    scale = max(.73, max(h,w)/1200)
    broad = cv2.GaussianBlur(gray, (0, 0), 4*scale)
    # Boost local contrast on each side of a silhouette.
    dark = 1 - (0.72*soft.astype('f') + 0.28*gray.astype('f')) / 255
    dark += (broad.astype('f') - gray) * (0.65/255)
    small = cv2.resize(gray, (max(1,round(w/(12*scale))), max(1,round(h/(12*scale)))), interpolation=cv2.INTER_AREA)
    relief = cv2.resize(cv2.GaussianBlur(small, (5,5), 1.4), (w,h), interpolation=cv2.INTER_CUBIC)
    # Measure edges once on a common working grid for preview and export.
    size = (max(1,round(w/scale)), max(1,round(h/scale)))
    base = cv2.resize(gray, size, interpolation=cv2.INTER_AREA)
    smooth = cv2.GaussianBlur(base, (0,0), 1.65)
    edges = cv2.Canny(smooth, 18, 42, L2gradient=True)
    distance = None
    if edges.any():
        dist = cv2.distanceTransform(255-edges, cv2.DIST_L2, 5)
        distance = cv2.resize(cv2.GaussianBlur(dist,(5,5),.85), (w,h))
    detail = cv2.absdiff(base, smooth)
    texture = cv2.GaussianBlur(detail, (0,0), 5)
    texture = cv2.resize(texture, (w,h))
    # Retain signed fine relief at native resolution, including single-pixel highlights.
    local = cv2.GaussianBlur(gray,(0,0),min(2.5,1.3*scale))
    residual = cv2.subtract(local,gray,dtype=cv2.CV_16S)
    canny = cv2.Canny(soft,29,78,L2gradient=True)
    contrast = cv2.morphologyEx(soft,cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))
    guard = cv2.max(cv2.GaussianBlur(canny,(5,5),.85),
                    cv2.convertScaleAbs(contrast,alpha=2.35))
    micro = micro_map(rgb,gray,residual,profile)
    pigment = None
    if profile=="paint":
        # Carry only the low-frequency chroma. Luminance remains ink-driven.
        reduced = cv2.resize(rgb,(max(1,w//4),max(1,h//4)),interpolation=cv2.INTER_AREA)
        wash = cv2.bilateralFilter(reduced,5,32,2)
        pigment = wash.astype('f')-cv2.cvtColor(wash,cv2.COLOR_RGB2GRAY)[:,:,None]
    return Analysis(dark.clip(0, 1), relief, distance=distance, texture=texture,
                    gray=gray,detail=residual,protection=guard,profile=profile,
                    micro=micro,middle=broad,pigment=pigment,source=rgb)
