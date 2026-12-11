"""
Fluxo de potência DC simples (sem perdas), usado para validar o FPO.

Implementação propositalmente independente da usada no FPO: aqui a matriz B'
é montada elemento a elemento, em pu, como no algoritmo clássico:

    B'_kk = Σ_m 1/x_km ,   B'_km = -Σ (1/x_km)  (circuitos em paralelo somam)

Passos:
  1. injeções especificadas P_k = PG_k + r_k - PD_k (pu), exceto na referência;
  2. injeções equivalentes dos defasadores, Pφ;
  3. solução de B'_red · θ_red = (P + Pφ)_red, com θ_ref = 0;
  4. fluxos P_km = (θ_k - θ_m - φ_km)/x_km (convenção ANAREDE);
  5. geração da barra de referência pelo balanço: P_ref = (B'θ)_ref - Pφ_ref.
"""

from dataclasses import dataclass
import numpy as np

from leitura_dados import SBASE
from modelo_dc import CONVENCAO_DEFASAGEM


@dataclass
class ResultadoFluxoDC:
    theta: np.ndarray      # rad
    fluxo: np.ndarray      # MW (De -> Para)
    Pinj: np.ndarray       # injeção líquida calculada em todas as barras (MW)
    PG: np.ndarray         # geração por barra (MW), com a referência calculada
    Bp: np.ndarray         # matriz B' completa (pu)
    Pphi: np.ndarray       # injeções equivalentes dos defasadores (MW)
    Pesp: np.ndarray       # injeções especificadas usadas no lado direito (MW)


def montar_Bp(sis):
    """Matriz B' em pu, montada circuito a circuito."""
    Bp = np.zeros((sis.nb, sis.nb))
    for l in range(sis.nl):
        k, m, y = sis.de[l], sis.para[l], 1.0 / sis.x[l]
        Bp[k, k] += y
        Bp[m, m] += y
        Bp[k, m] -= y
        Bp[m, k] -= y
    return Bp


def injecoes_defasadores(sis, convencao=None):
    """Pφ (pu): B'θ = P + Pφ."""
    s = 1.0 if (convencao or CONVENCAO_DEFASAGEM).upper() == 'ANAREDE' else -1.0
    Pphi = np.zeros(sis.nb)
    for l in range(sis.nl):
        if sis.defas[l] != 0.0:
            t = s * sis.defas[l] / sis.x[l]
            Pphi[sis.de[l]] += t
            Pphi[sis.para[l]] -= t
    return Pphi


def fluxo_dc(sis, PG, r=None, convencao=None):
    """Fluxo DC com as gerações PG (MW) das barras PV; a geração da barra de
    referência é recalculada. r = corte de carga (MW) por barra, se houver."""
    s = 1.0 if (convencao or CONVENCAO_DEFASAGEM).upper() == 'ANAREDE' else -1.0
    nb, ref = sis.nb, sis.ref
    r = np.zeros(nb) if r is None else np.asarray(r, float)

    Bp = montar_Bp(sis)
    Pphi = injecoes_defasadores(sis, convencao)
    P = (np.asarray(PG, float) + r - sis.PD) / SBASE       # pu
    P[ref] = 0.0                                             # incógnita

    idx = [k for k in range(nb) if k != ref]
    theta = np.zeros(nb)
    theta[idx] = np.linalg.solve(Bp[np.ix_(idx, idx)], (P + Pphi)[idx])

    fluxo = np.array([(theta[sis.de[l]] - theta[sis.para[l]] - s * sis.defas[l])
                      / sis.x[l] for l in range(sis.nl)]) * SBASE
    Pinj = (Bp @ theta - Pphi) * SBASE
    PGcalc = np.array(PG, float).copy()
    PGcalc[ref] = Pinj[ref] + sis.PD[ref] - r[ref]
    return ResultadoFluxoDC(theta=theta, fluxo=fluxo, Pinj=Pinj, PG=PGcalc,
                            Bp=Bp, Pphi=Pphi * SBASE, Pesp=P * SBASE)
