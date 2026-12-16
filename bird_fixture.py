"""Offline geometric test illustration with known masks. No reference pixels used."""
import cv2
import numpy as np


def fixture():
    y,x = np.mgrid[:660,:1000]
    gray = (148+70*y/660+4*np.sin(y*1.8)).astype('uint8')
    truth = np.zeros_like(gray)
    def shape(pts,c,k):
        poly = np.int32(pts)
        cv2.fillPoly(gray,[poly],c)
        cv2.polylines(gray,[poly],True,31,2,cv2.LINE_AA)
        cv2.fillPoly(truth,[poly],k)
    def oval(center,axes,angle,c,k):
        shape(cv2.ellipse2Poly(center,axes,angle,0,360,5),c,k)
    for cx,cy,r in [(135,302,90),(885,330,100),(120,65,60),(710,95,45)]:
        for dx,dy,s in [(-1,0,.75),(0,-.27,1),(.92,0,.68)]:
            oval((int(cx+dx*r),int(cy+dy*r)),(int(r*s),int(r*s*.48)),0,239,1)
    for i in range(3):
        pts = [(0,660)]+[(xx, int(475+65*i+44*np.sin(xx*.014+i)+18*np.sin(xx*.067)))
                        for xx in range(0,1021,20)]+[(1000,660)]
        shape(pts,146-50*i,2)
        for (a,b),(c,d) in zip(pts[1:-2],pts[2:-1]):
            for j in range(0,20,4):
                xx,yy = a+j,int(b+(d-b)*j/20)
                cv2.line(gray,(xx,yy),(xx-20,yy+53),70-25*i,1)
    for i in range(7):
        oval((446+i*17,395),(14,84),int(22-i*7),62+i*10,3)
    for sign in (-1,1):
        k = 4 if sign<0 else 5
        def point(a,b):
            return int(500+sign*a),int(b)
        shape([point(a,b) for a,b in [(8,240),(170,143),(320,151),(413,99),
              (336,265),(149,329),(35,346)]],70,k)
        for row in range(3):
            for i in range(14):
                t = i/13
                ax,ay = 43+210*t,252-94*t+row*3
                bx = 65+410*t-62*row
                by = 356-255*t**3-43*row
                if row:
                    bx = ax+(bx-ax)*.75
                    by = ay+(by-ay)*.65
                center = point((ax+bx)/2,(ay+by)/2)
                angle = int(np.degrees(np.arctan2(by-ay,sign*(bx-ax))))
                oval(center,(int(np.hypot(bx-ax,by-ay)/2)+14,16),angle,
                     51+row*25+i%3*9,k)
                cv2.line(gray,point(ax,ay),point(bx,by),182,1,cv2.LINE_AA)
    oval((500,304),(69,111),-4,57,3)
    for i in range(7):
        for j in range(-3,4):
            oval((500+j*15,266+i*17-abs(j)*6),(9,17),j*10,80+i*7,3)
    oval((504,239),(52,54),0,229,3)
    shape([(531,221),(579,237),(568,256),(565,244),(530,249)],167,3)
    oval((527,223),(7,6),0,16,3)
    cv2.line(gray,(490,204),(542,221),38,5,cv2.LINE_AA)
    return cv2.cvtColor(gray,cv2.COLOR_GRAY2RGB),truth
