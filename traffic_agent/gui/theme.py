"""Colours, fonts and small drawing helpers shared by the GUI."""

from __future__ import annotations

import pygame

# ----------------------------------------------------------------- palette
BG = (15, 18, 26)
PANEL = (22, 26, 36)
CARD = (30, 35, 48)
CARD_HI = (38, 44, 60)
BORDER = (50, 57, 76)
TEXT = (234, 236, 242)
MUTED = (148, 155, 172)
DIM = (98, 105, 122)
ACCENT = (51, 140, 237)      # agent / blue
BASELINE = (231, 102, 36)    # fixed-time / orange

GRASS = (34, 52, 40)
GRASS_DOT = (40, 60, 46)
ASPHALT = (52, 55, 63)
ASPHALT_BOX = (58, 61, 70)
CURB = (112, 116, 126)
MARKING = (226, 228, 232)
CENTER_LINE = (232, 186, 52)

LIGHT_ON = {"RED": (240, 64, 56), "YELLOW": (250, 192, 36), "GREEN": (46, 214, 104)}
LIGHT_OFF = {"RED": (70, 30, 30), "YELLOW": (72, 60, 24), "GREEN": (24, 62, 38)}

LEVEL_COLORS = {
    "EMPTY": (92, 99, 116),
    "LOW": (46, 174, 110),
    "MEDIUM": (236, 160, 20),
    "HIGH": (236, 70, 71),
}
ACTION_COLORS = {"KEEP": (46, 174, 110), "SWITCH": (236, 160, 20)}

CAR_COLORS = [
    (84, 140, 230), (226, 228, 234), (70, 74, 86), (204, 72, 72),
    (88, 176, 136), (150, 112, 210), (60, 170, 200), (210, 130, 80),
]
BUS_COLOR = (238, 172, 40)
BIKE_COLOR = (196, 198, 208)

# ------------------------------------------------------------------- fonts
_SANS = "inter,segoeui,helveticaneue,helvetica,arial,dejavusans"
_MONO = "jetbrainsmono,consolas,menlo,dejavusansmono,couriernew"
_cache: dict[tuple, pygame.font.Font] = {}


def reset_fonts() -> None:
    """Drop cached fonts (they become invalid after ``pygame.quit()``)."""
    _cache.clear()


def font(size: int, bold: bool = False, mono: bool = False) -> pygame.font.Font:
    key = (size, bold, mono)
    if key not in _cache:
        _cache[key] = pygame.font.SysFont(_MONO if mono else _SANS, size, bold=bold)
    return _cache[key]


def text(surface, msg: str, pos, size=13, color=TEXT, bold=False, mono=False, anchor="topleft"):
    img = font(size, bold, mono).render(str(msg), True, color)
    rect = img.get_rect(**{anchor: pos})
    surface.blit(img, rect)
    return rect


def wrap(msg: str, size: int, width: int, bold=False) -> list[str]:
    f = font(size, bold)
    words, lines, cur = msg.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if f.size(trial)[0] <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def card(surface, rect, title: str | None = None, step: str | None = None):
    pygame.draw.rect(surface, CARD, rect, border_radius=10)
    pygame.draw.rect(surface, BORDER, rect, 1, border_radius=10)
    if title:
        x = rect[0] + 12
        if step:
            badge = pygame.Rect(x, rect[1] + 9, 20, 18)
            pygame.draw.rect(surface, ACCENT, badge, border_radius=5)
            text(surface, step, badge.center, 11, (255, 255, 255), bold=True, anchor="center")
            x += 28
        text(surface, title.upper(), (x, rect[1] + 10), 11, MUTED, bold=True)


def chip(surface, label: str, pos, color, size=11, anchor="topleft", pad=(8, 3)):
    f = font(size, True)
    w, h = f.size(label)
    r = pygame.Rect(0, 0, w + pad[0] * 2, h + pad[1] * 2)
    setattr(r, anchor, pos)
    bg = tuple(int(c * 0.28) + 12 for c in color)
    pygame.draw.rect(surface, bg, r, border_radius=r.height // 2)
    pygame.draw.rect(surface, color, r, 1, border_radius=r.height // 2)
    surface.blit(f.render(label, True, color), (r.x + pad[0], r.y + pad[1]))
    return r
