"""Fitting engine: penalised-likelihood and Bayesian (emcee) fits of latent mortality models
to heterogeneous fossil-like evidence."""
import numpy as np
from scipy.optimize import minimize
from mortality_models import (MortalityModel, observed_distribution, loglik_ages,
                              loglik_grouped, loglik_max_only, Q_FAMILIES)

# Parametrization: all params strictly positive, fitted on log scale.
FAMILY_PARAMS = {
    'weibull': ['lam', 'k'],
    'gompertz_makeham': ['a', 'b', 'c'],
    'siler': ['a1', 'b1', 'a2', 'a3', 'b3'],
    'piecewise': ['h0', 'h1', 'h2', 'h3', 'h4'],
}

# Optimiser starting values (log scale). The weak penalty / prior itself is
# Normal(0, PRIOR_SD_LOG) on each log-parameter, i.e. centred on a value of 1.
START_LOG = {
    'weibull': {'lam': np.log(15), 'k': np.log(2)},
    'gompertz_makeham': {'a': np.log(0.01), 'b': np.log(0.1), 'c': np.log(0.02)},
    'siler': {'a1': np.log(0.5), 'b1': np.log(1.0), 'a2': np.log(0.02),
              'a3': np.log(1e-4), 'b3': np.log(0.2)},
    'piecewise': {f'h{i}': np.log(0.05) for i in range(5)},
}
PRIOR_SD_LOG = 2.5

def make_model(family, xlog, piecewise_edges=None):
    return MortalityModel(family, np.exp(xlog), piecewise_edges)

def study_loglik(g, ages, studies, G):
    """studies: list of dicts:
      {'type':'ages','intervals':[(lo,hi)]}            # hi=None lower-bound
      {'type':'grouped','edges':[..],'counts':[..]}
      {'type':'max_only','m':m,'n':n}
    """
    ll = 0.0
    for st in studies:
        if st['type'] == 'ages':
            ll += loglik_ages(g, ages, st['intervals'], G)
        elif st['type'] == 'grouped':
            ll += loglik_grouped(g, ages, np.asarray(st['edges']), np.asarray(st['counts']), G)
        elif st['type'] == 'max_only':
            ll += loglik_max_only(g, ages, st['m'], st['n'], G)
    return ll

def validate_studies(ages, studies):
    """Reject inputs that would otherwise be floored to a tiny probability."""
    top = ages[-1]
    for st in studies:
        if st['type'] == 'ages':
            for lo, hi in st['intervals']:
                if lo < 0 or lo > top or (hi is not None and hi < lo):
                    raise ValueError(f'age interval ({lo}, {hi}) outside [0, {top}]')
        elif st['type'] == 'grouped':
            e, c = np.asarray(st['edges'], float), np.asarray(st['counts'])
            if e.size != c.size + 1:
                raise ValueError('grouped data need one more edge than counts')
            if np.any(np.diff(e) <= 0) or np.any(c < 0):
                raise ValueError('grouped edges must increase and counts be >= 0')
            if np.any(c[e[:-1] >= top] > 0):
                raise ValueError('grouped counts lie above the age grid')
        elif st['type'] == 'max_only':
            if not 0 < st['m'] <= top or st['n'] < 1:
                raise ValueError('maximum outside the age grid or n < 1')
        else:
            raise ValueError(f"unknown study type {st['type']!r}")

def build_negloglik(family, ages, studies, assemblage='attritional', r=0.0,
                    q_family='constant', q_kw=None, piecewise_edges=None,
                    prior=PRIOR_SD_LOG):
    def nll(xlog):
        try:
            m = make_model(family, xlog, piecewise_edges)
            g, G = observed_distribution(m, ages, assemblage, r, q_family, q_kw)
            if not (np.all(np.isfinite(g)) and np.all(np.isfinite(G))):
                return 1e10
            ll = study_loglik(g, ages, studies, G)
            if not np.isfinite(ll):
                return 1e10
            lp = -0.5 * np.sum((xlog / prior) ** 2) if prior else 0.0
            return -(ll + lp)
        except (FloatingPointError, OverflowError, ValueError):
            return 1e10
    return nll

def default_x0(family, piecewise_edges=None):
    return np.array([START_LOG[family][p] for p in FAMILY_PARAMS[family]])

NM_OPTIONS = {'maxiter': 4000, 'xatol': 1e-4, 'fatol': 1e-6}
MAX_RETRIES = 3
BOUND_SD = 5.0          # a valid log parameter lies within this many penalty SDs of 0
PLATEAU = 1e9           # build_negloglik returns 1e10 where the model cannot be evaluated

