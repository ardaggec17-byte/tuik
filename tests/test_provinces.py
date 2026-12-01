import pytest

import tuik
from tuik.errors import ProvinceNotFoundError, TuikResponseError
from tuik.provinces import canonical_from_tuik, resolve_province, resolve_provinces


def test_provinces_table():
    df = tuik.provinces()
    assert len(df) == 81 and list(df.columns) == [
        "code",
        "name",
        "name_upper",
        "nuts1",
        "nuts2",
        "nuts3",
    ]
    assert df.code.tolist() == list(range(1, 82))
    assert df.set_index("code").loc[6, "name"] == "Ankara"


def test_provinces_returns_copy():
    df = tuik.provinces()
    df.loc[0, "name"] = "X"
    assert tuik.provinces().loc[0, "name"] != "X"


def test_provinces_integrity():
    df = tuik.provinces()
    assert df.code.is_unique and df.name.is_unique and df.name_upper.is_unique
    assert df.nuts3.is_unique
    assert all(r.nuts3.startswith(r.nuts2) and r.nuts2.startswith(r.nuts1) for r in df.itertuples())
    by = df.set_index("name")
    for name, nuts3 in [
        ("Ankara", "TR510"),
        ("İstanbul", "TR100"),
        ("İzmir", "TR310"),
        ("Adana", "TR621"),
        ("Van", "TRB21"),
    ]:
        assert by.loc[name, "nuts3"] == nuts3
    assert by.loc["Iğdır", "name_upper"] == "IĞDIR"
    assert by.loc["Afyonkarahisar", "name_upper"] == "AFYONKARAHİSAR"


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
