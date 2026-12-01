"""Right-hand dashboard: percepts -> state -> table lookup -> action, plus metrics."""

from __future__ import annotations

import pygame

from .. import config
from ..agent import TableDrivenAgent
from ..scenarios import SCENARIOS, arrival_rates
from ..state import queue_level, timer_bucket
from . import theme

PANEL_X = config.CANVAS_SIZE + 12
PANEL_W = 516


class Dashboard:
    def __init__(self) -> None:
        self.x = PANEL_X
        self.w = PANEL_W

    def draw(self, surface, app) -> None:
        sim = app.sim
        pygame.draw.rect(surface, theme.PANEL, (config.CANVAS_SIZE, 0, surface.get_width() - config.CANVAS_SIZE, surface.get_height()))
        self._header(surface, app)
        self._percepts(surface, sim, 92)
        self._state_and_lookup(surface, sim, 228)
        self._trace(surface, sim, 392)
        self._metrics(surface, sim, 512)
        self._sparkline(surface, sim, 632)

    # ----------------------------------------------------------------- header
    def _header(self, s, app) -> None:
        sim = app.sim
        x = self.x
        theme.text(s, "Smart Traffic Light Agent", (x, 12), 20, theme.TEXT, bold=True)
        theme.text(s, "Table-driven agent controlling a four-way intersection", (x, 38), 12, theme.MUTED)
        status, col = app.status
        theme.chip(s, status, (x + self.w, 16), col, 12, anchor="topright", pad=(10, 4))
        is_agent = isinstance(sim.controller, TableDrivenAgent)
        ctrl_col = theme.ACCENT if is_agent else theme.BASELINE
        name, rate = config.DENSITY_LEVELS[sim.density]
        y = 62
        r = theme.chip(s, sim.controller.short_name.upper(), (x, y), ctrl_col, 10)
        items = [
            f"t = {sim.time:6.1f} s",
            f"speed {app.speed:g}x",
            SCENARIOS[sim.scenario].name.replace("_", " "),
            f"density {name} ({rate:g}/min base)",
        ]
        cx = r.right + 10
        for it in items:
            rr = theme.text(s, it, (cx, y + 2), 12, theme.MUTED)
            cx = rr.right + 14

    # --------------------------------------------------------------- percepts
    def _percepts(self, s, sim, y) -> None:
        h = 128
        theme.card(s, (self.x, y, self.w, h), "Percepts - approach sensors", "1")
        p = sim.last_percept
        rates = arrival_rates(sim.scenario, sim.density, sim.time)
        theme.text(s, "vehicles · queued · arrivals/min", (self.x + self.w - 12, y + 10), 10, theme.DIM, anchor="topright")
        for i, d in enumerate(config.DIRECTIONS):
            ry = y + 34 + i * 22
            count = sim.env.vehicles.approach_count(d)
            queued = sim.env.vehicles.queued_count(d)
            level = queue_level(count)
            col = theme.LEVEL_COLORS[level]
            theme.text(s, config.DIRECTION_NAMES[d], (self.x + 14, ry), 13, theme.TEXT, bold=True)
            bar_x, bar_w = self.x + 78, 220
            pygame.draw.rect(s, theme.CARD_HI, (bar_x, ry + 4, bar_w, 10), border_radius=5)
            fill = int(bar_w * min(count, 16) / 16)
            if fill:
                pygame.draw.rect(s, col, (bar_x, ry + 4, max(fill, 8), 10), border_radius=5)
            # level threshold ticks (3 | 7)
            for t in (3.5, 7.5):
                tx = bar_x + int(bar_w * t / 16)
                pygame.draw.line(s, theme.PANEL, (tx, ry + 3), (tx, ry + 14), 2)
            theme.text(s, f"{count:2d}", (bar_x + bar_w + 10, ry), 13, theme.TEXT, bold=True, mono=True)
            theme.text(s, f"{queued:2d}", (bar_x + bar_w + 40, ry), 13, theme.MUTED, mono=True)
            theme.text(s, f"{rates[d] * 60:4.1f}", (bar_x + bar_w + 68, ry), 13, theme.DIM, mono=True)
            theme.chip(s, level, (self.x + self.w - 12, ry - 1), col, 10, anchor="topright")

    # -------------------------------------------------- state + lookup cards
    def _state_and_lookup(self, s, sim, y) -> None:
        h = 156
        w1 = 212
        w2 = self.w - w1 - 8
        x2 = self.x + w1 + 8
        ctrl = sim.controller
        dec = ctrl.last_decision
        is_agent = isinstance(ctrl, TableDrivenAgent)

        theme.card(s, (self.x, y, w1, h), "State", "2")
        sig = sim.env.signals
        phase_txt = {"NS": "N-S green", "EW": "E-W green"}.get(sig.green_axis or "", f"{sig.phase.value.replace('_', ' ').lower()}")
        elapsed = ctrl.memory.elapsed(sim.time) if ctrl.memory.phase else 0.0
        rows = [
            ("Signal", phase_txt),
            ("Green for", f"{elapsed:5.1f} s" if sig.is_green_phase else "-"),
            ("Timer", timer_bucket(elapsed) if sig.is_green_phase else "-"),
        ]
        for i, (k, v) in enumerate(rows):
            theme.text(s, k, (self.x + 14, y + 36 + i * 22), 12, theme.MUTED)
            theme.text(s, v, (self.x + 86, y + 36 + i * 22), 13, theme.TEXT, bold=True)
        theme.text(s, "table key", (self.x + 14, y + 106), 10, theme.DIM)
        key = dec.state.key if (dec is not None and dec.state is not None) else ("(fixed-time: no state)" if not is_agent else "-")
        parts = key.split("|")
        if len(parts) == 6:
            line1 = "|".join(parts[:2]) + "|"
            line2 = "|".join(parts[2:])
            theme.text(s, line1, (self.x + 14, y + 120), 11, (190, 214, 255), mono=True)
            theme.text(s, line2, (self.x + 14, y + 136), 11, (190, 214, 255), mono=True)
        else:
            theme.text(s, key, (self.x + 14, y + 122), 11, theme.MUTED)

        theme.card(s, (x2, y, w2, h), "Lookup table -> action", "3")
        if dec is None:
            theme.text(s, "Waiting for first percept...", (x2 + 14, y + 40), 12, theme.MUTED)
            return
        theme.chip(s, dec.action.value, (x2 + 14, y + 36), theme.ACTION_COLORS[dec.action.value], 14, pad=(12, 4))
        src_col = theme.TEXT if dec.table_hit or not is_agent else theme.LEVEL_COLORS["HIGH"]
        theme.text(s, dec.source, (x2 + 120, y + 36), 13, src_col, bold=True)
        theme.text(s, f"decided at t = {dec.time:.1f} s", (x2 + 120, y + 54), 11, theme.DIM)
        for i, line in enumerate(theme.wrap(dec.rationale, 12, w2 - 28)[:2]):
            theme.text(s, line, (x2 + 14, y + 80 + i * 17), 12, theme.TEXT)
        if is_agent:
            t = ctrl.table
            info = f"{len(t)} entries · hits {ctrl.hits} · misses {ctrl.misses}"
            theme.text(s, info, (x2 + 14, y + 130), 11, theme.MUTED)
            if ctrl.misses:
                theme.text(s, "unknown -> KEEP", (x2 + w2 - 12, y + 130), 11, theme.LEVEL_COLORS["HIGH"], anchor="topright")
        else:
            theme.text(s, "Ignores sensors; switches on a timer", (x2 + 14, y + 130), 11, theme.MUTED)
        res = sim.last_result
        if res is not None and not res.applied:
            theme.text(s, f"rejected: {res.message}", (x2 + w2 - 12, y + 10), 10, theme.LEVEL_COLORS["MEDIUM"], anchor="topright")

    # --------------------------------------------------------- decision trace
    def _trace(self, s, sim, y) -> None:
        h = 112
        theme.card(s, (self.x, y, self.w, h), "Decision trace (latest first)", "4")
        theme.text(s, "time   state                 source        action", (self.x + 14, y + 30), 10, theme.DIM, mono=True)
        decs = list(sim.controller.decisions)[-4:][::-1]
        for i, d in enumerate(decs):
            ry = y + 46 + i * 15
            st = d.state.short() if d.state else "-"
            src = f"#{d.entry_id}" if d.entry_id else ("DEFAULT" if isinstance(sim.controller, TableDrivenAgent) else "timer")
            line = f"{d.time:6.1f} {st:<21s} {src:<13s}"
            theme.text(s, line, (self.x + 14, ry), 11, theme.TEXT if i == 0 else theme.MUTED, mono=True)
            theme.text(s, d.action.value, (self.x + self.w - 14, ry), 11, theme.ACTION_COLORS[d.action.value],
                       bold=True, mono=True, anchor="topright")

    # ---------------------------------------------------------------- metrics
    def _metrics(self, s, sim, y) -> None:
        h = 112
        theme.card(s, (self.x, y, self.w, h), "Performance", "5")
        m = sim.metrics
        tiles = [
            ("Processed", f"{m.processed}", "vehicles"),
            ("Avg wait", f"{m.avg_wait:.1f}", "s"),
            ("Max wait", f"{m.max_wait:.1f}", "s"),
            ("Avg queue", f"{m.avg_queue:.1f}", "vehicles"),
            ("Throughput", f"{m.throughput_per_min:.1f}", "veh/min"),
            ("Congestion", f"{m.congestion_time:.0f}", "s"),
        ]
        tw = (self.w - 24) // 3
        for i, (label, val, unit) in enumerate(tiles):
            cx = self.x + 12 + (i % 3) * tw
            cy = y + 30 + (i // 3) * 40
            theme.text(s, label, (cx + 2, cy), 10, theme.MUTED)
            r = theme.text(s, val, (cx + 2, cy + 13), 18, theme.TEXT, bold=True)
            theme.text(s, unit, (r.right + 5, cy + 20), 10, theme.DIM)

    def _sparkline(self, s, sim, y) -> None:
        h = 72
        theme.card(s, (self.x, y, self.w, h), "Total queue - last 2 minutes")
        samples = sim.metrics.samples[-120:]
        gx, gy, gw, gh = self.x + 14, y + 30, self.w - 28, h - 38
        pygame.draw.line(s, theme.BORDER, (gx, gy + gh), (gx + gw, gy + gh), 1)
        if len(samples) < 2:
            return
        vals = [p["total_queue"] for p in samples]
        top = max(10, max(vals))
        pts = [(gx + gw * i / 119, gy + gh - gh * v / top) for i, v in enumerate(vals)]
        col = theme.ACCENT if isinstance(sim.controller, TableDrivenAgent) else theme.BASELINE
        pygame.draw.lines(s, col, False, pts, 2)
        theme.text(s, f"now {vals[-1]}  ·  peak {max(vals)}", (self.x + self.w - 12, y + 10), 10, theme.MUTED, anchor="topright")
