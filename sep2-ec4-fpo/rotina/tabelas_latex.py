"""
Gera as tabelas do relatório (LaTeX/booktabs) a partir de
../resultados/resultados_ec4.json. As tabelas são gravadas em
../relatorio/tabelas/*.tex e incluídas no relatório com \\input.

Uso:  python tabelas_latex.py
"""

import json
from pathlib import Path
import numpy as np

AQUI = Path(__file__).resolve().parent
ARQ_RES = AQUI.parent / 'resultados' / 'resultados_ec4.json'
PASTA = AQUI.parent / 'relatorio' / 'tabelas'

KV = {1: 500, 2: 500, 3: 500, 4: 500, 5: 500, 6: 500, 7: 500,
      8: 230, 9: 230, 10: 230, 11: 230, 12: 230}


def br(v, nd=2, sinal=False):
    """Número no formato brasileiro, com sinal de menos tipográfico."""
    if abs(v) < 0.5 * 10 ** (-nd):
        v = 0.0
    s = f'{abs(v):,.{nd}f}'.replace(',', '§').replace('.', ',').replace('§', '.')
    if v < 0:
        return '$-$' + s
    return ('$+$' + s) if (sinal and v > 0) else s


def sci(v):
    """Diferenças numéricas pequenas: 1,4·10^{-14}."""
    if v == 0:
        return '0'
    e = int(np.floor(np.log10(abs(v))))
    m = v / 10 ** e
    ms = f'{abs(m):.1f}'.replace('.', ',')
    return f"${'-' if v < 0 else ''}{ms}\\cdot 10^{{{e}}}$"


def negrito(txt, cond):
    return f'\\textbf{{{txt}}}' if cond else txt


def grava(nome, linhas, sep=None):
    PASTA.mkdir(parents=True, exist_ok=True)
    if sep is not None:
        linhas = [f'\\setlength{{\\tabcolsep}}{{{sep}pt}}'] + linhas
    (PASTA / f'{nome}.tex').write_text('\n'.join(linhas) + '\n', encoding='utf-8')


def rot(s, l):
    n = s['num']
    return f"{n[s['de'][l]]}-{n[s['para'][l]]} ({s['ncir'][l]})"


# ---------------------------------------------------------------------------
def tab_barras(res):
    s = res['sistema']
    tipos = {1: 'PV', 2: 'PV', 3: 'SW', 5: 'PV', 10: 'PV'}
    L = [r'\begin{tabular}{cccrrrr}', r'\toprule',
         r'Barra & Tensão (kV) & Tipo & $P_D$ (MW) & $P_G^{arq}$ (MW) & '
         r'$P_G^{m\acute{a}x}$ (MW) & Custo (\$/MW) \\', r'\midrule']
    for k, b in enumerate(s['num']):
        g = k in s['ger']
        pesp = ('balanço' if k == s['ref'] else br(res['caso_base']['PG'][k])) if g else '--'
        L.append(f"{b} & {KV[b]} & {tipos.get(b, 'PQ')} & "
                 f"{br(s['PD'][k]) if s['PD'][k] > 0 else '--'} & {pesp} & "
                 f"{br(s['PGmax'][k], 0) if g else '--'} & {br(s['custo'][k], 0) if g else '--'} \\\\")
    L += [r'\midrule',
          f"Total & & & {br(sum(s['PD']))} & & {br(sum(s['PGmax'][k] for k in s['ger']), 0)} & \\\\",
          r'\bottomrule', r'\end{tabular}']
    grava('tab_barras', L)


