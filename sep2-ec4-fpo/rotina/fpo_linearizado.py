"""
Fluxo de Potência Ótimo linearizado (FPO DC) com minimização do custo de
produção e do corte de carga.

    min  z = Σ_i c_i·PG_i + c_r·Σ_k r_k

    s.a. Σ_{i∈k} PG_i + r_k - Σ_m P_km(θ) = PD_k     ∀k            (λ_k)
         -Pmax_l <= P_l(θ) <= Pmax_l                 ∀l      (μ_l+, μ_l-)
         PGmin_i <= PG_i <= PGmax_i                  ∀i  (π_i^min, π_i^max)
         0 <= r_k <= PD_k                            ∀k  (ρ_k^min, ρ_k^max)
         θ_ref = 0

Variáveis: x = [θ_1..θ_nb | PG das barras de geração | r das barras de carga].
O problema é um PL resolvido pelo HiGHS (método dual simplex) via
scipy.optimize.linprog. Os multiplicadores de Lagrange vêm dos "marginals"
do linprog, que são as derivadas ∂z*/∂(lado direito). Como as potências estão
em MW, todos os multiplicadores saem em $/MW.
"""

from dataclasses import dataclass
import numpy as np
from scipy.optimize import linprog

from modelo_dc import ModeloDC

CUSTO_CORTE = 1200.0   # $/MW
TOL = 1e-7             # tolerância para dizer que uma restrição está ativa


@dataclass
class SolucaoFPO:
    sis: object
    modelo: object
    custo_corte: float
    status: int
    mensagem: str
    z: float                 # custo total ($/h)
    theta: np.ndarray        # rad
    PG: np.ndarray           # geração por barra (MW), zero onde não há gerador
    r: np.ndarray            # corte de carga por barra (MW)
    Pinj: np.ndarray         # injeção líquida PG + r - PD (MW)
    fluxo: np.ndarray        # fluxo De->Para em cada circuito (MW)
    lam: np.ndarray          # λ_k: custo marginal de operação nodal ($/MW)
    mu_mais: np.ndarray      # μ_l+ (limite no sentido De->Para) ($/MW)
    mu_menos: np.ndarray     # μ_l- (limite no sentido Para->De) ($/MW)
    pi_max: np.ndarray       # π_i^max por barra ($/MW)
    pi_min: np.ndarray       # π_i^min por barra ($/MW)
    rho_max: np.ndarray      # ρ_k^max por barra ($/MW)
    rho_min: np.ndarray      # ρ_k^min por barra ($/MW)
    cap: np.ndarray = None   # capacidades usadas nesta solução (MW)
    PD: np.ndarray = None    # cargas usadas nesta solução (MW)
    res: object = None       # saída bruta do linprog

    # ---------- grandezas derivadas ----------
    @property
    def custo_geracao(self):
        return float(self.sis.custo @ self.PG)

    @property
    def custo_corte_total(self):
        return float(self.custo_corte * self.r.sum())

    @property
    def mu(self):
        """Multiplicador com sinal: + se o limite ativo é De->Para."""
        return self.mu_mais - self.mu_menos

    @property
    def carregamento(self):
        return 100.0 * np.abs(self.fluxo) / self.cap

    def circuitos_ativos(self):
        return np.flatnonzero(np.abs(np.abs(self.fluxo) - self.cap) <= 1e-6)

    def situacao_geradores(self):
        """'max', 'min' ou 'marginal' para cada barra de geração."""
        sis = self.sis
        out = {}
        for k in sis.ger:
            if self.PG[k] >= sis.PGmax[k] - 1e-6:
                out[k] = 'max'
            elif self.PG[k] <= sis.PGmin[k] + 1e-6:
                out[k] = 'min'
            else:
                out[k] = 'marginal'
        return out


def _limpa(v, tol=1e-9):
    v = np.array(v, dtype=float)
    v[np.abs(v) < tol] = 0.0
    return v


def montar_pl(sis, custo_corte=CUSTO_CORTE, convencao=None, cap=None, PD=None):
    """Monta as matrizes do PL no formato do linprog:
        min cᵀx  s.a.  Aub·x <= bub,  Aeq·x = beq,  lim (limites de x).
    cap e PD permitem alterar capacidades/cargas sem mexer no objeto sis
    (usado nas análises de sensibilidade)."""
    mod = ModeloDC(sis, convencao)
    nb, nl = sis.nb, sis.nl
    ger, car = sis.ger, sis.car
    ng, nc = len(ger), len(car)
    cap = sis.cap if cap is None else np.asarray(cap, float)
    PD = sis.PD if PD is None else np.asarray(PD, float)
    nv = nb + ng + nc
    iG = nb + np.arange(ng)          # posição das variáveis PG em x
    iR = nb + ng + np.arange(nc)     # posição das variáveis r em x

    # ---- função objetivo ----
    c = np.zeros(nv)
    c[iG] = sis.custo[ger]
    c[iR] = custo_corte

    # ---- balanço de potência em cada barra (igualdade) ----
    #   PG + r - (B'θ + P0) = PD   =>   -B'θ + PG + r = PD + P0
    Aeq = np.zeros((nb, nv))
    Aeq[:, :nb] = -mod.B
    Aeq[ger, iG] = 1.0
    Aeq[car, iR] = 1.0
    beq = PD + mod.P0

    # ---- limites de fluxo (desigualdades) ----
    #   Bf θ + f0 <= cap      e      -(Bf θ + f0) <= cap
    Aub = np.zeros((2 * nl, nv))
    Aub[:nl, :nb] = mod.Bf
    Aub[nl:, :nb] = -mod.Bf
    bub = np.r_[cap - mod.f0, cap + mod.f0]

    # ---- limites das variáveis ----
    lim = [(None, None)] * nb
    lim[sis.ref] = (0.0, 0.0)                       # θ_ref = 0
    lim += [(sis.PGmin[k], sis.PGmax[k]) for k in ger]
    lim += [(0.0, PD[k]) for k in car]

    return dict(c=c, Aub=Aub, bub=bub, Aeq=Aeq, beq=beq, lim=lim,
                iG=iG, iR=iR, modelo=mod, PD=PD)


