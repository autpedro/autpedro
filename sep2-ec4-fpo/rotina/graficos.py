"""
Figuras do relatório (EC4). Lê ../resultados/resultados_ec4.json (gerado por
main_ec4.py) e grava as figuras em ../relatorio/figuras/.

Uso:  python graficos.py
"""

import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MultipleLocator
from matplotlib.patches import Circle, FancyBboxPatch
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib import cm

AQUI = Path(__file__).resolve().parent
ARQ_RES = AQUI.parent / 'resultados' / 'resultados_ec4.json'
PASTA_FIG = AQUI.parent / 'relatorio' / 'figuras'

# ---------------- paleta e estilo ----------------
TINTA = '#191919'        # texto principal
TINTA2 = '#666666'       # texto secundário, eixos
GRADE = '#e7e7e7'
EIXO = '#c2c2c2'
AZUL = '#257de0'         # série principal
LARANJA = '#f47230'      # segunda série
CRITICO = '#dc3c3d'      # circuito no limite (status "crítico", sempre com rótulo)
LINHA = '#9a9a9a'        # circuito fora do limite
RAMPA_AZUL = ['#cce3fd', '#b6d5f8', '#9dc8f7', '#84b9f3', '#6aabf1', '#519ced',
              '#338ced', '#257de0', '#2370cd', '#1b64be', '#1757ac', '#0f4a96', '#0e3d7e']

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Inter', 'DejaVu Sans', 'Arial', 'Helvetica'],
    'font.size': 8,
    'axes.edgecolor': EIXO,
    'axes.labelcolor': TINTA2,
    'axes.linewidth': 0.8,
    'xtick.color': TINTA2,
    'ytick.color': TINTA2,
    'xtick.major.size': 0,
    'ytick.major.size': 0,
    'axes.grid': True,
    'grid.color': GRADE,
    'grid.linewidth': 0.8,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'legend.frameon': False,
    'pdf.fonttype': 3,
    'savefig.bbox': 'tight',
    'savefig.pad_inches': 0.03,
})


def br(v, nd=2):
    """Número no formato brasileiro: 14.840,43"""
    s = f'{v:,.{nd}f}'
    return s.replace(',', '§').replace('.', ',').replace('§', '.')


def fmt_eixo(nd=0):
    return FuncFormatter(lambda v, _: br(v, nd))


# ---------------------------------------------------------------------------
# Diagrama unifilar com o resultado
# ---------------------------------------------------------------------------
# geometria copiada da Figura 1 do enunciado (pixels a 150 dpi -> coordenadas)
def _p(x, y):
    return (x / 100.0, (537 - y) / 100.0)


# barra: (x, y_topo, y_base) em pixels
BARRAS = {1: (75, 152, 215), 2: (75, 290, 357), 3: (245, 22, 113), 4: (165, 237, 303),
          5: (245, 403, 500), 6: (353, 302, 380), 7: (353, 160, 213), 8: (455, 158, 232),
          9: (455, 310, 375), 10: (620, 20, 105), 11: (620, 235, 303), 12: (620, 398, 490)}

