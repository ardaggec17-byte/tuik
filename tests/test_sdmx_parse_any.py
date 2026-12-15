"""Tests for ``tuik._sdmx.parse_any`` (any period form, observation attributes)."""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from tuik._sdmx import parse_any
from tuik.errors import TuikResponseError

DATA = Path(__file__).parent / "fixtures" / "sdmx_data"
URL = "https://example.test/data"
HEAD = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<message:GenericData xmlns:message="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message"'
    ' xmlns:generic="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/data/generic">'
    "<message:DataSet>"
)
TAIL = "</message:DataSet></message:GenericData>"


def _series(*obs: str, key: str = '<generic:Value id="REF_AREA" value="TR" />') -> str:
    return (
        f"<generic:Series><generic:SeriesKey>{key}</generic:SeriesKey>"
        + "".join(obs)
        + "</generic:Series>"
    )


def _obs(period: str, value: str | None = "1", attrs: str = "") -> str:
    v = "" if value is None else f'<generic:ObsValue value="{value}" />'
    a = f"<generic:Attributes>{attrs}</generic:Attributes>" if attrs else ""
    return f'<generic:Obs><generic:ObsDimension id="TIME_PERIOD" value="{period}" />{v}{a}</generic:Obs>'


def test_annual_periods() -> None:
    series = parse_any((DATA / "annual.xml").read_text(encoding="utf-8"), URL)
    assert series
    key, obs = series[0]
    assert key["REF_AREA"] == "TR" and key["FREQ"] == "A"
    periods = [p for p, _, _ in obs]
    assert "2014" in periods
    assert all(len(p) == 4 for _, o in series for p, _, _ in o)
    assert all(isinstance(v, float) for _, o in series for _, v, _ in o)


def test_quarterly_periods() -> None:
    series = parse_any((DATA / "quarterly.xml").read_text(encoding="utf-8"), URL)
    assert len(series) == 21
    periods = {p for _, o in series for p, _, _ in o}
    assert "2021-Q1" in periods
    assert all(p[4:6] == "-Q" for p in periods)


def test_monthly_periods() -> None:
    series = parse_any(HEAD + _series(_obs("2024-01"), _obs("2024-12")) + TAIL, URL)
    assert [p for p, _, _ in series[0][1]] == ["2024-01", "2024-12"]


def test_missing_values_are_nan() -> None:
    xml = HEAD + _series(
        _obs("2020", "NaN"), _obs("2021", ""), _obs("2022", "-"), _obs("2023", None)
    )
    series = parse_any(xml + TAIL, URL)
    assert all(math.isnan(v) for _, v, _ in series[0][1])


def test_obs_attributes_kept() -> None:
    attrs = '<generic:Value id="OBS_STATUS" value="P" />'
    series = parse_any(HEAD + _series(_obs("2020", "5.5", attrs)) + TAIL, URL)
    assert series[0][1] == [("2020", 5.5, {"OBS_STATUS": "P"})]
    real = parse_any((DATA / "annual.xml").read_text(encoding="utf-8"), URL)
    assert real[0][1][0][2].get("CONF_STATUS") == "F"


def test_rejects_doctype_and_wrong_root() -> None:
    with pytest.raises(TuikResponseError, match="DOCTYPE"):
        parse_any('<!DOCTYPE x [<!ENTITY a "b">]><x/>', URL)
    with pytest.raises(TuikResponseError, match="SDMX-ML 2.1 data message"):
        parse_any("<x/>", URL)
    with pytest.raises(TuikResponseError, match="no series"):
        parse_any(HEAD + TAIL, URL)


def test_bad_period_and_value_raise() -> None:
    with pytest.raises(TuikResponseError, match="TIME_PERIOD"):
        parse_any(HEAD + _series(_obs("2024-13")) + TAIL, URL)
    with pytest.raises(TuikResponseError, match="not a number"):
        parse_any(HEAD + _series(_obs("2024", "abc")) + TAIL, URL)


