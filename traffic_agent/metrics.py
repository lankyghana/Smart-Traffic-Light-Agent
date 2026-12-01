"""Performance evaluation.

Metric definitions
------------------
* **Vehicles processed** - vehicles whose front crossed the stop line.
* **Waiting time** - time a vehicle spends stopped (speed < 4 px/s) before
  the stop line, plus any time it spent queued off-screen.
* **Average / maximum waiting time** - over processed vehicles.
* **Average queue length** - time-weighted mean of the number of stopped
  vehicles summed over all four approaches.
* **Vehicles per minute** - processed / elapsed minutes.
* **Congestion time** - simulated time during which at least one approach
  had >= ``CONGESTION_QUEUE_THRESHOLD`` vehicles queued.
"""

from __future__ import annotations

from typing import Iterable, Mapping

import pandas as pd

from . import config


class PerformanceTracker:
    def __init__(self, label: str = "") -> None:
        self.label = label
        self.reset()

    def reset(self) -> None:
        self.elapsed = 0.0
        self.processed = 0
        self.wait_times: list[float] = []
        self.processed_by_dir = {d: 0 for d in config.DIRECTIONS}
        self._queue_area = 0.0
        self._queue_area_by_dir = {d: 0.0 for d in config.DIRECTIONS}
        self.congestion_time = 0.0
        self.current_queue = {d: 0 for d in config.DIRECTIONS}
        self._samples: list[dict] = []
        self._next_sample = 0.0

    # -------------------------------------------------------------- recording
    def record_crossings(self, vehicles: Iterable) -> None:
        for v in vehicles:
            self.processed += 1
            self.processed_by_dir[v.direction] += 1
            self.wait_times.append(float(v.wait_time))

    def record_step(self, time: float, dt: float, queued: Mapping[str, int], phase: str = "") -> None:
        self.elapsed += dt
        total = 0
        for d in config.DIRECTIONS:
            q = int(queued[d])
            total += q
            self._queue_area_by_dir[d] += q * dt
        self._queue_area += total * dt
        self.current_queue = dict(queued)
        if max(queued.values()) >= config.CONGESTION_QUEUE_THRESHOLD:
            self.congestion_time += dt
        if time + 1e-9 >= self._next_sample:
            self._samples.append({
                "time": round(time, 3),
                **{f"queue_{d}": int(queued[d]) for d in config.DIRECTIONS},
                "total_queue": total,
                "processed": self.processed,
                "avg_wait": self.avg_wait,
                "phase": phase,
            })
            self._next_sample += config.TIMESERIES_SAMPLE_INTERVAL

    # ---------------------------------------------------------------- metrics
    @property
    def avg_wait(self) -> float:
        return sum(self.wait_times) / len(self.wait_times) if self.wait_times else 0.0

    @property
    def max_wait(self) -> float:
        return max(self.wait_times) if self.wait_times else 0.0

    @property
    def avg_queue(self) -> float:
        return self._queue_area / self.elapsed if self.elapsed > 0 else 0.0

    def avg_queue_by_dir(self) -> dict[str, float]:
        if self.elapsed <= 0:
            return {d: 0.0 for d in config.DIRECTIONS}
        return {d: a / self.elapsed for d, a in self._queue_area_by_dir.items()}

    @property
    def throughput_per_min(self) -> float:
        return self.processed / (self.elapsed / 60.0) if self.elapsed > 0 else 0.0

    @property
    def congestion_share(self) -> float:
        return self.congestion_time / self.elapsed if self.elapsed > 0 else 0.0

    def summary(self) -> dict:
        return {
            "controller": self.label,
            "sim_time_s": round(self.elapsed, 2),
            "vehicles_processed": self.processed,
            "avg_wait_s": round(self.avg_wait, 2),
            "max_wait_s": round(self.max_wait, 2),
            "avg_queue_len": round(self.avg_queue, 2),
            "vehicles_per_min": round(self.throughput_per_min, 2),
            "congestion_time_s": round(self.congestion_time, 2),
        }

    # ------------------------------------------------------------- dataframes
    def timeseries_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self._samples)

    def wait_frame(self) -> pd.DataFrame:
        return pd.DataFrame({"wait_s": self.wait_times})

    @property
    def samples(self) -> list[dict]:
        return self._samples
