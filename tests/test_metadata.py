from importlib.metadata import metadata


def test_classifiers_and_urls() -> None:
    meta = metadata("tuik")
    classifiers = set(meta.get_all("Classifier") or [])
    for c in (
        "Programming Language :: Python :: 3 :: Only",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Operating System :: OS Independent",
        "Intended Audience :: Science/Research",
        "Topic :: Scientific/Engineering :: Information Analysis",
        "Natural Language :: English",
        "Natural Language :: Turkish",
    ):
        assert c in classifiers
    urls = {
        u.split(",", 1)[0].strip().lower(): u.split(",", 1)[1].strip()
        for u in meta.get_all("Project-URL") or []
    }
    base = "https://github.com/ardaggec17-byte/tuik"
    assert urls["homepage"] == base and urls["source"] == base
    assert urls["issues"] == base + "/issues"
    # PEP 639: the SPDX License-Expression replaces license classifiers
    assert meta["License-Expression"] == "MIT"
    assert not any(c.startswith("License ::") for c in classifiers)


def test_keywords() -> None:
    raw = metadata("tuik")["Keywords"] or ""
    keywords = {k.strip() for k in raw.split(",")}
    for k in ("tuik", "turkstat", "turkey", "türkiye", "population", "migration", "pandas"):
        assert k in keywords
