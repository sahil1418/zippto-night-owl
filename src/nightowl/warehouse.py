"""Fetch the source archive, verify it, and build the cleaned tables in memory."""
import hashlib
import urllib.request
import zipfile

import duckdb

from .config import DATA_SHA256, DATA_URL, RAW, SQL


def fetch():
    """Download the original archive once and refuse anything but the audited release."""
    if (RAW / "orders.csv").exists():
        return
    RAW.mkdir(parents=True, exist_ok=True)
    archive = RAW.parent / "source.zip"
    urllib.request.urlretrieve(DATA_URL, archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != DATA_SHA256:
        raise ValueError(f"Source archive changed: expected {DATA_SHA256}, got {digest}")
    with zipfile.ZipFile(archive) as z:
        z.extractall(RAW)


def connect(raw=RAW):
    db = duckdb.connect()
    db.execute((SQL / "model.sql").read_text(encoding="utf-8").replace("${RAW}", str(raw).replace("\\", "/")))
    return db


def answers(db):
    """Run sql/answers.sql and return [(number, title, sql, dataframe)]."""
    out = []
    for block in (SQL / "answers.sql").read_text(encoding="utf-8").split(";"):
        if not block.strip():
            continue
        head, sql = block.strip().split("\n", 1)
        num, title = head.lstrip("- ").split(" | ", 1)
        out.append((int(num), title, sql.strip() + ";", db.sql(sql).df()))
    return out