def tab_circuitos_base(res):
    s = res['sistema']
    fb = np.array(res['caso_base']['fluxo'])
    fm = np.array(res['merito']['fluxo'])
    cap = np.array(s['cap'])
    L = [r'\begin{tabular}{lcrrrrrrr}', r'\toprule',
         r'\multirow{2}{*}{Circuito} & \multirow{2}{*}{Tipo} & \multirow{2}{*}{$x$ (pu)} & '
         r'\multirow{2}{*}{Tape} & \multirow{2}{*}{$\varphi$ ($^\circ$)} & \multirow{2}{*}{Cap. (MW)} & '
         r'\multicolumn{2}{c}{Caso base (arquivo)} & Mérito \\',
         r'\cmidrule(lr){7-8}\cmidrule(lr){9-9}',
         r' & & & & & & $P_{km}$ (MW) & Carreg. (\%) & Carreg. (\%) \\', r'\midrule']
    for l in range(len(cap)):
        tr = s['tap'][l] != 1.0 or s['defas_graus'][l] != 0.0
        cb = 100 * abs(fb[l]) / cap[l]
        cm = 100 * abs(fm[l]) / cap[l]
        L.append(f"{rot(s, l)} & {'TR' if tr else 'LT'} & {br(s['x'][l], 4)} & {br(s['tap'][l], 2)} & "
                 f"{br(s['defas_graus'][l], 0)} & {br(cap[l], 0)} & {br(fb[l])} & "
                 f"{negrito(br(cb, 1), cb > 100)} & {negrito(br(cm, 1), cm > 100)} \\\\")
    L += [r'\bottomrule', r'\end{tabular}']
    grava('tab_circuitos_base', L, sep=4)


def tab_despachos(res):
    """Despacho do arquivo, por ordem de mérito e do FPO (Item 1)."""
    s = res['sistema']
    pb, pm, p1 = res['caso_base']['PG'], res['merito']['PG'], res['item1']['PG']
    L = [r'\begin{tabular}{lrrrrr}', r'\toprule',
         r'Gerador & Custo (\$/MW) & $P_G^{m\acute{a}x}$ (MW) & Arquivo (MW) & Mérito (MW) & FPO (MW) \\',
         r'\midrule']
    for k in s['ger']:
        b = s['num'][k]
        L.append(f"G{b} & {br(s['custo'][k], 0)} & {br(s['PGmax'][k], 0)} & "
                 f"{negrito(br(pb[k]), pb[k] > s['PGmax'][k] + 1e-6)} & {br(pm[k])} & {br(p1[k])} \\\\")
    L += [r'\midrule',
          f"Total & & {br(sum(s['PGmax'][k] for k in s['ger']), 0)} & {br(sum(pb))} & {br(sum(pm))} & {br(sum(p1))} \\\\",
          f"\\multicolumn{{3}}{{l}}{{Custo (\\$/h)}} & {br(res['caso_base']['custo'])} & {br(res['merito']['custo'])} & {br(res['item1']['z'])} \\\\",
          f"\\multicolumn{{3}}{{l}}{{Circuitos acima da capacidade}} & 3 & 3 & 0 \\\\",
          r'\bottomrule', r'\end{tabular}']
    grava('tab_despachos', L)


def tab_geradores(res, ch, nome):
    s = res['sistema']
    d = res[ch]
    L = [r'\begin{tabular}{lrrrrrl}', r'\toprule',
         r'Gerador & $P_G$ (MW) & $P_G^{m\acute{a}x}$ (MW) & $c_i$ (\$/MW) & $\lambda_k$ (\$/MW) & '
         r'$\pi_i^{m\acute{a}x}$ (\$/MW) & Situação \\', r'\midrule']
    for k in s['ger']:
        b = s['num'][k]
        pg, pmax = d['PG'][k], s['PGmax'][k]
        sit = 'no máximo' if pg >= pmax - 1e-6 else ('no mínimo' if pg <= s['PGmin'][k] + 1e-6 else 'marginal')
        L.append(f"G{b} & {br(pg, 2)} & {br(pmax, 0)} & {br(s['custo'][k], 0)} & {br(d['lam'][k])} & "
                 f"{br(d['pi_max'][k])} & {sit} \\\\")
    L += [r'\midrule', f"Total & {br(sum(d['PG']))} & {br(sum(s['PGmax'][k] for k in s['ger']), 0)} & & & & \\\\",
          r'\bottomrule', r'\end{tabular}']
    grava(nome, L, sep=5)


