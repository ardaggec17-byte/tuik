"""The names promised in docs/en/stability.md are still there.

If a test here fails because you added something, add it to ``api_contract.json``.
If it fails because you renamed or removed something, that has to wait for a new
major version; see CONTRIBUTING.md.
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import Any

import tuik
from tuik.registry import registry, resolve

CONTRACT: dict[str, Any] = json.loads(
    (Path(__file__).parent / "api_contract.json").read_text(encoding="utf-8")
)


def _arguments(func: Any) -> list[str]:
    return sorted(inspect.signature(func).parameters)


def test_public_names() -> None:
    assert sorted(tuik.__all__) == sorted([*CONTRACT["functions"], *CONTRACT["other_names"]])


def test_arguments_of_functions() -> None:
    now = {name: _arguments(getattr(tuik, name)) for name in CONTRACT["functions"]}
    assert now == {name: sorted(args) for name, args in CONTRACT["functions"].items()}


def test_dataset_ids_and_their_arguments() -> None:
    now = {name: _arguments(resolve(name)) for name in registry()["id"]}
    assert now == {name: sorted(args) for name, args in CONTRACT["datasets"].items()}


def test_source_in_attrs(fake_nip: object) -> None:
    assert set(CONTRACT["attrs"]) <= set(tuik.births().attrs)


def test_fixed_columns_and_environment_variables_are_the_documented_ones() -> None:
    root = Path(__file__).resolve().parent.parent
    for lang in ("tr", "en"):
        page = (root / "docs" / lang / "stability.md").read_text(encoding="utf-8")
        for key in ("sdmx_columns", "environment", "attrs"):
            for name in CONTRACT[key]:
                assert f"`{name}`" in page, (lang, name)
