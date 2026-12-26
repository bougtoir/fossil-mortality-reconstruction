"""Phase 1 — derive data/processed/*.csv from the archived source files.

Sources (see data/raw/provenance.csv for URLs, access dates and checksums):
  Woodward et al. 2015  Dryad 10.5061/dryad.7vf45, Supplementary Table 1
  Zhao et al. 2013      Supplementary Table S1 (18 individuals with an age)
  Newham et al. 2020    Supplementary Data (MOESM5), three observers
  Griebeler 2021        Dryad 10.5061/dryad.5mkkwh765, README (Albertosaurus lx)
  Ronget et al. 2026    malddaba life tables
Run with --check to compare with the existing files without writing.
"""
import paths  # noqa: F401 — resolves project root from script location, creates output dirs
import io, re, sys, warnings
import numpy as np
import pandas as pd
from paths import DATA_RAW, DATA_PROCESSED
from provenance import ledger, verify


def maiasaura():
    import docx
    doc = docx.Document(DATA_RAW / 'dryad/woodward_2015_Supplementary_Figures_and_Tables.docx')
    rows = [[c.text.strip() for c in r.cells] for r in doc.tables[0].rows[2:]]
    return pd.DataFrame(rows, columns=[
        'specimen', 'tibia_length_cm', 'min_diaphyseal_circumference_cm',
        'calc_femur_length_cm', 'lag_count', 'lags_within_efs'])


def psittacosaurus():
    from pypdf import PdfReader
    text = '\n'.join(p.extract_text() for p in
                     PdfReader(DATA_RAW / 'nature/zhao_2013_supinfo.pdf').pages)
    text = text[text.index('Supplementary Tables'):text.index('Supplementary Table S1.')]
    rows = []
    for m in re.finditer(r'((?:IVPP|ELDM) V[\d.]+)([^\n]*?)(<1|\d+)\s*$', text, re.M):
        name, age = m.group(1), m.group(3)
        base = name.split(' V')[1].split('.')[0]
        cluster = f'V{base}_cluster' if base in ('16902', '1037', '1038', '14341') else 'isolated'
        lo = 0 if age == '<1' else int(age)
        rows.append((name, cluster, age, lo, lo + 1))
    return pd.DataFrame(rows, columns=['specimen', 'cluster', 'age_years_reported',
                                       'age_lo', 'age_hi'])


def mammaliaforms():
    d = pd.read_excel(DATA_RAW / 'nature/newham_2020_MOESM5.xlsx').iloc[:, :5]
    d.columns = ['taxon', 'specimen', 'observer1', 'observer2', 'observer3']
    d['specimen'] = d['specimen'].astype(str).str.split().str.join(' ')
    return d.dropna(subset=['taxon']).reset_index(drop=True)


def albertosaurus():
    text = (DATA_RAW / 'dryad/griebeler_README.txt').read_text(errors='replace')
    block = text[text.index('Albertosaurus'):]
    vec = lambda name: [int(v) for v in re.search(
        name + r'\s*<-\s*c\(([^)]*)\)', block).group(1).split(',')]
    return pd.DataFrame({'age_years': vec('empirical_x'),
                         'lx_per_1000': vec('empirical_lx')})


def _malddaba_list():
    import rdata
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        return rdata.read_rda(
            DATA_RAW / 'malddaba/life_table_data/malddaba_life_table.Rdata')['result_list']


def malddaba_populations():
    rows = []
    for p in _malddaba_list():
        m, u = p['demographic_metric'].iloc[0], p['data_used'].iloc[0]
        rows.append(dict(species=str(p['species']['Species'].iloc[0]),
                         r=m['r'], R0=m['R0'], Tc=m['Tc'], AFR=m['AFR'],
                         age_interval=u['Age_interval'],
                         survival_modelled=str(u['Survival_modeled']),
                         survival_censored=str(u['Censored_survival']),
                         survival_extended=str(u['Extended_survival'])))
    return pd.DataFrame(rows)


def malddaba():
    tables = []
    for p in _malddaba_list():
        t = p['life_table'].copy()
        t['species'] = str(p['species']['Species'].iloc[0])
        tables.append(t)
    return pd.concat(tables, ignore_index=True)


BUILD = {'maiasaura_woodward2015_tibiae.csv': maiasaura,
         'psittacosaurus_zhao2013_specimens.csv': psittacosaurus,
         'newham2020_cementum_counts.csv': mammaliaforms,
         'albertosaurus_griebeler2021_lx.csv': albertosaurus,
         'malddaba_life_tables.csv': malddaba,
         'malddaba_populations.csv': malddaba_populations}

if __name__ == '__main__':
    check = '--check' in sys.argv
    bad = 0
    for name, fn in BUILD.items():
        new = pd.read_csv(io.StringIO(fn().to_csv(index=False)))
        if check:
            old = pd.read_csv(DATA_PROCESSED / name)
            same = list(old.columns) == list(new.columns) and len(old) == len(new)
            if same:
                for c in old:
                    a, b = pd.to_numeric(old[c], errors='coerce'), pd.to_numeric(new[c], errors='coerce')
                    same &= (np.allclose(a, b, equal_nan=True) if a.notna().any()
                             else (old[c].fillna('') == new[c].fillna('')).all())
            print(name, len(new), 'matches' if same else 'DIFFERS'); bad += not same
        else:
            new.to_csv(DATA_PROCESSED / name, index=False, lineterminator='\n')
            verify(next(r for r in ledger() if r['path'] == f'data/processed/{name}'))
            print(name, len(new), 'written and verified')
    sys.exit(bool(bad))