def tab_cortes(res, ch, nome):
    s = res['sistema']
    d = res[ch]
    L = [r'\begin{tabular}{crrrrrl}', r'\toprule',
         r'Barra & $P_D$ (MW) & $r_k$ (MW) & Atendido (MW) & $\lambda_k$ (\$/MW) & $\rho_k^{m\acute{i}n}$ (\$/MW) & Situação \\',
         r'\midrule']
    for k in s['car']:
        b = s['num'][k]
        pd, r = d['PD'][k], d['r'][k]
        sit = 'sem corte' if r <= 1e-6 else ('corte total' if r >= pd - 1e-6 else 'corte parcial')
        L.append(f"{b} & {br(pd)} & {br(r)} & {br(pd - r)} & {br(d['lam'][k])} & {br(d['rho_min'][k])} & {sit} \\\\")
    L += [r'\midrule', f"Total & {br(sum(d['PD']))} & {br(sum(d['r']))} & {br(sum(d['PD']) - sum(d['r']))} & & & \\\\",
          r'\bottomrule', r'\end{tabular}']
    grava(nome, L, sep=5)


def tab_barras_res(res, ch, nome):
    s = res['sistema']
    d = res[ch]
    tem_corte = sum(d['r']) > 1e-6
    cab = r'Barra & $\theta_k$ ($^\circ$) & $P_{G}$ (MW) & $P_{D}$ (MW) & '
    cab += (r'$r_k$ (MW) & ' if tem_corte else '')
    cab += r'$P_k$ (MW) & $\lambda_k$ (\$/MW) \\'
    L = [r'\begin{tabular}{c' + 'r' * (6 if tem_corte else 5) + '}', r'\toprule', cab, r'\midrule']
    for k, b in enumerate(s['num']):
        lin = f"{b} & {br(d['theta_graus'][k], 4)} & {br(d['PG'][k]) if k in s['ger'] else '--'} & " \
              f"{br(d['PD'][k]) if d['PD'][k] > 0 else '--'} & "
        if tem_corte:
            lin += (f"{br(d['r'][k])} & " if k in s['car'] else '-- & ')
        lin += f"{br(d['Pinj'][k])} & {br(d['lam'][k])} \\\\"
        L.append(lin)
    tot = f"Total & & {br(sum(d['PG']))} & {br(sum(d['PD']))} & "
    tot += (f"{br(sum(d['r']))} & " if tem_corte else '')
    tot += f"{br(sum(d['Pinj']))} & \\\\"
    L += [r'\midrule', tot, r'\bottomrule', r'\end{tabular}']
    grava(nome, L)


def tab_circuitos_res(res, ch, nome):
    s = res['sistema']
    d = res[ch]
    cap = np.array(s['cap'])
    L = [r'\begin{tabular}{lrrrrl}', r'\toprule',
         r'Circuito & $P_{km}$ (MW) & Cap. (MW) & Carreg. (\%) & $\mu_{km}$ (\$/MW) & Restrição \\', r'\midrule']
    for l in range(len(cap)):
        f = d['fluxo'][l]
        c = 100 * abs(f) / cap[l]
        ativo = abs(c - 100) < 1e-4
        mu = d['mu_mais'][l] - d['mu_menos'][l]
        L.append(f"{rot(s, l)} & {negrito(br(f), ativo)} & {br(cap[l], 0)} & {negrito(br(c, 2), ativo)} & "
                 f"{negrito(br(abs(mu)), ativo)} & {'ativa' if ativo else 'não ativa'} \\\\")
    L += [r'\bottomrule', r'\end{tabular}']
    grava(nome, L)


def tab_decomposicao(res, ch, nome):
    """β_{l,k}, parcelas -β_{l,k}·μ_l, λ_k e verificação por perturbação (0,1 MW)."""
    s = res['sistema']
    d = res[ch]
    a = res['analises'][ch]
    contrib = np.array(a['contrib'])
    beta = np.array(a['beta'])
    ativos = d['ativos']
    na = len(ativos)
    nomes = [rot(s, l).split()[0] for l in ativos]
    L = [r'\begin{tabular}{c' + 'r' * na + '|' + 'r' * na + 'rr}', r'\toprule',
         r'\multirow{2}{*}{Barra} & \multicolumn{' + str(na) + r'}{c|}{$\beta_{l,k}$} & '
         r'\multicolumn{' + str(na) + r'}{c}{$-\beta_{l,k}\,\mu_l$ (\$/MW)} & '
         r'\multirow{2}{*}{$\lambda_k$ (\$/MW)} & \multirow{2}{*}{$\Delta z/\Delta P_{Dk}$} \\',
         ' & ' + ' & '.join(nomes) + ' & ' + ' & '.join(nomes) + r' & & \\', r'\midrule']
    for k, b in enumerate(s['num']):
        bt = ' & '.join(br(beta[l][k], 4) for l in ativos)
        parc = ' & '.join(br(contrib[l][k], 2, sinal=True) for l in ativos)
        L.append(f"{b} & {bt} & {parc} & {br(d['lam'][k])} & {br(a['pert_carga'][k])} \\\\")
    mus = ' & '.join(br(d['mu_mais'][l] - d['mu_menos'][l]) for l in ativos)
    L += [r'\midrule', r'$\mu_l$ (\$/MW) & ' + mus + ' & ' + ' & ' * (na - 1) + r' & & \\',
          r'\bottomrule', r'\end{tabular}']
    grava(nome, L)


