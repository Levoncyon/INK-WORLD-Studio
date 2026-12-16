import cv2
import numpy as np

VIEWS = ("版画","原图","区域分割","区域轮廓","局部方向场","方向场曲率","局部纹理","边缘强度","明暗分布","纹理方向","明暗梯度","边缘保护分析")


def boundaries(labels):
    edges = np.zeros(labels.shape,np.uint8)
    edges[:,1:] |= labels[:,1:]!=labels[:,:-1]
    edges[1:] |= labels[1:]!=labels[:-1]
    return edges.astype(bool)


def visualize(rgb, part, view, selected=()):
    f = part.maps
    ids = part.labels
    if view==1:
        return rgb
    if view==11:
        edge = cv2.max(f.protection,cv2.convertScaleAbs(f.edge,alpha=7))
        out = cv2.cvtColor(edge,cv2.COLOR_GRAY2RGB)
        contact = cv2.dilate(boundaries(ids).astype('uint8'),np.ones((3,3),'uint8'))
        out[(contact>0)&(edge>80)] = (255,174,63)
        return out
    if view in (2,3):
        if view==2:
            palette = np.random.default_rng(17).integers(50,245,(int(ids.max())+1,3),dtype=np.uint8)
            out = cv2.addWeighted(palette[ids],.74,rgb,.26,0)
        else:
            out = rgb.copy()
        hidden = [i for i,r in part.regions.items() if not r.visible]
        if hidden:
            out[np.isin(ids,hidden)] = (54,55,58)
        out[boundaries(ids)] = (23,25,28) if view==2 else (255,184,64)
        marked = [i for i,r in part.regions.items() if r.focus]
        if marked:
            mask = np.isin(ids,marked).astype('uint8')
            out[cv2.morphologyEx(mask,cv2.MORPH_GRADIENT,np.ones((5,5),'uint8'))>0] = (52,233,203)
        if selected:
            mask = np.isin(ids,selected).astype('uint8')
            out[mask>0] = cv2.addWeighted(out,.5,np.full_like(out,(255,188,56)),.5,0)[mask>0]
            outline = cv2.morphologyEx(mask,cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))
            out[outline>0] = (255,255,244)
        return out
    if view in (4,9,10):
        theta = {4:f.direction,9:f.texture_direction}.get(view)
        if view==10:
            theta = np.arctan2(f.gradient[:,:,1],f.gradient[:,:,0])
        out = cv2.cvtColor((f.brightness*.46).astype('uint8'),cv2.COLOR_GRAY2RGB)
        step = max(7,max(ids.shape)//58)
        y,x = np.mgrid[step//2:ids.shape[0]:step,step//2:ids.shape[1]:step]
        valid = (f.edge[y,x]>.8) if view==10 else (f.confidence[y,x]>.13)
        y,x = y[valid],x[valid]
        t = theta[y,x]
        mid = np.stack((x,y),axis=1)
        d = np.stack((np.cos(t),np.sin(t)),axis=1)*step*.45
        lines = np.stack((mid-d,mid+d),axis=1).round().astype('int32')
        if len(lines):
            cv2.polylines(out,lines,False,(255,208,107),max(1,step//12),cv2.LINE_AA)
        return out
    if view==8:
        return cv2.cvtColor(f.brightness,cv2.COLOR_GRAY2RGB)
    data, gain = {5:(f.curvature,3100),6:(f.texture,10),7:(f.edge,9)}[view]
    heat = cv2.applyColorMap(np.clip(data.astype('f')*gain,0,255).astype('uint8'),cv2.COLORMAP_INFERNO)
    return cv2.cvtColor(heat,cv2.COLOR_BGR2RGB)
