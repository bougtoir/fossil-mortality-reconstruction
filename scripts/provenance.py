"""Read data/raw/provenance.csv and check files against it."""
import csv
import hashlib
import sys
from paths import ROOT

LEDGER = ROOT / 'data' / 'raw' / 'provenance.csv'


def ledger():
    with open(LEDGER, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def verify(row):
    """Stop the run if the file is missing or is not the version analysed."""
    path = ROOT / row['path']
    if not path.exists():
        sys.exit(f"{row['path']} is missing. Obtain it from {row['official_url']}")
    found = hashlib.sha256(path.read_bytes()).hexdigest()
    if found != row['sha256']:
        sys.exit(f"{row['path']}: SHA-256 {found} differs from {row['sha256']} in the "
                 f"provenance ledger. Source: {row['official_url']}")
