"""
EC4 - Fluxo de Potência Ótimo linearizado (Análise de SEP II - UFSJ)

Executa:
  0. caso base do arquivo (fluxo DC com o despacho especificado) e despacho
     por ordem de mérito, para verificar o atendimento dos limites;
  1. Item 1: FPO DC com minimização do custo de produção + corte de carga;
  2. Item 2: validação do Item 1 com fluxo DC simples (sem perdas);
  3. Item 3: FPO com todas as cargas em 125% do valor original (+ validação);
  4. análises complementares (verificação dos multiplicadores, decomposição
     dos custos marginais, unicidade, varreduras paramétricas).

Uso:   python main_ec4.py [arquivo_de_dados]
Saídas: texto no terminal e em ../resultados/, figuras em ../relatorio/figuras/
"""

import sys
import json
from pathlib import Path
import numpy as np

from leitura_dados import ler_dados
from modelo_dc import CONVENCAO_DEFASAGEM
from fpo_linearizado import resolver_fpo, verificar_kkt, CUSTO_CORTE
from fluxo_dc import fluxo_dc
import analises as an

AQUI = Path(__file__).resolve().parent
PASTA_RES = AQUI.parent / 'resultados'
FATOR_CARGA_ITEM3 = 1.25

_saida = []


def p(txt=''):
    """Imprime e guarda o texto para o arquivo de resultados."""
    print(txt)
    _saida.append(txt)


def titulo(txt):
    p()
    p('=' * 78)
    p(txt)
    p('=' * 78)


# ---------------------------------------------------------------------------
def imprime_sistema(sis):
    titulo('DADOS DO SISTEMA')
    p(f'Arquivo: {Path(sis.nome_arquivo).name}   |   barras: {sis.nb}   '
      f'circuitos: {sis.nl}   referência: barra {sis.num[sis.ref]}')
    p(f'Convenção da defasagem: {CONVENCAO_DEFASAGEM}   |   custo do corte: {CUSTO_CORTE:.0f} $/MW')
    p(f'Carga total: {sis.PD.sum():.2f} MW   |   capacidade de geração: '
      f'{sis.PGmax[sis.ger].sum():.2f} MW')
    p()
    p(' Barra  Tipo   PD (MW)  PGesp (MW)  PGmin  PGmax  Custo ($/MW)')
    for k in range(sis.nb):
        g = k in sis.ger
        p(f'{sis.num[k]:5d}   {sis.tipo[k]:3s} {sis.PD[k]:9.2f} '
          f'{(sis.PGesp[k] if g else 0):10.2f} '
          f'{(sis.PGmin[k] if g else 0):6.1f} {(sis.PGmax[k] if g else 0):6.1f} '
          f'{(sis.custo[k] if g else 0):10.2f}')


def imprime_fluxo_caso(sis, nome, PG, r=None):
    """Fluxo DC de um despacho qualquer e verificação de limites."""
    res = fluxo_dc(sis, PG, r)
    titulo(f'FLUXO DC - {nome}')
    custo = float(sis.custo @ res.PG)
    p(f'Geração da referência (barra {sis.num[sis.ref]}): {res.PG[sis.ref]:.2f} MW '
      f'(limite {sis.PGmin[sis.ref]:.0f}-{sis.PGmax[sis.ref]:.0f} MW)   custo: {custo:.2f} $/h')
    viol_g = [k for k in sis.ger if res.PG[k] > sis.PGmax[k] + 1e-6 or res.PG[k] < sis.PGmin[k] - 1e-6]
    p('Geradores fora dos limites: ' + (', '.join(
        f'G{sis.num[k]} = {res.PG[k]:.2f} MW' for k in viol_g) or 'nenhum'))
    p(' Circuito     P (MW)   Cap (MW)  Carreg (%)')
    for l in range(sis.nl):
        carr = 100 * abs(res.fluxo[l]) / sis.cap[l]
        p(f'{sis.rotulo_circuito(l):>10s} {res.fluxo[l]:10.2f} {sis.cap[l]:9.1f} {carr:10.1f}'
          + ('   <-- VIOLAÇÃO' if carr > 100 + 1e-6 else ''))
    return res


