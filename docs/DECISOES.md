# Decisões e correções

## Decisões do operador (o que vale)

| Data | Decisão |
|---|---|
| 27/09/2026 | Doc do plantão só com sinais vitais, laboratório e prescrição; alertas no chat, uma vez só. |
| 10/10/2026 | Ficha-cola tem de trazer TODOS os sinais vitais e o balanço, não versão resumida. |
| 10/10/2026 | Ficha-cola = 1 folha por leito (paisagem); evolução pode ter mais de uma página. |
| 11/10/2026 | Sinais vitais em 24 h, não só o turno noturno. |
| 11/10/2026 | Evolução só com o que importa (7 blocos); sem repetir identificação, história, dispositivos, exames antigos. **Trocada em 24/12/2026: evolução completa, com doze partes.** |
| 11/10/2026 | Times New Roman 10, negrito mantido, visual limpo. |
| 11/10/2026 | Repositório próprio `plantao-ao-vivo`, independente, sem symlinks. |
| 11/10/2026 | Admissão com skill própria (`admissao-uti`), no padrão das evoluções reais dele: sem escore, sem rodapé, sem "Exame físico por sistemas"; entrega em Word Times New Roman 10. |
| 12/10/2026 | O projeto do claude.ai sincroniza o `plantao-ao-vivo`; as instruções do projeto ficam versionadas em `docs/instrucoes-projeto.md` (v1.0; hoje v1.8, de 25/12/2026). |
| 19/10/2026 | Admissão em A4 (não Carta), margens 1,25 / 1,34 / 2,5 cm. Gerador em `gerador/gerar_admissao.py`. |
| 19/10/2026 | ATB: dia de início = D0 (iniciou ontem: ontem D0, hoje D1). UTI: dia da admissão = D1. O motor calcula os dois (`preparar` em `gerador/motor/evolucao.py`). |
| 19/10/2026 | Plantão roda no projeto do claude.ai (hooks do Claude Code não valem lá): as regras viram script, teste e CI. |
| 19/10/2026 | Exceções aprovadas ao "TNR 10 em tudo", só na ficha-cola: 8 (rótulo LEITO), 9 (rótulos e flags), 13 (nome), 20 (nº do leito) e o "– " de EXAMES. |
| 19/10/2026 | Mudanças entram por branch + PR com CI; o merge na `main` é de uma vez, com o "prosseguir" dele. |
| 11/11/2026 | Ficha-cola, cabeçalho: `HD:` no lugar de Dx para hipóteses (JSON `hd` no leito e opcional `ficha.hd`; `diagnostico` e `ficha.dx` aposentados). Idade/Sexo legíveis; `Peso`/`Altura` no cabeçalho. Balanço da ficha sem Ganhos. `vitais.Dx` = glicemia. |
| 07/11/2026 | Ficha-cola, opção A ("faixas cinza"), escolhida entre 3 no canvas: título em faixa cinza, linha sim/linha não em cinza, alergia e alertas em caixa; o cinza é só de fundo e o texto continua preto. Embaixo, EXAME FÍSICO em 6 quadros por sistema no lugar da grade CONTROLES DO PLANTÃO, sem a faixa de bundle (FAST HUGS BID): ele mandou tirar. Folha cheia: o exame fica compacto antes de a fonte descer. |
| 01/11/2026 | Peso no plantão (item 2 das melhorias): o motor calcula a dose das bombas pela diluição da prescrição (tabela e contas do app calculadoras-uti), o débito em ml/kg/h com KDIGO pelo débito, o ClCr (Cockcroft-Gault) e, em VM, o peso predito com o VC de 6 a 8 ml/kg. Nada por kg de cabeça. |
| 21/11/2026 | ACM = "a critério médico" = a princípio suspenso: bloco próprio; não conta como droga em uso (Clexane + Xarelto ACM não são 2 anticoagulantes). |
| 21/11/2026 | PROFILAXIA = TEV + LAMG: o pantoprazol vai em PROFILAXIA, não em TGI. |
| 21/11/2026 | Evolução sem "Terapias vigentes" (a ficha-cola traz a prescrição); texto conciso e assertivo: eventos só com fatos, leitura na Impressão, plano com ordens curtas. |
| 21/11/2026 | Outputs do plantão no OneDrive, em `000_PLANTÂO_AO_VIVO/<plantão>/outputs` (uma pasta de outputs só); arquivo refeito com sufixo `-v2`, `-v3`. |
| 22/11/2026 | Ficha-cola com TODOS os itens da prescrição, um por linha (pele, tópicos, sintomáticos também): acabou a regra de 11/10/2026 que os tirava. ACM na coluna 3. |
| 22/11/2026 | Laboratório da ficha-cola em série de 72 h (`gerador/labs_72h.py`). |
| 22/11/2026 | Pendências da ficha tiradas das evoluções anteriores dele (o plano), mais as condutas que ele ditar no plantão. |
| 22/11/2026 | Sincronização com o OneDrive pelo rclone (`sync/plantao_sync.py`), rodada pelo Claude no começo do plantão e depois da entrega. Sem timer: o de 2 min saiu no mesmo dia, a pedido dele. `000_PLANTÂO_AO_VIVO/` só com o plantão vigente, os anteriores em `Plantao-ao-vivo-historico/` (ideia dele). |
| 12/10/2026 | Ficha-cola: modelo novo aprovado (`gerador/ficha_cola.py`) — hipóteses no cabeçalho (hoje rótulo **HD:** e JSON `hd`; na época imprimia como Dx), prescrição em 2 blocos (infusões/terapias + por sistemas), controles em grade, PDF junto. Profilaxia só TEV/LAMG. Folha que estoura no Word = erro grave. |
| 29/11/2026 | Evolução: sinais vitais + balanço com um item por linha (ele desfez à mão a linha única nos leitos 02 e 03 de 28/11); o débito urinário fica na linha da diurese. |
| 29/11/2026 | Laboratório do plantão direto do Banco de Resultados, sem ele baixar PDF: skill `ler-exames-pelo-chrome` (Claude in Chrome, na sessão dele, com o leitor do fluxo n8n) ou `ler-exames-pelo-n8n` (n8n). Série de 72 h da ficha pelo `labs_72h.py --valores`. |
| 28/11/2026 | Janela real: o motor rotula pelo que a folha cobre; sinais vitais e balanço com coberturas diferentes saem com janelas separadas. |
| 28/11/2026 | "Conferir" curto: só o que depende dele, no máximo 5 itens por leito (naquele plantão saíram 207). |
| 05/12/2026 | Gasometria só com pH, pCO2, pO2, HCO3, BE, SatO2 e lactato, com a data e a hora da coleta no rótulo. |
| 05/12/2026 | Eventos sem fonte: só o título, e ele escreve à mão. Espaçamento enxuto na evolução, para não sobrar folha com 2 ou 3 linhas. |
| 13/12/2026 | Admissão chega preenchida, sem rótulo vazio para ele completar. |
| 15/12/2026 | Gasometria com o tipo, arterial ou venosa: pO2 > 60 mmHg = arterial. Entram só os sete itens. |
| 20/12/2026 | Admissão chega preenchida (segunda vez que ele pede). |
| 23/12/2026 | Peso e altura são dois números do leito (`peso_kg` e `altura_cm`), sem fonte e sem data, como na evolução real dele. Sai o bloco `peso` com fonte e data (01/11/2026) e o aviso de peso antigo; o validador recusa o bloco antigo. |
| 23/12/2026 | A esteira (`esteira/`, desativada desde 27/11/2026) sai do repositório, com os testes e o SDK `anthropic` que só ela usava. |
| 24/12/2026 | Evolução completa, nas doze partes das evoluções reais dele, com os blocos fixos (problemas, história, dispositivos, uso, exames) levados da evolução anterior. Troca a evolução de 7 blocos de 11/10. |
| 24/12/2026 | Correções dos 8 prints: `Não.` sem comentário no Uso; antibiótico no Uso sem dose, via e intervalo; bomba só com a série de doses, sem diluição nem ml/h; peso e altura uma vez, junto dos antecedentes. |
| 24/12/2026 | Da leitura das evoluções reais dele: Infusões depois do BH; alto fluxo na linha `Sup O2:`; UR e CR numa linha e eletrólitos na de baixo; gasometria com o tipo no rótulo. |
| 24/12/2026 | Evolução só em Word. O PDF entregue é o da ficha-cola. |
| 24/12/2026 | Sigla com a grafia conferida (KDIGO); erro que vem do texto anterior é corrigido na passagem. |
| 24/12/2026 | Formatação visual do Word (espaçamento e negrito) parada por ordem dele: fica para a rodada seguinte. |
| 25/12/2026 | Contrato do JSON na versão 2 (`meta.contrato: 2`): esquema em `gerador/contrato/plantao.schema.json`, guia em `gerador/schema-plantao.md`, com a tabela de campos gerada do esquema. |
| 25/12/2026 | Motor em `gerador/motor/` (estava em `scripts/`, na skill do banco SASI); `build_passagem.py` virou `evolucao.py`. |
| 25/12/2026 | Skills em `skills/<nome>/`, com link em `.claude/skills/<nome>` para o Claude Code carregar. São oito. |
| 25/12/2026 | Nome de skill e de arquivo de apoio diz o que ele faz ou traz, em português, sem número na frente. A tabela nome antigo => nome novo está em "Nomes das skills e dos arquivos de apoio", abaixo. |
| 25/12/2026 | Uma regra, um arquivo: texto no `docs/BRIEFING.md`, Word e ficha-cola no `docs/formato-entrega.md`, campos no `gerador/schema-plantao.md`, datas aqui. `tests/test_fonte_unica.py` confere. |
| 25/12/2026 | Teste de referência com o dado real dele: os testes leem os plantões reais da pasta do plantão, pela variável `PLANTAO_REAL`. |
| 25/12/2026 | Linha de peso, de alergias ou do Uso em outra forma, que o leitor lê inteira numa linha só, sai como na anterior enquanto o valor for o mesmo; a forma do `docs/BRIEFING.md` é a do paciente novo e a de quando o valor muda. Vem da evolução real de 20/12/2026, editada por ele, que é a referência do formato. |
| 25/12/2026 | A página de extração (`extracao-web/`) sai do repositório, com os testes dela. O JSON do plantão já montado continua sendo entrada da skill `plantao`. |
| 25/12/2026 | Teste só com dado real, por três portas: estrutura, sem dado clínico; as amostras reais de `skills/ler-folha-de-controle/references/amostras/`; e o acervo de plantões dele, em `PLANTAO_REAL`. |
| 25/12/2026 | Cada skill é um estágio do pipeline e segue o cartão do estágio: `## Entrada e saída`, `## Passos`, `## Erros e retomada` e, quando há apoio, `## Arquivos de apoio`. |

