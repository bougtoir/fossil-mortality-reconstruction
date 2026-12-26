"""Palaeontology figures 1-7, drawn only from output/tables and data/processed."""
import json
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch
import figstyle as fs
from paths import TABLES, DATA_PROCESSED
from mortality_models import MortalityModel, observed_distribution, expected_max
from fitting import fit_converged, make_model, study_loglik
from scenarios import FOCAL, SCENARIOS, TARGETS, TAXA, focal_rows

plt, MM = fs.plt, fs.MM
C = {'weibull': '#0072B2', 'gompertz_makeham': '#009E73', 'siler': '#D55E00'}
MARK = {'weibull': 'o', 'gompertz_makeham': 's', 'siler': '^'}
NAME = {'weibull': 'Weibull', 'gompertz_makeham': 'Gompertz–Makeham', 'siler': 'Siler'}
GREY = '#555555'
rec = pd.read_csv(TABLES / 'recoverability_map.csv')


def _signed(v):
    return '0' if round(v) == 0 else f'{v:+.0f}'.replace('-', '−')


def letter(ax, s, x=-0.14):
    ax.text(x, 1.04, s, transform=ax.transAxes, fontsize=9, fontweight='bold', va='bottom')


def fig1():
    fig, ax = plt.subplots(figsize=(166 * MM, 58 * MM))
    fig.subplots_adjust(0.005, 0.02, 0.995, 0.98)
    ax.axis('off')
    ax.set(xlim=(0, 100), ylim=(0, 35))
    boxes = [('Latent mortality', 'hazard μ(a)\nsurvival S(a)\ndeath ages f(a)'),
             ('Assemblage', 'attritional: f(a)\nstanding crop:\nS(a) × growth term'),
             ('Observation', 'q(a): preservation,\ndiscovery, collection'),
             ('Age estimate', 'exact, interval,\nlower bound'),
             ('Report', 'all individuals,\ngrouped counts,\nmaximum with n')]
    w, gap = 17.0, 3.6
    for i, (head, body) in enumerate(boxes):
        x = 0.5 + i * (w + gap)
        ax.add_patch(FancyBboxPatch((x + 0.4, 13), w - 0.8, 20, boxstyle='round,pad=0.3',
                                    fc='#EAF2F8' if i else '#FBEEDD', ec=GREY, lw=0.7))
        ax.text(x + w / 2, 30, head, ha='center', va='center', fontweight='bold', fontsize=8)
        ax.text(x + w / 2, 21, body, ha='center', va='center', fontsize=7.5, linespacing=1.4)
        if i:
            ax.annotate('', (x + 0.1, 23), (x - gap - 0.1, 23),
                        arrowprops=dict(arrowstyle='-|>', lw=1, color=GREY))
    ax.annotate('', (9, 6), (91, 6), arrowprops=dict(arrowstyle='-|>', lw=1.2, color='#D55E00'))
    ax.text(50, 7.2, 'inference runs backwards through every step', ha='center', fontsize=8)
    ax.text(50, 2.2, 'q(a) and population growth rate r cannot be estimated from the ages alone',
            ha='center', fontsize=8)
    fs.save(fig, 1)