# corredores: (de, para) -> polilinhas (uma por circuito, em pixels), posição e
# alinhamento do rótulo do fluxo e índice do segmento que recebe a seta
CORREDORES = {
    (1, 3): dict(cam=[[(75, 165), (100, 165), (215, 72), (245, 72)]], rot=(150, 108), ha='right', seg=1),
    (1, 4): dict(cam=[[(75, 200), (100, 200), (135, 248), (165, 248)]], rot=(110, 232), ha='right', seg=1),
    (2, 4): dict(cam=[[(75, 302), (100, 302), (135, 265), (165, 265)]], rot=(126, 262), ha='right', seg=1),
    (2, 5): dict(cam=[[(75, 330), (100, 330), (215, 418), (245, 418)],
                      [(75, 338), (100, 338), (215, 426), (245, 426)]], rot=(150, 392), ha='right', seg=1),
    (3, 4): dict(cam=[[(245, 98), (218, 98), (192, 252), (165, 252)]], rot=(212, 168), ha='left', seg=1),
    (3, 7): dict(cam=[[(245, 88), (270, 88), (325, 172), (353, 172)]], rot=(304, 120), ha='left', seg=1),
    (4, 6): dict(cam=[[(165, 268), (192, 268), (325, 342), (353, 342)]], rot=(262, 262), ha='center', seg=1),
    (5, 6): dict(cam=[[(245, 430), (272, 430), (325, 362), (353, 362)]], rot=(304, 410), ha='left', seg=1),
    (6, 7): dict(cam=[[(353, 310), (330, 310), (330, 200), (353, 200)]], rot=(325, 255), ha='right', seg=1),
    (6, 9): dict(cam=[[(353, 322), (455, 322)], [(353, 348), (455, 348)]], rot=(404, 374), ha='center',
                 seg=0, trafo=True),
    (7, 8): dict(cam=[[(353, 185), (455, 185)]], rot=(404, 211), ha='center', seg=0, trafo=True),
    (8, 9): dict(cam=[[(455, 210), (505, 210), (505, 318), (455, 318)]], rot=(510, 264), ha='left', seg=1),
    (8, 10): dict(cam=[[(455, 166), (480, 166), (590, 55), (620, 55)],
                       [(455, 174), (486, 174), (596, 63), (620, 63)]], rot=(548, 138), ha='left', seg=1),
    (9, 11): dict(cam=[[(455, 330), (490, 330), (590, 258), (620, 258)]], rot=(548, 305), ha='left', seg=1),
    (9, 12): dict(cam=[[(455, 362), (485, 362), (590, 432), (620, 432)]], rot=(534, 420), ha='right', seg=1),
    (10, 11): dict(cam=[[(620, 85), (595, 85), (595, 245), (620, 245)]], rot=(590, 165), ha='right', seg=1),
    (11, 12): dict(cam=[[(620, 290), (595, 290), (595, 412), (620, 412)]], rot=(590, 352), ha='right', seg=1),
}

# geradores: centro do círculo e posição do rótulo (x, y, ha, va)
GERADORES = {1: ((24, 185), (24, 207, 'center', 'top')),
             2: ((24, 322), (24, 344, 'center', 'top')),
             3: ((198, 45), (176, 45, 'right', 'center')),
             5: ((198, 467), (176, 467, 'right', 'center')),
             10: ((573, 40), (551, 40, 'right', 'center'))}
# cargas: ponto de saída na barra e lado da seta (+1 direita, -1 esquerda)
CARGAS = {4: ((165, 290), -1, 14), 5: ((245, 488), 1, 20), 8: ((455, 226), 1, 20),
          10: ((620, 95), 1, 20), 11: ((620, 296), 1, 20), 12: ((620, 478), 1, 20)}
# caixa de λ: posição absoluta (px) e alinhamento
LAMBDA = {1: (63, 144, 'right'), 2: (63, 282, 'right'), 3: (260, 14, 'left'),
          4: (177, 320, 'left'), 5: (232, 522, 'right'), 6: (366, 398, 'left'),
          7: (364, 150, 'left'), 8: (443, 248, 'right'), 9: (466, 395, 'center'),
          10: (638, 12, 'left'), 11: (638, 227, 'left'), 12: (638, 390, 'left')}


def _seta(ax, a, b, cor, frac=0.5, tam=7):
    """Triângulo no meio do segmento a->b apontando no sentido a->b."""
    a, b = np.array(a), np.array(b)
    m = a + frac * (b - a)
    d = (b - a) / np.linalg.norm(b - a)
    ax.annotate('', xy=m + 0.06 * d, xytext=m - 0.06 * d,
                arrowprops=dict(arrowstyle='-|>,head_length=0.55,head_width=0.3',
                                color=cor, lw=0, shrinkA=0, shrinkB=0), zorder=6)


def _trafo(ax, x, y, cor):
    for dx in (-0.09, 0.09):
        ax.add_patch(Circle((x + dx * 0.9, y), 0.13, fill=True, facecolor='white',
                            edgecolor=cor, lw=1.2, zorder=5))
    for dx in (-0.09, 0.09):
        ax.add_patch(Circle((x + dx * 0.9, y), 0.13, fill=False, edgecolor=cor, lw=1.2, zorder=5))


