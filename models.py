"""
models.py
Small shared helpers: sparkline rendering + alert record type.
"""

from dataclasses import dataclass
from datetime import datetime

SPARK_CHARS = "▁▂▃▄▅▆▇█"


def sparkline(values: list[float]) -> str:
    """Render a list of numbers as a unicode sparkline string."""
    if not values:
        return ""
    lo, hi = min(values), max(values)
    if hi == lo:
        # flat line -> mid-height bars
        return SPARK_CHARS[len(SPARK_CHARS) // 2] * len(values)

    span = hi - lo
    bars = []
    for v in values:
        idx = int((v - lo) / span * (len(SPARK_CHARS) - 1))
        bars.append(SPARK_CHARS[idx])
    return "".join(bars)


@dataclass
class Alert:
    time: str
    message: str

    @classmethod
    def now(cls, message: str) -> "Alert":
        return cls(time=datetime.now().strftime("%H:%M:%S"), message=message)

    def render(self) -> str:
        return f"{self.time}  ⚠ {self.message}"
