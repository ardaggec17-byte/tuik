"""Build the documentation site, Turkish and English, into ``site/tuik``.

Run ``python scripts/build_docs.py``; look at it with
``python -m http.server -d site`` and http://localhost:8000/tuik/.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site" / "tuik"
# The theme keeps the reader on the same page when they change the language only
# if neither language's address is inside the other's, so the root just forwards.
FORWARD = """<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>tuik</title>
<link rel="canonical" href="https://ardaggec17-byte.github.io/tuik/tr/">
<script>
location.replace(/^tr/i.test(navigator.language) ? "tr/" : "en/");
</script>
</head>
<body>
<p><a href="tr/">Türkçe</a> | <a href="en/">English</a></p>
</body>
</html>
"""


def main() -> None:
    shutil.rmtree(ROOT / "site", ignore_errors=True)
    for config in ("mkdocs.yml", "mkdocs.en.yml"):
        command = ["zensical", "build", "--clean", "--strict", "-f", config]
        subprocess.run(command, cwd=ROOT, check=True)
    (SITE / "index.html").write_text(FORWARD, encoding="utf-8")
    shutil.copy(SITE / "tr" / "404.html", SITE / "404.html")


if __name__ == "__main__":
    main()