def diagrama(res, chave, arquivo, titulo=None, mostrar_lambda=True, rotulo_pct=True,
             limite_txt='no limite'):
    s = res['sistema']
    d = res[chave]
    num = s['num']
    fluxo = np.array(d['fluxo'])
    cap = np.array(s['cap'])
    carreg = 100 * np.abs(fluxo) / cap
    PG = np.array(d['PG'])
    PD = np.array(d.get('PD', s['PD']))
    r = np.array(d.get('r', np.zeros(len(num))))
    lam = np.array(d['lam']) if (mostrar_lambda and 'lam' in d) else None

    fig, ax = plt.subplots(figsize=(6.6, 5.55))
    ax.set_xlim(-0.35, 7.0)
    ax.set_ylim(-0.72, 5.45)
    ax.set_aspect('equal')
    ax.axis('off')

    # circuitos agrupados por corredor
    circ = {}
    for l, (k, m) in enumerate(zip(s['de'], s['para'])):
        circ.setdefault((num[k], num[m]), []).append(l)

    for (bk, bm), geo in CORREDORES.items():
        ls = circ[(bk, bm)]
        viol = [l for l in ls if carreg[l] > 100 + 1e-6]
        ativo = [l for l in ls if abs(carreg[l] - 100) <= 1e-4]
        destaque = bool(viol or ativo)
        cor = CRITICO if destaque else LINHA
        lw = 2.2 if destaque else 1.3
        for i, cam in enumerate(geo['cam']):
            pts = [_p(*q) for q in cam]
            xs, ys = zip(*pts)
            ax.plot(xs, ys, color=cor, lw=lw, solid_capstyle='round', solid_joinstyle='round', zorder=2)
        # seta no sentido do fluxo (no primeiro caminho)
        pts = [_p(*q) for q in geo['cam'][0]]
        a, b = pts[geo['seg']], pts[geo['seg'] + 1]
        f = fluxo[ls[0]]
        if f < 0:
            a, b = b, a
        if abs(f) > 1e-6 and not geo.get('trafo'):
            _seta(ax, a, b, cor)
        if geo.get('trafo'):
            for cam in geo['cam']:
                yy = _p(*cam[0])[1]
                xm = 0.5 * (_p(*cam[0])[0] + _p(*cam[-1])[0])
                _trafo(ax, xm, yy, cor)
            # seta à direita do símbolo
            yy = _p(*geo['cam'][0][0])[1]
            xa, xb = _p(430, 0)[0], _p(445, 0)[0]
            if f < 0:
                xa, xb = xb, xa
            _seta(ax, (xa, yy), (xb, yy), cor)
        # rótulo do fluxo (MW por circuito)
        n = len(ls)
        val = br(abs(f), 1)
        txt = (f'{n}×{val}' if n > 1 else val)
        if viol and rotulo_pct:
            txt += f'\n({br(carreg[ls[0]], 1)}%)'
        x, y = _p(*geo['rot'])
        ax.text(x, y, txt, ha=geo['ha'], va='center', fontsize=7, linespacing=1.0,
                color=(CRITICO if destaque else TINTA), fontweight=('semibold' if destaque else 'normal'),
                zorder=7, bbox=dict(boxstyle='round,pad=0.12', fc='white', ec='none', alpha=0.85))

    # λ: escala sequencial (azul)
    if lam is not None:
        cmap = LinearSegmentedColormap.from_list('azul', RAMPA_AZUL[1:])
        norm = Normalize(vmin=lam.min(), vmax=lam.max())

    # barras
    for k, bnum in enumerate(num):
        x, yt, yb = BARRAS[bnum]
        (x0, y0), (_, y1) = _p(x, yt), _p(x, yb)
        ax.plot([x0, x0], [y0, y1], color=TINTA, lw=3.2, solid_capstyle='butt', zorder=8)
        ax.text(x0, y0 + 0.08, str(bnum), ha='center', va='bottom', fontsize=8,
                fontweight='bold', color=TINTA, zorder=9)
        if lam is not None:
            lx, ly, ha = LAMBDA[bnum]
            xl, yl = _p(lx, ly)
            c = cmap(norm(lam[k]))
            lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
            ax.text(xl, yl, br(lam[k], 2), ha=ha, va='center', fontsize=6.8,
                    color=('white' if lum < 0.55 else TINTA), zorder=9,
                    bbox=dict(boxstyle='round,pad=0.22', fc=c, ec='none'))

    # geradores
    for bnum, ((gx, gy), (tx, ty, tha, tva)) in GERADORES.items():
        k = num.index(bnum)
        cx, cy = _p(gx, gy)
        xb = _p(BARRAS[bnum][0], 0)[0]
        ax.plot([cx + 0.17, xb], [cy, cy], color=TINTA2, lw=1.0, zorder=3)
        ax.add_patch(Circle((cx, cy), 0.17, facecolor='white', edgecolor=TINTA, lw=1.1, zorder=4))
        ax.text(cx, cy, '~', ha='center', va='center', fontsize=10, color=TINTA, zorder=5)
        acima = PG[k] > s['PGmax'][k] + 1e-6
        nolim = PG[k] >= s['PGmax'][k] - 1e-6
        txt = f'G{bnum}\n{br(PG[k], 1)}'
        if acima:
            txt += f'\n(máx. {br(s["PGmax"][k], 0)})'
        x, y = _p(tx, ty)
        ax.text(x, y, txt, ha=tha, va=tva, fontsize=6.8, linespacing=1.0, zorder=5,
                color=(CRITICO if acima else TINTA), fontweight=('semibold' if nolim else 'normal'))

    # cargas
    for bnum, ((lx, ly), lado, queda) in CARGAS.items():
        k = num.index(bnum)
        x0, y0 = _p(lx, ly)
        xt, yt = x0 + lado * 0.25, y0 - queda / 100.0
        ax.annotate('', xy=(xt, yt), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle='-|>,head_length=0.35,head_width=0.18',
                                    color=TINTA2, lw=0.9,
                                    connectionstyle='angle,angleA=0,angleB=90,rad=0'), zorder=3)
        corte = r[k] > 1e-6
        txt = br(PD[k] - r[k], 1)
        if corte:
            txt += f'\ncorte {br(r[k], 1)}'
        ax.text(xt, yt - 0.04, txt, ha='center', va='top', fontsize=6.6, linespacing=1.0, zorder=5,
                color=(CRITICO if corte else TINTA2), fontweight=('semibold' if corte else 'normal'))

    if lam is not None:
        (cx0, cy0), (cx1, _) = _p(470, 598), _p(620, 598)
        cax = ax.inset_axes([cx0, cy0, cx1 - cx0, 0.07], transform=ax.transData)
        cb = fig.colorbar(cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation='horizontal')
        cb.outline.set_visible(False)
        cb.ax.tick_params(labelsize=6.5, colors=TINTA2, length=0)
        cb.ax.xaxis.set_major_formatter(fmt_eixo(2))
        cb.set_ticks([lam.min(), lam.max()])
        cb.ax.set_title('custo marginal λ ($/MW)', fontsize=6.8, color=TINTA2, pad=3)

    from matplotlib.lines import Line2D
    alto = 'sobrecarregado (> 100%)' if np.any(carreg > 100 + 1e-6) else 'no limite (100%)'
    leg = [Line2D([], [], color=CRITICO, lw=2.2, label=f'circuito {alto}'),
           Line2D([], [], color=LINHA, lw=1.3, label='abaixo da capacidade')]
    x0, y0 = _p(-30, 600)
    ax.legend(handles=leg, loc='center left', bbox_to_anchor=(x0, y0), bbox_transform=ax.transData,
              fontsize=6.8, handlelength=2.2, borderaxespad=0, labelcolor=TINTA2, ncol=2,
              columnspacing=1.6)

    if titulo:
        ax.set_title(titulo, fontsize=9, color=TINTA, loc='left')
    PASTA_FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(PASTA_FIG / arquivo)
    plt.close(fig)


