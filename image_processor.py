from PIL import Image, ImageOps
import numpy as np
import cv2


def load(path):
    with Image.open(path) as source:
        im = ImageOps.exif_transpose(source)
        if im.has_transparency_data:
            bg = Image.new("RGBA", im.size, "white")
            im = Image.alpha_composite(bg, im.convert("RGBA"))
        if im.mode.startswith("I;16"):
            im = Image.fromarray((np.asarray(im) >> 8).astype(np.uint8))
        return np.asarray(im.convert("RGB"))


def preview(rgb, limit=1400):
    h, w = rgb.shape[:2]
    scale = limit / max(h, w)
    if scale >= 1:
        return rgb
    return cv2.resize(rgb, (max(1, round(w*scale)), max(1, round(h*scale))),
                      interpolation=cv2.INTER_AREA)
