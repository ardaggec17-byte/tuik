import pytest

from tuik._text import parse_tr_int, title_tr, tr_fold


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
