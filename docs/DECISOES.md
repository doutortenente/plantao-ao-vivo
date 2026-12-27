# Decisões e correções

## Decisões do operador (o que vale)

| Data | Decisão |
|---|---|
| 27/09/2026 | Doc do plantão só com sinais vitais, laboratório e prescrição; alertas no chat, uma vez só. |
| 10/10/2026 | Ficha-cola tem de trazer TODOS os sinais vitais e o balanço, não versão resumida. |
| 10/10/2026 | Ficha-cola = 1 folha por leito (paisagem); evolução pode ter mais de uma página. |
| 11/10/2026 | Sinais vitais em 24 h, não só o turno noturno. |
| 11/10/2026 | Evolução só com o que importa (7 blocos); sem repetir identificação, história, dispositivos, exames antigos. |
| 11/10/2026 | Times New Roman 10, negrito mantido, visual limpo. |
| 11/10/2026 | Repositório próprio `plantao-ao-vivo`, independente, sem symlinks. |
| 11/10/2026 | Admissão com skill própria (`admissao-uti`), no padrão das evoluções reais dele: sem escore, sem rodapé, sem "Exame físico por sistemas"; entrega em Word Times New Roman 10. |
| 12/10/2026 | O projeto do claude.ai sincroniza o `plantao-ao-vivo`; as instruções do projeto ficam versionadas em `docs/instrucoes-projeto.md` (v1.0; hoje v1.5, de 27/12/2026, que só atualiza comandos e caminhos). |
| 19/10/2026 | Admissão em A4 (não Carta), margens 1,25 / 1,34 / 2,5 cm. Gerador em `gerador/gerar_admissao.py`. |
| 19/10/2026 | ATB: dia de início = D0 (iniciou ontem: ontem D0, hoje D1). UTI: dia da admissão = D1. O motor calcula os dois (`preparar` em `build_passagem.py`). |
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
| 29/11/2026 | Laboratório do plantão direto do Banco de Resultados, sem ele baixar PDF: skill `exames-navegador` (Claude in Chrome, na sessão dele, com o leitor do fluxo n8n) ou `exames-lab` (n8n). Série de 72 h da ficha pelo `labs_72h.py --valores`. |
| 23/12/2026 | Peso e altura são dois números do leito (`peso_kg` e `altura_cm`), sem fonte e sem data, como na evolução real dele. Sai o bloco `peso` com fonte e data (01/11/2026) e o aviso de peso antigo; o validador recusa o bloco antigo. |
| 23/12/2026 | A esteira (`esteira/`, desativada desde 27/11/2026) sai do repositório, com os testes e o SDK `anthropic` que só ela usava. |

## Decisões do Claude na reescrita como pipeline (26 e 27/12/2026)

O Dr. Nicolas mandou reescrever o repositório como pipeline de dados. As escolhas abaixo são **do Claude, não dele**:
qualquer uma muda se ele disser. O motivo de cada uma está em `docs/reescrita-plano.md`, seção 8, com o mesmo número.