# ---------------------------------------------------------------------------
def grafico_lambda(res, arquivo):
    """λ por barra nos dois cenários. As barras partem de λ_ref (barra 3): o
    comprimento de cada barra é a parcela de congestionamento de λ_k."""
    s = res['sistema']
    num = s['num']
    fig, axs = plt.subplots(2, 1, figsize=(6.4, 4.9), gridspec_kw=dict(height_ratios=[1, 1.15]))
    casos = [('item1', '(a) Cargas originais (Item 1)', [(40.0, 'custo de G10\n(40)')]),
             ('item3', '(b) Cargas em 125% (Item 3)', [(1200.0, 'custo do\ncorte (1.200)')])]
    for ax, (ch, tit, refs) in zip(axs, casos):
        lam = np.array(res[ch]['lam'])
        lref = lam[s['ref']]
        xs = np.arange(len(num))
        ax.bar(xs, lam - lref, bottom=lref, width=0.55, color=AZUL, zorder=3)
        amp = lam.max() - min(lam.min(), lref)
        nd = 2 if ch == 'item1' else 0          # no Item 3, valores inteiros (tabela tem o resto)
        for x, v in zip(xs, lam):
            acima = v >= lref
            ax.text(x, v + (0.025 if acima else -0.025) * amp, br(v, nd), ha='center',
                    va=('bottom' if acima else 'top'), fontsize=6.6, color=TINTA, zorder=5,
                    bbox=dict(facecolor='white', edgecolor='none', pad=0.6))
        ax.axhline(lref, color=TINTA2, lw=1.0, zorder=4)
        ax.text(len(num) - 0.35, lref, f'λ da ref.\n(G3, {br(lref, 0)})', ha='left', va='center',
                fontsize=6.6, color=TINTA2, linespacing=1.0, clip_on=False)
        for yref, txt in refs:
            ax.axhline(yref, color=TINTA2, lw=1.0, ls=(0, (6, 4)), zorder=2)
            ax.text(len(num) - 0.35, yref, txt, ha='left', va='center', fontsize=6.6,
                    color=TINTA2, linespacing=1.0, clip_on=False)
        ax.set_xticks(xs, [str(n) for n in num])
        ax.set_xlim(-0.6, len(num) - 0.4)
        lo = min(lam.min(), lref) - 0.14 * amp
        hi = lam.max() + 0.14 * amp
        ax.set_ylim(max(lo, 0) if ch == 'item3' else lo, hi)
        ax.yaxis.set_major_locator(MultipleLocator(2 if ch == 'item1' else 200))
        ax.yaxis.set_major_formatter(fmt_eixo(0))
        ax.grid(axis='x', visible=False)
        ax.set_ylabel('λ ($/MW)')
        ax.set_title(tit, fontsize=8.5, color=TINTA, loc='left')
    axs[1].set_xlabel('Barra')
    fig.tight_layout(h_pad=1.2)
    fig.subplots_adjust(right=0.86)
    fig.savefig(PASTA_FIG / arquivo)
    plt.close(fig)


