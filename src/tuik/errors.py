"""Exception and warning types raised by tuik."""

__all__ = [
    "ProvinceNotFoundError",
    "TuikConnectionError",
    "TuikDataWarning",
    "TuikError",
    "TuikResponseError",
]


class TuikError(Exception):
    """Base class for all errors raised by tuik."""


class TuikConnectionError(TuikError):
    """The TÜİK service could not be reached (network failure, timeout, HTTP error)."""


class TuikResponseError(TuikError):
    """The TÜİK service responded, but the response structure was not as expected."""


class ProvinceNotFoundError(TuikError, ValueError):
    """A province name or code could not be resolved to a known province."""


class TuikDataWarning(UserWarning):
    """The returned data is structurally valid but numerically inconsistent."""
