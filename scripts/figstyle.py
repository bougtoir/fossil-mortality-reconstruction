"""Shared Palaeontology figure style: 166 mm wide, sans serif 7-8 pt, 600 dpi LZW TIFF."""
import io
import paths  # noqa: F401
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
from paths import FIGURES

MM = 1 / 25.4
plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Liberation Sans', 'DejaVu Sans'],
    'font.size': 7.5, 'axes.titlesize': 8, 'axes.labelsize': 8, 'xtick.labelsize': 7,
    'ytick.labelsize': 7, 'legend.fontsize': 7, 'axes.linewidth': 0.6,
    'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False,
    'mathtext.fontset': 'dejavusans', 'savefig.facecolor': 'white'})


def save(fig, number, width=166):
    stem = FIGURES / 'palaeontology' / f'Fig{number}_{width}'
    stem.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    fig.savefig(buf, dpi=600, format='png')
    Image.open(buf).convert('RGB').save(stem.with_suffix('.tif'), compression='tiff_lzw', dpi=(600, 600))
    fig.savefig(stem.with_suffix('.png'), dpi=220)
    plt.close(fig)
