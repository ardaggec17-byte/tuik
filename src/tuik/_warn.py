"""Warnings that point at the user's code, not at tuik internals."""

from __future__ import annotations

import sys
import warnings


def _internal(module: object) -> bool:
    return isinstance(module, str) and (module == "tuik" or module.startswith("tuik."))


def warn(message: str, category: type[Warning]) -> None:
    """Issue ``message`` attributed to the first stack frame outside the tuik package."""
    frame = sys._getframe(1)
    level = 2  # stacklevel of ``frame`` as seen from warnings.warn below
    while frame.f_back is not None and _internal(frame.f_globals.get("__name__")):
        frame = frame.f_back
        level += 1
    warnings.warn(message, category, stacklevel=level)
