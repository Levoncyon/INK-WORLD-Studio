from pathlib import Path
from dataclasses import replace
from tempfile import NamedTemporaryFile
import numpy as np
import cv2
from PIL import Image
from hatching_engine import hatch
from structural_ink import geometry, ink, protect_explicit, pixel_ink
from structure_view import boundaries
from tone_design import Design
from ink_blocks import divide, compose
from negative_ink import carve
from languages import screen,finish


def render(analysis, settings, engine=hatch, partition=None):
    if partition is None or engine is not hatch:
        return _paint(analysis,settings,engine,partition)
    # Cache only the preview underprint. Local changes do not invalidate it.
    overrides = {}
    base_key = []
    for idx,r in partition.regions.items():
        local = r.strategy is not None and r.strategy.local
        if local and r.visible:
            strategy = replace(r.strategy,paper=settings.paper,grain=settings.grain)
            overrides.setdefault(strategy,[]).append(idx)
        if r.focus or not r.visible or (r.strategy and not local):
            base_key.append((idx,r.focus,r.visible,None if local else r.strategy))
    global_key = settings if settings.pattern=="radial" else replace(settings,origin=(.5,.32))
    key = (global_key,tuple(base_key))
    preview = analysis.gray is partition.maps.brightness
    saved = partition.plate_cache.get("underprint") if preview else None
    if saved is not None and saved[0]==key:
        base = saved[1]
    else:
        base = _paint(analysis,settings,engine,partition)
        if preview:
            partition.plate_cache["underprint"] = (key,base)
    if not overrides:
        return base
    result = base.copy()
    h,w = result.shape[:2]
    ids = partition.labels if partition.labels.shape==(h,w) else cv2.resize(
        partition.labels,(w,h),interpolation=cv2.INTER_NEAREST)
    for strategy,regions in overrides.items():
        cache_key = ("local",tuple(regions),strategy)
        saved = partition.plate_cache.get(cache_key) if preview else None
        if saved is not None and saved[0]==key:
            index,pixels = saved[1:]
            result.reshape(-1,3)[index] = pixels
            continue
        mask = np.isin(ids,regions).astype('uint8')
        # Feather only inward. Strong source contours remain crisp.
        alpha = np.minimum(1,cv2.distanceTransform(mask,cv2.DIST_L2,3)/
                           max(2,max(h,w)/530)+analysis.protection*.0025)*mask
        _paint(analysis,strategy,engine,partition,result,alpha)
        if preview:
            # A bounded, sparse patch for quick re-use of other unchanged selections.
            if mask.sum()<mask.size*.35:
                index = np.flatnonzero(mask).astype('int32')
                partition.plate_cache[cache_key] = (key,index,result.reshape(-1,3)[index])
            patches = [k for k in partition.plate_cache.copy() if isinstance(k,tuple)]
            for stale in patches[:-3]:
                partition.plate_cache.pop(stale,None)
    return result