| Nº | Decisão do Claude |
|---|---|
| D1 | Um caminho só: leitura → dlt → DuckDB → dbt → docxtpl. Nenhuma conta em Python. |
| D2 | O Claude lê o papel por visão e preenche o formulário que sai dos modelos do Pydantic. |
| D3 | Exame em linha: uma por coleta e analito. |
| D4 | O paciente é o número de atendimento; o leito é um atributo dele. |
| D5 | A janela sai das células preenchidas, não de um texto. |
| D6 | Um destino do banco por ambiente. |
| D7 | Modelos Word versionados; ficha sem o quadro EXAME FÍSICO. |
| D8 | Prova com os plantões de 15/12, 19/12 e 20/12. |
| D9 | Sai todo o código antigo. |
| D10 | Mensagem do chat por Jinja; conferência dividida entre dbt e pytest. |
| #1 | Nenhum comando grava em `outputs/` de plantão entregue; a saída tem pasta própria, fora do repositório. |
| #6 | O banco padrão é a nuvem (MotherDuck); os testes usam o arquivo local; sem token, o comando para e ensina `--alvo local`. |
| #7 | Nunca sobrescrever: a versão é contada por documento, pela lista de arquivos da pasta de saída. |
| #15 | O texto do laudo em PDF é extraído e guardado; valor transcrito que não está nele vira aviso. |
| #27 | A ficha segue as entregas de 19/12 e 20/12, sem EXAME FÍSICO; o `formato-entrega.md` fica como está, e a contradição é aberta para ele. |
| #37, #38 | A lista do site de exames entra bruta no banco; o filtro por nome e data é regra em SQL. |
| #40 | A lista do que é "vermelho" fica na skill como orientação, não como regra calculada. |
| #41 | O comparador dos testes só apara espaços; não normaliza mais nada. |
| #44 | O que a prova tem de circular é declarado no plano e no relatório. |
| #45 | Quem confere as diferenças aceitas não é quem escreveu os documentos. |
| #47 | O que mexe no projeto dbt roda em sequência. |
| #49 | Seguir sem as credenciais que faltam e dizer o que não foi provado. |
| #50 | Só as regras 1 e 2 do pedido são citação dele; o resto é resumo. |
| #52 | A variante "denso" da ficha (menos ar entre as linhas) fica. |
| #56 | Nome de paciente no histórico do git vai para o relatório final. |
| #57 | Os modelos Word foram montados do zero. |
| 1 | O dbt é chamado pelo `dbtRunner`, com `build`. |
| 2 | `ALVO_DO_BANCO` escolhe o destino do dlt e o alvo do dbt. |
| 3 | Leitura em JSON planos, um por tabela; número como texto, com vírgula. |
| 4 | Só vale a última carga de cada plantão. |
| 5 | O dbt calcula o plantão em foco; os anteriores servem aos exames. |
| 6 | Suspensão, ACM, SN, alergia negada, selo e suporte são campos que o leitor marca, não busca por palavra. |
| 7 | Vazão de bomba é sempre transcrita. |
| 8 | Um modelo de ficha só, com dois jogos de estilo. |
| 9 | A ficha é medida em lote, não leito a leito. |
| 10 | A versão não depende do banco; a pasta `historico/` acaba. |
| 11 | Gaso da ficha sem "V:/A:" e INR com vírgula, como no BRIEFING, embora as entregas de 19 e 20/12 divirjam. |
| 12 | Limites de plausibilidade: os que já existiam. Nenhum novo. |
| 13 | Nenhum teste com exemplo inventado. |
| 14 | Diferença aceita fica fora do repositório, com motivo e fonte. |
| 15 | SOFA e as saídas do SASI saem. |
| 16 | Alergia sem registro e fármaco fora da tabela são aviso, não erro. |
| 17 | Alergia lida por fonte, para a divergência entre folha e prescrição aparecer. |
| 18 | Início de antibiótico diferente entre texto e prescrição é aviso. |
| 19 | A medida de largura do texto da ficha foi recalibrada nas 16 fichas entregues. |
| 20 | PowerPICC só sai na admissão quando há dado. |
| 21 | O laudo é lido pelo Claude; o texto extraído só confere o valor. |
| 22 | A lista de arquivos da entrada vai para o banco; o tipo de cada um é dado em `arquivos_da_entrada.json`. |
| 23 | Item de balanço fora do dicionário soma no lado da coluna em que está e vira aviso. |
| 24 | Volume anotado para depois da hora do escaneamento não se transcreve. **Derrubada pela 75 do plano:** transcreve-se, e o banco corta e avisa. |
| 25 | A marca da droga em bomba sai de uma tabela; sem marca na prescrição, sai o genérico. |
| 26 | Gaso, INR, PCR, troponina e D-dímero ficam com as casas do laudo, como nas entregas (aberto para ele). |
| 27 | A ficha também obedece ao corte `exames_ate`. |
| 28 | Laudo de nome parecido não conta quando é, pelo nome exato, de outro paciente do plantão. |
| 29 | Alergia a remédio fora da tabela gera alerta pelo nome. |
| 30 | Conteúdo da ampola ilegível ou zero barra o plantão. |
| 31 | Duas diluições da mesma droga são aviso; com concentrações diferentes, a dose não é calculada. |
| 32 | Droga que corre sem diluição prescrita é aviso do médico. **Derrubada pela 77 do plano:** é alerta, e a droga sai na evolução e na ficha. |
| 33 | As tabelas finais são lidas com `order by all`. |
| 34 | No laboratório da evolução, só o primeiro rótulo de cada linha vai em negrito. |
| 35 | A linha do peso sai sem fonte e data. |
| 36 | Fio e recuo na evolução. **Derrubada pela 52.** |
| 37 | CNAF entre parênteses na SpO2. **Derrubada:** sai em "Sup O2:". |
| 38 | Cuidados de enfermagem na ficha. **Derrubada pela 53.** |
| 39 | Títulos da ficha no banco; a água da sonda sai na linha da dieta. |
| 40 | INTERCORRÊNCIAS, CONDUTAS E PASSAGEM no pé da coluna 3. |
| 41 | Alergia escrita mais de uma vez sai uma vez só. |
| 42 | Na admissão, negrito nos rótulos de texto corrido e dos sinais vitais; nos outros blocos, só no título. |
| 43 | "Admissão (dd/mm/aa)" usa a data de admissão na UTI e, sem ela, a do plantão. |
| 44 | Leito que pede admissão sem leitura dela sai com a nota em branco. |
| 45 | O D do antibiótico também é calculado na admissão. |
| 46 | As células da planilha saem prontas do banco. |
| 47 | Duas amostras na mesma hora saem em duas colunas. |
| 48 | A DIH da planilha é a data mais antiga entre a internação e a admissão na UTI. |
| 49 | Refazer um plantão antigo não traz exame que só se soube depois. |
| 50 | Culturas com largura fixa; Resumo em paisagem, sem zebra. |
| 51 | Coleta sem hora no laudo sai com "?" no lugar da hora. |
| 52 | Evolução corrida: sem fio, sem quebra de página e sem recuo, como nas entregas de 19 e 20/12. |
| 53 | Cuidados de enfermagem fora da ficha, como nas entregas (aberto para ele). |
| 54 | "Se necessário" da pele fica em PELE; OUTROS vem antes de PELE. |
| 55 | Linha do plano que acaba em ":" não ganha pontuação. |
| 56 | "Entrega anterior" é a última registrada do mesmo plantão. |
| 57 | `registrar-entrega` só aceita rodada com código 0 e posterior à última carga da leitura. |
| 58 | `gerar` é tudo ou nada: rodada barrada não deixa arquivo pela metade. |
| 59 | A primeira linha da mensagem cita também a admissão e a planilha. |
| 60 | A largura das colunas da planilha é comparada pelo número do Excel. |
| 61 | A evolução de 20/12 é comparada inteira no teste. |
| 62 | O teste de gravação em `outputs/` usa uma cópia. |
| 63 | O teste do histórico de exames confere todos os leitos de 20/12. |
| 64 | O teste de recarga esvazia primeiro um arquivo, depois tira um leito. |