def is_valid_point(res, prior):
    limit = BOUND_SD * (prior or PRIOR_SD_LOG)
    return bool(np.isfinite(res.fun) and res.fun < PLATEAU
                and np.all(np.isfinite(res.x)) and np.all(np.abs(res.x) <= limit))

def fit_mle(family, ages, studies, assemblage='attritional', r=0.0,
            q_family='constant', q_kw=None, piecewise_edges=None,
            n_starts=6, seed=0, prior=PRIOR_SD_LOG):
    """Penalised maximum likelihood (plain MLE if prior is None) with jittered
    restarts, under docs/palaeontology/CONVERGENCE_RULE.md.

    Returns (model, info). The model may be non-None when info['converged'] is
    False; use fit_converged() where an unconverged estimate must not pass."""
    validate_studies(ages, studies)
    rng = np.random.default_rng(seed)
    nll = build_negloglik(family, ages, studies, assemblage, r, q_family,
                          q_kw, piecewise_edges, prior)
    x0 = default_x0(family, piecewise_edges)

    def run(x):
        return minimize(nll, x, method='Nelder-Mead', options=NM_OPTIONS)

    runs = [run(x0 + (0 if i == 0 else rng.normal(0, 0.7, x0.size))) for i in range(n_starts)]
    n_finished = sum(bool(q.success) for q in runs)
    best, retries = None, 0
    while True:
        valid = [q for q in runs if is_valid_point(q, prior)]
        best = min(valid, key=lambda q: q.fun) if valid else None
        if (best is not None and best.success) or retries == MAX_RETRIES:
            break
        retries += 1
        runs.append(run(best.x if best is not None else x0 + rng.normal(0, 0.7, x0.size)))
    last = best if best is not None else runs[-1]
    info = {'converged': bool(best is not None and best.success), 'opt_code': int(last.status),
            'opt_message': str(last.message), 'n_starts': n_starts, 'n_finished': n_finished,
            'n_retries': retries, 'fit_seed': seed}
    if best is None:
        return None, {**info, 'status': 'invalid', 'n_agree': 0, 'nll': np.nan}
    info.update(status=('nonconverged' if not best.success else
                        'retry_recovered' if retries else 'converged'),
                n_agree=sum(q.fun <= best.fun + 0.01 for q in valid),
                nll=float(best.fun), xlog=best.x)
    return make_model(family, best.x, piecewise_edges), info

FIT_LOG = ['status', 'opt_code', 'opt_message', 'n_starts', 'n_finished', 'n_agree',
           'n_retries', 'fit_seed', 'nll']

def fit_converged(family, ages, studies, **kw):
    """fit_mle for estimates that are reported one by one: stop if not converged."""
    model, info = fit_mle(family, ages, studies, **kw)
    if model is None or not info['converged']:
        raise RuntimeError(f"{family} fit {info['status']}: {info['opt_message']}")
    return model, info

def sample_posterior(family, ages, studies, assemblage='attritional', r=0.0,
                     q_family='constant', q_kw=None, piecewise_edges=None,
                     n_walkers=24, n_steps=4000, burn=1500, thin=1, seed=0,
                     prior=PRIOR_SD_LOG, x_start=None):
    """emcee ensemble sampler on log-params with weakly-informative prior."""
    import emcee
    nll = build_negloglik(family, ages, studies, assemblage, r, q_family,
                          q_kw, piecewise_edges, prior)
    ndim = len(FAMILY_PARAMS[family])
    if x_start is None:
        x_start = default_x0(family, piecewise_edges)
    rng = np.random.default_rng(seed)
    p0 = x_start + rng.normal(0, 0.3, (n_walkers, ndim))
    sampler = emcee.EnsembleSampler(n_walkers, ndim, lambda x: -nll(x))
    sampler.random_state = np.random.RandomState(seed).get_state()
    sampler.run_mcmc(p0, n_steps, progress=False)
    chain = sampler.get_chain(discard=burn, thin=thin, flat=True)
    lnp = sampler.get_log_prob(discard=burn, thin=thin, flat=True)
    tau = sampler.get_autocorr_time(discard=burn, quiet=True)
    acc = float(np.mean(sampler.acceptance_fraction))
    return {'chain': chain, 'logpost': lnp, 'acc': acc, 'tau': tau,
            'ess': (n_steps - burn) * n_walkers / tau.max(),
            'param_names': FAMILY_PARAMS[family]}