def tab_beta(res, ch, nome):
    s = res['sistema']
    d = res[ch]
    a = res['analises'][ch]
    beta = np.array(a['beta'])
    ativos = d['ativos']
    nomes = [rot(s, l).split()[0] for l in ativos]
    L = [r'\begin{tabular}{l' + 'r' * len(s['num']) + '}', r'\toprule',
         'Circuito & ' + ' & '.join(str(b) for b in s['num']) + r' \\', r'\midrule']
    for l, n in zip(ativos, nomes):
        L.append(f'LT {n} & ' + ' & '.join(br(beta[l][k], 3) for k in range(len(s['num']))) + r' \\')
    L += [r'\bottomrule', r'\end{tabular}']
    grava(nome, L)


def tab_redespacho(res, ch, nome):
    s = res['sistema']
    d = res[ch]
    a = res['analises'][ch]
    un = a['unidades']
    cab = ' & '.join((f'$\\Delta P_{{G{s["num"][k]}}}$' if t == 'G' else f'$\\Delta r_{{{s["num"][k]}}}$')
                     for t, k, _ in un)
    custos = ' & '.join(br(c, 0) for _, _, c in un)
    L = [r'\begin{tabular}{c' + 'r' * (len(un) + 1) + '}', r'\toprule',
         r'+1 MW na barra & ' + cab + r' & $\sum c\,\Delta$ (\$/MW) \\',
         r'\midrule', r'\textit{custo (\$/MW)} & ' + ' & '.join(f'\\textit{{{br(c, 0)}}}' for _, _, c in un) + r' & \\',
         r'\midrule']
    for k, b in enumerate(s['num']):
        dd = a['redespacho'][str(b)]
        custo = sum(x * c for x, (_, _, c) in zip(dd, un))
        L.append(f"{b} & " + ' & '.join(br(x, 4, sinal=True) for x in dd) + f" & {br(custo)} \\\\")
    L += [r'\bottomrule', r'\end{tabular}']
    grava(nome, L)


def tab_Bp(res):
    s = res['sistema']
    B = np.array(res['item2']['Bp'])
    n = len(s['num'])
    L = [r'\begin{tabular}{c' + 'r' * n + '}', r'\toprule',
         ' & ' + ' & '.join(str(b) for b in s['num']) + r' \\', r'\midrule']
    for i in range(n):
        cel = []
        for j in range(n):
            v = B[i][j]
            txt = '$\\cdot$' if abs(v) < 1e-12 else br(v, 2)
            if i == s['ref'] or j == s['ref']:
                txt = f'\\textcolor{{gray}}{{{txt}}}'
            cel.append(txt)
        L.append(f"{s['num'][i]} & " + ' & '.join(cel) + r' \\')
    L += [r'\bottomrule', r'\end{tabular}']
    grava('tab_Bp', L, sep=3.2)


