"""Marker watershed followed by adjacency-constrained agglomeration."""
import heapq
import cv2
import numpy as np


def segment(rgb, maps, precision=60, merge=50):
    texture,direction,confidence = maps.texture,maps.direction,maps.confidence
    h, w = rgb.shape[:2]
    scale = min(1., (480+precision*7)/max(h,w))
    size = max(1,round(w*scale)), max(1,round(h*scale))
    if min(size)<6:
        return np.ones((h,w),np.int32)
    pixel = maps.profile=="pixel"
    small = cv2.resize(rgb,size,interpolation=cv2.INTER_NEAREST if pixel else cv2.INTER_AREA)
    lab = cv2.cvtColor(small if pixel else cv2.bilateralFilter(small,7,34,4),cv2.COLOR_RGB2LAB)
    micro = cv2.resize(maps.micro,size,interpolation=cv2.INTER_AREA)
    tex = cv2.resize(texture,size,interpolation=cv2.INTER_AREA)
    # Axial orientation features distinguish similarly shaded, differently
    # oriented strokes. Suppress the angle in low-confidence flat areas.
    # Isolated silhouettes should not turn flat sky into textured strips.
    energy = maps.energy
    strength = confidence*np.clip((energy-4)*17,0,82)
    orientation = [cv2.resize(strength*fn(direction*2),size,interpolation=cv2.INTER_AREA)
                   for fn in (np.cos,np.sin)]
    # Local contrast at a broader scale separates mottled cloud banks from
    # similarly lit, uniform sky even when their mean luminance is close.
    luma = lab[:,:,0].astype('f')
    def blur(frame):
        return cv2.GaussianBlur(frame,(0,0),5)
    spread = np.sqrt(np.maximum(0,blur(luma*luma)-blur(luma)**2))
    broad = cv2.resize(maps.global_light,size,interpolation=cv2.INTER_AREA)
    features = np.dstack((lab, np.minimum(tex,48), *orientation,spread*.78,broad*.42)).astype('f')
    features[:,:,1:3] *= 2.1 if pixel else 1.45
    features[:,:,3] *= 1.42
    features = cv2.GaussianBlur(features,(0,0),.6 if pixel else 1.4)
    # Place sparse seeds at local low-gradient points within each cell.
    markers = np.zeros(tex.shape,np.int32)
    grad = cv2.morphologyEx(lab,cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8)).max(2)
    step = max(4,round(np.sqrt(tex.size/(540+precision*24))))
    count = 0
    for y in range(2,size[1]-2,step):
        for x in range(2,size[0]-2,step):
            cell = grad[y:min(y+step//2,size[1]-1),x:min(x+step//2,size[0]-1)]
            dy,dx = np.unravel_index(cell.argmin(),cell.shape)
            count += 1
            markers[y+dy,x+dx] = count
    cv2.watershed(lab if pixel else cv2.GaussianBlur(lab,(5,5),1),markers)
    # Assign ridge pixels to nearest basin without preferring higher IDs.
    _, nearest = cv2.distanceTransformWithLabels((markers<=0).astype('uint8'),
        cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    lut = np.zeros(nearest.max()+1,np.int32)
    valid = markers>0
    lut[nearest[valid]] = markers[valid]
    labels = lut[nearest]
    ids = labels.ravel()
    n = count+1
    area = np.bincount(ids,minlength=n)
    protected = np.bincount(ids,(micro.ravel()>185),minlength=n)
    sums = np.stack([np.bincount(ids,c.ravel(),minlength=n)
                     for c in features.transpose(2,0,1)],axis=1)
    means = sums/np.maximum(area[:,None],1)
    # Store summed edge evidence and contact length for each shared border.
    barrier = cv2.resize(np.maximum(maps.edge*10,maps.protection*.55),size,
                         interpolation=cv2.INTER_AREA).clip(0,255)
    barrier = np.maximum(barrier,micro*np.float32(.85 if pixel else .44))
    neighbors = [dict() for _ in range(n)]
    for a,b,g in [(labels[1:],labels[:-1],np.maximum(barrier[1:],barrier[:-1])),
                  (labels[:,1:],labels[:,:-1],np.maximum(barrier[:,1:],barrier[:,:-1]))]:
        diff = a!=b
        keys,inverse = np.unique(a[diff]*n+b[diff],return_inverse=True)
        for code,value,length in zip(keys,np.bincount(inverse,g[diff]),np.bincount(inverse)):
            i,j = divmod(int(code),n)
            total,num = neighbors[i].get(j,(0,0))
            neighbors[i][j] = neighbors[j][i] = (total+value,num+length)
    parent = np.arange(n,dtype=np.int32)
    heap = []
    minimum = max(4,tex.size//(440+precision*5))

    def enqueue(i,j):
        d = means[i]-means[j]
        total,num = neighbors[i][j]
        edge = total/num
        cost = float(d@d)+(edge*.17)**2
        small_id = i if area[i]<area[j] else j
        distinct = (protected[small_id]>.25*area[small_id] and edge>115 and
                    (abs(d[0])>28 or abs(d[1])+abs(d[2])>36))
        if distinct:
            cost += 14**2
        elif min(area[i],area[j]) < minimum*(.72 if edge>115 else 1.25):
            cost = cost/(1+cost)
        else:
            # Penalize merging two already large, distinct basins.
            cost *= min(3.5,max(1.,.6+.13*min(area[i],area[j])/minimum))
        if cost < (16+merge*.23)**2:
            heapq.heappush(heap,(cost,i,j,area[i],area[j]))

    for i, adj in enumerate(neighbors):
        for j in adj:
            if j>i:
                enqueue(i,j)
    while heap:
        _,i,j,ai,aj = heapq.heappop(heap)
        if area[i]!=ai or area[j]!=aj:
            continue
        if ai<aj:
            i,j = j,i
        parent[j] = i
        protected[i] += protected[j]
        area[i] += area[j]
        area[j] = 0
        sums[i] += sums[j]
        means[i] = sums[i]/area[i]
        del neighbors[i][j]
        for k,(value,length) in neighbors[j].items():
            if k==i:
                continue
            del neighbors[k][j]
            total,num = neighbors[i].get(k,(0,0))
            neighbors[i][k] = neighbors[k][i] = (value+total,length+num)
        for k in neighbors[i]:
            enqueue(i,k)
    while np.any(parent!=parent[parent]):
        parent = parent[parent]
    compact = np.cumsum(area>0,dtype=np.int32)
    return cv2.resize(compact[parent[labels]],(w,h),interpolation=cv2.INTER_NEAREST)
