# O que extrair de cada documento

Uma seção por `source.type`. Os códigos em crase são de `eventos_clinicos.tipo`; a lista inteira e as tabelas próprias
(antibiótico, cultura, dispositivo, janela de sinais vitais) estão em
`references/tabelas-do-banco-e-codigos-de-tipo.md`.

## Conversões, P/F e PAM

Quem faz a conta é `gerador/motor/conversoes.py`. Um objeto por coleta ou por hora, só com o que a fonte traz. O número
vai como está nela, sem o separador de milhar: "180.000" vai como `180000`, "12.500" como `12500`.

```json
{"cr": 150, "plaq": 180000, "po2": 100, "fio2": 40, "gaso": "arterial", "lactato_mg_dl": 18}
```

```bash
python3 gerador/motor/conversoes.py --json '<JSON>'
```

- Os valores saem com o nome do evento e na unidade do banco. `requires_review` lista os eventos a marcar; `missing` e
  `plaq_unit_ambiguous` vão para o evento, e `warnings`, para `source.warnings`.
- Unidade escrita na fonte vai junto, em `cr_unidade`, `plaq_unidade` ou `leuco_unidade`. Sem ela, o script decide pela
  grandeza do número. Plaquetas ou leucócitos que não combinam com a unidade escrita saem em `requires_review`.
- Código 2 é entrada recusada: a mensagem cita o campo. Acertar pela fonte e rodar de novo.
- `source_text` guarda o valor e a unidade da fonte. Os campos estão no começo do script.

## `folha_enfermagem`

- **Cabeçalho:** leito, UTI, data da folha e turno.
- **Retrato (`evolucao_snapshot`):** respiratório, hemodinâmico, renal e neurológico, nos campos de
  `references/contrato-do-banco-e-do-json.md`. Suporte: PEEP escrito é `IOT + VM`; VNI escrita é `VNI`; cateter com
  fluxo é `CN`.
- **Drogas em bomba:** droga, diluição e vazão. A diluição vem da prescrição ou do rótulo; a dose, do motor.
- **Séries para o motor:** cada célula com a hora, em `vitais`, `ganhos`, `perdas` e `infusoes_continuas`.

Eventos:

- `pam` (a média, quando a folha traz), `fc`, `fr` e `temp` (o maior), `spo2` (o menor), `bh_h`. O máximo, o mínimo e
  a contagem do período vão em `janelas_24h`.
- Diurese: `diurese_h` em ml/h, quando a folha dá por hora; `diurese_24h`, quando dá só o total do dia;
  `diurese_parcial`, no total de um período menor.
- `gcs`, `rass`, e a dose de cada droga vasoativa (seção SOFA).

Cuidados:

- "80-110" em FC ou FR é faixa: mínimo 80, máximo 110.
- Temperatura é em ºC; 99,5 é erro de leitura.
- BH negativo é real: mantenha o sinal.
- PA com a média escrita: `pas`, `pad` e `pam` no script, que confere a média.
- Bomba em gotas/min: `gotas_min` ou `microgotas_min` no script. Sem saber o equipo, guarde o valor e a unidade em
  `source_text`.

## `lab_bioquimica`

Nome do exame, valor, unidade, referência do laudo e hora da **coleta**. Códigos: `ur`, `cr`, `na`, `k`, `bb`
(bilirrubina total), `bd`, `bi`, `tgo`, `tgp`, `ggt`, `fa`, `amilase`, `lipase`, `dhl`, `troponina`, `probnp`.

- Creatinina: `cr` no script.
- PCR em mg/L (0 a 200 é o comum); glicemia em mg/dl.

## `lab_hemograma`

Hb, Ht, leucócitos com segmentados e bastões, plaquetas. Eventos: `hb`, `plaq`, `leuco`, os dois últimos em ×10³/µL.

- Plaquetas e leucócitos: `plaq` e `leuco` no script, com a unidade quando o laudo traz.

## `lab_gasometria`

pH, pCO2, pO2, HCO3, BE, SatO2, lactato e a FiO2, quando o laudo traz. O tipo (arterial ou venosa) vem do título do
laudo; laudo sem título segue a parte do laboratório de `docs/BRIEFING.md`, seção "As doze partes".

