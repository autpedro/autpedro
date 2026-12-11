# EC4 – Fluxo de Potência Ótimo linearizado

Estudo de Caso 04 de Análise de Sistemas Elétricos de Potência II (UFSJ, 2026.2).
FPO DC do sistema de 12 barras com minimização do custo de produção mais o corte de
carga (1200 $/MW), validação por fluxo DC e cenário com as cargas em 125%.

## Entrega

A rotina entregue é o caderno `rotina/EC4_FPO.ipynb`, junto com o arquivo de dados
`rotina/dados_sistema12B_EC4.txt` e o relatório `relatorio/relatorio_ec4.pdf`. O caderno é
autocontido: não precisa de nenhum dos arquivos `.py` abaixo.

Os módulos `.py` são a mesma rotina dividida por assunto. Eles ficam no repositório só porque
`main_ec4.py`, `graficos.py` e `tabelas_latex.py` geram os resultados, as figuras e as tabelas do
relatório, sem digitação manual de números. Não fazem parte da entrega.

## Estrutura

```
rotina/
  EC4_FPO.ipynb              caderno Jupyter com a rotina completa (autocontido, com resultados)
  dados_sistema12B_EC4.txt   dados de entrada (arquivo do enunciado)
  --- módulos usados para gerar o relatório ---
  leitura_dados.py           leitura do arquivo (DBAR/DCIR, só circuitos ligados)
  modelo_dc.py               matriz de incidência, B', Bf, fatores β; convenção do defasador
  fpo_linearizado.py         montagem e solução do PL (HiGHS), multiplicadores e verificação KKT
  fluxo_dc.py                fluxo DC independente (validação do Item 2)
  analises.py                decomposição de λ, redespacho, perturbações, unicidade, varreduras
  main_ec4.py                executa todos os itens e grava os resultados
  graficos.py                figuras do relatório
  tabelas_latex.py           tabelas do relatório (LaTeX)
resultados/                  saída em texto e JSON
relatorio/                   relatorio_ec4.tex / .pdf, figuras/ e tabelas/
```

## Como executar

### Caderno Jupyter

Abra `rotina/EC4_FPO.ipynb` no Jupyter, no VS Code ou no Google Colab e execute todas as células
(*Run All*). O arquivo `dados_sistema12B_EC4.txt` precisa estar na mesma pasta do caderno; no
Colab, a primeira célula de código pede o envio do arquivo. O caderno não depende dos módulos
`.py`: todas as funções estão nas células, com a explicação de cada etapa, e os resultados
aparecem em tabelas e gráficos. Ele já vem com as saídas gravadas, então também pode ser lido sem
executar. Requisitos: `numpy`, `scipy` (1.7 ou mais novo), `pandas` e `matplotlib`.

### Módulos Python (resultados, figuras e tabelas do relatório)

Requisitos: Python 3.9 ou mais novo, `numpy`, `scipy` (1.7 ou mais novo, por causa dos
multiplicadores do HiGHS) e, para as figuras, `matplotlib`.

```bash
cd rotina
python main_ec4.py
```

A execução leva alguns segundos e grava `resultados/resultados_ec4.txt` (relatório em texto de
todos os itens) e `resultados/resultados_ec4.json`. Em seguida gera as figuras e as tabelas do
relatório; se o `matplotlib` não estiver instalado, só essa última etapa é pulada. O caderno e o
`main_ec4.py` produzem os mesmos números.

Para recompilar o relatório:

```bash
cd relatorio
pdflatex relatorio_ec4.tex
pdflatex relatorio_ec4.tex
```

## Parâmetros

Os mesmos parâmetros estão na primeira célula de código do caderno.

| Parâmetro | Arquivo | Valor |
|---|---|---|
| `CUSTO_CORTE` | `fpo_linearizado.py` | 1200 $/MW |
| `FATOR_CARGA_ITEM3` | `main_ec4.py` | 1,25 |
| `CONVENCAO_DEFASAGEM` | `modelo_dc.py` | `'ANAREDE'`: P = (θk − θm − φ)/x, defasagem referida à barra "De" (mesma convenção do tape no ANAREDE). `'MONTICELLI'`: P = (θk − θm + φ)/x |

## Principais resultados (convenção ANAREDE)

| | Item 1 (100%) | Item 3 (125%) |
|---|---|---|
| Custo ótimo | 14.840,43 $/h | 83.816,81 $/h |
| Corte de carga | 0 | 55,69 MW (barras 4, 5 e 12) |
| Circuitos no limite | 2-4, 4-6 | 2-4, 3-4, 4-6 |
| Custo marginal λ | 30,00 a 41,74 $/MW | 35,00 a 1.355,62 $/MW |

A validação por fluxo DC (Item 2) reproduz ângulos e fluxos do FPO com diferenças da ordem de
10⁻¹⁴ MW.