def tab_validacao_barras(res, ch_fpo, ch_dc, nome):
    s = res['sistema']
    d, v = res[ch_fpo], res[ch_dc]
    Pphi = res['item2']['Pphi']
    L = [r'\begin{tabular}{crrrrrr}', r'\toprule',
         r'\multirow{2}{*}{Barra} & \multirow{2}{*}{$P_k^{esp}$ (MW)} & \multirow{2}{*}{$P^{\varphi}_k$ (MW)} & '
         r'\multicolumn{3}{c}{$\theta_k$ ($^\circ$)} & \multirow{2}{*}{$P_{G}$ calc. (MW)} \\',
         r'\cmidrule(lr){4-6}', r' & & & FPO & Fluxo DC & Diferença & \\', r'\midrule']
    for k, b in enumerate(s['num']):
        pesp = '(ref.)' if k == s['ref'] else br(d['PG'][k] + d['r'][k] - d['PD'][k])
        pg = br(v['PG'][k]) if k == s['ref'] else '--'
        dif = v['theta_graus'][k] - d['theta_graus'][k]
        L.append(f"{b} & {pesp} & {br(Pphi[k]) if abs(Pphi[k]) > 1e-9 else '--'} & "
                 f"{br(d['theta_graus'][k], 5)} & {br(v['theta_graus'][k], 5)} & {sci(dif)} & {pg} \\\\")
    L += [r'\bottomrule', r'\end{tabular}']
    grava(nome, L)


def tab_validacao_circuitos(res, ch_fpo, ch_dc, nome):
    s = res['sistema']
    d, v = res[ch_fpo], res[ch_dc]
    cap = np.array(s['cap'])
    L = [r'\begin{tabular}{lrrrrc}', r'\toprule',
         r'Circuito & FPO (MW) & Fluxo DC (MW) & Diferença (MW) & Carreg. (\%) & Atende? \\',
         r'\midrule']
    for l in range(len(cap)):
        f1, f2 = d['fluxo'][l], v['fluxo'][l]
        c = 100 * abs(f2) / cap[l]
        L.append(f"{rot(s, l)} & {br(f1, 4)} & {br(f2, 4)} & {sci(f2 - f1)} & {br(c, 2)} & "
                 f"{'sim' if c <= 100 + 1e-6 else 'não'} \\\\")
    L += [r'\bottomrule', r'\end{tabular}']
    grava(nome, L)


def tab_regimes(res):
    s = res['sistema']
    PD = sum(s['PD'])
    L = [r'\begin{tabular}{rrllll}', r'\toprule',
         r'\multicolumn{2}{c}{Carga (\% do original)} & Geradores no & Unidades & Circuitos & \\',
         r'\cmidrule(lr){1-2}',
         r'de & até & limite máximo & marginais & ativos & $\lambda_6$ (\$/MW) \\', r'\midrule']
    for rg in res['regimes_carga']:
        g = ', '.join(x.split('(')[0] for x in rg['no_limite'])
        m = ', '.join(x.replace('r', 'r$_{') + '}$' if x.startswith('r') else x for x in rg['marginais'])
        L.append(f"{br(100 * rg['inicio'], 2)} & {br(100 * rg['fim'], 2)} & {g} & {m} & "
                 f"{', '.join(rg['ativos'])} & {br(rg['lam'][5])} \\\\")
    L += [r'\bottomrule', r'\end{tabular}']
    grava('tab_regimes', L)


def tab_regimes_cap34(res):
    L = [r'\begin{tabular}{rrrllrr}', r'\toprule',
         r'\multicolumn{2}{c}{Capacidade de 3-4} & $\mu_{3\text{-}4}$ & Unidades & Circuitos & $\lambda_4$ & '
         r'Redução de $z$ \\',
         r'\cmidrule(lr){1-2}',
         r'de (MW) & até (MW) & (\$/MW) & marginais & ativos & (\$/MW) & no trecho (\$/h) \\', r'\midrule']
    total = 0.0
    for rg in res['regimes_cap34']:
        fim = rg['fim'] if rg['mu'] > 1e-9 else None
        red = rg['mu'] * (rg['fim'] - rg['inicio']) if fim else 0.0
        total += red
        m = ', '.join(x.replace('r', 'r$_{') + '}$' if x.startswith('r') else x for x in rg['marginais'])
        ate = br(rg['fim'], 2) if fim else r'$\infty$'
        L.append(f"{br(rg['inicio'], 2)} & {ate} & {br(rg['mu'])} & "
                 f"{m} & {', '.join(rg['ativos'])} & {br(rg['lam'][3])} & {br(red)} \\\\")
    L += [r'\midrule', f"\\multicolumn{{6}}{{l}}{{Total (de 80~MW até capacidade ilimitada)}} & {br(total)} \\\\",
          r'\bottomrule', r'\end{tabular}']
    grava('tab_regimes_cap34', L, sep=5)


