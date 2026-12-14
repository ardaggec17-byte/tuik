"""A one-line download progress indicator on stderr, without extra dependencies."""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from typing import TextIO

__all__ = ["Progress"]


def _interactive(stream: TextIO) -> bool:
    isatty = getattr(stream, "isatty", None)
    return bool(isatty and isatty()) or "ipykernel" in sys.modules


class Progress:
    """Shows ``<label>: 48.2 MB (37%)`` once a download has taken ``delay`` seconds.

    Silent when the stream is not a terminal or notebook (logs, CI), and for
    downloads that finish quickly.
    """

    def __init__(
        self,
        label: str,
        total: int | None,
        *,
        stream: TextIO | None = None,
        delay: float = 2.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._label = label
        self._total = total if total and total > 0 else None
        self._stream = stream if stream is not None else sys.stderr
        self._clock = clock
        self._start = clock()
        self._delay = delay
        self._done = 0
        self._shown = False
        self._on = _interactive(self._stream)

    def _line(self) -> str:
        text = f"\r{self._label}: {self._done / 1_000_000:.1f} MB"
        if self._total:
            text += f" ({min(100, round(100 * self._done / self._total))}%)"
        return text

    def update(self, nbytes: int) -> None:
        self._done += nbytes
        if self._on and self._clock() - self._start >= self._delay:
            self._stream.write(self._line())
            self._stream.flush()
            self._shown = True

    def close(self) -> None:
        if self._shown:
            self._stream.write(self._line() + " done\n")
            self._stream.flush()