Das skills e dos documentos (Tarefa 15), também do Claude:

| Decisão do Claude |
|---|
| `docs/formato-entrega.md` fica como está em três pontos que o código não segue: EXAME FÍSICO na ficha, "1 leito por página" e "filete" na evolução. Estão em `docs/PENDENTE.md`, para ele decidir. |
| Pasta local do plantão em `~/plantao-ao-vivo-dados/plantoes/<plantão>/`, ao lado da pasta de saída e fora do repositório. |
| Um leitor por leito, com o leito no nome do arquivo (`sinais_vitais.02.json`); a segunda leitura às cegas fica em `leitura/segunda-leitura/`, e quem a compara com a primeira é o banco (decisão 89 do plano). |
| OneDrive pelo caminho da pasta, sem guardar id. |
| Arquivo desta máquina sobe pela sessão de envio do Microsoft Graph, com `fail` em nome repetido; a ferramenta de envio do Composio só aceita arquivo que já está com ele. Ainda não testado. |
| D de antibiótico escrito à mão barra o `gerar`; o `CLAUDE.md` ainda diz que ele é corrigido e vira aviso (em `docs/PENDENTE.md`). |
| Em `docs/instrucoes-projeto.md`, eco, hemodinâmica e ingest aparecem como fora deste repositório, porque as skills saíram dele. |