def imprime_fpo(sol, nome):
    sis = sol.sis
    titulo(f'FPO LINEARIZADO - {nome}')
    p(f'Status: {sol.mensagem}')
    p(f'Custo total: {sol.z:.4f} $/h  (geração {sol.custo_geracao:.4f} + '
      f'corte {sol.custo_corte_total:.4f})')
    p(f'Carga total: {sis.PD.sum():.4f} MW | geração: {sol.PG.sum():.4f} MW | '
      f'corte: {sol.r.sum():.4f} MW')
    p()
    p(' Barra  θ (graus)   PG (MW)   PD (MW)    r (MW)  Pinj (MW)   λ ($/MW)')
    for k in range(sis.nb):
        p(f'{sis.num[k]:5d} {np.rad2deg(sol.theta[k]):10.4f} {sol.PG[k]:9.4f} '
          f'{sis.PD[k]:9.4f} {sol.r[k]:9.4f} {sol.Pinj[k]:10.4f} {sol.lam[k]:10.4f}')
    p()
    p(' Circuito     P (MW)   Cap (MW)  Carreg (%)   μ+ ($/MW)   μ- ($/MW)')
    for l in range(sis.nl):
        ativo = abs(abs(sol.fluxo[l]) - sis.cap[l]) <= 1e-6
        p(f'{sis.rotulo_circuito(l):>10s} {sol.fluxo[l]:10.4f} {sis.cap[l]:9.1f} '
          f'{sol.carregamento[l]:10.2f} {sol.mu_mais[l]:11.4f} {sol.mu_menos[l]:11.4f}'
          + ('   ATIVA' if ativo else ''))
    p()
    p(' Gerador  PG (MW)  Faixa (MW)   Custo   λ_barra   π_max    π_min   Situação')
    sit = sol.situacao_geradores()
    for k in sis.ger:
        p(f'  G{sis.num[k]:<3d} {sol.PG[k]:9.4f}  {sis.PGmin[k]:4.0f}-{sis.PGmax[k]:<4.0f} '
          f'{sis.custo[k]:8.2f} {sol.lam[k]:9.4f} {sol.pi_max[k]:8.4f} {sol.pi_min[k]:8.4f}   {sit[k]}')
    p()
    p(' Corte   r (MW)   PD (MW)   λ_barra   ρ_max      ρ_min')
    for k in sis.car:
        p(f'  r{sis.num[k]:<3d} {sol.r[k]:9.4f} {sis.PD[k]:9.4f} {sol.lam[k]:9.4f} '
          f'{sol.rho_max[k]:9.4f} {sol.rho_min[k]:10.4f}')
    kkt = verificar_kkt(sol)
    p()
    p('Verificação das condições KKT (maiores resíduos):')
    for chave, v in kkt.items():
        p(f'   {chave:18s} {v: .3e}')


