"""
Modelo linearizado (DC) da rede, sem perdas.

Hipóteses: |V| = 1 pu em todas as barras, r << x (resistência desprezada),
sen(θ) ≈ θ. O tape dos transformadores em fase é desprezado; a defasagem dos
transformadores defasadores é mantida.

Fluxo no circuito l = (k, m), em MW:

    ANAREDE    : P_km = (θ_k - θ_m - φ_km) / x_km   (φ referido à barra "De")
    MONTICELLI : P_km = (θ_k - θ_m + φ_km) / x_km

A convenção ANAREDE (padrão da rotina) é a mesma usada nos estudos de caso
anteriores para o tape: o transformador é t:1 com t = a·e^{jφ} do lado da barra
"De". Com fluxo nulo, a tensão da barra "De" fica adiantada de φ em relação à
barra "Para".

Em forma matricial (A = matriz de incidência circuito x barra):
    f = Bf·θ + f0,        Bf = diag(b)·A,   b = Sbase/x,   f0 = -s·b·φ
    P = Aᵀ·f = B'·θ + P0, B' = Aᵀ·diag(b)·A, P0 = Aᵀ·f0
em que s = +1 (ANAREDE) ou -1 (MONTICELLI). O termo P0 é o modelo do
defasador por injeções equivalentes: B'·θ = P + Pφ, com Pφ = -P0.
"""

import numpy as np
from leitura_dados import SBASE

CONVENCAO_DEFASAGEM = 'ANAREDE'   # ou 'MONTICELLI'


class ModeloDC:
    def __init__(self, sis, convencao=None):
        convencao = (convencao or CONVENCAO_DEFASAGEM).upper()
        if convencao not in ('ANAREDE', 'MONTICELLI'):
            raise ValueError("convencao deve ser 'ANAREDE' ou 'MONTICELLI'")
        self.convencao = convencao
        s = 1.0 if convencao == 'ANAREDE' else -1.0

        nb, nl = sis.nb, sis.nl
        A = np.zeros((nl, nb))
        A[np.arange(nl), sis.de] = 1.0
        A[np.arange(nl), sis.para] = -1.0

        self.A = A
        self.b = SBASE / sis.x                  # MW/rad
        self.Bf = self.b[:, None] * A           # f = Bf θ + f0
        self.f0 = -s * self.b * sis.defas       # parcela do fluxo devida ao defasador (MW)
        self.B = A.T @ self.Bf                  # matriz B' (MW/rad)
        self.P0 = A.T @ self.f0                 # injeção equivalente dos defasadores
        self.Pphi = -self.P0                    # B'θ = P + Pφ
        self.ref = sis.ref
        self.nb, self.nl = nb, nl

    def fluxos(self, theta):
        return self.Bf @ theta + self.f0

    def injecoes(self, theta):
        return self.B @ theta + self.P0

    def ptdf(self):
        """Fatores de sensibilidade β (nl x nb): variação do fluxo no circuito l
        para 1 MW injetado na barra k e retirado na barra de referência."""
        idx = [k for k in range(self.nb) if k != self.ref]
        X = np.zeros((self.nb, self.nb))
        X[np.ix_(idx, idx)] = np.linalg.inv(self.B[np.ix_(idx, idx)])
        return self.Bf @ X
