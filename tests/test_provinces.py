import pandas as pd
import pytest

import tuik
from tuik.errors import ProvinceNotFoundError, TuikResponseError
from tuik.provinces import canonical_from_tuik, resolve_province, resolve_provinces


def test_provinces_table():
    df = tuik.provinces()
    assert len(df) == 81 and list(df.columns) == [
        "province_code",
        "province",
        "province_upper",
        "nuts1",
        "nuts2",
        "nuts3",
    ]
    assert df.province_code.tolist() == list(range(1, 82))
    assert df.set_index("province_code").loc[6, "province"] == "Ankara"


def test_provinces_returns_copy():
    df = tuik.provinces()
    df.loc[0, "province"] = "X"
    assert tuik.provinces().loc[0, "province"] != "X"


def test_provinces_integrity():
    df = tuik.provinces()
    assert df.province_code.is_unique and df.province.is_unique and df.province_upper.is_unique
    assert df.nuts3.is_unique
    assert all(r.nuts3.startswith(r.nuts2) and r.nuts2.startswith(r.nuts1) for r in df.itertuples())
    by = df.set_index("province")
    for name, nuts3 in [
        ("Ankara", "TR510"),
        ("İstanbul", "TR100"),
        ("İzmir", "TR310"),
        ("Adana", "TR621"),
        ("Van", "TRB21"),
    ]:
        assert by.loc[name, "nuts3"] == nuts3
    assert by.loc["Iğdır", "province_upper"] == "IĞDIR"
    assert by.loc["Afyonkarahisar", "province_upper"] == "AFYONKARAHİSAR"


def test_provinces_merges_with_every_province_table():
    # with a column called "name", a merge with baby_names matched provinces to babies
    df = tuik.provinces()
    names = pd.DataFrame(
        {"province_code": pd.array([6], "Int64"), "province": ["Ankara"], "name": ["Asel"]}
    )
    assert df.merge(names)[["province", "name", "nuts3"]].values.tolist() == [
        ["Ankara", "Asel", "TR510"]
    ]


@pytest.mark.parametrize(
    "v", ["İstanbul", "istanbul", "ISTANBUL", "Istanbul", "ıstanbul", 34, "34"]
)
def test_resolve_istanbul(v):
    assert resolve_province(v) == 34


@pytest.mark.parametrize(
    "v,code",
    [
        ("izmir", 35),
        ("İZMİR", 35),
        ("IĞDIR", 76),
        ("igdir", 76),
        ("06", 6),
        (6, 6),
        ("afyon karahisar", 3),
        ("Elâzığ", 23),
    ],
)
def test_resolve_misc(v, code):
    assert resolve_province(v) == code


def test_unknown_suggests():
    with pytest.raises(ProvinceNotFoundError, match="Did you mean: Ankara"):
        resolve_province("Ankra")
    with pytest.raises(ProvinceNotFoundError):
        resolve_province(82)


def test_resolve_many():
    assert resolve_provinces(["Ankara", 34]) == [6, 34]
    assert resolve_provinces(None) is None
    assert resolve_provinces("Ankara") == [6]
    assert resolve_provinces(34) == [34]


def test_canonical_from_tuik():
    assert canonical_from_tuik("AFYONKARAHİSAR") == (3, "Afyonkarahisar")
    assert canonical_from_tuik("ELAZIĞ  (ELAZİZ)") == (23, "Elazığ")
    assert canonical_from_tuik("İÇEL (İÇEL ve MERSİN)") == (33, "Mersin")
    assert canonical_from_tuik("BAYAZIT") == (None, "Bayazıt")
    with pytest.raises(TuikResponseError):
        canonical_from_tuik("ATLANTİS")


def test_resolve_numpy_integer():
    import numpy as np

    assert resolve_province(np.int64(34)) == 34
    assert type(resolve_province(np.int64(34))) is int
    assert resolve_provinces(np.int64(6)) == [6]
    assert resolve_provinces(np.array([6, 34])) == [6, 34]


@pytest.mark.parametrize("v", [6.0, None, b"06", 6.5])
def test_resolve_rejects_other_types(v):
    with pytest.raises(TypeError, match="plate code"):
        resolve_province(v)


def test_resolve_rejects_bool():
    with pytest.raises(ProvinceNotFoundError):
        resolve_province(True)


@pytest.mark.parametrize("v", ["²", "٣", "①"])
def test_resolve_non_ascii_digits(v):
    with pytest.raises(ProvinceNotFoundError):
        resolve_province(v)


@pytest.mark.parametrize(
    ("alias", "code"),
    [
        ("Afyon", 3),
        ("Antep", 27),
        ("Urfa", 63),
        ("Maraş", 46),
        ("K.Maraş", 46),
        ("K. Maraş", 46),
        ("İçel", 33),
        ("Elaziz", 23),
        ("afyon", 3),
        ("URFA", 63),
        ("k.maraş", 46),
    ],
)
def test_alias_resolves(alias, code):
    assert resolve_province(alias) == code


def test_alias_suggestion():
    with pytest.raises(ProvinceNotFoundError, match="Afyonkarahisar"):
        resolve_province("Afyo")


def test_alias_keys_do_not_shadow_names():
    mod = __import__("tuik.provinces", fromlist=["x"])
    names = {mod._key(n) for n in mod._NAME_BY_CODE.values()} | {
        mod._key(n) for n in mod._TABLE["name_upper"]
    }
    assert mod._ALIASES
    assert not names & set(mod._ALIASES)


def test_alias_does_not_change_canonical_from_tuik():
    with pytest.raises(TuikResponseError):
        canonical_from_tuik("Antep")