def fig2():
    s = json.loads((TABLES / 'identifiability_summary.json').read_text())
    prof = pd.read_csv(TABLES / 'identifiability_r_profile.csv')
    ages = np.linspace(1e-4, 40, 4001)
    qkw = dict(q_adult=1.0, age_full=6.0)
    truth = MortalityModel('weibull', [10.0, 2.0])
    alt = MortalityModel('weibull', [s['iso_alt_lam'], s['iso_alt_k']])
    fig, axs = plt.subplots(1, 3, figsize=(166 * MM, 62 * MM))
    fig.subplots_adjust(0.075, 0.17, 0.985, 0.84, wspace=0.42)
    ax = axs[0]
    ax.plot(ages, truth.f(ages), color=C['weibull'], lw=1, ls='--')
    ax.plot(ages, alt.f(ages), color=C['siler'], lw=1, ls='--')
    ax.plot(ages, observed_distribution(truth, ages, q_family='juvenile_deficit', q_kw=qkw)[0],
            color=C['weibull'], lw=2)
    ax.plot(ages, observed_distribution(alt, ages)[0], color=C['siler'], lw=1)
    ax.set(xlim=(0, 28), ylim=(0, 0.145), xlabel='Age (years)', ylabel='Density (per year)')
    ax.legend(handles=[Line2D([], [], color=C['weibull'], label='juveniles missed'),
                       Line2D([], [], color=C['siler'], label='q constant'),
                       Line2D([], [], color=GREY, ls='--', label='deaths'),
                       Line2D([], [], color=GREY, label='observed')], loc='upper right')
    letter(ax, 'A')
    ax = axs[1]
    ax.plot(prof.r, prof['mean'], color=C['weibull'], label='mean')
    ax.plot(prof.r, prof['median'], color=C['weibull'], ls='--', label='median')
    ax.axvline(-0.05, color=GREY, lw=0.8, ls=':')
    ax.set(xlabel='Assumed growth rate r (per year)', ylabel='Fitted age at death (years)', ylim=(0, None))
    ax.legend(loc='lower right')
    letter(ax, 'B')
    ax = axs[2]
    lam, k = np.linspace(4, 34, 70), np.linspace(0.5, 4.0, 60)
    for m, n, col in [(s['max5_reports'][1], 5, C['weibull']), (s['max100_reports'][0], 100, C['siler'])]:
        st = [{'type': 'max_only', 'm': m, 'n': n}]
        LL = np.array([[_ll(la, kk, ages, st) for la in lam] for kk in k])
        ax.contour(lam, k, LL - LL.max(), levels=[-1.92], colors=[col], linewidths=1.2, linestyles='solid')
        ax.plot([], [], color=col, label=f'n = {n}, oldest {m:.1f} years')
    ax.plot(10, 2, 'k*', ms=6)
    ax.set(xlabel='Weibull scale λ (years)', ylabel='Weibull shape k', ylim=(0.5, 4.0), xlim=(4, 28))
    ax.legend(loc='lower right', bbox_to_anchor=(1.04, 1.01), borderaxespad=0)
    ax.set_xticks([5, 10, 15, 20, 25])
    letter(ax, 'C')
    fs.save(fig, 2)


def _ll(lam, k, ages, studies):
    g, G = observed_distribution(MortalityModel('weibull', [lam, k]), ages)
    return study_loglik(g, ages, studies, G)


def fig3():
    d = focal_rows(rec)
    rows = [(lab, n) for lab, _ in SCENARIOS for n in (20, 50)]
    M = np.array([[d[(d.scenario == lab) & (d.n == n)][f'{t}_relbias'].mean() * 100
                   for t in TARGETS] for lab, n in rows])
    naive = focal_rows(rec, 'naive')
    N = np.array([[naive[(naive.scenario == lab) & (naive.n == n)][f'{t}_relbias'].mean() * 100
                   for t in TARGETS] for lab, n in rows])
    fig, axs = plt.subplots(1, 2, figsize=(166 * MM, 128 * MM), sharey=True)
    fig.subplots_adjust(0.27, 0.145, 0.985, 0.95, wspace=0.05)
    norm = TwoSlopeNorm(0, -60, 100)
    for ax, X, t in zip(axs, (N, M), ('Naive analysis', 'Informed analysis')):
        im = ax.imshow(X, cmap='RdBu_r', norm=norm, aspect='auto')
        for i in range(X.shape[0]):
            for j in range(X.shape[1]):
                v = X[i, j]
                ax.text(j, i, _signed(v), ha='center', va='center', fontsize=6.5,
                        color='white' if v > 70 or v < -42 else 'black')
        ax.set_xticks(range(len(TARGETS)), TARGETS.values())
        ax.set_yticks(range(len(rows)), [f'{lab}, n = {n}' for lab, n in rows])
        ax.tick_params(length=0)
        ax.set_title(t)
        for y in range(2, len(rows), 2):
            ax.axhline(y - 0.5, color='white', lw=1.5)
        ax.spines[:].set_visible(False)
    cax = fig.add_axes([0.40, 0.075, 0.45, 0.014])
    fig.colorbar(im, cax=cax, orientation='horizontal', extend='both', ticks=[-50, 0, 50, 100]
                 ).set_label('Mean relative bias (%)', labelpad=1)
    fs.save(fig, 3)


