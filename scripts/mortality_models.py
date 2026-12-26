"""Mortality models, observation processes, and likelihoods for fossil
age-at-death reconstruction.

Latent model: age at death T ~ F with hazard mu(t), survival S(t), density f(t).
Assemblage formation:
  attritional   : base density d(a) = f(a)            (deaths)
  catastrophic  : base density n(a) ∝ S(a) exp(-r a)  (standing crop / living)
Observation   : q_j(a) = P(preserved/recovered/measurable | age a, study j)
  observed g_j(a) ∝ base_j(a) * q_j(a)
Report types  : exact ages | interval ages | lower bounds | grouped counts |
                maximum-only (order statistic of observed dist)
"""
import numpy as np
from scipy.special import gammainc, gamma

# ---------------------------------------------------------------- hazards

def hazard_weibull(t, lam, k):
    t = np.maximum(np.asarray(t, dtype=float), 1e-9)
    return (k / lam) * (t / lam) ** (k - 1)

def cumhaz_weibull(t, lam, k):
    return (t / lam) ** k

def hazard_gompertz_makeham(t, a, b, c):
    return c + a * np.exp(b * t)

def cumhaz_gompertz_makeham(t, a, b, c):
    return c * t + (a / b) * (np.exp(b * t) - 1.0)

def hazard_siler(t, a1, b1, a2, a3, b3):
    return a1 * np.exp(-b1 * t) + a2 + a3 * np.exp(b3 * t)

def cumhaz_siler(t, a1, b1, a2, a3, b3):
    return (a1 / b1) * (1.0 - np.exp(-b1 * t)) + a2 * t + (a3 / b3) * (np.exp(b3 * t) - 1.0)

def hazard_piecewise(t, edges, rates):
    """edges: (nbins+1,) bin boundaries incl. 0; rates: (nbins,) constant hazard per bin."""
    idx = np.clip(np.searchsorted(edges, t, side='right') - 1, 0, len(rates) - 1)
    return np.asarray(rates)[idx]

def cumhaz_piecewise(t, edges, rates):
    edges = np.asarray(edges); rates = np.asarray(rates)
    widths = np.diff(edges)
    cum = np.concatenate([[0.0], np.cumsum(rates * widths)])
    idx = np.clip(np.searchsorted(edges, t, side='right') - 1, 0, len(rates) - 1)
    return cum[idx] + rates[idx] * (np.asarray(t) - edges[idx])

HAZARDS = {
    'weibull': (hazard_weibull, cumhaz_weibull),
    'gompertz_makeham': (hazard_gompertz_makeham, cumhaz_gompertz_makeham),
    'siler': (hazard_siler, cumhaz_siler),
    'piecewise': (hazard_piecewise, cumhaz_piecewise),
}


class MortalityModel:
    """Hazard-parameterized latent mortality distribution."""

    def __init__(self, family, params, piecewise_edges=None):
        self.family = family
        self.params = tuple(np.atleast_1d(params))
        self.edges = piecewise_edges
        if family == 'piecewise':
            assert piecewise_edges is not None
            self._h = lambda t: hazard_piecewise(t, piecewise_edges, self.params)
            self._H = lambda t: cumhaz_piecewise(t, piecewise_edges, self.params)
        else:
            h, H = HAZARDS[family]
            self._h = lambda t: h(t, *self.params)
            self._H = lambda t: H(t, *self.params)

    def hazard(self, t):
        return self._h(np.asarray(t, dtype=float))

    def cumhaz(self, t):
        return self._H(np.asarray(t, dtype=float))

    def S(self, t):
        return np.exp(-self.cumhaz(t))

    def f(self, t):
        return self.hazard(t) * self.S(t)


def _base_masses(model, ages, assemblage, r):
    """Density at each age and the mass of [0, a_0], [a_0, a_1], ...

    Death masses are exact survivorship differences. A trapezoid rule on f(a)
    fails when f diverges at age 0 (e.g. Weibull with k < 1).
    """
    S = model.S(ages)
    if assemblage == 'attritional':
        return model.f(ages), np.concatenate([[1.0 - S[0]], S[:-1] - S[1:]])
    w = S * np.exp(-r * ages)
    first = (1.0 + w[0]) / 2.0 * ages[0]
    return w, np.concatenate([[first], (w[:-1] + w[1:]) / 2.0 * np.diff(ages)])


# ------------------------------------------------------- observation q(a)

def q_constant(ages, p=1.0):
    return np.full_like(ages, p, dtype=float)

def q_logistic(ages, qmax, a50, s):
    """Monotone increasing detectability: qmax * logistic((a - a50)/s)."""
    z = (ages - a50) / np.maximum(s, 1e-6)
    return qmax / (1.0 + np.exp(-z))

def q_juvenile_deficit(ages, q_adult, age_full, ramp='linear'):
    """q(a) = q_adult for a >= age_full; ramped-up detection below."""
    q = np.full_like(ages, q_adult, dtype=float)
    young = ages < age_full
    if ramp == 'linear':
        q[young] = q_adult * ages[young] / age_full
    elif ramp == 'quadratic':
        q[young] = q_adult * (ages[young] / age_full) ** 2
    return q