# ---------------------------------------------------------------------------
def grafico_varredura_carga(res, arquivo):
    v = res['varredura_carga']
    s = res['sistema']
    f = 100 * np.array(v['fatores'])
    z = np.array(v['z'])
    corte = np.array(v['corte'])
    PDtot = sum(s['PD'])
    capger = sum(s['PGmax'][k] for k in s['ger'])
    deficit = np.maximum(0, f / 100 * PDtot - capger)
    regs = res['regimes_carga']
    f_corte = 100 * regs[3]['inicio']           # início do corte (4º regime)
    f_ger = 100 * capger / PDtot                 # geração esgotada

    fig, axs = plt.subplots(2, 1, figsize=(6.4, 4.8), sharex=True)
    ax = axs[0]
    ax.plot(f, z / 1000, color=AZUL, lw=2, zorder=3)
    for fx, zz in ((100, z[0]), (125, z[-1])):
        ax.plot([fx], [zz / 1000], 'o', ms=5, color=AZUL, mec='white', mew=1.5, zorder=4, clip_on=False)
    ax.annotate(f'Item 1\n{br(z[0], 2)} $/h', (100, z[0] / 1000), xytext=(4, 7),
                textcoords='offset points', fontsize=6.8, color=TINTA, va='bottom', linespacing=1.0)
    ax.text(125.6, z[-1] / 1000, f'Item 3\n{br(z[-1], 2)} $/h', ha='left', va='center',
            fontsize=6.8, color=TINTA, linespacing=1.0, clip_on=False)
    ax.set_ylabel('Custo total (mil $/h)')
    ax.yaxis.set_major_formatter(fmt_eixo(0))
    ax.set_ylim(0, z.max() / 1000 * 1.12)
    ax.set_title('(a) Custo ótimo', fontsize=8.5, color=TINTA, loc='left')

    ax = axs[1]
    ax.plot(f, deficit, color=TINTA2, lw=1.5, ls=(0, (6, 4)), zorder=3)
    ax.plot(f, corte, color=AZUL, lw=2, zorder=4)
    ax.fill_between(f, deficit, corte, color=AZUL, alpha=0.10, lw=0, zorder=2)
    ax.plot([125], [corte[-1]], 'o', ms=5, color=AZUL, mec='white', mew=1.5, zorder=5, clip_on=False)
    ax.text(125.6, corte[-1], f'FPO\n{br(corte[-1], 2)} MW', ha='left', va='center',
            fontsize=6.8, color=TINTA, linespacing=1.0, clip_on=False)
    ax.text(125.6, deficit[-1], f'déficit de\ngeração\n{br(deficit[-1], 2)} MW', ha='left',
            va='center', fontsize=6.8, color=TINTA2, linespacing=1.0, clip_on=False)
    xm = 114.4
    ym = 0.42 * np.interp(xm, f, corte)
    ax.text(xm, ym, 'corte causado\npela transmissão', ha='center', va='center', fontsize=6.6,
            color=TINTA2, linespacing=1.0)
    ax.set_ylabel('Corte de carga (MW)')
    ax.yaxis.set_major_formatter(fmt_eixo(0))
    ax.set_ylim(0, corte.max() * 1.18)
    ax.set_title('(b) Corte de carga', fontsize=8.5, color=TINTA, loc='left')
    ax.set_xlabel('Carga (% do valor original)')
    ax.xaxis.set_major_formatter(fmt_eixo(0))
    ax.set_xlim(99.5, 125)

    for ax in axs:
        for fx in (f_corte, f_ger):
            ax.axvline(fx, color=TINTA2, lw=1.0, ls=(0, (6, 4)), zorder=1)
    for fx, txt in ((f_corte, f'início do corte\n{br(f_corte, 2)}%'),
                    (f_ger, f'geração esgotada\n{br(f_ger, 2)}%')):
        axs[1].text(fx - 0.3, corte.max() * 1.13, txt, ha='right', va='top', fontsize=6.6,
                    color=TINTA2, linespacing=1.0)
    fig.tight_layout(h_pad=1.0)
    fig.subplots_adjust(right=0.87)
    fig.savefig(PASTA_FIG / arquivo)
    plt.close(fig)


def gerar_figuras(res=None):
    if res is None:
        res = json.loads(ARQ_RES.read_text(encoding='utf-8'))
    s = res['sistema']
    # caso base (despacho do arquivo) - sem λ
    base = dict(res['caso_base'])
    base['PD'] = s['PD']
    res['_base'] = base
    diagrama(res, '_base', 'fig_caso_base.pdf', mostrar_lambda=False)
    diagrama(res, 'item1', 'fig_diagrama_item1.pdf')
    diagrama(res, 'item3', 'fig_diagrama_item3.pdf')
    grafico_lambda(res, 'fig_lambda.pdf')
    grafico_varredura_carga(res, 'fig_varredura_carga.pdf')
    print(f'Figuras gravadas em {PASTA_FIG}')


if __name__ == '__main__':
    gerar_figuras()
