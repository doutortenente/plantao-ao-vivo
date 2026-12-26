# Tabelas do SASI e regras de gravação

Vale o banco depois das migrações de 10/08/2026. Antes de gravar, ler o esquema vivo pelo MCP: se divergir deste arquivo,
vale o banco, e este arquivo se corrige.

## `pacientes`

Um registro por paciente. Só criar ou mudar quando ele pedir (paciente novo, alta, transferência).

- `leito`, `uti` (`UTI2` | `UTI3` | `UTI4`), `nome`, `idade`, `peso` (kg), `altura` (cm), `hd`, `data_adm`, `alergias`,
  `sofa_baseline`.
- `gravidade`: `estavel` | `watcher` | `instavel` | `critico`. Óbito não é gravidade: é `status_leito`.
- `status_leito`: `ativo` | `alta` | `obito` | `transferencia`. Um paciente ativo por leito.
- `dispositivos` é **derivado: proibido escrever nele** (o banco recalcula a partir de `dispositivo_episodios`).
- Leitos: UTI2 = 1 a 12; UTI3 = 1 a 13; UTI4 = 1 a 8.

## `evolucoes`

Um registro por paciente por plantão.

- `data_evolucao`, `data_plantao` (a data do título ou da folha, não a do relógio), `turno` (`diurna` | `noturna`),
  `illness_severity` (mesmos valores de `gravidade`, para aquela nota), `tipo_nota` (`admissao` | `seriada` | `alta` |
  `andar`), `autor_crm` / `autor_nome` quando a fonte mostrar.
- Sem `turno` ou `data_plantao`, o banco deriva: noturna iniciada antes das 07 h cai no dia anterior.
- `internacao_id`: NUNCA preencher, em tabela nenhuma. O banco carimba.
- `impressao` e `conduta`: listas de texto.
- Blocos por sistema (JSON):
  - `resp`: `suporte`, `fr`, `spo2`, `fio2O2` ou `vmFio2`, `pao2`, `ausculta`, `secrecao`;
  - `hemo`: `pa_sys_min/max`, `pa_dia_min/max`, `pam1` (MÍNIMO), `pam2` (máximo), `fc_min/max`, `perfusao`, `pulso`;
  - `renal`: `diurese`, `diureseHoras`, `bh`, `cr1` (pior), `cr2` (melhor), `ur`, `trrc`, `na_ur`;
  - `hemato`: `hb`, `ht`, `leuco`, `plaq1` (pior), `plaqUnit`, `inr`;
  - `neuro`, `tgi`, `infecto`;
  - `dvas` e `sedativos`: lista com `droga`, `diluicao_mg`, `diluicao_ml`, `vazao_ml_h`, `started_at`.

## `eventos_clinicos`

Série no tempo: cada valor numérico importante é uma linha.

- `paciente_id`, `evolucao_id`, `ts` (hora da medida, não da digitação), `tipo`, `valor_num`, `valor_json`, `unidade`,
  `fonte` (`claude_ocr` se lido de imagem, `manual` se ditado por ele), `confidence` (0 a 1), `source_text`,
  `requires_review`.
- `tipo` sai de um vocabulário fechado (79 códigos em 10/08/2026). Os mais usados:
  - gerais: `pam`, `pf_ratio`, `lactato`, `diurese_h`, `bh_h`, `temp`, `fc`, `fr`, `spo2`, `hb`, `plaq`, `cr`, `ur`,
    `leuco`, `na`, `k`, `bb` (bilirrubina TOTAL), `inr`, `nor_dose`, `adr_dose`, `vaso_dose`, `dobuta_dose`, `gcs`, `rass`,
    `cam_icu`;
  - laboratório: `troponina`, `probnp`, `d_dimero`, `tp`, `ttpa`, `tgo`, `tgp`, `ggt`, `fa`, `bd`, `bi`, `amilase`, `lipase`,
    `dhl`, `vhs`, `tsh`, `t4l`;
  - folha: `pvc`, `diurese_24h`, `diurese_parcial`, `uf_dialise`, `debito_dreno`.
- `pam_min` e `pas_min` são legado: janela de vitais vai em `janelas_24h`.
- `custom` acabou. Valor sem tipo no vocabulário: avisar e não gravar.

## `janelas_24h`

Uma linha por vital por janela: `tipo`, `janela_inicio`, `janela_fim`, `valor_max`, `valor_min`, `n_total` (nº de aferições
NA FOLHA, não chutar 12), `n_fora_baixo` + `limiar_baixo`, `n_fora_alto` + `limiar_alto`, `fonte`, `confidence`,
`source_text`.

