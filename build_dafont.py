"""Build the offline lookup from the public NikiTricky DaFont metadata snapshot."""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen
from zipfile import ZipFile, is_zipfile

URL = "https://www.kaggle.com/api/v1/datasets/download/nikitricky/dafont/fonts.csv"
HASH = "329b5cdcd16d987c4bb1700d90bfee52ab7bdb040935912164e21947a06f6ffe"


def build(data):
    if is_zipfile(io.BytesIO(data)):
        with ZipFile(io.BytesIO(data)) as archive:
            with archive.open("fonts.csv") as file:
                data = file.read(8_000_000)
    if hashlib.sha256(data).hexdigest() != HASH:
        raise ValueError("Unexpected DaFont metadata snapshot. Check the upstream version.")
    records = []
    for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        name, slug = row["Font Name"].strip(), row["Download ID"].strip()
        if (name and name.isprintable() and len(name) <= 120
                and re.fullmatch(r"[a-zA-Z0-9_-]{1,140}", slug)):
            records.append((name, slug))
    Path("dafont-index.json").write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    print(len(records), "DaFont names indexed")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        build(Path(sys.argv[1]).read_bytes())
    else:
        with urlopen(URL, timeout=100) as response:
            build(response.read(9_000_000))
