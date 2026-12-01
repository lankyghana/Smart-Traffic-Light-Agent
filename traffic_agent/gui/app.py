"""Pygame application: main loop, controls and overlay views."""

from __future__ import annotations

import os
from pathlib import Path

import pygame

from .. import config
from ..agent import TableDrivenAgent
from ..baseline import FixedTimeController
from ..lookup_table import LookupTable
from ..scenarios import SCENARIO_ORDER, SCENARIOS
from ..simulation import Simulation
from . import theme
from .dashboard import PANEL_W, PANEL_X, Dashboard
from .renderer import IntersectionRenderer
from .widgets import Button

WINDOW_W = config.CANVAS_SIZE + PANEL_W + 24
WINDOW_H = config.CANVAS_SIZE
SPEEDS = [0.5, 1, 2, 4, 8]


class TrafficApp:
    def __init__(self, scenario: str = "balanced", density: int = config.DEFAULT_DENSITY, seed: int = 42,
                 table: LookupTable | None = None, controller: str = "agent", fps: int = 60):
        pygame.display.init()
        pygame.font.init()
        theme.reset_fonts()
        pygame.display.set_caption("Smart Traffic Light Agent - Table-Driven Agent")
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        self.clock = pygame.time.Clock()
        self.fps = fps
        self.table = table if table is not None else LookupTable.load_default()
        self.agent = TableDrivenAgent(self.table)
        self.fixed = FixedTimeController()
        ctrl = self.agent if controller == "agent" else self.fixed
        self.sim = Simulation(ctrl, scenario, density, seed)
        self.renderer = IntersectionRenderer()
        self.dashboard = Dashboard()
        self.running = False
        self.started = False
        self.speed_idx = 1
        self.overlay: str | None = None
        self.compare_surface: pygame.Surface | None = None
        self.compare_caption = ""
        self._accum = 0.0
        self._quit = False
        self._build_buttons()

    # ------------------------------------------------------------- controls
    @property
    def speed(self) -> float:
        return SPEEDS[self.speed_idx]

    @property
    def status(self) -> tuple[str, tuple]:
        if self.running:
            return "RUNNING", theme.LEVEL_COLORS["LOW"]
        if self.started:
            return "PAUSED", theme.LEVEL_COLORS["MEDIUM"]
        return "READY", theme.MUTED

    def toggle_run(self) -> None:
        self.running = not self.running
        self.started = True

    def reset(self) -> None:
        self.sim.reset()
        self.running = False
        self.started = False
        self._accum = 0.0

    def change_density(self, delta: int) -> None:
        self.sim.set_density(self.sim.density + delta)

    def change_speed(self, delta: int) -> None:
        self.speed_idx = max(0, min(len(SPEEDS) - 1, self.speed_idx + delta))

    def next_scenario(self) -> None:
        i = SCENARIO_ORDER.index(self.sim.scenario)
        self.sim.set_scenario(SCENARIO_ORDER[(i + 1) % len(SCENARIO_ORDER)])

    def toggle_controller(self) -> None:
        ctrl = self.fixed if isinstance(self.sim.controller, TableDrivenAgent) else self.agent
        self.sim.set_controller(ctrl)
        self.running = False
        self.started = False

    def toggle_overlay(self, name: str) -> None:
        self.overlay = None if self.overlay == name else name
        if self.overlay == "compare":
            self._run_comparison()

    def _build_buttons(self) -> None:
        x, w = PANEL_X, PANEL_W
        y1, y2, h = 714, 758, 38
        row1 = [
            (lambda: "Pause" if self.running else "Start", self.toggle_run, "Space", True),
            ("Reset", self.reset, "R", False),
            ("Density -", lambda: self.change_density(-1), "Down", False),
            ("Density +", lambda: self.change_density(1), "Up", False),
            ("Slower", lambda: self.change_speed(-1), "Left", False),
            ("Faster", lambda: self.change_speed(1), "Right", False),
        ]
        row2 = [
            ("Scenario", self.next_scenario, "S", False),
            (lambda: "Use fixed-time" if isinstance(self.sim.controller, TableDrivenAgent) else "Use agent",
             self.toggle_controller, "M", False),
            ("Lookup table", lambda: self.toggle_overlay("table"), "T", False),
            ("Compare", lambda: self.toggle_overlay("compare"), "C", False),
            ("Help", lambda: self.toggle_overlay("help"), "H", False),
        ]
        self.buttons: list[Button] = []
        for row, y in ((row1, y1), (row2, y2)):
            gap = 6
            bw = (w - gap * (len(row) - 1)) / len(row)
            for i, (label, cb, key, primary) in enumerate(row):
                self.buttons.append(Button((x + i * (bw + gap), y, bw, h), label, cb, key, primary))

    def handle_event(self, event) -> None:
        if event.type == pygame.QUIT:
            self._quit = True
            return
        if event.type == pygame.KEYDOWN:
            k = event.key
            if k == pygame.K_ESCAPE:
                if self.overlay:
                    self.overlay = None
                else:
                    self._quit = True
            elif k == pygame.K_SPACE:
                self.toggle_run()
            elif k == pygame.K_r:
                self.reset()
            elif k in (pygame.K_UP, pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.change_density(1)
            elif k in (pygame.K_DOWN, pygame.K_MINUS, pygame.K_KP_MINUS):
                self.change_density(-1)
            elif k == pygame.K_RIGHT:
                self.change_speed(1)
            elif k == pygame.K_LEFT:
                self.change_speed(-1)
            elif k == pygame.K_s:
                self.next_scenario()
            elif k == pygame.K_m:
                self.toggle_controller()
            elif k == pygame.K_t:
                self.toggle_overlay("table")
            elif k == pygame.K_c:
                self.toggle_overlay("compare")
            elif k == pygame.K_h:
                self.toggle_overlay("help")
            return
        if self.overlay and event.type == pygame.MOUSEBUTTONDOWN:
            self.overlay = None
            return
        for b in self.buttons:
            if b.handle(event):
                break

    # ------------------------------------------------------------ simulation
    def advance(self, real_dt: float) -> None:
        if not self.running:
            return
        self._accum += min(real_dt, 0.1) * self.speed
        while self._accum >= config.SIM_DT:
            self.sim.tick(config.SIM_DT)
            self._accum -= config.SIM_DT

    # --------------------------------------------------------------- drawing
    def draw(self) -> None:
        self.screen.fill(theme.BG)
        canvas = self.screen.subsurface((0, 0, config.CANVAS_SIZE, config.CANVAS_SIZE))
        self.renderer.draw(canvas, self.sim)
        self.dashboard.draw(self.screen, self)
        for b in self.buttons:
            b.draw(self.screen)
        if not self.started and not self.overlay:
            self._draw_banner("Press Start (Space) to begin the simulation")
        if self.overlay == "help":
            self._draw_help()
        elif self.overlay == "table":
            self._draw_table()
        elif self.overlay == "compare":
            self._draw_compare()

    def _draw_banner(self, msg: str) -> None:
        f = theme.font(15, True)
        w = f.size(msg)[0] + 40
        r = pygame.Rect(0, 0, w, 44)
        r.midbottom = (config.CENTER, config.CANVAS_SIZE - 92)
        bg = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(bg, (15, 18, 26, 225), bg.get_rect(), border_radius=10)
        self.screen.blit(bg, r.topleft)
        pygame.draw.rect(self.screen, theme.ACCENT, r, 1, border_radius=10)
        theme.text(self.screen, msg, r.center, 15, theme.TEXT, bold=True, anchor="center")

    def _modal(self, title: str, w: int = 1180, h: int = 720) -> pygame.Rect:
        shade = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        shade.fill((5, 7, 12, 200))
        self.screen.blit(shade, (0, 0))
        r = pygame.Rect(0, 0, w, h)
        r.center = (WINDOW_W // 2, WINDOW_H // 2)
        pygame.draw.rect(self.screen, theme.PANEL, r, border_radius=14)
        pygame.draw.rect(self.screen, theme.BORDER, r, 1, border_radius=14)
        theme.text(self.screen, title, (r.x + 24, r.y + 18), 18, theme.TEXT, bold=True)
        theme.text(self.screen, "Esc or click to close", (r.right - 24, r.y + 22), 11, theme.MUTED, anchor="topright")
        return r

    def _draw_help(self) -> None:
        r = self._modal("How the agent works", 860, 470)
        lines = [
            ("Percepts", "Every simulated second the approach sensors report the number of vehicles on each of the four approaches and the signal phase currently shown."),
            ("Internal state", "The agent remembers when it first saw the current green phase, so it knows how long the green has lasted (MIN / NORMAL / EXTENDED / MAX)."),
            ("State", "Counts are bucketed to EMPTY (0), LOW (1-3), MEDIUM (4-7) and HIGH (8+). Phase + timer + four levels form the table key: 2 x 4 x 4^4 = 2,048 states."),
            ("Lookup", "The key is looked up in the table loaded from lookup_table.csv. The row's action (KEEP or SWITCH) is sent to the signal. Nothing else decides."),
            ("Unknown states", "If a key is missing from the table (or a sensor reading is invalid) the agent applies the documented default KEEP and counts a miss."),
            ("Safety", "Yellow (3 s), all-red (2 s) and a 6 s minimum green are enforced by the signal hardware, not the agent."),
        ]
        y = r.y + 64
        for head, body in lines:
            theme.text(self.screen, head, (r.x + 28, y), 13, theme.ACCENT, bold=True)
            for ln in theme.wrap(body, 13, r.width - 220):
                theme.text(self.screen, ln, (r.x + 180, y), 13, theme.TEXT)
                y += 19
            y += 10
        keys = "Space start/pause  ·  R reset  ·  Up/Down density  ·  Left/Right speed  ·  S scenario  ·  M switch controller  ·  T table  ·  C compare  ·  H help"
        for i, ln in enumerate(theme.wrap(keys, 12, r.width - 56)):
            theme.text(self.screen, ln, (r.x + 28, r.bottom - 56 + i * 18), 12, theme.MUTED)

    def _draw_table(self) -> None:
        t = self.table
        counts = t.action_counts()
        r = self._modal(f"Lookup table  -  {t.name}", 1180, 720)
        info = (f"{len(t)} entries  ·  coverage {t.coverage() * 100:.1f}% of 2,048 states  ·  "
                f"KEEP {counts['KEEP']}  ·  SWITCH {counts['SWITCH']}  ·  agent hits {self.agent.hits}, misses {self.agent.misses}")
        theme.text(self.screen, info, (r.x + 24, r.y + 48), 12, theme.MUTED)
        dec = self.agent.last_decision
        entries = list(t)
        cur_id = dec.entry_id if dec and dec.entry_id else None
        if cur_id is None:
            idx = 0
        else:
            idx = next((i for i, e in enumerate(entries) if e.entry_id == cur_id), 0)
        start = max(0, min(idx - 14, len(entries) - 30))
        cols = [("id", 0), ("phase", 60), ("timer", 120), ("north", 210), ("south", 290), ("east", 370),
                ("west", 450), ("action", 540), ("rationale", 630)]
        y = r.y + 80
        for name, dx in cols:
            theme.text(self.screen, name.upper(), (r.x + 28 + dx, y), 10, theme.DIM, bold=True)
        y += 20
        for e in entries[start:start + 30]:
            current = e.entry_id == cur_id
            if current:
                pygame.draw.rect(self.screen, (34, 58, 96), (r.x + 16, y - 2, r.width - 32, 19), border_radius=4)
            vals = [str(e.entry_id), *e.state, e.action.value, e.rationale]
            for (name, dx), v in zip(cols, vals):
                col = theme.TEXT if current else theme.MUTED
                if name == "action":
                    col = theme.ACTION_COLORS[v]
                elif name in ("north", "south", "east", "west"):
                    col = theme.LEVEL_COLORS[v] if current else tuple(int(c * 0.8) for c in theme.LEVEL_COLORS[v])
                theme.text(self.screen, v, (r.x + 28 + dx, y), 11, col, mono=name != "rationale", bold=current and name == "action")
            y += 19
        footer = ("Highlighted: the row the agent used for its latest decision." if cur_id else
                  "Start the simulation with the agent selected to see the active row highlighted.")
        theme.text(self.screen, footer, (r.x + 24, r.bottom - 28), 11, theme.MUTED)

    def _run_comparison(self) -> None:
        from ..evaluation import head_to_head, plot_head_to_head
        import matplotlib.pyplot as plt

        self.draw()
        self._draw_banner("Running both controllers on identical traffic...")
        pygame.display.flip()
        sc, den, seed = self.sim.scenario, self.sim.density, self.sim.seed
        df, ts = head_to_head(sc, den, seed, duration=300.0, table=self.table)
        fig = plot_head_to_head(df, ts, dark=True, figsize=(11.3, 5.9))
        fig.canvas.draw()
        import numpy as np
        arr = np.asarray(fig.canvas.buffer_rgba())
        h, w = arr.shape[:2]
        self.compare_surface = pygame.image.frombuffer(arr.tobytes(), (w, h), "RGBA").copy()
        plt.close(fig)
        a = df.iloc[0]
        f = df.iloc[1]
        self.compare_caption = (
            f"{SCENARIOS[sc].name.replace('_', ' ')}, density {config.DENSITY_LEVELS[den][0].lower()}, seed {seed}, 300 s:  "
            f"avg wait {a.avg_wait_s:.1f}s vs {f.avg_wait_s:.1f}s  ·  avg queue {a.avg_queue_len:.1f} vs {f.avg_queue_len:.1f}  ·  "
            f"processed {a.vehicles_processed} vs {f.vehicles_processed}"
        )

    def _draw_compare(self) -> None:
        r = self._modal("Table-Driven Agent vs Fixed-Time Controller", 1180, 720)
        theme.text(self.screen, self.compare_caption, (r.x + 24, r.y + 48), 12, theme.MUTED)
        if self.compare_surface is not None:
            img = self.compare_surface
            self.screen.blit(img, (r.centerx - img.get_width() // 2, r.y + 74))

    # ------------------------------------------------------------------ loop
    def run(self, max_frames: int | None = None, screenshot: str | None = None,
            autostart: bool = False, warmup: float = 0.0) -> None:
        if autostart:
            self.running = self.started = True
        if warmup > 0:
            steps = int(warmup / config.SIM_DT)
            for _ in range(steps):
                self.sim.tick(config.SIM_DT)
        frames = 0
        while not self._quit:
            real_dt = self.clock.tick(self.fps) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            self.advance(real_dt)
            self.draw()
            pygame.display.flip()
            frames += 1
            if max_frames is not None and frames >= max_frames:
                break
        if screenshot:
            Path(screenshot).parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(self.screen, screenshot)
        pygame.quit()


def headless() -> None:
    """Use SDL's dummy video driver (for screenshots / CI)."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
