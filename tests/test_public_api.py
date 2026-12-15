import tuik


def test_all_exact() -> None:
    assert tuik.__all__ == [
        "migration",
        "population",
        "population_by_age",
        "provinces",
        "cite",
        "clear_cache",
        "__version__",
        "TuikError",
        "TuikConnectionError",
        "TuikResponseError",
        "ProvinceNotFoundError",
        "TuikDataWarning",
        "datasets",
        "dataset",
        "births",
        "deaths",
        "marriages",
        "divorces",
        "migration_summary",
        "international_migration",
        "migration_reasons",
        "population_indicators",
        "age_dependency",
        "households",
        "marital_status",
        "foreign_population",
        "baby_names",
        "common_names",
        "common_surnames",
        "province_shapes",
        "inflation",
        "unemployment",
        "TuikAuthError",
        "get",
        "search",
        "education",
        "sdmx_table",
        "sdmx_info",
        "update_catalog",
        "quality",
        "revisions",
        "download",
    ]


def test_errors_are_the_same_classes() -> None:
    from tuik import errors

    for name in ("TuikError", "TuikConnectionError", "TuikResponseError"):
        assert getattr(tuik, name) is getattr(errors, name)
    assert tuik.ProvinceNotFoundError is errors.ProvinceNotFoundError
    assert tuik.TuikDataWarning is errors.TuikDataWarning
    assert tuik.TuikAuthError is errors.TuikAuthError


def test_all_names_resolve() -> None:
    for name in tuik.__all__:
        assert hasattr(tuik, name)


def test_clear_cache_empties_cache(tmp_cache) -> None:  # type: ignore[no-untyped-def]
    (tmp_cache / "x.json").write_text("{}", encoding="utf-8")
    tuik.clear_cache()
    assert not list(tmp_cache.glob("*.json"))


_NOT_DATA = {
    "cite",
    "clear_cache",
    "datasets",
    "dataset",
    "search",
    "get",
    "sdmx_info",
    "update_catalog",
    "quality",
    "revisions",
    "download",
    "__version__",
}


def test_data_functions_have_entry() -> None:
    for name in tuik.__all__:
        obj = getattr(tuik, name)
        if name in _NOT_DATA or isinstance(obj, type):
            continue
        assert hasattr(obj, "__tuik_entry__"), f"{name} lacks @data_function"
