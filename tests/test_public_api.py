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
