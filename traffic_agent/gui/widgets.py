"""Minimal button widget for the control bar."""

from __future__ import annotations

from typing import Callable

import pygame

from . import theme


class Button:
    def __init__(self, rect, label: str | Callable[[], str], on_click: Callable[[], None],
                 hotkey: str = "", primary: bool = False):
        self.rect = pygame.Rect(rect)
        self._label = label
        self.on_click = on_click
        self.hotkey = hotkey
        self.primary = primary
        self.hover = False

    @property
    def label(self) -> str:
        return self._label() if callable(self._label) else self._label

    def handle(self, event) -> bool:
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            self.on_click()
            return True
        return False

    def draw(self, surface) -> None:
        if self.primary:
            bg = (66, 152, 245) if self.hover else theme.ACCENT
            fg = (255, 255, 255)
            border = bg
        else:
            bg = theme.CARD_HI if self.hover else theme.CARD
            fg = theme.TEXT
            border = theme.BORDER
        pygame.draw.rect(surface, bg, self.rect, border_radius=8)
        pygame.draw.rect(surface, border, self.rect, 1, border_radius=8)
        cy = self.rect.centery - (5 if self.hotkey else 0)
        theme.text(surface, self.label, (self.rect.centerx, cy), 12, fg, bold=True, anchor="center")
        if self.hotkey:
            theme.text(surface, self.hotkey, (self.rect.centerx, self.rect.centery + 10), 9,
                       (220, 232, 255) if self.primary else theme.DIM, anchor="center")