def tab_restricoes(res, ch, nome):
    """Restrições de desigualdade ativas e não ativas, com os multiplicadores."""
    s = res['sistema']
    d = res[ch]
    num = s['num']
    ativos = d['ativos']
    nl = len(s['cap'])
    fl_at = ', '.join(f"{rot(s, l).split()[0]} ({br(abs(d['mu_mais'][l] - d['mu_menos'][l]))})" for l in ativos)
    gmax = [k for k in s['ger'] if d['PG'][k] >= s['PGmax'][k] - 1e-6]
    gmin = [k for k in s['ger'] if d['PG'][k] <= s['PGmin'][k] + 1e-6]
    rz = [k for k in s['car'] if d['r'][k] <= 1e-6]
    rt = [k for k in s['car'] if d['r'][k] >= d['PD'][k] - 1e-6]

    def lista_g(ks, mult=None):
        if not ks:
            return '--'
        if mult is None:
            return ', '.join(f'G{num[k]}' for k in ks)
        return ', '.join(f'G{num[k]} ({br(d[mult][k])})' for k in ks)

    def lista_b(ks, mult=None):
        if not ks:
            return '--'
        if mult is None:
            return ', '.join(str(num[k]) for k in ks)
        return ', '.join(f'{num[k]} ({br(d[mult][k])})' for k in ks)

    nao_g = lambda ks: 'todos' if not ks else (lista_g([k for k in s['ger'] if k not in ks]) if len(ks) < len(s['ger']) else '--')
    nao_b = lambda ks: lista_b([k for k in s['car'] if k not in ks]) if len(ks) < len(s['car']) else '--'
    n_at = len(ativos) + len(gmax) + len(gmin) + len(rz) + len(rt)
    L = [r'\begin{tabular}{>{\raggedright\arraybackslash}p{0.27\linewidth}'
         r'>{\raggedright\arraybackslash}p{0.44\linewidth}>{\raggedright\arraybackslash}p{0.21\linewidth}}',
         r'\toprule',
         r'Restrição & Ativas (multiplicador em \$/MW) & Não ativas \\', r'\midrule',
         f"Fluxo nos circuitos, $|P_{{km}}| \\le P_{{km}}^{{m\\acute{{a}}x}}$ ({2 * nl}) & {fl_at}, no sentido De$\\to$Para "
         f"($\\mu^{{+}}$) & as outras {2 * nl - len(ativos)} \\\\",
         f"Geração máxima ({len(s['ger'])}) & {lista_g(gmax, 'pi_max')} ($\\pi^{{m\\acute{{a}}x}}$) & {nao_g(gmax)} \\\\",
         f"Geração mínima ({len(s['ger'])}) & {lista_g(gmin, 'pi_min')} & {nao_g(gmin)} \\\\",
         f"Corte nulo, $r_k \\ge 0$ ({len(s['car'])}) & barras {lista_b(rz, 'rho_min')} ($\\rho^{{m\\acute{{i}}n}}$) & "
         f"{('barras ' + nao_b(rz)) if len(rz) < len(s['car']) else '--'} \\\\",
         f"Corte total, $r_k \\le P_{{Dk}}$ ({len(s['car'])}) & {lista_b(rt, 'rho_max')} & "
         f"{'todas' if not rt else nao_b(rt)} \\\\",
         r'\midrule',
         f"Total de desigualdades ativas & {n_at} & \\\\",
         r'\bottomrule', r'\end{tabular}']
    grava(nome, L)


