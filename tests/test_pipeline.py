"""Regression tests for the observation model, likelihoods and data handling."""
import sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import paths  # noqa: E402,F401
import fitting  # noqa: E402
from degrade import LifeTable  # noqa: E402
from fitting import fit_mle, study_loglik  # noqa: E402
from mortality_models import (MortalityModel, expected_max, loglik_max_only,  # noqa: E402
                              mortality_targets, observed_density, observed_distribution)
from phase4_experiments import life_table  # noqa: E402

AGES = np.linspace(1e-4, 60, 6001)
WEIB = MortalityModel('weibull', [10.0, 2.0])


@pytest.mark.parametrize('name', ['Suricata_suricatta', 'Cervus_elaphus',
                                  'Loxodonta_africana', 'Urocitellus_armatus'])
def test_life_table_truth_matches_its_own_samples(name):
    lt = life_table(name)
    x = lt.sample_deaths(400_000, np.random.default_rng(0))
    t = lt.targets()
    tol = 0.01 * lt.Amax
    assert abs(np.median(x) - t['median']) < tol
    assert abs(np.quantile(x, 0.9) - t['q90']) < tol
    assert abs(np.quantile(x, 0.95) - t['q95']) < tol
    assert abs(x.mean() - t['mean_age']) < tol
    assert abs(x.reshape(-1, 50).max(1).mean() - t['E_M50']) < tol


@pytest.mark.parametrize('r', [-0.05, 0.0, 0.05])
def test_standing_crop_sampler_matches_stated_density(r):
    lt = life_table('Cervus_elaphus')
    x = lt.sample_standing(400_000, np.random.default_rng(1), r)
    a = np.linspace(0, lt.Amax, 20001)
    w = np.interp(a, lt.edges, np.append(lt.lx, 0)) * np.exp(-r * a)
    assert abs(x.mean() - np.trapezoid(a * w, a) / np.trapezoid(w, a)) < 0.05


def test_every_life_table_is_usable():
    species = pd.read_csv(paths.DATA_PROCESSED / 'malddaba_populations.csv').species
    assert len(species) == 45
    for name in species:
        lt = life_table(name)
        assert np.all(lt.death_pdf >= 0) and np.isfinite(list(lt.targets().values())).all()


def test_uniform_life_table_quantiles():
    t = LifeTable(np.arange(10), np.linspace(1, 0.1, 10)).targets()
    assert t['median'] == pytest.approx(5) and t['q90'] == pytest.approx(9)


def test_weibull_closed_forms():
    t = mortality_targets(WEIB, AGES)
    assert t['median'] == pytest.approx(10 * np.log(2) ** 0.5, abs=0.02)
    assert t['q90'] == pytest.approx(10 * np.log(10) ** 0.5, abs=0.02)


def test_growth_shifts_standing_crop_not_deaths():
    young = observed_density(WEIB, AGES, 'catastrophic', 0.1)
    old = observed_density(WEIB, AGES, 'catastrophic', -0.1)
    mean = lambda g: np.trapezoid(AGES * g, AGES)
    assert mean(young) < mean(old)


def test_maximum_density_and_expectation():
    g, G = observed_distribution(WEIB, AGES)
    dens = np.exp([loglik_max_only(g, AGES, m, 20, G) for m in AGES[1:]])
    assert np.trapezoid(dens, AGES[1:]) == pytest.approx(1, abs=1e-3)
    assert np.trapezoid(AGES[1:] * dens, AGES[1:]) == pytest.approx(
        expected_max(G, AGES, 20), abs=0.01)
    x = np.interp(np.random.default_rng(2).random((40_000, 20)), G, AGES)
    assert x.max(1).mean() == pytest.approx(expected_max(G, AGES, 20), abs=0.05)


def test_grouped_equals_interval_likelihood():
    g, G = observed_distribution(WEIB, AGES)
    grouped = [{'type': 'grouped', 'edges': [0, 5, 10, 40], 'counts': [2, 1, 3]}]
    ivs = [(0, 5)] * 2 + [(5, 10)] + [(10, 40)] * 3
    assert study_loglik(g, AGES, grouped, G) == pytest.approx(
        study_loglik(g, AGES, [{'type': 'ages', 'intervals': ivs}], G))


@pytest.mark.parametrize('study', [
    {'type': 'grouped', 'edges': [0, 1, 2], 'counts': [1, 2, 3]},
    {'type': 'grouped', 'edges': [0, 50, 70, 80], 'counts': [1, 0, 1]},
    {'type': 'ages', 'intervals': [(70, 71)]},
    {'type': 'max_only', 'm': 90, 'n': 5}])
def test_malformed_input_is_rejected(study):
    with pytest.raises(ValueError):
        fit_mle('weibull', AGES, [study], n_starts=1)


def test_albertosaurus_bins():
    lx = pd.read_csv(paths.DATA_PROCESSED / 'albertosaurus_griebeler2021_lx.csv').lx_per_1000
    counts = np.round(-np.diff(lx) / 1000 * 22)
    assert counts.sum() == 22 and counts.size == lx.size - 1


def test_psittacosaurus_individuals():
    d = pd.read_csv(paths.DATA_PROCESSED / 'psittacosaurus_zhao2013_specimens.csv')
    assert len(d) == 18 and d.specimen.is_unique
    assert (d.age_lo == 10).sum() == 1
    assert (d[d.age_years_reported == '<1'].age_lo == 0).all()


