"""Download the source files listed as `fetched` in data/raw/provenance.csv and verify
the SHA-256 of every input. Existing files are never overwritten.

The two CC0 Dryad files are supplied in data/raw/dryad.
"""
import urllib.request
import zipfile
from paths import DATA_RAW, ROOT
from provenance import ledger, verify


def main():
    for row in (r for r in ledger() if r['role'] == 'input'):
        path = ROOT / row['path']
        if row['method'] == 'fetched' and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(row['official_url'], headers={'User-Agent': 'Mozilla/5.0'})
            path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        verify(row)
        print(row['path'], 'verified')
    rdata = DATA_RAW / 'malddaba/life_table_data/malddaba_life_table.Rdata'
    if not rdata.exists():
        with zipfile.ZipFile(DATA_RAW / 'malddaba/life_table_data.zip') as z:
            member = next(m for m in z.namelist() if m.endswith('malddaba_life_table.Rdata'))
            rdata.parent.mkdir(parents=True, exist_ok=True)
            rdata.write_bytes(z.read(member))


if __name__ == '__main__':
    main()
