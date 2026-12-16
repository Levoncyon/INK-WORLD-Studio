"""Paper, ink masses and transitional positive screens."""
from typing import NamedTuple
import numpy as np
from tone_design import STYLES,ease


class Blocks(NamedTuple):
    black: np.ndarray
    white: np.ndarray
    gray: np.ndarray
    hatch: np.ndarray


def divide(tone,focus,manual,p):
    style = STYLES[p.edition]
    mid = p.midtones/100
    # Move the thresholds apart to keep more continuous tones. A marked
    # subject keeps internal modelling even in an otherwise solid shadow.
    keep = .11*focus + .20*manual
    black_at = style.black_point+.14*(mid-.65)+keep-.36*(p.black/100-.55)
    white_at = style.white_point-.13*(mid-.65)-.65*keep+.34*(p.white/100-.5)
    feather = .045+.075*mid
    black = ease((tone-black_at)/feather+.5)*min(1,p.black/28)
    white = ease((white_at-tone)/feather+.5)*min(1,p.white/28)
    remaining = np.maximum(0,1-black-white)
    screen = remaining*(p.positive/100)*(1-.26*mid)*(1-.22*manual)
    return Blocks(black,white,remaining-screen,screen)


def compose(positive,tone,focus,manual,blocks,cuts,p):
    # Preserve the P1 screen's signed variations about its local tone.
    strength = {"faithful":.18,"bold":.75,"art":.58}[p.edition]
    contrast = strength*(1-p.midtones/100*.76)
    middle = np.clip(tone+(tone-.5)*contrast,0,1)
    # Keep hand-set line weights linear so a 60/40 mix is reproducible.
    screen = (positive if p.mode=="manual" else
              positive*(1-contrast)+np.clip(positive*1.56-.28,0,1)*contrast)
    if p.edition=="art":
        simplify = np.minimum(.9,p.rebuild/100)*(1-focus)**2
        screen = screen+(middle-screen)*simplify
    coverage = blocks.black*(1-cuts)+blocks.gray*middle+blocks.hatch*screen
    return coverage.clip(0,1)