Os números saem do código, não do LLM. Limiares = os de `docs/texto-clinico.md`; hipertensão (PAM > 110) quando a folha
justificar. Chave única `(paciente, tipo, janela_fim)`: reprocessar a mesma folha não duplica. A visão
`vw_janelas_24h_render` já devolve no formato da nota.

## `atbs`

Uma linha por CURSO: `droga`, `dose`, `via`, `frequencia`, `data_inicio`, `data_fim` (null = ativo),
`duracao_planejada_dias` (o "7" do D7/7), `foco`, `intencao` (`empirica` | `dirigida` | `profilatica`).

- O D do ATB nunca se grava: é derivado (`vw_dias_atb_ativo`).
- "Escalonado X para Y": fechar X (`data_fim` + `motivo_suspensao`) e abrir Y.
- ATB de nota antiga também entra, como curso fechado.

## `culturas` + `antibiograma`

- `culturas`: `material`, `coleta_ts`, `laudo_ts` (null = sem laudo final), `crescimento`, `agente`, `ufc_por_ml`,
  `observacoes`. Parcial: `laudo_ts` null e `observacoes` com o que o laudo diz.
- `antibiograma`: uma linha por antibiótico, `cultura_id`, `antibiotico`, `resultado` (`S` | `I` | `R`), `cim`. Listar TODOS os
  do laudo.

## `dispositivo_episodios`

| Na fonte | Gravar |
|---|---|
| "CVC sim (dd/mm)" | Abrir episódio `{tipo: 'cvc', sitio, data_inicio}`, se não houver um aberto igual |
| "SVD não (dd/mm a dd/mm)" | Episódio fechado, com `data_inicio` e `data_fim` |
| "PICC retirado por infecção dd/mm" | No episódio aberto: `data_fim` + `motivo_fim: 'infeccao'` |

- `tipo`: iot · traqueo · cvc · picc · arterial · svd · sne · sng · dreno · gtt · trr · marca_passo · outro.
- `motivo_fim`: eletivo · infeccao · troca · disfuncao · alta · obito · outro.
- Dias de uso: `vw_dispositivos_ativos`.

## `pendencias`

`{tarefa, prioridade}`: `1` = tempo-sensível ou segurança; `2` = rotina do dia (padrão); `3` = pode esperar.

- É pendência: tarefa do próximo turno (solicitar, agendar, reavaliar, colher, discutir com…), espera de exame, parecer ou
  cultura, ação com hora marcada.
- Não é: diagnóstico, meta contínua já em curso, dose ou prescrição.
- Só o que está escrito ou dito. Frase ambígua fica no resumo, com aviso.

## Medidas de eco

Antes, iam como `custom` + `valor_json.subtipo`; o `custom` acabou. Ler no banco quais tipos de eco o vocabulário aceita.
Medida sem tipo: avisar e não gravar; o texto do eco pode ir em `hemo` da evolução, se ele mandar.

- Um evento por número relevante (débito, índice cardíaco, RVS, PSAP, VTI, FEVE, TAPSE, E/e', VCI…), com `ts` = hora do
  exame.
- Débito calculado com diâmetro da VSVE estimado: `valor_json: {"lvot_estimado": true}` e `requires_review: true`. RVS com PVC
  estimada pela VCI: `requires_review: true`.
- `confidence`: medida direta limpa, cerca de 0,95; estimativa ou janela ruim, cerca de 0,7; inferido, abaixo de 0,6.

## Payload do `sasi_deploy_ingest` (`sasi-ocr-ingest/v1`)

```json
{
  "$schema": "sasi-ocr-ingest/v1",
  "extracted_at": "AAAA-MM-DDTHH:MM:00-03:00",
  "source": {"type": "<tipo do documento>", "fonte": "claude_ocr", "confidence_overall": 0.0, "warnings": []},
  "target": {"uti": "UTIn", "leito": "N", "paciente_id": null},
  "paciente_upsert": null,
  "evolucao_snapshot": null,
  "eventos_clinicos": [
    {"ts": "…", "tipo": "…", "valor_num": null, "unidade": "…", "confidence": 0.0, "source_text": "…", "requires_review": false}
  ],
  "pendencias": [{"tarefa": "…", "prioridade": 2}]
}
```

- `paciente_id` null: a ferramenta procura o paciente ativo por UTI e leito; se não achar, exige `paciente_upsert`.
- `evolucao_snapshot` null quando o documento é só laboratório ou imagem.
- `eventos_clinicos` é sempre lista.
