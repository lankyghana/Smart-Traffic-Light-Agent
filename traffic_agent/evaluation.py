"""Head-to-head evaluation: Table-Driven Agent vs fixed-time controller.

Both controllers are run on identical traffic: same scenario, density,
random seed and therefore the same arrival times and vehicle types (arrivals
are generated independently of the controller, see :mod:`scenarios`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from . import config  # noqa: E402
from .agent import TableDrivenAgent  # noqa: E402
from .baseline import FixedTimeController  # noqa: E402
from .lookup_table import LookupTable  # noqa: E402
from .simulation import Simulation  # noqa: E402

# Chart palette (validated categorical slots 1-2, light & dark variants)
COLORS_LIGHT = {"Table-Driven Agent": "#257de0", "Fixed-Time Controller": "#f47230"}
COLORS_DARK = {"Table-Driven Agent": "#338ced", "Fixed-Time Controller": "#e76624"}

DEFAULT_CASES: list[tuple[str, int]] = [
    ("balanced", 2),
    ("balanced", 4),
    ("ns_heavy", 4),
    ("one_way_peak", 3),
    ("rush_hour", 4),
    ("balanced", 5),
]

METRICS = [
    ("avg_wait_s", "Average wait (s)"),
    ("max_wait_s", "Maximum wait (s)"),
    ("avg_queue_len", "Average queue (vehicles)"),
    ("vehicles_per_min", "Throughput (vehicles/min)"),
    ("congestion_time_s", "Congestion time (s)"),
    ("vehicles_processed", "Vehicles processed"),
]


def controller_factories(table: LookupTable | None = None) -> list[Callable]:
    return [lambda: TableDrivenAgent(table), lambda: FixedTimeController()]


def run_episode(controller, scenario: str, density: int, seed: int,
                duration: float = 600.0, dt: float = 0.1) -> tuple[dict, pd.DataFrame]:
    sim = Simulation(controller, scenario, density, seed)
    summary = sim.run(duration, dt)
    summary.update({"scenario": scenario, "density": density, "seed": seed})
    ts = sim.metrics.timeseries_frame()
    ts["controller"] = controller.name
    ts["scenario"], ts["density"], ts["seed"] = scenario, density, seed
    return summary, ts


def compare(cases: Sequence[tuple[str, int]] = DEFAULT_CASES, seeds: Iterable[int] = (1, 2, 3),
            duration: float = 600.0, dt: float = 0.1, table: LookupTable | None = None,
            progress: Callable[[str], None] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run every (case, seed) for both controllers. Returns (summaries, timeseries)."""
    rows, series = [], []
    for scenario, density in cases:
        for seed in seeds:
            for make in controller_factories(table):
                ctrl = make()
                if progress:
                    progress(f"{ctrl.short_name}: {scenario} / density {density} / seed {seed}")
                s, ts = run_episode(ctrl, scenario, density, seed, duration, dt)
                rows.append(s)
                series.append(ts)
    return pd.DataFrame(rows), pd.concat(series, ignore_index=True)


def aggregate(summaries: pd.DataFrame) -> pd.DataFrame:
    """Mean of each metric per (scenario, density, controller) across seeds."""
    cols = [m for m, _ in METRICS]
    out = summaries.groupby(["scenario", "density", "controller"], sort=False)[cols].mean().round(2)
    return out.reset_index()


def improvement_table(agg: pd.DataFrame) -> pd.DataFrame:
    """Agent vs fixed-time, % change (negative = agent lower)."""
    rows = []
    for (sc, den), g in agg.groupby(["scenario", "density"], sort=False):
        a = g[g.controller == TableDrivenAgent.name].iloc[0]
        f = g[g.controller == FixedTimeController.name].iloc[0]
        row = {"scenario": sc, "density": den}
        for m, _ in METRICS:
            row[m] = round(100 * (a[m] - f[m]) / f[m], 1) if f[m] else 0.0
        rows.append(row)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Charts
# --------------------------------------------------------------------------- #
def _themed(fn):
    """Run a plotting function with consistent text colours and a fixed DPI."""
    import functools

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        dark = kwargs.get("dark", False)
        fg = "#efefef" if dark else "#191919"
        rc = {"figure.dpi": 100, "savefig.dpi": 130, "text.color": fg, "axes.titlecolor": fg,
              "axes.labelcolor": fg, "font.size": 9}
        with plt.rc_context(rc):
            return fn(*args, **kwargs)
    return wrapper