def tab_comparacao(res):
    s = res['sistema']
    d1, d3 = res['item1'], res['item3']

    def lin(nome, a, b, nd=2):
        return f"{nome} & {br(a, nd)} & {br(b, nd)} \\\\"
    pd1, pd3 = sum(d1['PD']), sum(d3['PD'])
    L = [r'\begin{tabular}{lrr}', r'\toprule', r'Grandeza & Item 1 (100\%) & Item 3 (125\%) \\', r'\midrule',
         lin('Carga total (MW)', pd1, pd3), lin('Geração total (MW)', sum(d1['PG']), sum(d3['PG'])),
         lin('Corte de carga (MW)', sum(d1['r']), sum(d3['r'])),
         lin('Geração disponível não usada (MW)', 530 - sum(d1['PG']), 530 - sum(d3['PG'])),
         lin('Custo de geração (\\$/h)', d1['custo_geracao'], d3['custo_geracao']),
         lin('Custo do corte (\\$/h)', d1['custo_corte'], d3['custo_corte']),
         lin('Custo total $z$ (\\$/h)', d1['z'], d3['z']),
         lin('Custo médio $z/P_D$ (\\$/MW)', d1['z'] / pd1, d3['z'] / pd3),
         lin('Custo sem limites de fluxo (\\$/h)', res['sem_rede']['z1'], res['sem_rede']['z3']),
         lin('Custo do congestionamento (\\$/h)', d1['z'] - res['sem_rede']['z1'], d3['z'] - res['sem_rede']['z3']),
         f"Circuitos no limite & {', '.join(rot(s, l).split()[0] for l in d1['ativos'])} & "
         f"{', '.join(rot(s, l).split()[0] for l in d3['ativos'])} \\\\",
         lin('$\\lambda$ mínimo (\\$/MW)', min(d1['lam']), min(d3['lam'])),
         lin('$\\lambda$ máximo (\\$/MW)', max(d1['lam']), max(d3['lam'])),
         r'\bottomrule', r'\end{tabular}']
    grava('tab_comparacao', L)


def tab_reforcos(res):
    d3 = res['item3']
    s = res['sistema']
    L = [r'\begin{tabular}{lrrrr>{\raggedright\arraybackslash}p{2.7cm}>{\raggedright\arraybackslash}p{1.9cm}}',
         r'\toprule',
         r'Limite retirado & $z$ (\$/h) & Corte (MW) & $P_{G1}$ (MW) & $P_{G3}$ (MW) & '
         r'Corte por barra (MW) & Circuitos ativos \\', r'\midrule']
    cortes3 = '; '.join(f"{s['num'][k]}: {br(d3['r'][k])}" for k in s['car'] if d3['r'][k] > 1e-6)
    L.append(f"nenhum (Item 3) & {br(d3['z'])} & {br(sum(d3['r']))} & {br(d3['PG'][0])} & "
             f"{br(d3['PG'][s['ref']])} & {cortes3} & 2-4, 3-4, 4-6 \\\\")
    for rf in res['reforcos']:
        if rf['unica']:
            por = '; '.join(f'{b}: {br(v)}' for b, v in rf['cortes'].items())
        else:
            por = 'indiferente$^{*}$'
        L.append(f"{rf['circuitos']} & {br(rf['z'])} & {br(rf['corte'])} & {br(rf['PG1'])} & "
                 f"{br(rf['PG3'])} & {por} & {', '.join(rf['ativos']) if rf['ativos'] else 'nenhum'} \\\\")
    L += [r'\bottomrule', r'\end{tabular}']
    grava('tab_reforcos', L, sep=4)


def gerar_tabelas(res=None):
    if res is None:
        res = json.loads(ARQ_RES.read_text(encoding='utf-8'))
    tab_barras(res)
    tab_circuitos_base(res)
    tab_despachos(res)
    for ch, suf in (('item1', '1'), ('item3', '3')):
        tab_geradores(res, ch, f'tab_geradores{suf}')
        tab_barras_res(res, ch, f'tab_barras{suf}')
        tab_circuitos_res(res, ch, f'tab_circuitos{suf}')
        tab_decomposicao(res, ch, f'tab_decomp{suf}')
        tab_redespacho(res, ch, f'tab_redespacho{suf}')
    tab_cortes(res, 'item3', 'tab_cortes3')
    tab_restricoes(res, 'item1', 'tab_restr1')
    tab_restricoes(res, 'item3', 'tab_restr3')
    tab_Bp(res)
    tab_validacao_barras(res, 'item1', 'item2', 'tab_valid_barras')
    tab_validacao_circuitos(res, 'item1', 'item2', 'tab_valid_circuitos')
    tab_regimes(res)
    tab_regimes_cap34(res)
    tab_comparacao(res)
    tab_reforcos(res)
    print(f'Tabelas gravadas em {PASTA}')


if __name__ == '__main__':
    gerar_tabelas()
