# Fossil mortality reconstruction: reproducing the results

Tested with Python 3.10 on Linux. One command regenerates the processed data, tables and figures:

```bash
python3 -m venv env && . env/bin/activate
pip install -r requirements.txt
./run_all.sh
```

On two processor cores the run takes about 45 minutes, most of it in `phase4_experiments.py` and `phase6b_bayes.py`. Output directories are created automatically. All random draws use fixed seeds.

## Steps

| Script | Purpose |
|---|---|
| `fetch_data.py` | Downloads three source files and checks the SHA-256 of all five inputs against `data/raw/provenance.csv` |
| `prepare_data.py` | Extracts the published ages and life tables to `data/processed` and checks their SHA-256 (`--check` compares without writing) |
| `phase3_identifiability.py` | Examples of confounding |
| `phase4_experiments.py`, `phase4_classify.py` | Degraded mammal life tables and recoverability classes |
| `phase5_maximum.py` | The oldest specimen as a function of sample size |
| `phase6_fossil.py` | Fits to the five fossil taxa |
| `phase6b_bayes.py` | Posterior distributions for *Maiasaura* |
| `phase7_sensitivity.py` | Sensitivity of the *Maiasaura* estimates |
| `make_figures_palaeontology.py` | Figures 1-7 (600 dpi TIFF and preview PNG) |

The run stops if a checksum differs. It also stops if a fit reported on its own does not converge; in the mammal experiments such fits are counted as failures. The rule is in `docs/palaeontology/CONVERGENCE_RULE.md`.

`expected_tables` holds the results behind the manuscript, for comparison only. No script reads it. `MANIFEST.sha256` lists every supplied file.

The article text and the scripts that build the Word documents are not included.

## Licence

The MIT licence in `LICENSE` applies only to the analysis code and tests: `scripts`, `tests` and `run_all.sh`. It does not cover data, result tables or publications. Third-party material keeps the terms given in `data/raw/provenance.csv`.

## Source data

`data/raw/provenance.csv` gives the address, retrieval date, checksum, licence, licence evidence and derivation of every source and derived file. `UNKNOWN` means that no statement was found.

| Source | Licence found | Handling |
|---|---|---|
| Woodward et al. 2015, Dryad 10.5061/dryad.7vf45 | CC0 1.0 | source file and extracted ages supplied, because Dryad file links need a browser or an account token |
| Griebeler 2021, Dryad 10.5061/dryad.5mkkwh765 | CC0 1.0 | as above |
| Newham et al. 2020, supplementary data 10.1038/s41467-020-18898-4 | CC BY 4.0 | downloaded; extracted counts supplied, with columns renamed |
| Zhao et al. 2013, supplementary information 10.1038/ncomms3079 | all rights reserved | downloaded; neither the file nor the extracted ages are supplied |
| malddaba life tables (Ronget et al. 2026) 10.1111/1365-2656.70276 | none found | downloaded; neither the file nor the converted tables are supplied |

If an automatic download fails, open the address in the ledger in a browser and save the file at the path given there; the checksum confirms the version. If malddaba is updated or withdrawn, the mammal experiments cannot be rerun from the supplied files alone; `expected_tables` keeps their results.
