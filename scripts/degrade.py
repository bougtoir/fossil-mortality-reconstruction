"""Fossilization operators: turn a perfect extant life table into a sparse,
biased, coarsely-reported fossil-like sample."""
import numpy as np
from mortality_models import Q_FAMILIES


class LifeTable:
    """Empirical latent mortality from a malddaba life table.

    lx[i] is survivorship to age[i]; deaths in [edges[i], edges[i+1]) are
    spread uniformly within the interval, so S(a) is linear between edges.
    Intervals are one year except where the source table is finer.
    """
    def __init__(self, age, lx):
        self.age = np.asarray(age, float)
        # one source table has a survival estimate of 1.0035, so lx rises by 0.001
        self.lx = np.minimum.accumulate(np.asarray(lx, float))
        d = -np.diff(self.lx, append=0.0)      # last interval: all remaining die
        self.death_pdf = d / d.sum()           # prob mass of death in each interval
        steps = np.diff(self.age)
        self.width = np.append(steps, steps[-1])
        self.Amax = float(self.age[-1] + self.width[-1])
        self.edges = np.append(self.age, self.Amax)

    def sample_deaths(self, n, rng):
        i = rng.choice(self.age.size, size=n, p=self.death_pdf)
        return self.age[i] + self.width[i] * rng.random(n)

    def sample_standing(self, n, rng, r=0.0):
        """Ages from the standing-crop density proportional to S(a) e^{-ra}."""
        grid = np.linspace(0.0, self.Amax, 20001)
        w = np.interp(grid, self.edges, np.append(self.lx, 0.0)) * np.exp(-r * grid)
        cdf = np.concatenate([[0.0], np.cumsum((w[:-1] + w[1:]) / 2)])
        return np.interp(rng.random(n), cdf / cdf[-1], grid)

    def targets(self):
        # F[i] = P(T < edges[i]), linear between edges
        F = np.concatenate([[0.0], np.cumsum(self.death_pdf)])
        F[-1] = 1.0
        quantile = lambda p: float(np.interp(p, F, self.edges))
        mean = float(np.sum(self.death_pdf * (self.age + self.width / 2)))
        grid = np.linspace(0.0, self.Amax, 20001)
        Fg = np.interp(grid, self.edges, F)
        e50 = float(np.trapezoid(1.0 - Fg ** 50, grid))
        return dict(median=quantile(0.5), q90=quantile(0.9), q95=quantile(0.95),
                    mean_age=mean, E_M50=e50)


# -- preservation q scenarios (params scaled to each species' lifespan) ------
def q_params(q_name, Amax):
    """Return (q_family, q_kw) for a scenario, scaled to species support."""
    return {
        'constant':  ('constant', {}),
        'juv_moderate': ('juvenile_deficit', {'q_adult': 1.0, 'age_full': 0.20 * Amax}),
        'juv_severe':   ('juvenile_deficit', {'q_adult': 1.0, 'age_full': 0.35 * Amax}),
        'monotone_logistic': ('logistic', {'qmax': 1.0, 'a50': 0.15 * Amax, 's': 0.05 * Amax}),
        'nonmonotone': ('nonmonotone', {'q_max': 1.0, 'a_pk': 0.45 * Amax, 'w': 0.30 * Amax}),
    }[q_name]

Q_SCENARIOS = {k: None for k in
               ('constant', 'juv_moderate', 'juv_severe', 'monotone_logistic', 'nonmonotone')}


def simulate_study(lt: LifeTable, n, rng, assemblage='attritional', r=0.0,
                   q_name='constant', resolution='exact',
                   reporting='all', amax_q=None):
    """Return a studies list for fitting.py, plus the kept raw ages."""
    # 1) draw ages from the assemblage process (oversample to allow rejection)
    pool = 5 * n
    ages_true = (lt.sample_deaths(pool, rng) if assemblage == 'attritional'
                 else lt.sample_standing(pool, rng, r))
    # 2) preservation/recovery rejection sampling
    qf, qkw = q_params(q_name, lt.Amax)
    qv = Q_FAMILIES[qf](ages_true, **qkw)
    keep = rng.random(pool) < qv
    a = ages_true[keep][:n]
    n_eff = a.size

    # 3) age-measurement resolution → intervals (lo, hi)
    def to_int(x, res):
        if res == 'exact':
            return (x, x)
        if res == 'rounded':
            return (np.floor(x), np.floor(x) + 1.0)
        if res == 'interval2':
            lo = 2.0 * np.floor(x / 2.0)
            return (lo, lo + 2.0)
        if res == 'noisy':
            lo, hi = sorted((max(0.0, x * np.exp(rng.normal(0, 0.10))),
                             max(0.0, x * np.exp(rng.normal(0, 0.10)))))
            return (lo, hi)
        raise ValueError(res)

    if reporting == 'all':
        ivs = [to_int(x, resolution) for x in a]
        return [{'type': 'ages', 'intervals': ivs}], a
    if reporting == 'grouped':
        edges = np.arange(0.0, lt.Amax + 2.0, 2.0)
        cnt, _ = np.histogram(a, bins=edges)
        return [{'type': 'grouped', 'edges': edges, 'counts': cnt}], a
    if reporting == 'max_only':
        m = float(np.max([to_int(x, resolution)[1] for x in a])) if n_eff else np.nan
        return [{'type': 'max_only', 'm': m, 'n': n_eff}], a
    if reporting == 'mixed':
        # n-1 individuals reported, plus a literature maximum from an
        # independent sample of n_lit specimens (no double counting)
        ivs = [to_int(x, resolution) for x in a[:-1]]
        n_lit = 30
        a2 = (lt.sample_deaths(n_lit, rng) if assemblage == 'attritional'
              else lt.sample_standing(n_lit, rng, r))
        m = float(a2.max())
        return [{'type': 'ages', 'intervals': ivs},
                {'type': 'max_only', 'm': m, 'n': n_lit}], a
    raise ValueError(reporting)