def imprime_analises(sis, sol, nome, perturbar=True):
    titulo(f'ANÁLISES COMPLEMENTARES - {nome}')
    lam_ref, contrib, beta = an.decomposicao_lmp(sol)
    ativos = sol.circuitos_ativos()
    p(f'Decomposição λ_k = λ_ref + Σ(-β_lk·μ_l)   (λ_ref = λ_{sis.num[sis.ref]} = {lam_ref:.4f})')
    cab = ''.join(f'{sis.rotulo_circuito(l):>14s}' for l in ativos)
    p(' Barra   λ_ref' + cab + '      soma     λ (FPO)')
    for k in range(sis.nb):
        parc = ''.join(f'{contrib[l, k]:14.4f}' for l in ativos)
        soma = lam_ref + contrib[:, k].sum()
        p(f'{sis.num[k]:5d} {lam_ref:8.2f}{parc} {soma:10.4f} {sol.lam[k]:10.4f}')
    p()
    p('Fatores de sensibilidade β (circuitos ativos):')
    p(' Barra' + cab)
    for k in range(sis.nb):
        p(f'{sis.num[k]:5d}' + ''.join(f'{beta[l, k]:14.5f}' for l in ativos))

    un = an.unidades_marginais(sol)
    p()
    p('Unidades marginais: ' + ', '.join(
        f'{t}{sis.num[k]} ({c:.0f} $/MW)' for t, k, c in un))
    p('Redespacho para atender +1 MW de carga em cada barra (base inalterada):')
    p(' Barra' + ''.join(f'{t + str(sis.num[k]):>10s}' for t, k, _ in un) + '   custo ($/MW)')
    redesp = {}
    for k in range(sis.nb):
        _, d, custo = an.redespacho_marginal(sol, k)
        redesp[int(sis.num[k])] = d.tolist()
        p(f'{sis.num[k]:5d}' + ''.join(f'{v:10.4f}' for v in d) + f'   {custo:10.4f}')

    pert_c, pert_cap, pert_c1, pert_cap1 = None, None, None, None
    if perturbar:
        pert_c = an.perturbacao_carga(sis, sol, 0.1)
        pert_c1 = an.perturbacao_carga(sis, sol, 1.0)
        p()
        p('Verificação de λ por perturbação da carga de cada barra:')
        p(' Barra   λ (FPO)   Δz/ΔP (0,1 MW)   Δz/ΔP (1 MW)')
        for k in range(sis.nb):
            p(f'{sis.num[k]:5d} {sol.lam[k]:10.4f} {pert_c[k]:14.4f} {pert_c1[k]:14.4f}')
        pert_cap = an.perturbacao_capacidade(sis, sol, 0.1)
        pert_cap1 = an.perturbacao_capacidade(sis, sol, 1.0)
        p('Verificação de μ por perturbação da capacidade dos circuitos ativos:')
        for l in pert_cap:
            p(f'   {sis.rotulo_circuito(l):>10s}   μ = {sol.mu[l]:10.4f}   '
              f'-Δz/ΔC (0,1 MW) = {pert_cap[l]:10.4f}   -Δz/ΔC (1 MW) = {pert_cap1[l]:10.4f}')
    return dict(lam_ref=lam_ref, contrib=contrib, beta=beta, unidades=un,
                redespacho=redesp, pert_carga=pert_c, pert_cap=pert_cap,
                pert_carga_1MW=pert_c1, pert_cap_1MW=pert_cap1)


def compara_fpo_fluxo(sol, nome):
    """Item 2: fluxo DC com o despacho do FPO e comparação."""
    sis = sol.sis
    res = fluxo_dc(sis, sol.PG, sol.r)
    titulo(f'VALIDAÇÃO POR FLUXO DC - {nome}')
    p(f'Geração da referência: FPO = {sol.PG[sis.ref]:.6f} MW | '
      f'fluxo DC = {res.PG[sis.ref]:.6f} MW')
    p(' Barra   θ FPO (°)   θ DC (°)    Δθ (°)     Pinj FPO   Pinj DC')
    for k in range(sis.nb):
        p(f'{sis.num[k]:5d} {np.rad2deg(sol.theta[k]):10.5f} {np.rad2deg(res.theta[k]):10.5f} '
          f'{np.rad2deg(res.theta[k] - sol.theta[k]):10.2e} {sol.Pinj[k]:10.4f} {res.Pinj[k]:10.4f}')
    p(' Circuito   P FPO (MW)  P DC (MW)    ΔP (MW)   Carreg (%)  Cap')
    for l in range(sis.nl):
        carr = 100 * abs(res.fluxo[l]) / sis.cap[l]
        p(f'{sis.rotulo_circuito(l):>10s} {sol.fluxo[l]:11.5f} {res.fluxo[l]:10.5f} '
          f'{res.fluxo[l] - sol.fluxo[l]:10.2e} {carr:10.2f}  {"ok" if carr <= 100 + 1e-6 else "VIOLA"}')
    dth = np.max(np.abs(res.theta - sol.theta))
    dfl = np.max(np.abs(res.fluxo - sol.fluxo))
    dpg = abs(res.PG[sis.ref] - sol.PG[sis.ref])
    viol_f = int(np.sum(np.abs(res.fluxo) > sis.cap + 1e-6))
    viol_g = int(sum(res.PG[k] > sis.PGmax[k] + 1e-6 or res.PG[k] < sis.PGmin[k] - 1e-6 for k in sis.ger))
    p(f'Maior |Δθ| = {np.rad2deg(dth):.2e} graus | maior |ΔP_km| = {dfl:.2e} MW | '
      f'|ΔPG_ref| = {dpg:.2e} MW')
    p(f'Balanço: Σ PG + Σ r - Σ PD = {res.PG.sum() + sol.r.sum() - sis.PD.sum():.2e} MW')
    p(f'Circuitos acima da capacidade: {viol_f} | geradores fora dos limites: {viol_g}')
    return res, dict(dth_graus=float(np.rad2deg(dth)), dfluxo=float(dfl), dPGref=float(dpg),
                     viol_fluxo=viol_f, viol_ger=viol_g)


