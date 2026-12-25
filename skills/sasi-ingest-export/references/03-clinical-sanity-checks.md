# Auditoria dos valores extraídos

A auditoria marca; o valor fica como foi lido. Cada desvio põe `requires_review: true` no evento e um aviso em
`source.warnings` com o código da tabela; em `culturas` e `laudos_imagem`, só o aviso. O JSON segue inteiro.

As faixas são de erro de leitura. Os limiares que contam aferição fora do alvo estão em `docs/BRIEFING.md`, seção
"Limiares".

## Respiratório e gasometria

| Valor | Marca quando | Código |
|---|---|---|
| SpO2 | acima de 100% | `physiological_error` |
| SpO2 | abaixo de 40% | `review` |
| FR | abaixo de 4 ou acima de 60 | `review` |
| FiO2 | fora de 21 a 100% (0,21 a 1 em fração), com ou sem gasometria; `gerador/motor/conversoes.py` só a confere na conta do P/F | `physiological_error` |
| pO2 | acima de 600 mmHg | `review` |
| P/F | acima de 500 | `review` |
| pH | fora de 6,80 a 7,80 | `physiological_error` |
| pCO2 | fora de 10 a 150 mmHg | `review` |
| HCO3 | fora de 4 a 50 mEq/L | `review` |
| Lactato | acima de 20 mmol/L | `review` |

## Hemodinâmico

| Valor | Marca quando | Código |
|---|---|---|
| PAS | fora de 40 a 280 mmHg | `physiological_error` |
| PAD | fora de 20 a 160 mmHg | `physiological_error` |
| PAM | fora de 30 a 180 mmHg | `physiological_error` |
| FC | fora de 20 a 250 bpm | `physiological_error` |
| Temperatura | fora de 32 a 42 ºC | `physiological_error`; hipotermia terapêutica escrita na fonte: `review` |

## Renal e balanço

| Valor | Marca quando | Código |
|---|---|---|
| Diurese em 24 h | acima de 8.000 ml | `review` |
| BH em 24 h | módulo acima de 10.000 ml | `logical_anomaly` |
| Creatinina | acima de 15 mg/dl | `review`: confira a unidade |
| Ureia | acima de 300 mg/dl | `review` |
| Na | fora de 110 a 180 mEq/L | `review` |
| K | abaixo de 2 ou acima de 8 mEq/L | `review` |

Diurese zero é valor possível. O débito por kg e o KDIGO pelo débito saem do motor.

## Sangue e coagulação

| Valor | Marca quando | Código |
|---|---|---|
| Hb | abaixo de 3 ou acima de 20 g/dl | `review` |
| Leucócitos | acima de 80 ×10³/µL | `review` |
| Plaquetas | abaixo de 10 ×10³/µL | `alert` |
| Plaquetas sem unidade | `gerador/motor/conversoes.py` devolve `plaq_unit_ambiguous` | `plaq_unit_ambiguous` |
| INR | acima de 8 | `review` |

## Dose de droga vasoativa

Dose alta demais costuma ser diluição ou vírgula lida errado.

| Droga | Marca quando | Código |
|---|---|---|
| Noradrenalina, adrenalina | acima de 2 mcg/kg/min | `dose_absurd_high` |
| Noradrenalina | abaixo de 0,001 mcg/kg/min | `dose_absurd_low` |
| Dobutamina, dopamina | acima de 30 mcg/kg/min | `dose_absurd_high` |
| Vasopressina | acima de 0,1 UI/min | `dose_absurd_high` |

A dose sai do motor, com vazão, diluição e peso (`infusoes_continuas`). Sem peso, a dose por kg é `null`, com
`missing: ["peso"]`.

## Coerência entre valores

| Achado | Marca |
|---|---|
| PAD maior que a PAS | `data_inversion_suspected`, com os dois como lidos |
| PAM que `gerador/motor/conversoes.py` lista em `requires_review` (longe da conta pela PAS e pela PAD) | `review` |
| pH normal com pCO2 acima de 60 e HCO3 abaixo de 20 | `review`: dígito trocado |
| pH acima de 7,5 com HCO3 abaixo de 20 e pCO2 que não é baixo | `review` |
| pH alto com pCO2 muito alto (7,6 com 80) | `review` |
| Gasometria venosa com rótulo de arterial | `review`; `pf_ratio` nulo |
| Cultura positiva sem antibiograma | `antibiograma_missing` |
| Droga por via oral em paciente com SNE | `clinical_incompatibility` |
| Liberação prolongada (retard, XR, SR, LP) ou sublingual por sonda | `clinical_incompatibility` |
| Glicemia de jejum acima de 200 mg/dl | `review` |
| Glicemia de jejum abaixo de 40 mg/dl | `critical_alert` |
| Variação do SOFA sem `sofa_baseline` | `delta_unavailable` |

Sem marca na via oral com SNE: paracetamol, dipirona, metformina, captopril e omeprazol em comprimido, que vão
triturados pela sonda.

## Datas

| Achado | Marca |
|---|---|
| Folha com data no futuro | `date_future` |
| Folha de mais de 7 dias | `date_stale` |
| Hora com AM ou PM | `review`: a folha usa 24 h |
