"""
Leitura do arquivo de dados do sistema (formato DBAR / DCIR da disciplina).

O arquivo é o mesmo formato usado nos estudos de caso anteriores:
  - bloco DBAR: uma linha por barra;
  - bloco DCIR: uma linha por circuito (circuitos em paralelo aparecem
    em linhas separadas, cada um com o seu número NCIR);
  - cada bloco termina com "####".

Todas as grandezas do arquivo estão em pu na base de 100 MVA. Aqui elas são
convertidas para MW, que é a unidade usada no FPO (assim os multiplicadores
de Lagrange já saem em $/MW).
"""

from dataclasses import dataclass, field
import numpy as np

SBASE = 100.0  # MVA


@dataclass
class Sistema:
    """Dados do sistema já convertidos (potências em MW, ângulos em rad)."""
    # ---- barras ----
    num: np.ndarray          # número da barra (1..nb)
    tipo: list               # 'PQ', 'PV' ou 'SW'
    PD: np.ndarray           # carga ativa (MW)
    QD: np.ndarray           # carga reativa (Mvar) - não usada no modelo DC
    PGesp: np.ndarray        # geração especificada no arquivo (MW)
    custo: np.ndarray        # custo de produção ($/MW)
    PGmin: np.ndarray        # limite mínimo de geração (MW)
    PGmax: np.ndarray        # limite máximo de geração (MW)
    # ---- circuitos (somente os ligados, "L") ----
    de: np.ndarray           # índice (0..nb-1) da barra "De"
    para: np.ndarray         # índice (0..nb-1) da barra "Para"
    ncir: np.ndarray         # número do circuito no arquivo
    r: np.ndarray            # resistência (pu) - não usada no modelo DC sem perdas
    x: np.ndarray            # reatância (pu)
    tap: np.ndarray          # tape (pu) - desprezado no modelo DC
    defas: np.ndarray        # defasagem (rad), referida à barra "De"
    cap: np.ndarray          # capacidade de fluxo de potência ativa (MW)
    nome_arquivo: str = ""
    # ---- derivados ----
    nb: int = field(init=False)
    nl: int = field(init=False)
    ref: int = field(init=False)      # índice da barra de referência (SW)
    ger: np.ndarray = field(init=False)   # índices das barras com gerador
    car: np.ndarray = field(init=False)   # índices das barras com carga

    def __post_init__(self):
        self.nb = len(self.num)
        self.nl = len(self.de)
        self.ref = self.tipo.index('SW')
        self.ger = np.flatnonzero(self.PGmax > 0)
        self.car = np.flatnonzero(self.PD > 0)

    def rotulo_circuito(self, l):
        """Ex.: '6-9 (11)'."""
        return f"{self.num[self.de[l]]}-{self.num[self.para[l]]} ({self.ncir[l]})"

    def com_carga(self, fator):
        """Cópia do sistema com todas as cargas multiplicadas por 'fator'."""
        from copy import deepcopy
        novo = deepcopy(self)
        novo.PD = self.PD * fator
        novo.QD = self.QD * fator
        novo.car = np.flatnonzero(novo.PD > 0)
        return novo


def _bloco(linhas, nome):
    """Devolve as linhas de dados de um bloco (pula o nome, a régua e o cabeçalho)."""
    i = next(k for k, s in enumerate(linhas) if s.strip() == nome)
    dados = []
    for s in linhas[i + 3:]:
        if s.strip().startswith('####'):
            break
        if s.strip():
            dados.append(s.split())
    return dados


def ler_dados(arquivo):
    """Lê o arquivo de dados e devolve um objeto Sistema."""
    # o arquivo da disciplina vem em ISO-8859-1 (latin-1) e com CRLF
    with open(arquivo, encoding='latin-1') as f:
        linhas = f.read().splitlines()

    dbar = _bloco(linhas, 'DBAR')
    dcir = _bloco(linhas, 'DCIR')

    num = np.array([int(c[0]) for c in dbar])
    pos = {n: k for k, n in enumerate(num)}   # número da barra -> índice

    # só entram os circuitos ligados (coluna LIG/DESL = 'L')
    dcir = [c for c in dcir if c[8].upper() == 'L']

    return Sistema(
        num=num,
        tipo=[c[4].upper() for c in dbar],
        PD=np.array([float(c[1]) for c in dbar]) * SBASE,
        QD=np.array([float(c[2]) for c in dbar]) * SBASE,
        PGesp=np.array([float(c[7]) for c in dbar]) * SBASE,
        custo=np.array([float(c[8]) for c in dbar]),
        PGmin=np.array([float(c[9]) for c in dbar]) * SBASE,
        PGmax=np.array([float(c[10]) for c in dbar]) * SBASE,
        de=np.array([pos[int(c[0])] for c in dcir]),
        para=np.array([pos[int(c[1])] for c in dcir]),
        ncir=np.array([int(c[2]) for c in dcir]),
        r=np.array([float(c[3]) for c in dcir]),
        x=np.array([float(c[4]) for c in dcir]),
        tap=np.array([float(c[6]) for c in dcir]),
        defas=np.deg2rad([float(c[7]) for c in dcir]),
        cap=np.array([float(c[9]) for c in dcir]) * SBASE,
        nome_arquivo=str(arquivo),
    )