## Nomes das skills e dos arquivos de apoio (25/12/2026)

Decisão dele: o nome diz o que a skill faz. As linhas deste arquivo e do plano usam o nome novo, inclusive nas decisões
de antes da troca.

| Nome antigo | Nome novo |
|---|---|
| `plantao` | `plantao`: fica, é a palavra do comando dele (`/plantao`, "novo plantão") |
| `admissao-uti` | `admissao-uti`: fica, nome simples, diz o que faz |
| `controles-vitais-janela` | `ler-folha-de-controle` |
| `exames-navegador` | `ler-exames-pelo-chrome` |
| `exames-lab` | `ler-exames-pelo-n8n` |
| `analise-ecott` | `interpretar-ecocardiograma` |
| `hemodinamica-calculada` | `calcular-hemodinamica` |
| `sasi-ingest-export` | `gravar-no-banco-sasi` |

Arquivos de apoio, dentro de `skills/<nome novo>/`:

| Skill | Arquivo antigo | Arquivo novo |
|---|---|---|
| `ler-folha-de-controle` | `references/exemplo-resolvido.md` | `references/exemplo-da-folha-ao-json.md` |
| `interpretar-ecocardiograma` | `references/red-flags.md` | `references/emergencias-no-eco.md` |
| `interpretar-ecocardiograma` | `references/exemplos.md` | `references/casos-resolvidos.md` |
| `calcular-hemodinamica` | `references/01-formulas-cutoffs.md` | `references/formulas-e-cortes.md` |
| `calcular-hemodinamica` | `references/02-estimativa-vsve.md` | `references/estimativa-do-diametro-da-vsve.md` |
| `calcular-hemodinamica` | `references/03-perfis-choque-conduta.md` | `references/perfis-de-choque-e-conduta.md` |
| `calcular-hemodinamica` | `references/04-schema-supabase.md` | `references/eco-no-json-do-sasi.md` |
| `calcular-hemodinamica` | `scripts/calc_hemo.py` | `scripts/calcular-hemodinamica.py` |
| `gravar-no-banco-sasi` | `references/01-schema-eventos-clinicos.md` | `references/contrato-do-banco-e-do-json.md` |
| `gravar-no-banco-sasi` | `references/02-extraction-dictionary.md` | `references/o-que-extrair-de-cada-documento.md` |
| `gravar-no-banco-sasi` | `references/03-clinical-sanity-checks.md` | `references/auditoria-dos-valores-extraidos.md` |
| `gravar-no-banco-sasi` | `references/05-export-passagem-turno.md` | `references/passagem-de-turno.md` |
| `gravar-no-banco-sasi` | `references/07-export-prescricao-ordenada.md` | `references/prescricao-ordenada-por-sistema.md` |
| `gravar-no-banco-sasi` | `references/08-p0-banco-10ago.md` | `references/tabelas-do-banco-e-codigos-de-tipo.md` |
| `gravar-no-banco-sasi` | `assets/payload-example.json` | `assets/exemplo-do-json-de-ingestao.json` |

