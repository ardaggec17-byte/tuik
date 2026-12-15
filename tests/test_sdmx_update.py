"""Tests for ``tuik.update_catalog()`` and the script that refreshes the bundled list."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
import pytest

import tuik
from tuik import _cache, _sdmx, _sdmx_catalog
from tuik._sdmx_catalog import flow, sdmx_catalog
from tuik.errors import TuikConnectionError, TuikResponseError

ROOT = Path(__file__).resolve().parent.parent
MSG = "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message"
STR = "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure"
COM = "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common"
KNOWN = "DF_TARMSAL_ALET"


def _names(tr: str, en: str) -> str:
    return (
        f'<c:Name xml:lang="tr">{escape(tr)}</c:Name><c:Name xml:lang="en">{escape(en)}</c:Name>'
        '<c:Description xml:lang="tr">uzun açıklama</c:Description>'
    )


def _message(body: str) -> str:
    return (
        f'<?xml version="1.0"?><m:Structure xmlns:m="{MSG}" xmlns:s="{STR}" xmlns:c="{COM}">'
        f"<m:Structures>{body}</m:Structures></m:Structure>"
    )


class FakeLists:
    """TÜİK's table list: the bundled one, plus or minus what a test changes."""

    def __init__(self) -> None:
        self.rows = sdmx_catalog()[
            ["id", "version", "dsd", "dsd_version", "title_tr", "title_en"]
        ].to_dict("records")
        self.dsds = {"DSD_YENI": ("Zaman Kullanım Veri Yapısı Tanımı (DSD)", "Time use DSD")}
        self.calls: list[str] = []
        self.fail: Exception | None = None

    def add(self, **row: str) -> None:
        base = {
            "id": "DF_YENI",
            "version": "1.0",
            "dsd": "DSD_YENI",
            "dsd_version": "1.0",
            "title_tr": "Yeni tablo",
            "title_en": "New table",
        }
        self.rows.append({**base, **row})

    def change(self, flow_id: str, **row: str) -> None:
        next(r for r in self.rows if r["id"] == flow_id).update(row)

    def fetch_dataflows(self) -> str:
        self.calls.append("flows")
        if self.fail is not None:
            raise self.fail
        return _message(
            "<s:Dataflows>"
            + "".join(
                f'<s:Dataflow id="{r["id"]}" agencyID="TR" version="{r["version"]}">'
                f"{_names(r['title_tr'], r['title_en'])}<s:Structure>"
                f'<Ref id="{r["dsd"]}" version="{r["dsd_version"]}" /></s:Structure></s:Dataflow>'
                for r in self.rows
            )
            + "</s:Dataflows>"
        )

    def fetch_structure_names(self) -> str:
        self.calls.append("dsds")
        return _message(
            "<s:DataStructures>"
            + "".join(
                f'<s:DataStructure id="{i}" agencyID="TR" version="1.0">{_names(*n)}</s:DataStructure>'
                for i, n in self.dsds.items()
            )
            + "</s:DataStructures>"
        )