def test_classes_penalise_underestimates():
    src = (paths.SCRIPTS / 'phase4_classify.py').read_text()
    ns = {'np': np}
    exec(src[src.index('def cls('):src.index('for t in [')], ns)
    row = dict(fail_freq=0.0, x_bias=-10.0, x_relbias=-0.9, x_rmse_rel=0.9)
    assert ns['cls'](row, 'x') == 'D'


@pytest.mark.parametrize('lam,k', [(1.74, 0.46), (5.0, 0.7), (10.0, 2.0)])
def test_diverging_density_at_birth_is_integrated_exactly(lam, k):
    ages = np.linspace(1e-4, 45, 5000)
    m = MortalityModel('weibull', [lam, k])
    G = observed_distribution(m, ages)[1]
    top = 1 - m.S(45.0)
    assert G == pytest.approx((1 - m.S(ages)) / top, abs=1e-12)
    want = lam * (-np.log(1 - 0.5 * top)) ** (1 / k)
    assert mortality_targets(m, ages)['median'] == pytest.approx(want, abs=1e-3)


def test_first_age_class_keeps_all_of_its_mass():
    ages = np.linspace(1e-4, 45, 5000)
    m = MortalityModel('weibull', [1.74, 0.46])
    g, G = observed_distribution(m, ages)
    want = (1 - m.S(1.0)) / (1 - m.S(45.0))
    for st in ({'type': 'ages', 'intervals': [(0.0, 1.0)]},
               {'type': 'grouped', 'edges': [0.0, 1.0], 'counts': [1]}):
        assert np.exp(study_loglik(g, ages, [st], G)) == pytest.approx(want, rel=1e-4)


def _fake_optimiser(monkeypatch, results):
    """Replace the optimiser by a fixed sequence of (x, fun, success)."""
    calls = iter(results)

    def fake(fun, x, **kw):
        z, f, ok = next(calls)
        return SimpleNamespace(x=np.asarray(z, float), fun=f, success=ok,
                               status=0 if ok else 2, message='finished' if ok else 'limit reached')
    monkeypatch.setattr(fitting, 'minimize', fake)


STUDY = [{'type': 'ages', 'intervals': [(3.0, 3.0), (8.0, 8.0), (12.0, 12.0)]}]


def test_exhausted_optimiser_is_not_converged(monkeypatch):
    monkeypatch.setitem(fitting.NM_OPTIONS, 'maxiter', 2)
    m, info = fitting.fit_mle('weibull', AGES, STUDY, n_starts=2)
    assert m is not None and not info['converged']
    assert info['status'] == 'nonconverged' and info['n_retries'] == fitting.MAX_RETRIES
    with pytest.raises(RuntimeError):
        fitting.fit_converged('weibull', AGES, STUDY, n_starts=2)


def test_better_unfinished_point_is_retried_not_replaced(monkeypatch):
    _fake_optimiser(monkeypatch, [([2, 1], 10.0, True), ([2, 0], 9.0, False), ([2, 0], 8.9, True)])
    _, info = fitting.fit_mle('weibull', AGES, STUDY, n_starts=2)
    assert info['status'] == 'retry_recovered' and info['nll'] == 8.9 and info['n_retries'] == 1


@pytest.mark.parametrize('x, f', [([2, np.nan], 5.0), ([2, 1], 1e10), ([2, 1], np.nan), ([40, 1], 5.0)])
def test_invalid_points_are_never_accepted(monkeypatch, x, f):
    _fake_optimiser(monkeypatch, [(x, f, True)] * 5)
    m, info = fitting.fit_mle('weibull', AGES, STUDY, n_starts=2)
    assert m is None and info['status'] == 'invalid' and not info['converged']


def test_phase4_counts_unconverged_model_as_failure(monkeypatch):
    import phase4_experiments as p4
    model = MortalityModel('weibull', [10.0, 2.0])
    info = dict.fromkeys(fitting.FIT_LOG, 0) | {'converged': False, 'status': 'nonconverged'}
    monkeypatch.setattr(p4, 'fit_mle', lambda *a, **k: (model, info))
    monkeypatch.setattr(p4, 'life_table', lambda s: LifeTable(np.arange(10), np.linspace(1, 0.1, 10)))
    row = p4.run_cell('x', 10, 'exact', 'constant', 'all', 'attritional', 0.0, 0, 'naive')
    assert row['fail'] and row['status'] == 'nonconverged' and 'median' not in row


def test_checksum_mismatch_and_missing_file_stop_the_run(tmp_path, monkeypatch):
    import provenance
    monkeypatch.setattr(provenance, 'ROOT', tmp_path)
    row = dict(path='a.bin', sha256='0' * 64, official_url='https://example.org')
    with pytest.raises(SystemExit, match='missing'):
        provenance.verify(row)
    (tmp_path / 'a.bin').write_bytes(b'altered')
    with pytest.raises(SystemExit, match='differs'):
        provenance.verify(row)


def test_ledger_covers_every_input_and_keeps_restricted_data_out_of_the_bundle():
    from provenance import ledger
    from prepare_data import BUILD
    rows = {r['path']: r for r in ledger()}
    assert {f'data/processed/{n}' for n in BUILD} <= set(rows)
    for r in rows.values():
        assert all(r[k] for k in r if k not in ('lineage', 'notes')), r['path']
        assert r['in_reviewer_bundle'] == 'no' or r['redistribution'].startswith('permitted'), r['path']