def _paint(analysis,settings,engine,partition,result=None,alpha=None):
    h, w = analysis.darkness.shape
    if result is None:
        result = np.empty((h,w,3), np.uint8)
    scale = max(.73, max(h,w)/1200)
    paper = np.array(settings.paper, dtype='f')
    plate = partition is not None and settings.edition!="p13" and engine is hatch
    delta = np.array((0,0,0) if plate and settings.ink==(12,12,12) else settings.ink, dtype='f') - paper
    if plate:
        design = Design(partition,(h,w))
        params = geometry(partition,settings)
    grain = np.random.default_rng(712) if settings.grain else None
    groups = {}
    if partition is not None:
        for idx, region in partition.regions.items():
            if not region.visible or (region.strategy and not region.strategy.local and alpha is None):
                groups.setdefault(region.strategy if region.visible else None,[]).append(idx)
    manual = partition is not None and engine is hatch and settings.mode=="manual"
    if groups or manual:
        labels = cv2.resize(partition.labels,(w,h),interpolation=cv2.INTER_NEAREST)
        border = cv2.dilate(boundaries(labels).astype('uint8'),np.ones((3,3),'uint8'))
    pixel = analysis.profile=="pixel" and engine is hatch and settings.mode=="auto"
    offsets = None
    if pixel and partition is not None:
        axis = np.zeros(int(partition.labels.max())+1,'f')
        for idx,r in partition.regions.items():
            if r.edge_strength>1:
                axis[idx] = np.deg2rad(32+round(r.main_angle/45)*45)
        offsets = cv2.resize(axis[partition.labels],(w,h),interpolation=cv2.INTER_NEAREST)
    guided = not pixel and partition is not None and engine is hatch and settings.mode=="auto"
    stylized = (partition is not None and engine is hatch and settings.mode=="auto"
                and (settings.language!="custom" or settings.pattern!="auto"))
    if (guided or stylized) and not plate:
        params = geometry(partition,settings)
        if stylized:
            design = Design(partition,(h,w))
    for start in range(0, h, 192):
        rows = slice(start, min(h, start+192))
        if alpha is not None and not alpha[rows].any():
            if grain is not None:
                grain.standard_normal((rows.stop-rows.start,w),dtype=np.float32)
            continue
        if plate or stylized:
            sample = design.sample(rows)
        if stylized:
            coverage = screen(analysis,settings,rows,scale,params,sample)
        elif pixel:
            coverage = pixel_ink(analysis,settings,rows,scale,None if offsets is None else offsets[rows])
        elif guided:
            coverage = ink(analysis,settings,rows,scale,params)
        else:
            coverage = engine(analysis,settings,rows,scale)
        if manual:
            coverage = protect_explicit(analysis,settings,rows,coverage,border[rows])
        for strategy, ids in groups.items():
            mask = np.isin(labels[rows],ids)
            if mask.any():
                if strategy is None:
                    coverage[mask] = 0
                else:
                    if analysis.profile=="pixel" and strategy.mode=="auto" and engine is hatch:
                        local = pixel_ink(analysis,strategy,rows,scale)
                    else:
                        local = engine(analysis,strategy,rows,scale)
                    if engine is hatch and not (analysis.profile=="pixel" and strategy.mode=="auto"):
                        local = protect_explicit(analysis,strategy,rows,local,border[rows])
                    coverage[mask] = local[mask]
        if plate:
            tone,focus,marked = design.reconstruct(analysis,settings,rows,sample)
            masks = divide(tone,focus,marked,settings)
            cuts = carve(analysis,settings,rows,scale,params,sample,tone,focus,masks)
            coverage = compose(coverage,tone,focus,marked,masks,cuts,settings)
            # Carry local tone through the uncut rim instead of printing every
            # segmentation seam as an extra black contour.
            rim = np.clip(1-sample[0][:,:,2]*.65,0,1)
            coverage += masks.black*rim*(tone-coverage)*.66
            if None in groups:
                coverage[np.isin(labels[rows],groups[None])] = 0
        pixels = paper + coverage[..., None]*delta
        if settings.pigment and analysis.pigment is not None and settings.mode!="legacy" and settings.language=="custom":
            ph,pw = analysis.pigment.shape[:2]
            yy = (np.arange(rows.start,rows.stop,dtype='f')+.5)*(ph/h)-.5
            xx = (np.arange(w,dtype='f')+.5)*(pw/w)-.5
            wash = cv2.remap(analysis.pigment,*np.meshgrid(xx,yy),
                             cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            pixels += wash*(2.2*coverage*(1-coverage))[...,None]
            np.clip(pixels,0,255,out=pixels)
        pixels = finish(analysis,settings,rows,pixels,coverage,paper)
        if None in groups:
            pixels[np.isin(labels[rows],groups[None])] = paper
        if grain is not None:
            noise = grain.standard_normal(coverage.shape, dtype=np.float32)
            pixels += (noise*(settings.grain*.14)*(1-coverage))[...,None]
            np.clip(pixels,0,255,out=pixels)
        if alpha is not None:
            weight = alpha[rows,...,None]
            pixels = pixels*weight+result[rows]*(1-weight)
        result[rows] = np.rint(pixels)
    return result


def save_png(path, pixels):
    path = Path(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        Image.fromarray(pixels).save(tmp, format="PNG", compress_level=3)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