- Eventos: `po2`, `pf_ratio`, `lactato`.
- P/F: `po2`, `fio2` e `gaso` no script. Sem FiO2 no laudo, busque na folha ou no ventilador.
- Lactato em mg/dl: `lactato_mg_dl` no script. Em mmol/L, vai como está.
- `spo2` é a da oximetria. A SatO2 do laudo fica na gasometria.

## `lab_coag`

`inr`, `tp`, `ttpa`, `d_dimero`.

## `lab_cultura`

Material, hora da coleta, crescimento, agente, UFC/ml e **todo** antibiótico do antibiograma, com S, I ou R
("sensível", "intermediário", "resistente"). Vai na chave `culturas` do JSON, com o antibiograma dentro; modelo em
`references/contrato-do-banco-e-do-json.md`.

- `coleta_ts` é a da fonte: sem hora, só a data; sem data, `null`. Os dois casos levam aviso.
- Cultura sem crescimento: `crescimento: false`, `agente: null` e `antibiograma: []`.

## `laudo_imagem`

Tipo do exame, data, achados e a conclusão copiada do laudo, com as palavras dele. Vai na chave `laudos_imagem` do
JSON, um item por exame.

## `prescricao`

Droga, dose com a unidade da fonte, via, frequência e horário, uma linha por item. Antibiótico vai em `atbs`; droga
vasoativa e sedativo em bomba, em `dvas` e `sedativos`. Para ordenar por sistema:
`references/prescricao-ordenada-por-sistema.md`.

## `texto_livre`

Sinais ("PAM 62"), drogas em bomba ("Nor 0,3 mcg/kg/min"), dispositivos com data, `impressao` (leitura do caso) e
`conduta` (manter, iniciar, suspender, aumentar). Trecho ambíguo: campo `null` e o trecho em `source.warnings`.

## SOFA: os seis componentes

O banco calcula o escore; a ingestão entrega os dados. Componente sem dado na fonte vai em `source.warnings`.

| Componente | Evento | Complemento (`valor_json`) | Fonte |
|---|---|---|---|
| Respiratório | `pf_ratio` e `po2` | `suporte_vent`: `VMI`, `VNI`, `HFNC` ou `none` | gasometria e FiO2 |
| Coagulação | `plaq` | - | hemograma |
| Hepático | `bb` | - | bioquímica |
| Cardiovascular | `pam` e `nor_dose`, `adr_dose`, `dopa_dose` ou `dobuta_dose` | `duracao_min` | folha e bomba |
| Neurológico | `gcs`, e `rass` com sedação | `pre_sedacao` e `confounded_by_sedation` | folha |
| Renal | `cr`, e `diurese_h` ou `diurese_24h` | - | bioquímica e folha |

- Suporte sem dado: `suporte_vent: null` e aviso. O banco só dá 3 ou 4 pontos no respiratório com suporte.
- Um evento por droga vasoativa. Sem peso, dose `null` e `missing: ["peso"]`.
- RASS -4 ou -5: grave o `gcs` com `confounded_by_sedation: true`. O Glasgow de antes da sedação leva
  `pre_sedacao: true`.

## Pendências

Pendência é tarefa que alguém precisa fazer ou conseguir no próximo turno, escrita ou dita na fonte. Vai em
`pendencias`, uma vez só.

- **Entra:** solicitar, programar, colher, trocar, puncionar, reavaliar, discutir com a especialidade; "aguarda" exame,
  parecer ou cultura; ação com hora marcada; reserva de hemoderivado ou de vaga.
- **Fica no campo dela:** diagnóstico (`impressao`), meta em curso, como manter a PAM (`conduta`), dose (`atbs`, `dvas`).

| `prioridade` | Quando | Exemplos |
|---|---|---|
| 1 | tem hora ou é segurança do paciente | transfusão urgente, distúrbio grave a corrigir, procedimento marcado |
| 2 (padrão) | rotina do dia | TC de controle, parecer, cultura a colher |
| 3 | pode esperar | conciliação de medicamentos, agendamento eletivo |

Frase entre conduta e tarefa: fica na `conduta`, com aviso.