def q_saturating(ages, qmax, rate):
    return qmax * (1.0 - np.exp(-rate * ages))

Q_FAMILIES = {
    'constant': lambda a, **kw: q_constant(a, **kw),
    'logistic': lambda a, **kw: q_logistic(a, **kw),
    'juvenile_deficit': lambda a, **kw: q_juvenile_deficit(a, **kw),
    'juvenile_deficit_sq': lambda a, **kw: q_juvenile_deficit(a, ramp='quadratic', **kw),
    'saturating': lambda a, **kw: q_saturating(a, **kw),
    'nonmonotone': lambda a, q_max=1.0, a_pk=2.0, w=1.0, **kw: q_max * np.exp(-((a - a_pk) / w) ** 2),
}


def observed_distribution(model, ages, assemblage='attritional', r=0.0,
                          q_family='constant', q_kw=None):
    """Observed density g and distribution function G, conditional on the grid
    range [0, ages[-1]]."""
    base, mass = _base_masses(model, ages, assemblage, r)
    q = Q_FAMILIES[q_family](ages, **(q_kw or {}))
    mass = mass * np.concatenate([[q[0]], (q[:-1] + q[1:]) / 2.0])
    tot = mass.sum()
    if not np.isfinite(tot) or tot <= 0:
        return np.full_like(ages, np.nan), np.full_like(ages, np.nan)
    G = np.cumsum(mass) / tot
    return base * q / tot, G


def observed_density(*args, **kw):
    return observed_distribution(*args, **kw)[0]


# ------------------------------------------------------------ likelihoods

def _density_at(x, ages, g):
    """Interpolate g on log-log axes, which is exact for a power law near age 0."""
    lg = np.log(np.maximum(g, 1e-300))
    return np.exp(np.interp(np.log(np.maximum(x, ages[0])), np.log(ages), lg))


def loglik_ages(g, ages, obs, G):
    """obs: (lo, hi) age intervals; lo == hi is an exact age, hi None a lower bound."""
    lo = np.array([o[0] for o in obs], float)
    hi = np.array([np.inf if o[1] is None else o[1] for o in obs], float)
    exact = hi == lo
    p = np.empty(lo.size)
    p[exact] = _density_at(lo[exact], ages, g)
    upper = np.where(np.isinf(hi), 1.0, np.interp(hi, ages, G))
    p[~exact] = (upper - np.interp(lo, ages, G, left=0.0))[~exact]
    return float(np.sum(np.log(np.maximum(p, 1e-300))))


def loglik_grouped(g, ages, edges, counts, G):
    """counts[i] specimens aged in [edges[i], edges[i+1])."""
    p = np.clip(np.diff(np.interp(edges, ages, G, left=0.0)), 1e-300, None)
    return float(np.sum(counts * np.log(p)))


def loglik_max_only(g, ages, m, n, G):
    """Maximum-only report: observed max m among n draws from g.
    Continuous order-statistic density n g(m) G(m)^{n-1}."""
    Gm = np.interp(m, ages, G)
    if Gm <= 0:
        return -np.inf
    return np.log(n) + np.log(max(_density_at(m, ages, g), 1e-300)) + (n - 1) * np.log(Gm)


def expected_max(G, ages, n):
    """E[M_n] for draws from the distribution function G."""
    # E[M_n] = int_0^A (1 - G(a)^n) da  (non-negative variable)
    return float(ages[0] + np.trapezoid(1.0 - G ** n, ages))


# ------------------------------------------------------------- targets

def mortality_targets(model, ages):
    """Summary quantities of the latent mortality distribution."""
    g, G = observed_distribution(model, ages)
    mu = model.hazard(ages)
    out = {}
    # quantiles
    for q, name in [(0.5, 'median'), (0.9, 'q90'), (0.95, 'q95')]:
        out[name] = float(np.interp(q, G, ages))
    # mean age at death
    out['mean_age'] = float(ages[0] + np.trapezoid(1.0 - G, ages))
    # juvenile hazard: mean hazard ages 0-10% of max
    a_juv = ages[-1] * 0.1
    jmask = ages <= a_juv
    out['juvenile_hazard'] = float(np.trapezoid(mu[jmask], ages[jmask]) / a_juv)
    # prime-age hazard: mean hazard middle 20-60% of lifespan
    pm = (ages > ages[-1] * 0.2) & (ages < ages[-1] * 0.6)
    out['prime_hazard'] = float(np.mean(mu[pm]))
    # late-life hazard slope: d log mu / da over last 40% of ages
    lm = ages > ages[-1] * 0.6
    if lm.sum() > 5:
        lg = np.log(np.clip(mu[lm], 1e-12, None))
        out['late_hazard_slope'] = float(np.polyfit(ages[lm], lg, 1)[0])
    # age of hazard minimum
    out['hazard_min_age'] = float(ages[np.argmin(mu)])
    # standardized expected maxima
    for nn in (50, 100):
        out[f'E_M{nn}'] = expected_max(G, ages, nn)
    return out
