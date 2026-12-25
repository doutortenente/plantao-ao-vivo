# Contrato do banco: `pacientes`, `evolucoes`, `eventos_clinicos` e o JSON de ingestão

Antibiótico, cultura, dispositivo, janela de sinais vitais e os códigos de `tipo` estão em
`references/08-p0-banco-10ago.md`.

## `pacientes`

Cadastro do leito. Cria ou muda só com pedido (paciente novo, alta, transferência). Um paciente ativo por leito.

| Coluna | Forma |
|---|---|
| `uti` | `UTI2` (leitos 1 a 12), `UTI3` (1 a 13) ou `UTI4` (1 a 8) |
| `leito`, `nome` | texto, obrigatórios |
| `idade` | 0 a 130 |
| `peso` | 1 a 400 kg |
| `altura` | 30 a 250 cm |
| `hd`, `alergias` | texto |
| `data_adm` | data |
| `gravidade` | `estavel`, `watcher`, `instavel` ou `critico` |
| `status_leito` | `ativo`, `alta`, `obito` ou `transferencia` |
| `sofa_baseline` | inteiro, para a variação do SOFA |

`dispositivos` é calculado pelo banco a partir de `dispositivo_episodios`.

## `evolucoes`

Um registro por paciente e por plantão, com o retrato dos sistemas.

| Coluna | Forma |
|---|---|
| `paciente_id` | uuid |
| `data_evolucao` | data e hora |
| `plantao` | `manha`, `tarde`, `noite` ou `plantao_24h` |
| `data_plantao` | data do plantão, a do título da folha |
| `turno` | `diurna` ou `noturna` |
| `illness_severity` | a gravidade nesta nota, com os valores de `gravidade` |
| `tipo_nota` | `admissao`, `seriada`, `alta` ou `andar` |
| `autor_crm`, `autor_nome` | texto, quando a fonte mostra |
| `neuro`, `resp`, `hemo`, `tgi`, `renal`, `hemato`, `infecto` | objeto JSON por sistema |
| `dvas`, `sedativos` | lista de infusões |
| `impressao`, `conduta` | lista de textos |
| `sofa_snapshot`, `sofa_total` | calculados pelo banco |

Campos de cada sistema (valores em texto, com ponto decimal):

- `neuro`: `gcs_pre_sedacao`, `rass`, `sedacao`, `pupilas`.
- `resp`: `suporte` (`AA`, `CN`, `O2`, `VNI`, `IOT + VM`), `modo`, `peep`, `ps`, `fr`, `spo2`, `fio2O2` (cateter ou
  máscara) ou `vmFio2` (ventilador), os dois em fração (`"0.35"`), `pao2`, `ausculta`, `secrecao`.
- `hemo`: `pa_sys_min`, `pa_sys_max`, `pa_dia_min`, `pa_dia_max`, `pam1` (a **menor** PAM), `pam2` (a maior), `fc_min`,
  `fc_max`, `perfusao`, `pulso`.
- `renal`: `diurese` (ml), `diureseHoras`, `bh`, `cr1` (a **maior**), `cr2` (a menor), `ur`, `na_ur`, `trrc`
  (verdadeiro ou falso).
- `hemato`: `hb`, `ht`, `leuco`, `plaq1` (a **menor**), `plaqUnit`, `inr`.
- `infecto`: `atbs_ativas`, com `droga`, `dose`, `via`, `freq`, `data_inicio` e `intencao`.
- item de `dvas`: `droga`, `diluicao_mg` (ou `diluicao_UI`), `diluicao_ml`, `vazao_ml_h`, `started_at`.
- item de `sedativos`: `droga`, a vazão com a unidade no nome (`vazao_mcg_h`, `vazao_mg_h`), `started_at`.

## `eventos_clinicos`

Série no tempo: uma linha por valor. Daqui saem a tendência de 72 h, a variação do SOFA e o balanço acumulado.

| Coluna | Forma |
|---|---|
| `paciente_id`, `evolucao_id` | uuid; o segundo pode ser `null` |
| `ts` | quando o valor foi medido, obrigatório |
| `tipo` | código do vocabulário |
| `valor_num` | número |
| `valor_json` | objeto, com o complemento do evento |
| `unidade` | texto |
| `fonte` | `claude_ocr` quando você leu; `manual` quando ele digitou |
| `confidence` | 0 a 1 |
| `source_text` | trecho da fonte |
| `requires_review` | verdadeiro ou falso |

## JSON `sasi-ocr-ingest/v1`

Exemplo inteiro: `assets/payload-example.json`.

| Campo | O que leva |
|---|---|
| `$schema` | `sasi-ocr-ingest/v1` |
| `extracted_at` | data e hora da extração |
| `source` | `type`, `fonte`, `confidence_overall` e `warnings` |
| `target` | `uti`, `leito` e `paciente_id` |
| `paciente_upsert` | paciente novo ou dado de cadastro mudado; senão `null` |
| `evolucao_snapshot` | as colunas de `evolucoes` |
| `eventos_clinicos` | lista, com 1 ou mais |
| `pendencias` | lista de `{tarefa, prioridade}` (1, 2 ou 3; padrão 2) |

1. `target.paciente_id` nulo: `sasi_deploy_ingest` procura o paciente ativo por UTI e leito. Leito sem paciente ativo
   precisa de `paciente_upsert`.
2. Só exame ou laudo: `evolucao_snapshot` é `null`, e os valores vão em `eventos_clinicos`, ligados à evolução do dia.
3. Dose de droga vasoativa: um evento por droga, na unidade do motor.
4. Cada pendência vira uma linha na tabela `pendencias`; `impressao` e `conduta` ficam sem ela.
