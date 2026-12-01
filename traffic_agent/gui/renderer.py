"""Draws the intersection, sensors, signals and vehicles."""

from __future__ import annotations

import random

import pygame

from .. import config
from ..signals import Light
from ..state import queue_level
from . import theme

C = config.CENTER
HW = config.ROAD_HALF_WIDTH
SIZE = config.CANVAS_SIZE
STOP_D = config.SPAWN_DISTANCE - config.STOP_LINE_S  # 66: stop line distance from centre


class IntersectionRenderer:
    def __init__(self) -> None:
        self.background = self._build_background()

    # ------------------------------------------------------------ static art
    def _build_background(self) -> pygame.Surface:
        s = pygame.Surface((SIZE, SIZE))
        s.fill(theme.GRASS)
        rng = random.Random(3)
        for _ in range(900):
            x, y = rng.randrange(SIZE), rng.randrange(SIZE)
            pygame.draw.circle(s, theme.GRASS_DOT, (x, y), rng.choice((1, 1, 2)))
        # sidewalks / curbs
        pygame.draw.rect(s, theme.CURB, (C - HW - 6, 0, 2 * HW + 12, SIZE))
        pygame.draw.rect(s, theme.CURB, (0, C - HW - 6, SIZE, 2 * HW + 12))
        # roads
        pygame.draw.rect(s, theme.ASPHALT, (C - HW, 0, 2 * HW, SIZE))
        pygame.draw.rect(s, theme.ASPHALT, (0, C - HW, SIZE, 2 * HW))
        pygame.draw.rect(s, theme.ASPHALT_BOX, (C - HW, C - HW, 2 * HW, 2 * HW))
        # centre lines (double yellow) outside the box
        for a, b in ((0, C - HW - 1), (C + HW + 1, SIZE)):
            pygame.draw.line(s, theme.CENTER_LINE, (C - 2, a), (C - 2, b), 2)
            pygame.draw.line(s, theme.CENTER_LINE, (C + 2, a), (C + 2, b), 2)
            pygame.draw.line(s, theme.CENTER_LINE, (a, C - 2), (b, C - 2), 2)
            pygame.draw.line(s, theme.CENTER_LINE, (a, C + 2), (b, C + 2), 2)
        # crosswalk stripes just outside the box on the outbound side
        for k in range(-HW + 6, HW - 4, 12):
            # north arm (outbound lane is east half, but draw full width faintly)
            pygame.draw.rect(s, (88, 92, 102), (C + k, C - HW - 18, 7, 12))
            pygame.draw.rect(s, (88, 92, 102), (C + k, C + HW + 6, 7, 12))
            pygame.draw.rect(s, (88, 92, 102), (C - HW - 18, C + k, 12, 7))
            pygame.draw.rect(s, (88, 92, 102), (C + HW + 6, C + k, 12, 7))
        # stop lines on the inbound lanes
        pygame.draw.rect(s, theme.MARKING, (C - HW, C - STOP_D - 4, HW, 4))      # N approach (west half)
        pygame.draw.rect(s, theme.MARKING, (C, C + STOP_D, HW, 4))               # S approach (east half)
        pygame.draw.rect(s, theme.MARKING, (C + STOP_D, C - HW, 4, HW))          # E approach (north half)
        pygame.draw.rect(s, theme.MARKING, (C - STOP_D - 4, C, 4, HW))           # W approach (south half)
        return s

    # -------------------------------------------------------------- dynamic
    def draw(self, surface: pygame.Surface, sim, show_sensors: bool = True) -> None:
        surface.blit(self.background, (0, 0))
        env = sim.env
        counts = {d: env.vehicles.approach_count(d) for d in config.DIRECTIONS}
        if show_sensors:
            self._draw_sensor_zones(surface, counts)
        self._draw_phase_arrows(surface, env.signals)
        for v in env.vehicles.all_vehicles():
            self._draw_vehicle(surface, v)
        for d in config.DIRECTIONS:
            self._draw_light(surface, d, env.signals.light_for(d))
            self._draw_label(surface, d, counts[d], len(env.vehicles.backlog[d]))

    def _zone_rect(self, d: str) -> pygame.Rect:
        far = C - STOP_D
        if d == "N":
            return pygame.Rect(C - HW + 3, 0, HW - 6, far - 4)
        if d == "S":
            return pygame.Rect(C + 3, C + STOP_D + 4, HW - 6, SIZE - (C + STOP_D + 4))
        if d == "E":
            return pygame.Rect(C + STOP_D + 4, C - HW + 3, SIZE - (C + STOP_D + 4), HW - 6)
        return pygame.Rect(0, C + 3, far - 4, HW - 6)

    def _draw_sensor_zones(self, surface, counts) -> None:
        for d in config.DIRECTIONS:
            level = queue_level(counts[d])
            if level == "EMPTY":
                continue
            r = self._zone_rect(d)
            overlay = pygame.Surface(r.size, pygame.SRCALPHA)
            col = theme.LEVEL_COLORS[level]
            overlay.fill((*col, 34))
            surface.blit(overlay, r.topleft)
            pygame.draw.rect(surface, (*col,), r, 1, border_radius=3)

    def _draw_phase_arrows(self, surface, signals) -> None:
        axis = signals.green_axis
        col = (70, 220, 120) if axis else (240, 190, 50)
        overlay = pygame.Surface((2 * HW, 2 * HW), pygame.SRCALPHA)
        o = HW  # local centre
        if axis == "NS":
            for x, sgn in ((o - config.LANE_OFFSET, 1), (o + config.LANE_OFFSET, -1)):
                tip = o + sgn * 40
                pygame.draw.line(overlay, (*col, 90), (x, o - sgn * 40), (x, tip), 4)
                pygame.draw.polygon(overlay, (*col, 120), [(x - 9, tip - sgn * 12), (x + 9, tip - sgn * 12), (x, tip + sgn * 2)])
        elif axis == "EW":
            for y, sgn in ((o - config.LANE_OFFSET, -1), (o + config.LANE_OFFSET, 1)):
                tip = o + sgn * 40
                pygame.draw.line(overlay, (*col, 90), (o - sgn * 40, y), (tip, y), 4)
                pygame.draw.polygon(overlay, (*col, 120), [(tip - sgn * 12, y - 9), (tip - sgn * 12, y + 9), (tip + sgn * 2, y)])
        else:
            pygame.draw.rect(overlay, (*col, 40), (6, 6, 2 * HW - 12, 2 * HW - 12), 3, border_radius=8)
        surface.blit(overlay, (C - HW, C - HW))

    def _draw_vehicle(self, surface, v) -> None:
        x, y, heading = v.position()
        L, W = v.length, v.width
        horizontal = heading in (0.0, 180.0)
        w, h = (L, W) if horizontal else (W, L)
        rect = pygame.Rect(0, 0, int(w), int(h))
        rect.center = (int(x), int(y))
        if v.vtype == "bus":
            body = theme.BUS_COLOR
        elif v.vtype == "motorbike":
            body = theme.BIKE_COLOR
        else:
            body = theme.CAR_COLORS[v.id % len(theme.CAR_COLORS)]
        shadow = rect.move(2, 2)
        pygame.draw.rect(surface, (20, 22, 26), shadow, border_radius=5)
        pygame.draw.rect(surface, body, rect, border_radius=5 if v.vtype != "motorbike" else 4)
        # windshield at the front, brake lights at the rear
        dark = tuple(max(0, c - 110) for c in body)
        braking = v.is_stopped or v.speed < 20
        brake = (255, 60, 50) if braking else (120, 30, 30)
        fx, fy = {0.0: (1, 0), 180.0: (-1, 0), 90.0: (0, 1), 270.0: (0, -1)}[heading]
        if v.vtype != "motorbike":
            if horizontal:
                wx = rect.centerx + fx * (L / 2 - 10) - 3
                pygame.draw.rect(surface, dark, (wx, rect.y + 3, 6, W - 6), border_radius=2)
                bx = rect.centerx - fx * (L / 2 - 1) - 1
                pygame.draw.rect(surface, brake, (bx, rect.y + 2, 2, 4))
                pygame.draw.rect(surface, brake, (bx, rect.bottom - 6, 2, 4))
            else:
                wy = rect.centery + fy * (L / 2 - 10) - 3
                pygame.draw.rect(surface, dark, (rect.x + 3, wy, W - 6, 6), border_radius=2)
                by = rect.centery - fy * (L / 2 - 1) - 1
                pygame.draw.rect(surface, brake, (rect.x + 2, by, 4, 2))
                pygame.draw.rect(surface, brake, (rect.right - 6, by, 4, 2))
        else:
            pygame.draw.circle(surface, (40, 40, 48), rect.center, 3)

    # traffic light housings sit on the right-hand kerb of each approach
    _LIGHT_POS = {
        "N": (C - HW - 22, C - STOP_D - 40),
        "S": (C + HW + 22, C + STOP_D + 40),
        "E": (C + STOP_D + 40, C - HW - 22),
        "W": (C - STOP_D - 40, C + HW + 22),
    }

    def _draw_light(self, surface, d: str, light: Light) -> None:
        cx, cy = self._LIGHT_POS[d]
        vertical = d in ("N", "S")
        order = ["RED", "YELLOW", "GREEN"]
        if d in ("S", "E"):
            order = order[::-1]
        w, h = (20, 56) if vertical else (56, 20)
        house = pygame.Rect(0, 0, w, h)
        house.center = (cx, cy)
        pygame.draw.rect(surface, (14, 15, 18), house.inflate(4, 4), border_radius=7)
        pygame.draw.rect(surface, (34, 36, 42), house, border_radius=6)
        for i, name in enumerate(order):
            off = (i - 1) * 17
            p = (cx, cy + off) if vertical else (cx + off, cy)
            on = light.value == name
            if on:
                glow = pygame.Surface((40, 40), pygame.SRCALPHA)
                pygame.draw.circle(glow, (*theme.LIGHT_ON[name], 60), (20, 20), 16)
                surface.blit(glow, (p[0] - 20, p[1] - 20))
            pygame.draw.circle(surface, theme.LIGHT_ON[name] if on else theme.LIGHT_OFF[name], p, 6)

    _LABEL_POS = {
        "N": (C - HW - 14, 14, "topright"),
        "S": (C + HW + 14, SIZE - 14, "bottomleft"),
        "E": (SIZE - 14, C - HW - 14, "bottomright"),
        "W": (14, C + HW + 14, "topleft"),
    }

    def _draw_label(self, surface, d: str, count: int, backlog: int) -> None:
        x, y, anchor = self._LABEL_POS[d]
        level = queue_level(count)
        col = theme.LEVEL_COLORS[level]
        name = config.DIRECTION_NAMES[d].upper()
        f_big, f_small = theme.font(13, True), theme.font(11)
        line1 = f_big.render(f"{name}", True, theme.TEXT)
        sub = f"{count} veh  ·  {level}" + (f"  (+{backlog} off-screen)" if backlog else "")
        line2 = f_small.render(sub, True, col)
        w = max(line1.get_width(), line2.get_width()) + 40
        h = 42
        box = pygame.Rect(0, 0, w, h)
        setattr(box, anchor, (x, y))
        bg = pygame.Surface(box.size, pygame.SRCALPHA)
        pygame.draw.rect(bg, (15, 18, 26, 210), bg.get_rect(), border_radius=8)
        surface.blit(bg, box.topleft)
        pygame.draw.rect(surface, col, box, 1, border_radius=8)
        # direction-of-travel arrow
        ax, ay = box.x + 16, box.centery
        dx, dy = {"N": (0, 1), "S": (0, -1), "E": (-1, 0), "W": (1, 0)}[d]
        tip = (ax + dx * 8, ay + dy * 8)
        base = (ax - dx * 6, ay - dy * 6)
        pygame.draw.line(surface, theme.TEXT, base, tip, 2)
        px, py = -dy, dx
        pygame.draw.polygon(surface, theme.TEXT, [
            (tip[0] + dx * 2, tip[1] + dy * 2),
            (tip[0] - dx * 5 + px * 5, tip[1] - dy * 5 + py * 5),
            (tip[0] - dx * 5 - px * 5, tip[1] - dy * 5 - py * 5),
        ])
        surface.blit(line1, (box.x + 30, box.y + 5))
        surface.blit(line2, (box.x + 30, box.y + 23))
