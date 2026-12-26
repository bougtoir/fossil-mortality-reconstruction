"""Labels shared by the Palaeontology figures, tables and text."""
FOCAL = ['Suricata_suricatta', 'Cervus_elaphus', 'Loxodonta_africana']
TARGETS = {'median': 'Median', 'mean_age': 'Mean', 'q90': 'q90', 'q95': 'q95', 'E_M50': 'E[M$_{50}$]'}
BASE = dict(resolution='exact', q='constant', reporting='all', assemblage='attritional', r=0.0)
SCENARIOS = [
    ('Complete record', {}),
    ('Whole-year ages', dict(resolution='rounded')),
    ('Two-year classes', dict(resolution='interval2')),
    ('Noisy ages', dict(resolution='noisy')),
    ('Moderate juvenile loss', dict(q='juv_moderate')),
    ('Severe juvenile loss', dict(q='juv_severe')),
    ('Logistic recovery', dict(q='monotone_logistic')),
    ('Peaked recovery', dict(q='nonmonotone')),
    ('Grouped counts', dict(reporting='grouped')),
    ('Maximum only', dict(reporting='max_only')),
    ('Ages + other maximum', dict(reporting='mixed')),
    ('Standing crop, r = −0.05', dict(assemblage='catastrophic', r=-0.05)),
    ('Standing crop, r = 0', dict(assemblage='catastrophic', r=0.0)),
    ('Standing crop, r = 0.05', dict(assemblage='catastrophic', r=0.05)),
]
AS = ('standing|r0', 'standing, r = 0')
TAXA = [
    dict(key='Maiasaura', label='Maiasaura', readings=[('attritional|q_const', 'attritional'), AS]),
    dict(key='Psittacosaurus', label='Psittacosaurus', readings=[('attritional', 'attritional'), AS]),
    dict(key='Albertosaurus', label='Albertosaurus', readings=[('attritional', 'attritional'), AS]),
    dict(key='Morganucodon', label='Morganucodon', readings=[('attritional', 'attritional'), AS]),
    dict(key='Kuehneotherium', label='Kuehneotherium', readings=[('attritional', 'attritional'), AS]),
]


def focal_rows(rec, analyst='informed'):
    """The 96 focal-schedule conditions of one analyst, labelled by scenario."""
    d = rec[rec.species.isin(FOCAL) & (rec.analyst == analyst)].copy()
    d['scenario'] = ''
    for lab, over in SCENARIOS:
        m = True
        for k, v in {**BASE, **over}.items():
            m = m & (d[k] == v)
        d.loc[m, 'scenario'] = lab
    assert (d.scenario != '').all()
    return d
