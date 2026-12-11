"""
Análises complementares da solução do FPO:

  - despacho por ordem de mérito (sem rede), como referência;
  - decomposição do custo marginal nodal em parcela de energia e de
    congestionamento, usando os fatores de sensibilidade β;
  - redespacho das "unidades marginais" que atende 1 MW adicional numa barra
    (explica de onde vem cada λ_k);
  - verificação numérica dos multiplicadores por perturbação (diferenças
    finitas na carga e na capacidade dos circuitos);
  - verificação de unicidade da solução (faixa de cada variável com custo ótimo);
  - varreduras paramétricas (fator de carga e capacidade de um circuito).
"""

import numpy as np
from scipy.optimize import linprog

from fpo_linearizado import resolver_fpo, montar_pl


# ---------------------------------------------------------------------------
def despacho_merito(sis):
    """Despacho econômico sem rede: carrega os geradores do mais barato ao mais
    caro até atender a carga total. Devolve (PG por barra, corte total)."""
    PG = np.zeros(sis.nb)
    falta = sis.PD.sum()
    for k in sorted(sis.ger, key=lambda g: sis.custo[g]):
        PG[k] = min(sis.PGmax[k], max(falta, sis.PGmin[k]))
        falta -= PG[k]
    return PG, max(falta, 0.0)


# ---------------------------------------------------------------------------
def decomposicao_lmp(sol):
    """λ_k = λ_ref - Σ_l β_lk·μ_l.
    Devolve (λ_ref, matriz nl x nb com a contribuição de cada circuito, β)."""
    beta = sol.modelo.ptdf()
    lam_ref = sol.lam[sol.sis.ref]
    contrib = -beta * sol.mu[:, None]
    return lam_ref, contrib, beta


# ---------------------------------------------------------------------------
def unidades_marginais(sol):
    """Variáveis de injeção estritamente entre os limites (básicas)."""
    sis = sol.sis
    un = []
    for k in sis.ger:
        if sis.PGmin[k] + 1e-6 < sol.PG[k] < sis.PGmax[k] - 1e-6:
            un.append(('G', k, sis.custo[k]))
    for k in sis.car:
        if 1e-6 < sol.r[k] < sis.PD[k] - 1e-6:
            un.append(('r', k, sol.custo_corte))
    return un


def redespacho_marginal(sol, barra_idx):
    """Como o FPO atende +1 MW de carga na barra 'barra_idx' sem mudar a base:
    só as unidades marginais variam e os circuitos ativos continuam no limite.
    Resolve: Σ Δinj = 1  e  Σ β_l,j·Δinj_j = β_l,barra  (para cada l ativo)."""
    un = unidades_marginais(sol)
    ativos = sol.circuitos_ativos()
    beta = sol.modelo.ptdf()
    n = len(un)
    M = np.zeros((1 + len(ativos), n))
    rhs = np.zeros(1 + len(ativos))
    M[0, :] = 1.0
    rhs[0] = 1.0
    for i, l in enumerate(ativos):
        for j, (_, k, _) in enumerate(un):
            M[1 + i, j] = beta[l, k]
        rhs[1 + i] = beta[l, barra_idx]
    if M.shape[0] == M.shape[1]:
        d = np.linalg.solve(M, rhs)
    else:   # caso degenerado: mínimos quadrados
        d = np.linalg.lstsq(M, rhs, rcond=None)[0]
    custo = sum(dj * cj for dj, (_, _, cj) in zip(d, un))
    return un, d, custo


# ---------------------------------------------------------------------------
def perturbacao_carga(sis, sol, dP=1.0):
    """Δz/ΔP ao acrescentar dP MW de carga em cada barra (compara com λ_k)."""
    out = []
    for k in range(sis.nb):
        PD = sis.PD.copy()
        PD[k] += dP
        s2 = resolver_fpo(sis, sol.custo_corte, sol.modelo.convencao, PD=PD)
        out.append((s2.z - sol.z) / dP)
    return np.array(out)


def perturbacao_capacidade(sis, sol, dC=1.0, circuitos=None):
    """-Δz/ΔC ao aumentar a capacidade de cada circuito ativo (compara com μ)."""
    circuitos = sol.circuitos_ativos() if circuitos is None else circuitos
    out = {}
    for l in circuitos:
        cap = sis.cap.copy()
        cap[l] += dC
        s2 = resolver_fpo(sis, sol.custo_corte, sol.modelo.convencao, cap=cap)
        out[l] = -(s2.z - sol.z) / dC
    return out


