"""Monotonic stopwatch, independent of Tk and wall-clock changes."""

import time


class Stopwatch:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.state = "idle"
        self.accumulated = 0.0
        self.started_at = None

    @property
    def elapsed(self) -> float:
        if self.state == "running":
            return self.accumulated + self.clock() - self.started_at
        return self.accumulated

    def start(self):
        if self.state not in ("idle", "stopped"):
            return
        self.accumulated = 0.0
        self.started_at = self.clock()
        self.state = "running"

    def pause(self):
        if self.state != "running":
            return
        self.accumulated = self.elapsed
        self.started_at = None
        self.state = "paused"

    def resume(self):
        if self.state != "paused":
            return
        self.started_at = self.clock()
        self.state = "running"

    def stop(self) -> float:
        if self.state in ("running", "paused"):
            self.accumulated = self.elapsed
            self.started_at = None
            self.state = "stopped"
        return self.accumulated

    def reset(self):
        self.accumulated = 0.0
        self.started_at = None
        self.state = "idle"


def format_elapsed(seconds: float) -> str:
    hours, remainder = divmod(int(seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def rounded_minutes(seconds: float) -> int:
    return int(seconds + 30) // 60