def _style(ax, dark: bool) -> None:
    fg = "#efefef" if dark else "#191919"
    mute = "#9c9c9c" if dark else "#666666"
    grid = "#3a3a3a" if dark else "#e6e6e6"
    ax.set_facecolor("none")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(mute)
    ax.tick_params(colors=mute, labelsize=8, length=0)
    ax.yaxis.grid(True, color=grid, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.title.set_color(fg)


@_themed
def plot_metric_bars(agg: pd.DataFrame, metrics=METRICS[:5], dark: bool = False,
                     figsize=(13, 7.5), title: str | None = None):
    colors = COLORS_DARK if dark else COLORS_LIGHT
    fg = "#efefef" if dark else "#191919"
    agg = agg.copy()
    agg["case"] = agg["scenario"].str.replace("_", " ") + "\nd=" + agg["density"].astype(str)
    cases = list(dict.fromkeys(agg["case"]))
    n = len(metrics)
    ncols = 3 if n > 2 else n
    nrows = -(-n // ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize, squeeze=False)
    fig.patch.set_facecolor("#161a24" if dark else "white")
    width = 0.38
    for ax, (m, label) in zip(axes.flat, metrics):
        _style(ax, dark)
        for i, ctrl in enumerate(colors):
            sub = agg[agg.controller == ctrl].set_index("case").reindex(cases)
            xs = [x + (i - 0.5) * (width + 0.02) for x in range(len(cases))]
            ax.bar(xs, sub[m].values, width=width, color=colors[ctrl], label=ctrl, zorder=2)
        ax.set_xticks(range(len(cases)))
        ax.set_xticklabels(cases, fontsize=7)
        ax.set_title(label, fontsize=10, loc="left")
    for ax in list(axes.flat)[n:]:
        ax.axis("off")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    leg = fig.legend(handles, labels, loc="upper right", ncol=2, frameon=False, fontsize=9)
    for t in leg.get_texts():
        t.set_color(fg)
    fig.suptitle(title or "Table-Driven Agent vs Fixed-Time Controller (mean over seeds)",
                 x=0.01, ha="left", fontsize=12, color=fg)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return fig


@_themed
def plot_queue_timeseries(ts: pd.DataFrame, scenario: str, density: int, seed: int, dark: bool = False,
                          figsize=(12, 4)):
    colors = COLORS_DARK if dark else COLORS_LIGHT
    fg = "#efefef" if dark else "#191919"
    fig, ax = plt.subplots(figsize=figsize)
    fig.patch.set_facecolor("#161a24" if dark else "white")
    _style(ax, dark)
    sel = ts[(ts.scenario == scenario) & (ts.density == density) & (ts.seed == seed)]
    for ctrl, color in colors.items():
        s = sel[sel.controller == ctrl]
        ax.plot(s["time"], s["total_queue"].rolling(10, min_periods=1).mean(), color=color, lw=2, label=ctrl)
    ax.set_xlabel("Simulated time (s)", color=fg, fontsize=9)
    ax.set_ylabel("Queued vehicles (10 s mean)", color=fg, fontsize=9)
    ax.set_title(f"Total queue over time - {scenario.replace('_', ' ')}, density {density}, seed {seed}",
                 loc="left", fontsize=11)
    leg = ax.legend(frameon=False, fontsize=9)
    for t in leg.get_texts():
        t.set_color(fg)
    fig.tight_layout()
    return fig


@_themed
def plot_wait_distribution(waits: dict[str, list[float]], dark: bool = False, figsize=(7, 4)):
    colors = COLORS_DARK if dark else COLORS_LIGHT
    fg = "#efefef" if dark else "#191919"
    fig, ax = plt.subplots(figsize=figsize)
    fig.patch.set_facecolor("#161a24" if dark else "white")
    _style(ax, dark)
    data = [waits[c] for c in colors]
    bp = ax.boxplot(data, patch_artist=True, widths=0.5, showfliers=False)
    for patch, c in zip(bp["boxes"], colors.values()):
        patch.set_facecolor(c)
        patch.set_edgecolor(c)
    for item in bp["medians"]:
        item.set_color("white")
    ax.set_xticks([1, 2])
    ax.set_xticklabels(list(colors), fontsize=9)
    ax.set_ylabel("Waiting time per vehicle (s)", color=fg, fontsize=9)
    ax.set_title("Distribution of waiting times", loc="left", fontsize=11)
    fig.tight_layout()
    return fig


def head_to_head(scenario: str, density: int, seed: int, duration: float = 300.0,
                 table: LookupTable | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One comparison on a single traffic case (used by the GUI's Compare view)."""
    rows, series = [], []
    for make in controller_factories(table):
        s, ts = run_episode(make(), scenario, density, seed, duration)
        rows.append(s)
        series.append(ts)
    return pd.DataFrame(rows), pd.concat(series, ignore_index=True)


@_themed
def plot_head_to_head(df: pd.DataFrame, ts: pd.DataFrame, dark: bool = True, figsize=(12, 6.4)):
    colors = COLORS_DARK if dark else COLORS_LIGHT
    fg = "#efefef" if dark else "#191919"
    fig = plt.figure(figsize=figsize)
    fig.patch.set_facecolor("#161a24" if dark else "white")
    gs = fig.add_gridspec(2, 5, height_ratios=[1, 1.1], hspace=0.55, wspace=0.45)
    names = list(colors)
    for i, (m, label) in enumerate(METRICS[:5]):
        ax = fig.add_subplot(gs[0, i])
        _style(ax, dark)
        vals = [float(df[df.controller == n][m].iloc[0]) for n in names]
        bars = ax.bar([0, 1], vals, color=[colors[n] for n in names], width=0.7, zorder=2)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:.1f}" if v < 100 else f"{v:.0f}",
                    ha="center", va="bottom", fontsize=8, color=fg)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["Agent", "Fixed"], fontsize=8)
        ax.set_title(label, fontsize=9, loc="left")
        ax.margins(y=0.18)
    ax = fig.add_subplot(gs[1, :])
    _style(ax, dark)
    for n in names:
        s = ts[ts.controller == n]
        ax.plot(s["time"], s["total_queue"].rolling(10, min_periods=1).mean(), color=colors[n], lw=2, label=n)
    ax.set_xlabel("Simulated time (s)", color=fg, fontsize=9)
    ax.set_ylabel("Queued vehicles", color=fg, fontsize=9)
    ax.set_title("Total queue over time (10 s mean)", fontsize=10, loc="left")
    leg = ax.legend(frameon=False, fontsize=9, loc="upper left")
    for t in leg.get_texts():
        t.set_color(fg)
    fig.subplots_adjust(left=0.06, right=0.98, top=0.92, bottom=0.1)
    return fig


def write_report(out_dir: str | Path = "results", cases=DEFAULT_CASES, seeds=(1, 2, 3),
                 duration: float = 600.0, progress=print) -> dict[str, Path]:
    """Run the full comparison and write CSVs + PNG charts to ``out_dir``."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    summaries, ts = compare(cases, seeds, duration, progress=progress)
    agg = aggregate(summaries)
    imp = improvement_table(agg)
    paths = {
        "runs": out / "comparison_runs.csv",
        "summary": out / "comparison_summary.csv",
        "improvement": out / "improvement_pct.csv",
        "bars": out / "comparison_metrics.png",
        "timeseries": out / "queue_timeseries.png",
        "waits": out / "wait_distribution.png",
        "trace": out / "agent_decision_trace.csv",
    }
    summaries.to_csv(paths["runs"], index=False)
    agg.to_csv(paths["summary"], index=False)
    imp.to_csv(paths["improvement"], index=False)

    fig = plot_metric_bars(agg)
    fig.savefig(paths["bars"], dpi=130)
    plt.close(fig)

    sc, den = ("rush_hour", 4) if ("rush_hour", 4) in list(cases) else cases[0]
    first_seed = list(seeds)[0]
    fig = plot_queue_timeseries(ts, sc, den, first_seed)
    fig.savefig(paths["timeseries"], dpi=130)
    plt.close(fig)

    waits = {}
    for make in controller_factories():
        ctrl = make()
        if isinstance(ctrl, TableDrivenAgent):
            ctrl = TableDrivenAgent(ctrl.table, history=100_000)
        sim = Simulation(ctrl, sc, den, first_seed)
        sim.run(duration, 0.1)
        waits[ctrl.name] = sim.metrics.wait_times
        if isinstance(ctrl, TableDrivenAgent):
            ctrl.trace_frame().to_csv(paths["trace"], index=False)
    fig = plot_wait_distribution(waits)
    fig.savefig(paths["waits"], dpi=130)
    plt.close(fig)
    return paths
