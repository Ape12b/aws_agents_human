from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


CATALOG_DIR = Path(__file__).resolve().parent.parent / "catalogs"


@lru_cache(maxsize=None)
def load_catalog(filename: str) -> Any:
    with (CATALOG_DIR / filename).open(encoding="utf-8") as catalog_file:
        return json.load(catalog_file)