Ficam como estavam: `modelo-da-nota.md`, `laudo-formal.md`, `pocus.md` e `protocolos-e-choque.md`, do ecocardiograma;
`mapa-folha.md` e `amostras/`, da folha de controle. O fluxo do n8n também fica: o endereço dele é
`/webhook/exames-lab`, que não é nome de skill.

## Forma da evolução: o que o plano de 25/12/2026 fechou

A especificação dele deixava estes pontos sem regra. A forma completa está no `docs/BRIEFING.md`; o plano, em
`docs/superpowers/plans/2026-12-25-skills-clinicas.md` (seção 3).

- **Uso**, na forma do paciente novo: um item por linha, drogas unidas por ` + `. Antibióticos com o mesmo início dividem
  o parêntese; com inícios diferentes, cada um leva o seu. Prévios unidos por ` // `; curso de um dia, `Apenas`.
  Hemocomponentes por último.
- **Dispositivos**: sem sítio, só a data; o retirado fica com o período; a troca vai no fim da linha.
- **Subitem `=>`**: três espaços no texto, recuo de parágrafo no Word.
- **Peso**: no lugar em que a evolução anterior o traz (`ordem_antecedentes`); sem anterior, depois dos antecedentes e
  antes das medicações. Peso predito e VC, só na ficha-cola.
