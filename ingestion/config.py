"""Settings and folders for reading pages: raw PDFs in, parsed text and tables out."""

from __future__ import annotations

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("INGEST_DATA_DIR", Path(__file__).resolve().parent / "data"))  # git-ignored
BRONZE_DIR = DATA_DIR / "raw"          # raw PDFs, keyed by content hash
SILVER_DIR = DATA_DIR / "parsed"       # extracted text, tables and images as JSON
CATALOG_PATH = DATA_DIR / "catalog.json"

# find_tables takes about 1.3 s a page, so the expensive work is capped.
MAX_PAGES = int(os.environ.get("INGEST_MAX_PAGES", "24"))          # pages parsed per doc; 0 = all
TABLE_SCAN_MAX_PAGES = int(os.environ.get("INGEST_TABLE_MAX_PAGES", "10"))  # tables live early in papers
