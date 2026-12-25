# Gravação no banco: tabelas próprias e códigos de `tipo`

`sasi_deploy_ingest` grava evento, evolução e pendência. As tabelas abaixo entram pelo MCP do Supabase. Campo sem fonte
é `null`.

## O que o banco preenche sozinho

- `internacao_id`, em toda tabela: vem da internação aberta. Reativar o leito abre outra.
- `pacientes.dispositivos`: vem de `dispositivo_episodios`.
- `data_plantao` e `turno`, quando faltam: noturno que começa antes das 07 h conta no dia anterior.
- Dia de antibiótico e dias de dispositivo: visões `vw_dias_atb_ativo` e `vw_dispositivos_ativos`. Grave as datas.

## `janelas_24h`: sinais vitais do período

Uma linha por sinal e por janela.

| Coluna | De onde sai |
|---|---|
| `tipo`, `janela_inicio`, `janela_fim` | sinal e a janela que a folha cobre |
| `valor_max`, `valor_min` | motor |
| `n_total` | número de aferições legíveis na folha |
| `n_fora_baixo`, `n_fora_alto` | motor: a contagem no fim da linha do sinal |
| `limiar_baixo`, `limiar_alto` | `docs/BRIEFING.md`, seção "Limiares" |
| `fonte`, `confidence`, `source_text` | como em `eventos_clinicos` |

A chave é paciente, `tipo` e `janela_fim`: a mesma folha gravada de novo fica em uma linha só. Lado sem
limiar no BRIEFING: `limiar` e contagem `null`. Leitura pronta: `vw_janelas_24h_render`.

## `atbs`: um curso por linha

`droga`, `dose`, `via`, `frequencia`, `data_inicio`, `data_fim` (`null` = em uso), `duracao_planejada_dias` (o segundo 7
de "D7/7"), `foco`, `intencao` (`empirica`, `dirigida` ou `profilatica`).

- Troca de antibiótico: fecha o curso antigo com `data_fim` e `motivo_suspensao` e abre o novo.
- Curso encerrado, lido em nota antiga, também entra.

## `culturas` e `antibiograma`

Saem da chave `culturas` do JSON: grave a cultura, pegue o `id` e grave o `antibiograma` dela.

- `culturas`: `material`, `coleta_ts`, `laudo_ts` (`null` = sem laudo final), `crescimento`, `agente`, `ufc_por_ml`,
  `observacoes`. Parcial: `laudo_ts` nulo e `observacoes: "parcial 72h negativa"`.
- `antibiograma`: uma linha por antibiótico, com `cultura_id`, `antibiotico`, `resultado` (`S`, `I` ou `R`) e `cim`.

## `dispositivo_episodios`

| Na fonte | Gravar |
|---|---|
| "CVC sim (08/05/26)" | episódio novo: `tipo: cvc`, `sitio`, `data_inicio: 2026-05-08`, se ainda não há um aberto igual |
| "SVD não (15/03 a 24/03)" | episódio fechado, com `data_inicio` e `data_fim` |
| "PICC retirado por infecção 14/01" | no episódio aberto: `data_fim` e `motivo_fim: infeccao` |

- `tipo`: `iot`, `traqueo`, `cvc`, `picc`, `arterial`, `svd`, `sne`, `sng`, `dreno`, `gtt`, `trr`, `marca_passo`, `outro`.
- `motivo_fim`: `eletivo`, `infeccao`, `troca`, `disfuncao`, `alta`, `obito`, `outro`.

## Vocabulário de `eventos_clinicos.tipo`

- Sinais e balanço: `pam`, `fc`, `fr`, `spo2`, `temp`, `pvc`, `bh_h`, `diurese_h`, `diurese_24h`, `diurese_parcial`,
  `uf_dialise`, `debito_dreno`.
- Neurológico: `gcs`, `rass`, `cam_icu`.
- Doses: `nor_dose`, `adr_dose`, `vaso_dose`, `dobuta_dose`, `dopa_dose`.
- Gasometria: `pf_ratio`, `po2`, `lactato`.
- Hemograma e coagulação: `hb`, `plaq`, `leuco`, `inr`, `tp`, `ttpa`, `d_dimero`.
- Bioquímica: `ur`, `cr`, `na`, `k`, `bb` (bilirrubina total), `bd`, `bi`, `tgo`, `tgp`, `ggt`, `fa`, `amilase`, `lipase`,
  `dhl`, `vhs`, `tsh`, `t4l`, `troponina`, `probnp`.
- SOFA, calculado pelo banco: `sofa_total`, `sofa_resp`, `sofa_coag`, `sofa_liver`, `sofa_cardio`, `sofa_neuro`,
  `sofa_renal`.

Fora do vocabulário acima: consulte no banco, pelo MCP do Supabase, os códigos aceitos em `tipo`. Valor sem código fica
em `source.warnings`, com o nome do exame, o valor e a data. `custom` está fora do vocabulário.

Medida de eco: `skills/hemodinamica-calculada/references/04-schema-supabase.md`.
