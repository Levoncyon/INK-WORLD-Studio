"""Shared structural maps and copy-on-edit partitions on the preview grid."""
from dataclasses import dataclass, replace, field
import cv2
import numpy as np
from segmentation import segment
from hatching_engine import Settings

CATEGORIES = ("平滑曲面","粗糙表面","细长结构","放射状结构","纹理密集区域","普通背景")


def tensor(gray, sigma):
    dx,dy = [cv2.Sobel(gray,cv2.CV_32F,i,1-i,scale=.125) for i in (1,0)]
    def smooth(x):
        return cv2.GaussianBlur(x,(0,0),sigma)
    x,y = smooth(dx*dx-dy*dy), smooth(2*dx*dy)
    power = smooth(dx*dx+dy*dy)
    confidence = cv2.magnitude(x,y)/(power+1)
    tangent = .5*np.arctan2(-y,-x)
    return tangent, confidence, dx, dy


@dataclass(frozen=True)
class Fields:
    brightness: np.ndarray
    texture: np.ndarray
    gradient: np.ndarray
    edge: np.ndarray
    direction: np.ndarray
    confidence: np.ndarray
    texture_direction: np.ndarray
    curvature: np.ndarray
    global_light: np.ndarray
    protection: np.ndarray
    energy: np.ndarray
    micro: np.ndarray
    profile: str


def fields(rgb, tone):
    gray = tone.gray
    if tone.profile=="pixel":
        direction, confidence, dx,dy = tensor(gray,2.2)
        direction = np.round(direction/(np.pi/4))*(np.pi/4)
    elif tone.profile=="paint":
        direction, confidence, dx,dy = tensor(cv2.bilateralFilter(gray,5,24,3),3.2)
    else:
        direction, confidence, dx,dy = tensor(cv2.GaussianBlur(gray,(0,0),1.5),5)
    fine = tensor(gray,2)[0]
    # Differentiate the doubled angle to avoid the +/- pi/2 wrap.
    energy = np.zeros_like(dx)
    for component in (np.cos(2*direction),np.sin(2*direction)):
        for i in (0,1):
            energy += cv2.Sobel(component,-1,i,1-i,scale=.125)**2
    curvature = .5*np.sqrt(energy)*confidence
    tone.direction, tone.curvature = direction, curvature
    energy = cv2.blur(np.minimum(np.abs(tone.detail),24).astype('f'),(15,15))
    return Fields(gray,tone.texture,np.dstack((dx,dy)),cv2.magnitude(dx,dy),
                  direction,confidence,fine,curvature,tone.relief,tone.protection,energy,
                  tone.micro,tone.profile)


@dataclass(frozen=True)
class Region:
    region_id: int
    bounding_box: tuple
    mask: np.ndarray
    category: str
    maps: Fields
    main_angle: float
    area: int
    perimeter: float
    elongation: float
    edge_strength: float
    contour_curvature: float
    visible: bool = True
    strategy: Settings | None = None
    focus: bool = False

    def crop(self,array):
        x,y,w,h = self.bounding_box
        return array[y:y+h,x:x+w]

    direction_field = property(lambda r:r.crop(r.maps.direction))
    curvature_map = property(lambda r:r.crop(r.maps.curvature))
    brightness_map = property(lambda r:r.crop(r.maps.brightness))
    texture_map = property(lambda r:r.crop(r.maps.texture))
    texture_direction = property(lambda r:r.crop(r.maps.texture_direction))
    gradient = property(lambda r:r.crop(r.maps.gradient))


def describe(labels, idx, f, previous=None):
    x,y,w,h = cv2.boundingRect((labels==idx).astype('uint8'))
    roi = np.s_[y:y+h,x:x+w]
    mask = labels[roi]==idx
    contours,_ = cv2.findContours(mask.astype('uint8'),cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE)
    length = turning = 0.
    for contour in contours:
        length += cv2.arcLength(contour,True)
        pts = contour[:,0].astype('f')
        step = min(6,len(pts)//4)
        if step:
            a = pts-np.roll(pts,step,axis=0)
            b = np.roll(a,-step,axis=0)
            turning += np.abs(np.arctan2(a[:,0]*b[:,1]-a[:,1]*b[:,0],
                                          (a*b).sum(1))).sum()/step
    rect = cv2.minAreaRect(np.concatenate(contours))
    elongation = (max(rect[1])+1)/(min(rect[1])+1)
    theta = f.direction[roi][mask]*2
    wt = f.confidence[roi][mask]
    angle = .5*np.degrees(np.arctan2((wt*np.sin(theta)).sum(),(wt*np.cos(theta)).sum()))
    texture = f.texture[roi][mask].mean()
    area = int(mask.sum())
    category = (2 if elongation>4 else 4 if texture>12 else 1 if texture>5
                else 5 if area>labels.size*.12 else 0)
    return Region(idx,(x,y,w,h),mask,previous.category if previous else CATEGORIES[category],
                  f,float(angle),area,length,elongation,float(f.edge[roi][mask].mean()),
                  float(turning/max(1,length)),previous.visible if previous else True,
                  previous.strategy if previous else None,previous.focus if previous else False)


@dataclass(frozen=True)
class Partition:
    labels: np.ndarray
    maps: Fields
    regions: dict
    cache: dict = field(default_factory=dict,compare=False)
    plate_cache: dict = field(default_factory=dict,compare=False)

    def update(self, ids, **changes):
        items = self.regions.copy()
        for idx in ids:
            items[idx] = replace(items[idx],**changes)
        return replace(self,regions=items)

    def edit(self, ids, line=None):
        labels = self.labels.copy()
        items = self.regions.copy()
        first = items[ids[0]]
        if line is None:
            labels[np.isin(labels,ids[1:])] = ids[0]
            for idx in ids[1:]:
                del items[idx]
        else:
            (ax,ay),(bx,by) = line
            x,y,w,h = first.bounding_box
            yy,xx = np.ogrid[y:y+h,x:x+w]
            side = first.mask & ((xx-ax)*(by-ay) > (yy-ay)*(bx-ax))
            if not side.any() or side.sum()==first.area:
                raise ValueError("请沿穿过选区的直线拖动。")
            idx = max(items)+1
            labels[y:y+h,x:x+w][side] = idx
            items[idx] = describe(labels,idx,self.maps,first)
        items[ids[0]] = describe(labels,ids[0],self.maps,first)
        if line is None and any(self.regions[i].focus for i in ids):
            items[ids[0]] = replace(items[ids[0]],focus=True)
        return replace(self,labels=labels,regions=items,cache={},plate_cache={})


def partition(rgb,tone,precision=60,merge=50,cached=None):
    f = cached if cached is not None else fields(rgb,tone)
    labels = segment(rgb,f,precision,merge)
    return Partition(labels,f,{int(i):describe(labels,int(i),f) for i in np.unique(labels)})