@pytest.fixture
def lists(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> FakeLists:
    f = FakeLists()
    monkeypatch.setattr(_sdmx, "_CLIENT", f)
    return f


def test_no_change_is_empty(lists: FakeLists, capsys: pytest.CaptureFixture[str]) -> None:
    before = sdmx_catalog()
    changes = tuik.update_catalog()
    assert list(changes.columns) == ["id", "change", "title_tr", "title_en", "detail"]
    assert changes.empty
    assert "up to date" in capsys.readouterr().out
    pd.testing.assert_frame_equal(sdmx_catalog(), before)


def test_new_removed_and_updated(lists: FakeLists, capsys: pytest.CaptureFixture[str]) -> None:
    lists.add()
    lists.rows = [r for r in lists.rows if r["id"] != "DF_UGOC_T8"]
    lists.change(KNOWN, version="1.2")
    changes = tuik.update_catalog().set_index("id")
    assert dict(changes["change"]) == {
        "DF_YENI": "new",
        "DF_UGOC_T8": "removed",
        KNOWN: "updated",
    }
    assert changes.loc[KNOWN, "detail"] == "version 1.1 → 1.2"
    assert "1 new, 1 removed, 1 updated" in capsys.readouterr().out
    row = flow("df_yeni")
    assert (row["topic_tr"], row["title_en"]) == ("Zaman Kullanım", "New table")
    assert row["frequency"] == "" and not row["no_data"] and not row["large"]
    assert flow(KNOWN)["version"] == "1.2"
    assert flow(KNOWN)["frequency"] == "annual"  # not in TÜİK's list: kept
    with pytest.raises(ValueError, match="Unknown SDMX table"):
        flow("DF_UGOC_T8")
    assert tuik.update_catalog().empty  # compared with the list in use


def test_search_finds_new_table(lists: FakeLists) -> None:
    def ids() -> set[str]:
        found = tuik.search("yeni tablo", as_frame=True)
        assert found is not None
        return set(found["id"])

    assert "DF_YENI" not in ids()
    lists.add()
    tuik.update_catalog()
    assert "DF_YENI" in ids()
    tuik.clear_cache()
    assert "DF_YENI" not in ids()


def test_new_version_of_an_empty_table_may_have_data(lists: FakeLists) -> None:
    assert flow("DF_UGOC_T1")["no_data"]
    lists.change("DF_UGOC_T1", version="1.2")
    tuik.update_catalog()
    assert not flow("DF_UGOC_T1")["no_data"]


def test_topic_that_is_a_number(lists: FakeLists) -> None:
    # TÜİK fills some Turkish structure names with a version number
    known = flow(KNOWN)
    lists.dsds = {known["dsd"]: ("1.1", "Other"), "DSD_YENI": ("1.0", "Time use")}
    lists.add()
    tuik.update_catalog()
    assert flow(KNOWN)["topic_tr"] == known["topic_tr"]
    assert flow("DF_YENI")["topic_tr"] == "Time use"


def test_list_from_another_version_is_ignored(
    lists: FakeLists, monkeypatch: pytest.MonkeyPatch
) -> None:
    lists.add()
    tuik.update_catalog()
    monkeypatch.setattr(_sdmx_catalog, "__version__", "99.0")
    with pytest.raises(ValueError, match="Unknown SDMX table"):
        flow("DF_YENI")


def test_short_or_broken_list_is_refused(lists: FakeLists) -> None:
    lists.rows = lists.rows[:100]
    with pytest.raises(TuikResponseError, match="100 tables"):
        tuik.update_catalog()
    lists.rows = []
    with pytest.raises(TuikResponseError):
        tuik.update_catalog()
    assert len(sdmx_catalog()) == len(FakeLists().rows)


def test_offline_keeps_the_list(lists: FakeLists) -> None:
    lists.add()
    tuik.update_catalog()
    lists.fail = TuikConnectionError("down")
    with pytest.raises(TuikConnectionError):
        tuik.update_catalog()
    assert flow("DF_YENI")["id"] == "DF_YENI"


def test_damaged_cached_list_falls_back(lists: FakeLists) -> None:
    from datetime import datetime, timezone

    _cache.write(_sdmx_catalog.CACHE_KEY, "{not json", datetime.now(timezone.utc))
    assert flow(KNOWN)["version"] == "1.1"


def test_doctype_refused() -> None:
    with pytest.raises(TuikResponseError, match="DOCTYPE"):
        _sdmx_catalog.parse_flows('<!DOCTYPE x [<!ENTITY e "b">]><x/>', "u")


def test_unknown_id_mentions_update() -> None:
    with pytest.raises(ValueError, match=r"tuik\.update_catalog\(\)"):
        flow("DF_TUFE_SDMX_TT0")


def test_missing_table_mentions_update(lists: FakeLists, monkeypatch: pytest.MonkeyPatch) -> None:
    def gone(*a: object, **k: object) -> str:
        raise _sdmx.NotFound("HTTP 404 from u")

    monkeypatch.setattr(lists, "fetch_data", gone, raising=False)
    with pytest.raises(TuikResponseError, match=r"404.*tuik\.update_catalog\(\)"):
        tuik.sdmx_table(KNOWN)


# --- scripts/update_sdmx_catalog.py -------------------------------------------------

_spec = importlib.util.spec_from_file_location(
    "update_sdmx_catalog", ROOT / "scripts" / "update_sdmx_catalog.py"
)
assert _spec is not None and _spec.loader is not None
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)


def test_script_check_prints_markdown_and_writes_nothing(
    lists: FakeLists,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(script, "OUT", tmp_path / "out.csv")
    lists.add(title_tr="A | B")
    script.main(["--check"])
    out = capsys.readouterr().out
    assert "1 new" in out and "| new | `DF_YENI` | A \\| B |" in out
    assert not (tmp_path / "out.csv").exists()
    lists.rows.pop()
    script.main(["--check"])
    assert capsys.readouterr().out == ""


def test_script_writes_csv_with_frequency(
    lists: FakeLists, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    out = tmp_path / "out.csv"
    monkeypatch.setattr(script, "OUT", out)
    lists.add()

    def available(dataflow: str, version: str, *, refresh: bool = False) -> object:
        if dataflow == "DF_YENI":
            return {"FREQ": ["A", "Q"]}, None
        raise TuikConnectionError("HTTP 500")

    monkeypatch.setattr(script, "available", available)
    script.main([])
    table = pd.read_csv(out, dtype=str, keep_default_na=False).set_index("id")
    assert table.loc["DF_YENI", "frequency"] == "mixed"
    assert table.loc["DF_UGOC_T8", "no_data"] == "True"
    assert list(table.reset_index().columns) == list(sdmx_catalog().columns)