- **Gasometria**: o tipo é o do título do laudo; sem título, vale o pO2; sem pO2, a linha sai sem o tipo. Os dois
  últimos casos dão aviso.
- **Eventos**: sem fonte, só o título; com fonte e sem evento, uma frase curta.
- **Admissão**: linha sem fonte em nenhum documento fica de fora da nota e vai para o "Conferir".
- **Plano**: uma ordem na linha do sistema; duas ou mais, uma por linha. Profilaxias numa linha só.

### Em aberto (esperam a palavra dele)

O código faz hoje o que está escrito; cada ponto muda se ele disser.

1. Cateter e máscara de O2 ficam entre parênteses no SpO2; só alto fluxo, VM, VNI, BiPAP e CPAP vão para `Sup O2:`.
2. O colchete `[KDIGO n pelo débito]` fica na linha do débito urinário.
3. Droga por kg em bomba, sem peso, sai com a vazão em ml/h.
4. Formatação visual do Word: rodada seguinte.

## Correções feitas ao montar este repositório (11/10/2026)

Origem: `doutortenente/claude-workspace`. O que estava desatualizado ou errado e como ficou aqui:

1. **Symlinks.** `EXTRACAO-CLINICA-SASI/` era feita de 7 symlinks para `skills-que-prestam/`. Aqui tudo é arquivo real.
2. **Balanço pelo rodapé × pelas células.** A skill `ler-folha-de-controle` dizia "rodapés = verdade"; o BRIEFING
   dizia "some as células, nunca o total escrito". Vale o BRIEFING. Corrigidos a skill, o exemplo dela e a skill
   `plantao`. Caso real que mostrou o erro: L10 de 11/10/2026, UF diurno
   920 ml pelas células, 960 ml no rodapé.