def imprime_regimes(sis, regs, nome, l_mu=None):
    """Imprime a tabela de regimes e devolve uma lista serializável."""
    out = []
    for rg in regs:
        ger, corte, ativos = rg['assinatura']
        s = rg['sol']
        marg = [f'G{g}' for g, t in ger if t == 'marginal'] + [f'r{b}' for b, t in corte if t == 'parcial']
        nolim = [f'G{g}({t})' for g, t in ger if t != 'marginal']
        circ = [sis.rotulo_circuito(l).split()[0] for l in ativos]
        txt = (f'  {nome} {rg["inicio"]:.6f} a {rg["fim"]:.6f} | no limite: {" ".join(nolim)} | '
               f'marginais: {" ".join(marg)} | ativos: {", ".join(circ) or "-"}')
        if l_mu is not None:
            txt += f' | mu = {s.mu[l_mu]:.4f}'
        p(txt)
        out.append(dict(inicio=float(rg['inicio']), fim=float(rg['fim']),
                        no_limite=nolim, marginais=marg, ativos=circ,
                        lam=s.lam.tolist(), mu=None if l_mu is None else float(s.mu[l_mu])))
    return out


# ---------------------------------------------------------------------------
def solucao_para_dict(sol):
    sis = sol.sis
    return dict(
        z=sol.z, custo_geracao=sol.custo_geracao, custo_corte=sol.custo_corte_total,
        PD=sis.PD.tolist(), theta_graus=np.rad2deg(sol.theta).tolist(), PG=sol.PG.tolist(),
        r=sol.r.tolist(), Pinj=sol.Pinj.tolist(), lam=sol.lam.tolist(),
        fluxo=sol.fluxo.tolist(), carregamento=sol.carregamento.tolist(),
        mu_mais=sol.mu_mais.tolist(), mu_menos=sol.mu_menos.tolist(),
        pi_max=sol.pi_max.tolist(), pi_min=sol.pi_min.tolist(),
        rho_max=sol.rho_max.tolist(), rho_min=sol.rho_min.tolist(),
        ativos=[int(l) for l in sol.circuitos_ativos()],
    )