def test_duplicate_period_with_two_values_raises() -> None:
    with pytest.raises(TuikResponseError, match="twice"):
        parse_any(HEAD + _series(_obs("2024", "1"), _obs("2024", "2")) + TAIL, URL)


def test_duplicate_period_keeps_the_observation_with_a_value() -> None:
    # DF_UHTI_* tables: a confidential observation without a value, then the value.
    conf = '<generic:Value id="CONF_STATUS" value="{}" />'
    xml = _series(
        _obs("2023", "5"),
        _obs("2024", None, conf.format("C")),
        _obs("2024", "29.4", conf.format("F")),
        _obs("2025", "7", conf.format("F")),
        _obs("2025", "NaN", conf.format("C")),
    )
    ((_, obs),) = parse_any(HEAD + xml + TAIL, URL)
    assert obs == [
        ("2023", 5.0, {}),
        ("2024", 29.4, {"CONF_STATUS": "F"}),
        ("2025", 7.0, {"CONF_STATUS": "F"}),
    ]


def test_duplicate_period_with_equal_values_is_kept_once() -> None:
    ((_, obs),) = parse_any(HEAD + _series(_obs("2024"), _obs("2024")) + TAIL, URL)
    assert obs == [("2024", 1.0, {})]


# --- the compact (structure-specific) form of the same message -----------------------

_MSG = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message}"
_GEN = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/data/generic}"


def compact(generic: str) -> str:
    """Rewrite a Generic message the way TÜİK writes it in the structure-specific format."""
    root = ET.Element(_MSG + "StructureSpecificData")
    data = ET.SubElement(root, _MSG + "DataSet")
    for s in ET.fromstring(generic).iter(_GEN + "Series"):
        key = {v.get("id", ""): v.get("value", "") for v in s.iterfind(f"{_GEN}SeriesKey/*")}
        series = ET.SubElement(data, "Series", {**key, "ONDALIK": "1"})  # a series attribute
        for o in s.iter(_GEN + "Obs"):
            cells = {"TIME_PERIOD": o.find(_GEN + "ObsDimension").get("value")}  # type: ignore[union-attr]
            value = o.find(_GEN + "ObsValue")
            if value is not None:
                cells["OBS_VALUE"] = value.get("value")
            cells |= {v.get("id"): v.get("value") for v in o.iterfind(f"{_GEN}Attributes/*")}
            ET.SubElement(series, "Obs", cells)  # type: ignore[arg-type]
    return ET.tostring(root, encoding="unicode")


@pytest.mark.parametrize(
    "path",
    [*sorted(DATA.glob("*.xml")), *sorted((DATA.parent / "sdmx_regression").glob("*.data.xml"))],
    ids=lambda p: p.name,
)
def test_compact_form_gives_the_same_series(path: Path) -> None:
    xml = path.read_text(encoding="utf-8")
    want = parse_any(xml, URL)
    got = parse_any(compact(xml), URL, dims={k for key, _ in want for k in key})
    assert repr(got) == repr(want)  # repr: nan equals nan


def test_compact_form_is_checked_like_the_generic_one() -> None:
    def xml(obs: str) -> str:
        ns = _MSG.strip("{}")
        return (
            f'<m:StructureSpecificData xmlns:m="{ns}"><m:DataSet><Series FREQ="A">{obs}'
            "</Series></m:DataSet></m:StructureSpecificData>"
        )

    with pytest.raises(TuikResponseError, match="not a known period"):
        parse_any(xml('<Obs OBS_VALUE="1"/>'), URL)
    with pytest.raises(TuikResponseError, match="appears twice"):
        parse_any(
            xml('<Obs TIME_PERIOD="2024" OBS_VALUE="1"/><Obs TIME_PERIOD="2024" OBS_VALUE="2"/>'),
            URL,
        )
    ((_, obs),) = parse_any(xml('<Obs TIME_PERIOD="2024" OBS_STATUS="C"/>'), URL)
    assert math.isnan(obs[0][1]) and obs[0][2] == {"OBS_STATUS": "C"}