def fig4():
    d = focal_rows(rec)
    base = rec[(rec.n == 30) & (rec.analyst == 'informed')]
    cols = ['#0072B2', '#85C1E9', '#F5B971', '#B03A2E']
    fig, axs = plt.subplots(1, 2, figsize=(166 * MM, 62 * MM), sharey=True)
    fig.subplots_adjust(0.085, 0.13, 0.985, 0.84, wspace=0.08)
    for ax, X, lab in ((axs[0], d, 'A'), (axs[1], base, 'B')):
        for j, t in enumerate(TARGETS):
            c = X[f'class_{t}'].value_counts()
            b = 0
            for kl, col in zip('ABCD', cols):
                h = 100 * c.get(kl, 0) / len(X)
                ax.bar(j, h, bottom=b, color=col, width=0.72)
                if h >= 6:
                    ax.text(j, b + h / 2, f'{h:.0f}', ha='center', va='center', fontsize=7,
                            color='white' if kl in 'AD' else 'black')
                b += h
        ax.set_xticks(range(len(TARGETS)), TARGETS.values())
        letter(ax, lab, -0.03)
    axs[0].set_ylabel('Share of conditions (%)')
    axs[1].set_ylabel('Share of life tables (%)')
    axs[1].yaxis.set_tick_params(labelleft=True)
    fig.subplots_adjust(wspace=0.22)
    fig.legend(handles=[Patch(color=c, label=f'Class {k}') for k, c in zip('ABCD', cols)],
               ncol=4, loc='upper center')
    fs.save(fig, 4)


def fig5():
    p5 = pd.read_csv(TABLES / 'phase5_model_comparison.csv')
    e = json.loads((TABLES / 'phase5_expected_maxima.json').read_text())
    ages = np.linspace(1e-4, 60, 6001)
    m = MortalityModel(e['true_family'], [e['true_lam'], e['true_k']])
    f = observed_distribution(m, ages)
    g = observed_distribution(m, ages, q_family='juvenile_deficit', q_kw=dict(q_adult=1.0, age_full=6.0))
    ns = np.arange(1, 201)
    fig, axs = plt.subplots(1, 2, figsize=(166 * MM, 65 * MM))
    fig.subplots_adjust(0.075, 0.16, 0.985, 0.92, wspace=0.5)
    ax = axs[0]
    ax.plot(ns, [expected_max(f[1], ages, n) for n in ns], color=C['weibull'], label='from death ages')
    ax.plot(ns, [expected_max(g[1], ages, n) for n in ns], color=C['siler'], ls='--',
            label='from observed ages, juveniles missed')
    ax.axhline(e['true_median'], color=GREY, lw=0.8, ls=':')
    ax.text(198, e['true_median'] + 0.4, 'median age at death', ha='right', color=GREY)
    ax.set(xlabel='Number of aged specimens, n', ylabel='Expected oldest age (years)', ylim=(0, 26), xlim=(0, 200))
    ax.legend(loc='lower right', bbox_to_anchor=(1, 0.04))
    letter(ax, 'A')
    ax = axs[1]
    labs = [('A_individual', 'All ages'), ('C_combined_indep', 'All ages +\nindependent maximum'),
            ('D_doublecounted', 'All ages + own\nmaximum (invalid)'), ('B_maxonly', 'Maximum only')]
    ax.boxplot([p5[p5.model == k]['median'] for k, _ in labs], vert=False, widths=0.55, showfliers=True,
               patch_artist=True, boxprops=dict(fc='#D6EAF8', lw=0.7), medianprops=dict(color='black'),
               whiskerprops=dict(lw=0.7), capprops=dict(lw=0.7), flierprops=dict(ms=2.5, mew=0.5))
    ax.axvline(e['true_median'], color=C['siler'], ls='--', lw=1)
    ax.set_yticks(range(1, 5), [v for _, v in labs])
    ax.invert_yaxis()
    ax.set(xlabel='Estimated median age at death (years)', xlim=(0, None))
    letter(ax, 'B')
    fs.save(fig, 5)


def _surviving(m, ages):
    """Survivorship conditional on death within the age range, as fitted."""
    return 1 - observed_distribution(m, ages)[1]