def main(arquivo=None):
    arquivo = Path(arquivo) if arquivo else AQUI / 'dados_sistema12B_EC4.txt'
    sis = ler_dados(arquivo)
    PASTA_RES.mkdir(exist_ok=True)
    resultados = {'convencao': CONVENCAO_DEFASAGEM, 'custo_corte': CUSTO_CORTE}

    # ---------------- caso base e referência ----------------
    imprime_sistema(sis)
    base = imprime_fluxo_caso(sis, 'CASO BASE (despacho do arquivo)', sis.PGesp)
    PGm, falta = an.despacho_merito(sis)
    merito = imprime_fluxo_caso(sis, 'DESPACHO POR ORDEM DE MÉRITO (sem rede)', PGm)
    resultados['caso_base'] = dict(PG=base.PG.tolist(), fluxo=base.fluxo.tolist(),
                                   theta_graus=np.rad2deg(base.theta).tolist(),
                                   custo=float(sis.custo @ base.PG))
    resultados['merito'] = dict(PG=merito.PG.tolist(), fluxo=merito.fluxo.tolist(),
                                custo=float(sis.custo @ merito.PG))

    # ---------------- Item 1 ----------------
    sol1 = resolver_fpo(sis)
    imprime_fpo(sol1, 'ITEM 1 (carga original)')
    an1 = imprime_analises(sis, sol1, 'ITEM 1')
    faixas1 = an.faixas_otimas(sol1)
    p('Faixa de cada variável entre as soluções de custo ótimo (unicidade):')
    for (t, k), (lo, hi) in faixas1.items():
        p(f'   {t}{sis.num[k]:<3d} [{lo:9.4f} , {hi:9.4f}]')
    resultados['item1'] = solucao_para_dict(sol1)

    # ---------------- Item 2 ----------------
    fdc1, cmp1 = compara_fpo_fluxo(sol1, 'ITEM 2 (despacho do Item 1)')
    resultados['item2'] = dict(theta_graus=np.rad2deg(fdc1.theta).tolist(),
                               fluxo=fdc1.fluxo.tolist(), PG=fdc1.PG.tolist(),
                               Pinj=fdc1.Pinj.tolist(), Pphi=fdc1.Pphi.tolist(),
                               Bp=fdc1.Bp.tolist(), **cmp1)

    # ---------------- Item 3 ----------------
    sis3 = sis.com_carga(FATOR_CARGA_ITEM3)
    p()
    p(f'Item 3: carga total = {sis3.PD.sum():.4f} MW; capacidade de geração = '
      f'{sis3.PGmax[sis3.ger].sum():.4f} MW; déficit mínimo = '
      f'{sis3.PD.sum() - sis3.PGmax[sis3.ger].sum():.4f} MW')
    sol3 = resolver_fpo(sis3)
    imprime_fpo(sol3, f'ITEM 3 (cargas em {100 * FATOR_CARGA_ITEM3:.0f}%)')
    an3 = imprime_analises(sis3, sol3, 'ITEM 3')
    faixas3 = an.faixas_otimas(sol3)
    p('Faixa de cada variável entre as soluções de custo ótimo (unicidade):')
    for (t, k), (lo, hi) in faixas3.items():
        p(f'   {t}{sis.num[k]:<3d} [{lo:9.4f} , {hi:9.4f}]')
    fdc3, cmp3 = compara_fpo_fluxo(sol3, 'ITEM 3 (validação do novo ponto)')
    resultados['item3'] = solucao_para_dict(sol3)
    resultados['item3_fluxo_dc'] = dict(theta_graus=np.rad2deg(fdc3.theta).tolist(),
                                        fluxo=fdc3.fluxo.tolist(), PG=fdc3.PG.tolist(), **cmp3)

    # FPO do Item 3 sem limites de fluxo (separa corte por falta de geração
    # do corte provocado pela transmissão)
    sol3_sem_rede = resolver_fpo(sis3, cap=np.full(sis.nl, 1e6))
    titulo('ITEM 3 SEM LIMITES DE FLUXO (referência)')
    p(f'Custo = {sol3_sem_rede.z:.4f} $/h | corte = {sol3_sem_rede.r.sum():.4f} MW | '
      f'PG = {[round(float(sol3_sem_rede.PG[k]), 4) for k in sis.ger]}')
    sol1_sem_rede = resolver_fpo(sis, cap=np.full(sis.nl, 1e6))
    p(f'(Item 1 sem limites de fluxo: custo = {sol1_sem_rede.z:.4f} $/h)')
    resultados['sem_rede'] = dict(z1=sol1_sem_rede.z, z3=sol3_sem_rede.z,
                                  corte3=float(sol3_sem_rede.r.sum()))

    # Item 3 retirando o limite de cada circuito ativo (quem "causa" o corte?)
    titulo('ITEM 3 - RETIRANDO O LIMITE DOS CIRCUITOS ATIVOS')
    reforcos = []
    ativos3 = list(sol3.circuitos_ativos())
    combinacoes = [[l] for l in ativos3] + [[l for l in ativos3 if sis.num[sis.de[l]] in (3, 4)
                                             and sis.num[sis.para[l]] in (4, 6)]]
    for comb in combinacoes:
        cap = sis.cap.copy()
        cap[comb] = 1e6
        s = resolver_fpo(sis3, cap=cap)
        nome = ' e '.join(sis.rotulo_circuito(l).split()[0] for l in comb)
        cortes = {int(sis.num[k]): float(s.r[k]) for k in sis.car if s.r[k] > 1e-6}
        fx = an.faixas_otimas(s)
        unica = all(hi - lo < 1e-4 for lo, hi in fx.values())
        reforcos.append(dict(circuitos=nome, z=s.z, corte=float(s.r.sum()),
                             PG3=float(s.PG[sis.ref]), PG1=float(s.PG[0]), cortes=cortes,
                             unica=unica,
                             ativos=[sis.rotulo_circuito(l).split()[0] for l in s.circuitos_ativos()]))
        p(f'sem limite em {nome:10s}: custo = {s.z:11.4f} $/h | corte = {s.r.sum():8.4f} MW '
          f'{cortes} | PG1 = {s.PG[0]:7.3f} | PG3 = {s.PG[sis.ref]:7.3f} | ativos: '
          + ', '.join(sis.rotulo_circuito(l).split()[0] for l in s.circuitos_ativos())
          + f" | solução {'única' if unica else 'múltipla'}")
        if not unica:
            p('     faixas: ' + ', '.join(f'{t}{sis.num[k]} [{lo:.2f}, {hi:.2f}]'
                                         for (t, k), (lo, hi) in fx.items() if hi - lo > 1e-4))
    resultados['reforcos'] = reforcos

    # ---------------- varredura do fator de carga ----------------
    fatores = np.round(np.arange(1.00, 1.2501, 0.0025), 4)
    sols_f = an.varredura_carga(sis, fatores, CUSTO_CORTE)
    titulo('VARREDURA DO FATOR DE CARGA')
    p(' Fator   Custo ($/h)   Corte (MW)  ' + ' '.join(f'PG{sis.num[k]:<4d}' for k in sis.ger)
      + '  Circuitos ativos')
    for f, s in zip(fatores, sols_f):
        if abs(f * 400 - round(f * 400)) < 1e-9 and round(f * 400) % 4 == 0:   # imprime de 1 em 1 %
            p(f'{f:6.3f} {s.z:12.2f} {s.r.sum():11.4f}  '
              + ' '.join(f'{s.PG[k]:6.2f}' for k in sis.ger) + '  '
              + ', '.join(sis.rotulo_circuito(l).split()[0] for l in s.circuitos_ativos()))
    resultados['varredura_carga'] = dict(
        fatores=fatores.tolist(), z=[s.z for s in sols_f],
        corte=[float(s.r.sum()) for s in sols_f],
        PG=[[float(s.PG[k]) for k in sis.ger] for s in sols_f],
        lam=[s.lam.tolist() for s in sols_f],
        ativos=[[int(l) for l in s.circuitos_ativos()] for s in sols_f])

    reg_f = an.regimes(lambda t: resolver_fpo(sis.com_carga(t)), 1.0, FATOR_CARGA_ITEM3, 0.0025)
    p()
    p('Regimes ao longo da varredura do fator de carga (mudanças de base):')
    resultados['regimes_carga'] = imprime_regimes(sis, reg_f, 'fator')

    # ---------------- varredura da capacidade do circuito 3-4 (Item 3) ----------------
    l34 = next(l for l in range(sis.nl) if (sis.num[sis.de[l]], sis.num[sis.para[l]]) == (3, 4))
    caps = np.arange(80.0, 140.01, 0.5)
    sols_c = an.varredura_capacidade(sis3, l34, caps, CUSTO_CORTE)
    titulo('ITEM 3 - VARREDURA DA CAPACIDADE DO CIRCUITO 3-4')
    p(' Cap (MW)  Custo ($/h)  Corte (MW)  PG3 (MW)   μ_34   Circuitos ativos')
    for c, s in zip(caps, sols_c):
        if abs(c - round(c / 5) * 5) < 1e-9:
            p(f'{c:8.1f} {s.z:12.2f} {s.r.sum():10.4f} {s.PG[2]:9.4f} {s.mu[l34]:8.2f}  '
              + ', '.join(sis.rotulo_circuito(l).split()[0] for l in s.circuitos_ativos()))
    def _sol_cap(cval):
        cap = sis.cap.copy()
        cap[l34] = cval
        return resolver_fpo(sis3, cap=cap)
    reg_c = an.regimes(_sol_cap, 80.0, 140.0, 0.5)
    p()
    p('Regimes ao longo da varredura da capacidade do circuito 3-4 (Item 3):')
    resultados['regimes_cap34'] = imprime_regimes(sis, reg_c, 'cap', l34)
    resultados['varredura_cap34'] = dict(
        caps=caps.tolist(), z=[s.z for s in sols_c], corte=[float(s.r.sum()) for s in sols_c],
        PG3=[float(s.PG[sis.ref]) for s in sols_c], mu=[float(s.mu[l34]) for s in sols_c],
        ativos=[[int(l) for l in s.circuitos_ativos()] for s in sols_c])

    # ---------------- gravação ----------------
    extra = {}
    for chave, a in (('item1', an1), ('item3', an3)):
        extra[chave] = dict(
            lam_ref=float(a['lam_ref']), contrib=a['contrib'].tolist(), beta=a['beta'].tolist(),
            unidades=[(t, int(k), float(c)) for t, k, c in a['unidades']],
            redespacho=a['redespacho'],
            pert_carga=None if a['pert_carga'] is None else a['pert_carga'].tolist(),
            pert_cap=None if a['pert_cap'] is None else {int(l): v for l, v in a['pert_cap'].items()},
            pert_carga_1MW=None if a['pert_carga_1MW'] is None else a['pert_carga_1MW'].tolist(),
            pert_cap_1MW=None if a['pert_cap_1MW'] is None else {int(l): v for l, v in a['pert_cap_1MW'].items()})
    resultados['analises'] = extra
    resultados['faixas'] = {
        'item1': {f'{t}{sis.num[k]}': v for (t, k), v in faixas1.items()},
        'item3': {f'{t}{sis.num[k]}': v for (t, k), v in faixas3.items()}}
    resultados['sistema'] = dict(
        num=sis.num.tolist(), PD=sis.PD.tolist(), PGmax=sis.PGmax.tolist(),
        PGmin=sis.PGmin.tolist(), custo=sis.custo.tolist(), ger=sis.ger.tolist(),
        car=sis.car.tolist(), de=sis.de.tolist(), para=sis.para.tolist(),
        ncir=sis.ncir.tolist(), x=sis.x.tolist(), cap=sis.cap.tolist(),
        defas_graus=np.rad2deg(sis.defas).tolist(), tap=sis.tap.tolist(), ref=int(sis.ref))

    (PASTA_RES / 'resultados_ec4.txt').write_text('\n'.join(_saida) + '\n', encoding='utf-8')
    with open(PASTA_RES / 'resultados_ec4.json', 'w', encoding='utf-8') as f:
        json.dump(resultados, f, indent=1, ensure_ascii=False)
    print(f'\nResultados gravados em {PASTA_RES}')
    return resultados


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
    # figuras e tabelas do relatório, lidas do JSON gravado (opcional: exige matplotlib)
    try:
        import graficos
        import tabelas_latex
        graficos.gerar_figuras()
        tabelas_latex.gerar_tabelas()
    except Exception as erro:                      # noqa: BLE001
        print(f'(figuras/tabelas não geradas: {erro})')