def resolver_fpo(sis, custo_corte=CUSTO_CORTE, convencao=None,
                 cap=None, PD=None):
    """Monta e resolve o FPO linearizado."""
    pl = montar_pl(sis, custo_corte, convencao, cap, PD)
    mod, PD, iG, iR = pl['modelo'], pl['PD'], pl['iG'], pl['iR']
    nb, nl = sis.nb, sis.nl
    ger, car = sis.ger, sis.car

    res = linprog(pl['c'], A_ub=pl['Aub'], b_ub=pl['bub'], A_eq=pl['Aeq'],
                  b_eq=pl['beq'], bounds=pl['lim'], method='highs-ds')
    if res.status != 0:
        raise RuntimeError(f"FPO sem solução: {res.message}")

    x = res.x
    theta = x[:nb]
    PG = np.zeros(nb); PG[ger] = x[iG]
    r = np.zeros(nb); r[car] = x[iR]
    PG, r = _limpa(PG), _limpa(r)

    up = res.upper.marginals
    lo = res.lower.marginals
    pi_max = np.zeros(nb); pi_max[ger] = -up[iG]
    pi_min = np.zeros(nb); pi_min[ger] = lo[iG]
    rho_max = np.zeros(nb); rho_max[car] = -up[iR]
    rho_min = np.zeros(nb); rho_min[car] = lo[iR]

    return SolucaoFPO(
        sis=sis, modelo=mod, custo_corte=custo_corte,
        status=res.status, mensagem=res.message, z=float(res.fun),
        theta=_limpa(theta, 1e-12), PG=PG, r=r,
        Pinj=_limpa(PG + r - PD), fluxo=_limpa(mod.fluxos(theta)),
        lam=_limpa(res.eqlin.marginals),
        mu_mais=_limpa(-res.ineqlin.marginals[:nl]),
        mu_menos=_limpa(-res.ineqlin.marginals[nl:]),
        pi_max=_limpa(pi_max), pi_min=_limpa(pi_min),
        rho_max=_limpa(rho_max), rho_min=_limpa(rho_min),
        cap=(sis.cap if cap is None else np.asarray(cap, float)).copy(),
        PD=PD.copy(), res=res,
    )


def verificar_kkt(sol):
    """Confere as condições de otimalidade (KKT) com os multiplicadores obtidos.
    Devolve um dicionário com o maior resíduo de cada grupo de condições."""
    sis, mod = sol.sis, sol.modelo
    out = {}
    # estacionariedade em PG:  c_i - λ_k + π_max - π_min = 0
    g = sis.ger
    out['estac_PG'] = np.max(np.abs(sis.custo[g] - sol.lam[g] + sol.pi_max[g] - sol.pi_min[g]))
    # estacionariedade em r:   c_r - λ_k + ρ_max - ρ_min = 0
    k = sis.car
    out['estac_r'] = np.max(np.abs(sol.custo_corte - sol.lam[k] + sol.rho_max[k] - sol.rho_min[k]))
    # estacionariedade em θ (barras ≠ ref):  B'λ + Bfᵀ(μ+ - μ-) = 0
    idx = [j for j in range(sis.nb) if j != sis.ref]
    est_th = mod.B @ sol.lam + mod.Bf.T @ sol.mu
    out['estac_theta'] = np.max(np.abs(est_th[idx]))
    # folgas complementares
    out['folga_fluxo'] = np.max(np.r_[sol.mu_mais * (sol.cap - sol.fluxo),
                                      sol.mu_menos * (sol.cap + sol.fluxo)])
    out['folga_PG'] = np.max(np.r_[sol.pi_max[g] * (sis.PGmax[g] - sol.PG[g]),
                                   sol.pi_min[g] * (sol.PG[g] - sis.PGmin[g])])
    out['folga_r'] = np.max(np.r_[sol.rho_max[k] * (sol.PD[k] - sol.r[k]),
                                  sol.rho_min[k] * sol.r[k]])
    # sinais dos multiplicadores de desigualdade
    out['min_multiplicador'] = min(sol.mu_mais.min(), sol.mu_menos.min(),
                                   sol.pi_max.min(), sol.pi_min.min(),
                                   sol.rho_max.min(), sol.rho_min.min())
    # balanço global (sem perdas)
    out['balanco'] = abs(sol.PG.sum() + sol.r.sum() - sol.PD.sum())
    return out