3. **Separador do Máx - Mín.** Skill e motor usavam "–"; BRIEFING e exemplo usam " - ". Padronizado " - ".
4. **Sup O2.** Skill: "na linha do SpO2 com ` | `". BRIEFING: AA/cateter entre parênteses; VM em linha própria.
   Vale o BRIEFING (skill, exemplo e motor corrigidos).
5. **`(revisar)` dentro do bloco.** Skill e templates mandavam marcar no valor; o BRIEFING proíbe explicação no bloco.
   Agora vai para o rodapé "Conferir".
6. **Janela.** BRIEFING dizia `[12 h / 6 h]`; vale 24 h.
7. **Módulo C da skill de controles** (sequência de 21/06/26) não tinha Laboratório e usava títulos diferentes do
   BRIEFING. Substituído pela sequência do BRIEFING.
8. **Motor `gerador/motor/evolucao.py`:**
   - classificava "evacuação" como GANHO (o radical "ev" casava por substring) — corrigido (radical curto só casa
     palavra inteira; vence o radical mais longo);
   - não conhecia UF/ultrafiltração nem diálise — acrescentado como perda;
   - punha divergência com a enfermagem DENTRO do bloco — agora vai para os avisos;
   - não tinha seção Laboratório e usava títulos fora do BRIEFING — alinhado;
   - Dx agora em ordem decrescente separado por " / ", aceita "< 20".
   - Flags acrescentadas: Dx < 70 e TAX > 37,8 (ver BRIEFING §2).
9. **Workflow `plantao.yml`** passava TODOS os segredos do repositório ao job (`toJSON(secrets)`). Agora passa só
   `AIRTABLE_TOKEN`. Caminhos dos workflows ajustados para este repo.
10. **Skill `plantao`** entregava `.md` no OneDrive via rclone; a entrega hoje é Word. Reescrita.
11. **Skill `admissao-uti`** apontava para caminhos do PC (`~/src/...`) que não existem neste repo — apontada para
    o template daqui.
12. **`doc-plantao-formato.md`** (Google Doc, Arial, caixa cinza) substituído por `docs/formato-entrega.md`.
13. **Skill `admissao-uti`** trazia o TEMPLATE-BASE v2 do SASI ("Exame físico por sistemas", escores, rodapé),
    espelhado no template de exportação do SASI. Reescrita em 11/10/2026 a partir das evoluções reais do Dr.
    (admissão do leito 02 de 10/10/26) e do rascunho v3 dele; o espelhamento com `04-export-evolucao-template.md` acabou.

## Automações de 19/10/2026 (PR da branch `claude/wonderful-einstein-0bp9p1`)

1. A ficha-cola antiga saiu do código; leito sem bloco `ficha` é erro.
2. `gerador/estilo.py` concentra fonte, tamanhos, cinzas, fios e margens. Os nomes são os do design system.
3. `gerador/validar.py` roda antes de gerar. Erros:
   - campo que falta;
   - tipo errado;
   - `meta.data` sem ano;
   - alergia divergente;
   - item de balanço fora do CANON;
   - "(revisar)" no bloco.

   O resto vira aviso.
4. `gerador/conferir.py` roda depois de gerar: fonte, tamanho, cor, texto proibido, 1 folha por leito (medida com a
   folga de 1,5 cm) e PNG de cada página.