## Correções feitas ao montar este repositório (11/10/2026)

Origem: `doutortenente/claude-workspace`. O que estava desatualizado ou errado e como ficou aqui:

1. **Symlinks.** `EXTRACAO-CLINICA-SASI/` era feita de 7 symlinks para `skills-que-prestam/`. Aqui tudo é arquivo real.
2. **Balanço pelo rodapé × pelas células.** A skill `controles-vitais-janela` dizia "rodapés = verdade"; o BRIEFING
   dizia "some as células, nunca o total escrito". Vale o BRIEFING. Corrigidos a skill, o `exemplo-resolvido.md`, a
   skill `plantao` e a página `extracao-web` (diurese). O erro apareceu num plantão real: a UF das células não fechava com
   a do rodapé.
3. **Separador do Máx - Mín.** Skill e motor usavam "–"; BRIEFING e exemplo usam " - ". Padronizado " - ".
4. **Sup O2.** Skill: "na linha do SpO2 com ` | `". BRIEFING: AA/cateter entre parênteses; VM em linha própria.
   Vale o BRIEFING (skill, exemplo, motor e página corrigidos).
5. **`(revisar)` dentro do bloco.** Skill e templates mandavam marcar no valor; o BRIEFING proíbe explicação no bloco.
   Agora vai para o rodapé "Conferir".
6. **Janela.** BRIEFING dizia `[12 h / 6 h]`; vale 24 h.
7. **Módulo C da skill de controles** (sequência de 21/06/26) não tinha Laboratório e usava títulos diferentes do
   BRIEFING. Substituído pela sequência do BRIEFING.
8. **Motor `build_passagem.py`:**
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
10. CI (`.github/workflows/testes.yml`): testes e o exemplo gerado e conferido a cada push e PR.
11. Página `extracao-web`, republicada no mesmo link:
    - conta pelas células;
    - usa os limiares do motor;
    - tira as marcas de dúvida do bloco;
    - exporta o JSON do plantão;
    - tem teste que compara a página com o motor.
12. `tests/test_doutrina.py`: docs, skills e a página não podem contradizer o BRIEFING nem o motor.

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
   (`labs.py`).
4. Valores seriais com " => " no lugar de " -> " (labs e vazão/dose das bombas). Leitura da CR (`peso.py`) e do
   peso da véspera (`evolucao_anterior.py`) aceitam o formato novo e o antigo.
5. Ficha-cola sem aferição de glicemia e sem escala de correção (`ficha_cola.sem_glicemia`; insulina em horário
   fixo ou em BIC fica).

A página `extracao-web` acompanhou 1 a 4. O modelo próprio da skill `controles-vitais-janela` (pedido
"sinais-labs-prescrição") não mudou.

## Água pela sonda na ficha-cola (02/11/2026)

Em TNE, a linha DIETA da ficha-cola leva a água pela sonda, com volume e frequência. E toda a prescrição da ficha-cola sai sem os horários de
administração ("=> 10-16-22-04"), que são ruído; o JSON pode trazê-los, quem tira é a ficha. O validar deixava a
água fora da ficha ("água NNN ml" estava na lista do que não vai); saiu da lista, e TNE sem água na DIETA agora vira
aviso.

## Pendente (não resolvido aqui)

Lista viva em `docs/PENDENTE.md`.