# ---------------------------------------------------------------------------
def faixas_otimas(sol, tol_abs=1e-6):
    """Para cada PG e cada r, mínimo e máximo possíveis entre as soluções de
    mesmo custo ótimo (acrescenta a restrição cᵀx <= z*). Faixa nula em todas
    => a solução ótima é única nessas variáveis."""
    sis = sol.sis
    pl = montar_pl(sis, sol.custo_corte, sol.modelo.convencao, cap=sol.cap, PD=sol.PD)
    c = pl['c']
    Aub = np.vstack([pl['Aub'], c])
    bub = np.r_[pl['bub'], sol.z + tol_abs]
    nv = len(c)
    faixas = {}
    for nome, idxs, barras in (('PG', pl['iG'], sis.ger), ('r', pl['iR'], sis.car)):
        for j, k in zip(idxs, barras):
            e = np.zeros(nv)
            e[j] = 1.0
            kw = dict(A_ub=Aub, b_ub=bub, A_eq=pl['Aeq'], b_eq=pl['beq'],
                      bounds=pl['lim'], method='highs-ds')
            lo = linprog(e, **kw)
            hi = linprog(-e, **kw)
            faixas[(nome, k)] = (lo.x[j], hi.x[j])
    return faixas


# ---------------------------------------------------------------------------
def varredura_carga(sis, fatores, custo_corte, convencao=None):
    """Resolve o FPO para vários fatores de carga (todas as cargas escaladas)."""
    sols = []
    for f in fatores:
        sols.append(resolver_fpo(sis.com_carga(f), custo_corte, convencao))
    return sols


def varredura_capacidade(sis, l, caps, custo_corte, convencao=None):
    """Resolve o FPO variando a capacidade do circuito l."""
    sols = []
    for c in caps:
        cap = sis.cap.copy()
        cap[l] = c
        sols.append(resolver_fpo(sis, custo_corte, convencao, cap=cap))
    return sols


# ---------------------------------------------------------------------------
def assinatura(sol, tol=1e-7):
    """Identifica a 'base' da solução: situação de cada gerador, barras com
    corte e circuitos no limite. Enquanto a assinatura não muda, os
    multiplicadores também não mudam (o PL continua na mesma base)."""
    sis = sol.sis
    sit = sol.situacao_geradores()
    ger = tuple((int(sis.num[k]), sit[k]) for k in sis.ger)
    corte = tuple((int(sis.num[k]), 'total' if sol.r[k] >= sol.PD[k] - tol else 'parcial')
                  for k in sis.car if sol.r[k] > tol)
    ativos = tuple(int(l) for l in sol.circuitos_ativos())
    return ger, corte, ativos


def regimes(resolver, t0, t1, passo):
    """Percorre o parâmetro t de t0 a t1 e localiza (por bisseção) os valores
    em que a assinatura da solução muda. 'resolver(t)' devolve a SolucaoFPO.
    A assinatura de cada regime é a dos pontos da grade (fora das fronteiras,
    onde a solução é degenerada). Devolve lista de dicionários
    {inicio, fim, assinatura, sol (no meio do regime)}."""
    ts = np.arange(t0, t1 + passo / 2, passo)
    sigs = [assinatura(resolver(t)) for t in ts]
    fronteiras, assin = [ts[0]], [sigs[0]]
    for i in range(1, len(ts)):
        if sigs[i] != sigs[i - 1]:
            lo, hi = ts[i - 1], ts[i]
            for _ in range(50):
                mid = 0.5 * (lo + hi)
                if assinatura(resolver(mid)) == sigs[i - 1]:
                    lo = mid
                else:
                    hi = mid
            fronteiras.append(hi)
            assin.append(sigs[i])
    fronteiras.append(ts[-1])
    out = []
    for j, a in enumerate(assin):
        ini, fim = fronteiras[j], fronteiras[j + 1]
        out.append(dict(inicio=ini, fim=fim, assinatura=a, sol=resolver(0.5 * (ini + fim))))
    return out