def fig6():
    lag = pd.to_numeric(pd.read_csv(DATA_PROCESSED / 'maiasaura_woodward2015_tibiae.csv').lag_count,
                        errors='coerce').dropna().to_numpy()
    st = [{'type': 'ages', 'intervals': [(a, a + 1.0) for a in lag]}]
    ages = np.linspace(1e-4, 45, 5000)
    chain = np.load(TABLES / 'phase6b_chain.npz')
    sens = pd.read_csv(TABLES / 'phase7_sensitivity.csv')
    fig, axs = plt.subplots(1, 3, figsize=(166 * MM, 74 * MM), gridspec_kw=dict(width_ratios=[1, 1.2, 1.1]))
    ax = axs[0]
    v = np.bincount(lag.astype(int))
    ax.bar(np.arange(v.size) + 0.5, v, width=0.9, color='#8FA6B8')
    ax.set(xlabel='Age class (years)', ylabel='Number of tibiae')
    letter(ax, 'A', -0.2)
    ax = axs[1]
    for fam in ('weibull', 'siler'):
        S = np.array([_surviving(make_model(fam, x), ages) for x in chain[fam][::3]])
        lo, hi = np.percentile(S, [2.5, 97.5], axis=0)
        ax.fill_between(ages, lo, hi, color=C[fam], alpha=0.22, lw=0)
    for fam in C:
        m, _ = fit_converged(fam, ages, st, seed=0, n_starts=5)
        ax.plot(ages, _surviving(m, ages), color=C[fam], lw=1.1)
    e = np.arange(0, 12)
    ax.plot(e, [(lag >= a).mean() for a in e], 'k.', ms=5)
    ax.set(xlabel='Age (years)', ylabel='Proportion surviving', xlim=(0, 14), ylim=(0, 1.02), xticks=[0, 5, 10])
    letter(ax, 'B', -0.2)
    ax = axs[2]
    show = [('baseline', 'baseline'), ('exclude_age0', 'without age 0'), ('exclude_top10pct', 'without oldest 10%'),
            ('ageerr_plus1lag', 'all ages + 1 year'), ('q_logistic', 'juveniles missed (logistic)'),
            ('q_juvdef', 'juveniles missed (linear)'), ('standing_r-0.10', 'standing crop, r = −0.10'),
            ('standing_r+0.00', 'standing crop, r = 0'), ('standing_r+0.10', 'standing crop, r = 0.10'),
            ('prior_sd1.5', 'stronger penalty'), ('prior_sd4.0', 'weaker penalty')]
    for i, (a, _) in enumerate(show):
        ax.axhline(i, color='#E5E5E5', lw=0.6, zorder=0)
        for r in sens[(sens.analysis == a) & ~sens.fail].itertuples():
            ax.plot(r.median, i, MARK[r.family], color=C[r.family], ms=4, mew=0)
    ax.set_yticks(range(len(show)), [s for _, s in show])
    ax.invert_yaxis()
    ax.set(xlabel='Median age at death (years)')
    letter(ax, 'C', -0.05)
    for a, box in zip(axs, ([0.065, 0.14, 0.20, 0.70], [0.335, 0.14, 0.27, 0.70], [0.795, 0.14, 0.19, 0.70])):
        a.set_position(box)
    fig.legend(handles=[Line2D([], [], color=C[f], marker=MARK[f], ms=4, label=NAME[f]) for f in C]
               + [Line2D([], [], color='k', marker='.', ls='', label='observed proportion')],
               ncol=4, loc='upper center')
    fs.save(fig, 6)


def fig7():
    foss = pd.read_csv(TABLES / 'phase6_fossil_fits.csv')
    fig, axs = plt.subplots(1, 2, figsize=(166 * MM, 80 * MM), sharey=True)
    fig.subplots_adjust(0.24, 0.13, 0.985, 0.87, wspace=0.08)
    for ax, col, lab in ((axs[0], 'mean', 'Mean age at death (years)'), (axs[1], 'q90', 'Age q90 (years)')):
        y, ticks = 0, []
        for t in TAXA:
            for key, name in t['readings']:
                d = foss[foss.dataset == f"{t['key']}|{key}"]
                ax.plot([d[col].min(), d[col].max()], [y, y], color='#B0B0B0', lw=2.5, solid_capstyle='round', zorder=1)
                for r in d.itertuples():
                    ax.plot(getattr(r, col), y, MARK[r.family], color=C[r.family], ms=4.2, mew=0, zorder=2)
                ticks.append((y, (t['label'], name)))
                y += 1
            y += 0.6
        ax.set(xlabel=lab, xlim=(0, None))
    axs[0].set_yticks([a for a, _ in ticks], [rf'$\it{{{t}}}$ {n}' for _, (t, n) in ticks])
    axs[0].invert_yaxis()
    letter(axs[0], 'A', -0.02)
    letter(axs[1], 'B', -0.02)
    fig.legend(handles=[Line2D([], [], color=C[f], marker=MARK[f], ls='', ms=4.2, label=NAME[f]) for f in C],
               ncol=3, loc='upper center')
    fs.save(fig, 7)


if __name__ == '__main__':
    for f in (fig1, fig2, fig3, fig4, fig5, fig6, fig7):
        f()
        print(f.__name__, 'done')