5. `checagens.py` (no motor) cruza a prescrição com a alergia (pela classe), a profilaxia de TEV (o plano só
   dispensa o alerta com justificativa), as duplicidades e o que o plano anterior mandou suspender (lido por oração).
6. Motor:
   - dias de ATB (D0) e de UTI (D1) em todos os textos do leito;
   - janela conferida pelas horas (só noite = ALERTA, como no erro de 11/10);
   - diurese do rodapé também conferida.
7. Leitura de laboratório (`labs.py`, beta), da evolução anterior (`gerador/evolucao_anterior.py`) e da pasta de
   entrada (`gerador/preparar.py`).
8. `gerador/entrega.py`: versão anterior em `historico/`, diff por leito e rascunho do chat em `mensagem.md`.
9. Admissão em arquivo testado (`gerador/gerar_admissao.py`, A4).
10. CI (`.github/workflows/testes.yml`): testes a cada push e PR.
11. `tests/test_doutrina.py`: docs e skills não podem contradizer o BRIEFING nem o motor.

Revisão adversarial das etapas 1 a 8, com cada achado reproduzido antes de corrigir: commit
`fix(motor): corrige os achados da revisão adversarial`.

## Revisão adversarial final (21/10/2026)

Cada achado foi reproduzido antes de corrigir e ganhou teste (commit `fix(revisao): …`). O que muda no uso:

- `mensagem.md`: alerta já dado só deixa de se repetir no mesmo plantão e numa rodada entregue. Antes, o alerta
  de TEV ou de alergia sumia do rascunho do dia seguinte.
- Segurança: "suspensão oral" é forma farmacêutica, não ordem de suspender. "Não tolera X" conta como alergia.
  "Suspendo X e Y" suspende os dois. Heparina de selo de cateter não é profilaxia de TEV. Novas abreviações: PNC,
  AINH, Pip/Tazo, SMX-TMP, Enoxa, HBPM, Flagyl, Dalacin, Fentanest, Ceftriaxone.
- Motor: "1.450" no rodapé = 1450 ml; janela "24h" e "24 horas" é conferida; vital só com máx/mín é conferido
  contra o limiar.

## Formato de entrega da evolução (02/11/2026)

Pedido do Dr. Nicolas no plantão de 01/11:

1. Sinais vitais + balanço numa linha só, itens separados por " | " (revertido em 29/11/2026: um item por linha) (`motor.compactar`, usado pelo Word e pelo
   texto). O motor continua guardando as linhas separadas em `secoes`, porque a ficha-cola lê item a item.
2. Sem "Ingesta hídrica" no bloco. Até 10/11/2026 os Ganhos da ficha vinham do motor; desde 11/11/2026 a grade de
   balanço da ficha não traz Ganhos.
3. UR e CR seriais na mesma linha dos eletrólitos; eletrólitos (NA, K, MG, CAI, P) sem série, só o valor atual
   (`labs.py`). **Trocado em 24/12/2026: UR e CR numa linha, eletrólitos na de baixo; eles continuam sem série.**
4. Valores seriais com " => " no lugar de " -> " (labs e vazão/dose das bombas). Leitura da CR (`peso.py`) e do
   peso da véspera (`evolucao_anterior.py`) aceitam o formato novo e o antigo.
5. Ficha-cola sem aferição de glicemia e sem escala de correção (`ficha_cola.sem_glicemia`; insulina em horário
   fixo ou em BIC fica).

O modelo próprio da skill `ler-folha-de-controle` (pedido
"sinais-labs-prescrição") não mudou (retirado em 25/12/2026).

## Água pela sonda na ficha-cola (02/11/2026)

Em TNE, a linha DIETA da ficha-cola leva a água pela sonda, com volume e frequência. E toda a prescrição da ficha-cola sai sem os horários de
administração ("=> 10-16-22-04"), que são ruído; o JSON pode trazê-los, quem tira é a ficha. O validar deixava a
água fora da ficha ("água NNN ml" estava na lista do que não vai); saiu da lista, e TNE sem água na DIETA agora vira
aviso.

## Pendente (não resolvido aqui)

Lista viva em `docs/PENDENTE.md`.
