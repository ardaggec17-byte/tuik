import pytest

from tuik._text import parse_tr_float, parse_tr_int, title_tr, tr_fold


@pytest.mark.parametrize(
    "a,b",
    [
        ("İstanbul", "istanbul"),
        ("ISTANBUL", "istanbul"),
        ("ıstanbul", "istanbul"),
        ("IĞDIR", "igdir"),
        ("Iğdır", "igdir"),
        ("ŞANLIURFA  (URFA)", "sanliurfa (urfa)"),
    ],
)
def test_tr_fold(a: str, b: str) -> None:
    assert tr_fold(a) == b


@pytest.mark.parametrize(
    "a,b",
    [
        ("AFYONKARAHİSAR", "Afyonkarahisar"),
        ("İZMİR", "İzmir"),
        ("IĞDIR", "Iğdır"),
        ("KAHRAMANMARAŞ", "Kahramanmaraş"),
        ("ÇANAKKALE", "Çanakkale"),
        ("iğdır bayazıt", "İğdır Bayazıt"),
    ],
)
def test_title_tr(a: str, b: str) -> None:
    assert title_tr(a) == b


def test_parse_tr_int() -> None:
    assert parse_tr_int("2.283.609") == 2283609
    assert parse_tr_int("0") == 0
    assert parse_tr_int(" 617.821 ") == 617821
    for bad in ["", "-", "2,5", "abc"]:
        with pytest.raises(ValueError):
            parse_tr_int(bad)


def test_tr_fold_circumflex_and_nfd() -> None:
    import unicodedata

    assert tr_fold("Elâzığ") == "elazig"
    assert tr_fold(unicodedata.normalize("NFD", "İstanbul")) == "istanbul"


@pytest.mark.parametrize("s,v", [("-6.279", -6279), ("-48", -48), ("0", 0)])
def test_parse_tr_int_signed(s, v):
    assert parse_tr_int(s) == v


@pytest.mark.parametrize("s", ["--1", "-", "-.5", "- 5"])
def test_parse_tr_int_signed_rejects(s):
    with pytest.raises(ValueError):
        parse_tr_int(s)


@pytest.mark.parametrize(
    "s,v",
    [
        ("7,8", 7.8),
        ("-2,7", -2.7),
        ("1.234,5", 1234.5),
        ("112", 112.0),
        ("4,97327492862422", 4.97327492862422),
        ("0,9", 0.9),
        (" 28,5 ", 28.5),
    ],
)
def test_parse_tr_float(s, v):
    assert parse_tr_float(s) == v


@pytest.mark.parametrize("s", ["", "-", "1,2,3", "1.23", "1.234.5", "abc", "1,", ",5", "--1"])
def test_parse_tr_float_rejects(s):
    with pytest.raises(ValueError):
        parse_tr_float(s)
