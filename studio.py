"""User presets, clipboard decoding and preview-only comparisons."""
from dataclasses import asdict
import json
from pathlib import Path
from math import isfinite
import numpy as np
from PySide6.QtCore import QStandardPaths,QSaveFile,QIODevice,Qt
from PySide6.QtGui import QImage,QPainter,QPixmap,QColor
from hatching_engine import Settings
from languages import LANGUAGES,PATTERNS,STYLE_IDS


def clipboard_rgb(image):
    image = image.convertToFormat(QImage.Format_RGBA8888)
    if image.isNull():
        raise ValueError("剪贴板中的图片无效")
    data = np.frombuffer(image.constBits(),np.uint8).reshape(image.height(),image.width(),4)
    alpha = data[:,:,3:].astype(np.uint16)
    return ((data[:,:,:3]*alpha+255*(255-alpha)+127)//255).astype(np.uint8)


def decode(raw):
    if not isinstance(raw,dict):
        raise ValueError("无效的预设")
    values = asdict(Settings())
    values.update(raw)
    for key,default in asdict(Settings()).items():
        v = values[key]
        if isinstance(default,tuple):
            if not isinstance(v,(list,tuple)) or len(v)!=len(default):
                raise ValueError(key)
            if key=="origin":
                if not all(isinstance(x,(int,float)) and isfinite(x) and 0<=x<=1 for x in v):
                    raise ValueError(key)
            elif not all(type(x)==int and 0<=x<=(100 if key=="weights" else 255) for x in v):
                raise ValueError(key)
            values[key] = tuple(v)
        elif type(v)!=type(default) or (type(v)==int and not -1000<v<1000):
            raise ValueError(key)
    language = values["language"].strip().casefold()
    values["language"] = STYLE_IDS.get(language,language)
    p = Settings(**values)
    if (p.language not in LANGUAGES or p.pattern not in PATTERNS or p.local
            or p.edition not in ("faithful","bold","art","p13")
            or p.mode not in ("auto","manual","legacy") or not any(p.weights)):
        raise ValueError("未知风格或排线方式")
    return p


class Presets:
    def __init__(self,path=None):
        self.path = path or Path(QStandardPaths.writableLocation(
            QStandardPaths.GenericDataLocation))/"INK WORLD"/"presets.json"
        self.items = {}
        self.error = None
        try:
            if self.path.exists():
                data = json.loads(self.path.read_text(encoding="utf8"))
                if not isinstance(data,dict):
                    raise ValueError("格式错误")
                # User names live in a separate list. A newly introduced built-in
                # name must never make an existing library unreadable.
                self.items = {self.name(k,existing=True):decode(v) for k,v in data.items()}
        except (OSError,ValueError,TypeError,OverflowError) as exc:
            self.error = f"无法读取预设，已保护原文件 {self.path}  {exc}"

    @staticmethod
    def name(text,*,existing=False):
        text = text.strip()
        if not text or len(text)>48 or (not existing and text.casefold() in STYLE_IDS):
            raise ValueError("请使用 1 至 48 个字符，避开内置风格名称。")
        return text

    def save(self,name,p):
        name = self.name(name)
        if any(s.casefold()==name.casefold() for s in self.items):
            raise ValueError("该名称已使用，请换一个名称。")
        self.write(self.items | {name:p})

    def delete(self,name):
        if name not in self.items:
            raise ValueError("只能删除个人预设")
        self.write({k:v for k,v in self.items.items() if k!=name})

    def write(self,items):
        if self.error:
            raise ValueError(self.error)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        data = json.dumps({k:asdict(v) for k,v in items.items()},ensure_ascii=False,indent=2).encode()
        file = QSaveFile(str(self.path))
        if not file.open(QIODevice.WriteOnly) or file.write(data)!=len(data) or not file.commit():
            raise OSError(file.errorString())
        self.items = items


class Comparison:
    """Retain only the two scaled sides while the split moves."""
    def __init__(self):
        self.cache = {}

    def side(self,key,arr,size):
        hit = self.cache.get(key)
        if hit and hit[0] is arr and hit[1]==size:
            return hit[2]
        h,w = arr.shape[:2]
        img = QImage(arr.data,w,h,arr.strides[0],QImage.Format_RGB888)
        pm = QPixmap.fromImage(img.scaled(size,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.cache[key] = arr,size,pm
        return pm

    def split(self,left,right,size,percent):
        pm = self.side("right",right,size).copy()
        x = round(pm.width()*percent/100)
        painter = QPainter(pm)
        painter.setClipRect(0,0,x,pm.height())
        painter.drawPixmap(pm.rect(),self.side("left",left,size))
        painter.setClipping(False)
        painter.fillRect(x-1,0,2,pm.height(),QColor("#f4cc8c"))
        painter.end()
        return pm
