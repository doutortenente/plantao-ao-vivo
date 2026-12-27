# Reescrita do plantao-ao-vivo como pipeline de dados: plano de implementação

> **Para os agentes executores:** SUB-SKILL OBRIGATÓRIA: usar superpowers:subagent-driven-development (ou superpowers:executing-plans) para executar este plano tarefa por tarefa. Os passos usam caixa (`- [ ]`) para acompanhamento.

**Goal:** trocar todo o código escrito à mão do repositório por um pipeline em que a leitura do plantão entra validada no banco, cada conta e cada regra é um modelo SQL, e os Word, a planilha e a mensagem do chat saem das tabelas finais do banco.

**Architecture:** a leitura do Claude (JSON no formato dos modelos Pydantic) é carregada pelo dlt no DuckDB ou no MotherDuck (esquema `bruto`). O dbt transforma `bruto` → `preparado` → `contas` → `regras` → `documentos`. O docxtpl, o XlsxWriter e o Jinja leem só o esquema `documentos`. Python só liga uma peça na outra.

**Tech Stack:** Python 3.13 + uv; Pydantic 2; dlt; DuckDB / MotherDuck; dbt-core 1.12.x + dbt-duckdb; docxtpl; XlsxWriter; Jinja2; pymupdf; LibreOffice 24.2; Typer; python-docx (confere o formato a cada entrega); pytest + openpyxl (só nos testes); conector Composio (OneDrive); Claude com visão, guiado por skill.

**Spec:** `CLAUDE.md`, `docs/BRIEFING.md`, `docs/formato-entrega.md`, `docs/DECISOES.md` (regras do dono) e a seção "Global Constraints" abaixo. Onde este plano e o BRIEFING divergirem, vale o BRIEFING. O código antigo é a referência das fórmulas: está nos caminhos citados até a Tarefa 16 e, depois dela, em `git show 5961578:<caminho>`.

## Global Constraints

Regras do dono, literais (só estas duas):

- "Peça pronta sempre: para cada coisa que o repositório faz, use a biblioteca, o framework, a skill, o plugin ou o conector que já existe e é mantido, começando pelo que já está ligado nesta sessão, com o uso conferido na documentação atual pelo Context7. Código escrito à mão só liga uma peça pronta na outra, e nenhuma parte é exceção: a sessão anterior escreveu código à mão e me respondeu 'é a conta clínica, que é sua'. Frase, regra ou decisão só é minha se eu escrevi; o que você decidir, diga que foi você."
- "Banco de dados: pipeline de engenharia de dados tem banco de dados. Ele fica dentro do pipeline, no caminho do dado, e não de lado, como um apêndice chamado 'banco do SASI'."

Resumo do pedido (palavras do orquestrador, não são citação do dono):

- Stack: Python com uv, e o pytest roda a comparação com o plantão real; dlt carrega no banco o que foi lido de cada plantão (folha de controle, exames, admissão), e o Pydantic valida antes de carregar; DuckDB em arquivo local nos testes e MotherDuck na nuvem, em que muda só o destino e o perfil; dbt com dbt-duckdb, cada conta e cada regra um modelo SQL; docxtpl preenche os modelos de Word a partir das tabelas finais do banco.
- O repositório guarda só código (plantão real, documento gerado, página de extração e exemplo inventado ficam fora); teste só com plantão real; cada skill, pasta, arquivo e função tem nome que diz o que faz, em português; nenhuma parte fica para depois; nada da tentativa anterior de reescrita é reaproveitado.

Consequências para todas as tarefas:

- **A entrega real é só leitura.** Nenhum comando nem teste grava, apaga ou renomeia nada em `<plantao>/outputs/`. O que é gerado vai para a pasta de saída própria (opção `--saida`, padrão `~/plantao-ao-vivo-dados/saidas/<chave_plantao>/`, fora do repositório); `gerar` recusa uma `--saida` que seja `<plantao>/outputs/` ou esteja dentro dela.
- **Nada é sobrescrito.** Arquivo refeito sai com -v2, -v3, contado por documento a partir do que já existe na pasta de saída; se o nome calculado já existir na hora de gravar, o comando para sem gravar.
- Regex de SQL roda no RE2 do DuckDB, que não tem asserção de vizinhança nem retro-referência (`\1` dentro do padrão): escrever com grupo comum, como nas seeds da seção 3.
- Nenhuma conta, limiar, regra, texto clínico fixo, largura, cor ou formatação de número em Python. Se um executor sentir falta disso, o lugar é um modelo SQL ou uma seed.
- Nenhum nome de paciente, valor clínico real, e-mail ou identificador em arquivo versionado, mensagem de commit, PR ou consulta a serviço externo. Neste plano só há nome de arquivo e leito.
- Antes de usar uma biblioteca, o executor confere o uso no Context7 com o `libraryId` da tabela da seção 1.
- Commits na branch `claude/beautiful-hawking-nnw0ep`, mensagem `tipo(escopo): o que mudou`, com as duas linhas finais de atribuição da sessão (`Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>` e `Claude-Session: https://claude.ai/code/session_012BQwgBP2NcbQ1khUUDcshs`). `git add` sempre com caminhos explícitos (há tarefas em paralelo na mesma árvore). Merge na `main` só com o "prosseguir" do dono.
- Alvo do banco: o comando do plantão usa `nuvem` (MotherDuck) por padrão; os testes, o CI e as provas das tarefas forçam `local`. Com alvo `nuvem` e sem `MOTHERDUCK_TOKEN`, o comando para antes de carregar, com código 2 e a mensagem "falta MOTHERDUCK_TOKEN; para rodar no arquivo local, repita o comando com --alvo local". Nunca troca de alvo sozinho.
- Variáveis de ambiente usadas por tudo: `ALVO_DO_BANCO` (`nuvem` ou `local`, padrão `nuvem`; a opção `--alvo` do comando vale mais), `ARQUIVO_DO_BANCO` (caminho do `.duckdb`, padrão `~/plantao-ao-vivo-dados/banco_do_plantao.duckdb`), `BANCO_NA_NUVEM` (padrão `plantao_ao_vivo`), `MOTHERDUCK_TOKEN`, `PASTA_DOS_PLANTOES` (só pytest; nesta sessão `/tmp/claude-0/s/944017952390/scratchpad/plantoes`), `PASTA_DAS_SAIDAS` (só pytest e provas; padrão `~/plantao-ao-vivo-dados/saidas-de-teste`, nesta sessão `/tmp/claude-0/s/944017952390/scratchpad/saidas`).

## Review Focus

Condições reais que mais provavelmente quebram o uso, e a tarefa que prova cada uma. Todas são provadas com os três plantões reais, sem exemplo inventado.

1. **Célula ilegível ou com texto** ("?", "jejum", "-", "++P") no balanço: não soma, avisa, e o débito não é calculado se for na diurese. Tarefa 4, passo 5.
2. **O mesmo plantão recarregado com menos linhas** (leitura corrigida, arquivo que ficou vazio): as linhas antigas somem dos documentos. Tarefa 14b, `test_recarregar_o_plantao_substitui_a_leitura`.
3. **O mesmo paciente com leito diferente** na folha, na prescrição e na evolução, e em plantões seguidos: o histórico de exames junta pelo atendimento e não duplica coleta. Tarefa 14b, `test_historico_de_exames_junta_os_plantoes`.
4. **Prescrição longa que não cabe em 1 folha com fonte 10**: a ficha encolhe, continua com 1 folha por leito e nenhum item some. Tarefa 9, passo 6.
5. **Coleta de madrugada e hora 24/00**: a coleta das 00:2x fica no dia certo, sem deslocamento de fuso, fora do documento do plantão anterior ao corte e dentro da planilha. Tarefa 6, passo 5.

---

## 1. O que o repositório faz → peça pronta → onde foi conferido

`C7:` = Context7 `libraryId`. "Lev." = levantamento desta sessão, fora do repositório (relatório final da sessão). Caminhos novos abreviados: `P/` = `pipeline_do_plantao/`, `R/` = `regras_em_sql/`.

† = linha que entrou depois da crítica independente: o uso **não** foi conferido no Context7 (a ferramenta não existia naquela sessão). O que foi testado na versão instalada está na seção 7. O executor confere no `libraryId` indicado antes de escrever.

### Entrada e leitura

| Função antiga (arquivo) | Peça pronta nova | Arquivo novo | Conferido em |
|---|---|---|---|
| Baixar e subir o material do OneDrive (`sync/plantao_sync.py`, rclone) | Conector Composio (OneDrive) | `skills/trocar-arquivos-com-onedrive/SKILL.md` | COMPOSIO_SEARCH_TOOLS (nomes na Tarefa 15) |
| Arquivar plantão antigo depois de 12 h (`plantao_sync.py`) | `ONE_DRIVE_MOVE_ITEM` do Composio | a mesma skill | idem |
| Páginas do PDF em JPEG (`plantao_sync.py`, `preparar.py`) | pymupdf `get_pixmap(dpi=)` | `P/transformar_pdf_em_imagens.py` | C7:/pymupdf/pymupdf |
| Recorte da folha em 300 dpi (`preparar.py`) | pymupdf `get_pixmap(dpi=, clip=)` | o mesmo, opção `--recorte` | C7:/pymupdf/pymupdf |
| Inventário da entrada, `manifest.json` (`preparar.py`) | dlt `filesystem` lista a pasta e pymupdf conta as páginas (tabela `bruto.arquivos_de_entrada`); o tipo de cada arquivo é lido pelo Claude (`arquivos_da_entrada.json`) | `P/listar_arquivos_do_plantao.py`, `skills/rodar-plantao/SKILL.md` | † C7:/dlt-hub/dlt, /pymupdf/pymupdf |
| Avisos da entrada: páginas ímpares, tipo de arquivo que faltou, leito sem laboratório, pares × leitos (`preparar.py` l.112-158) | modelo SQL | `R/models/regras/regras_avisos.sql` | † C7:/duckdb/duckdb-web |
| Ler a folha de controle (skill `controles-vitais-janela`) | Claude com visão + JSON Schema do Pydantic | `skills/ler-folha-de-controle/SKILL.md`, `P/modelos_da_leitura.py` | C7:/pydantic/pydantic |
| Ler a prescrição (skill `plantao`) | idem | `skills/ler-prescricao-e-bombas/SKILL.md` | idem |
| Texto de laudo em PDF, por regex (`labs.py`) | Claude lê o laudo e grava no formulário; o texto do PDF com camada de texto é extraído pelo pymupdf `get_text` e carregado bruto pelo dlt | `skills/ler-exames-do-laboratorio/SKILL.md`, `P/listar_arquivos_do_plantao.py` | C7:/pydantic/pydantic; † /pymupdf/pymupdf |
| Segunda leitura do laudo (não havia: o número vinha do texto) | modelo SQL: valor transcrito que não aparece no texto do laudo vira aviso | `R/models/regras/regras_exames_sem_fonte_no_laudo.sql` | † C7:/duckdb/duckdb-web |
| Trava de unidade em outra escala (`labs.py` l.70 e 159) | seed + modelo SQL | `R/seeds/unidades_em_outra_escala.csv`, `R/models/preparado/preparado_exames.sql` | † C7:/duckdb/duckdb-web |
| Ler a evolução anterior (`evolucao_anterior.py`) | Claude lê o `.docx` e grava textos, peso, altura e suspensões | `skills/escrever-evolucao/SKILL.md` | C7:/pydantic/pydantic |
| Contrato de entrada (`schema-plantao.md`) | `TypeAdapter(...).json_schema()` do Pydantic | `P/modelos_da_leitura.py`, comando `formulario` | C7:/pydantic/pydantic |
| Validação do JSON (`validar.py`, parte de tipo e faixa) | Pydantic (`TypeAdapter.validate_json`, `extra='forbid'`) | `P/conferir_leitura.py` | C7:/pydantic/pydantic |
| Erros da leitura em português, com arquivo e linha (`validar.py`) | pydantic-i18n (`JsonLoader`, `translate`) | `modelos_texto/erros_da_leitura/pt_BR.json`, `P/conferir_leitura.py` | C7:/boardpack/pydantic-i18n |
| Validação do JSON (`validar.py`, parte de regra) | dbt singular data tests, severidade `error` | `R/tests/erro_*.sql` | C7:/dbt-labs/docs.getdbt.com |
| Avisos do `validar.py` | modelo SQL | `R/models/regras/regras_avisos.sql` | idem |
| Carga dos dados (não havia; JSON direto no motor) | dlt, `merge` + `delete-insert` por `chave_plantao` | `P/carregar_leitura_no_banco.py` | C7:/dlt-hub/dlt |
| Banco (Supabase do SASI, à parte) | DuckDB / MotherDuck no caminho do dado | `.dlt/config.toml`, `R/profiles.yml`, `P/escolher_banco.py` | C7:/dlt-hub/dlt, /duckdb/dbt-duckdb, /websites/motherduck |

### Laboratório

| Função antiga (arquivo) | Peça pronta nova | Arquivo novo | Conferido em |
|---|---|---|---|
| Login e busca no Banco de Resultados (`n8n/exames/fluxo-*.json`, `navegador.js`) | dlt `rest_api` com a `session` já autenticada (o login é um POST pelo `Client` do dlt) e paginação no corpo; a lista entra bruta, sem filtro em Python | `P/buscar_laudos_no_site.py` | C7:/dlt-hub/dlt |
| Laudo do paciente certo: nome exato e data de internação (nó "Documentos" do n8n) | modelo SQL | `R/models/preparado/preparado_laudos_do_site.sql` | † C7:/duckdb/duckdb-web |
| Avisos do site: nenhum laudo com o nome, nome parecido, PDF não devolvido, sem coleta em 36 h (`montar_resposta.js`) | modelo SQL | `R/models/regras/regras_avisos_do_site.sql`, `regras_avisos.sql` | † C7:/duckdb/duckdb-web |
| Busca sem credencial (skill `exames-navegador`) | Claude in Chrome na sessão do médico | `skills/ler-exames-do-laboratorio/SKILL.md` | conector da sessão |
| PDF do laudo em base64 → texto → siglas (`ler_laudo.js`) | Claude lê o PDF gravado pelo comando `buscar-laudos` | a mesma skill | não se aplica |
| Laudo já lido só se lê de novo se a inclusão ou a pendência mudou, ou se não deu nenhum valor (nó "A baixar" do n8n) | modelo SQL sobre `bruto.laudos_lidos` | `R/models/regras/regras_laudos_ainda_nao_lidos.sql` | C7:/dbt-labs/docs.getdbt.com |
| Siglas, unidades, casas (`labs.py` l.29-47, `montar_resposta.js`) | seed do dbt | `R/seeds/analitos.csv` | idem |
| Série "anterior => atual", corte de 36 h (`montar_resposta.js`) | modelo SQL | `R/models/contas/contas_exames_da_evolucao.sql` | C7:/duckdb/duckdb-web |
| Gaso só com 7 itens e data/hora no rótulo (`labs.py`, `motor.py lab_limpo`) | modelo SQL + coluna `e_da_gasometria` da seed | idem | idem |
| Zeros à direita, 1 casa em CR/K/MG (`motor.py`) | macro SQL | `R/macros/numeros.sql` | idem |
| Série de 72 h (`labs_72h.py`) | modelo SQL | `R/models/contas/contas_exames_72h.sql` | idem |
| Dois exames na mesma linha da ficha (`labs_72h.py parear`) | modelo SQL recursivo | `R/models/contas/contas_linhas_de_exames_da_ficha.sql` | idem |
| Série por coleta (`labs_72h.py --por-coleta`) | deixa de existir: nenhuma das 3 entregas usa, e a planilha já mostra todas as coletas (decisão do Claude) | não há | não se aplica |
| Amostra da máquina de diálise, laudo reemitido (`montar_resposta.js`) | campos da leitura + deduplicação em SQL | `R/models/preparado/preparado_exames.sql` | C7:/duckdb/duckdb-web |
| Culturas e pendentes (`montar_resposta.js`) | leitura + modelo SQL | `preparado_culturas.sql`, `preparado_exames_pendentes.sql` | idem |
| Planilha `exames-internacao.xlsx` (script avulso da sessão) | XlsxWriter | `P/gravar_planilha_de_exames.py` | C7:/jmcnamara/xlsxwriter |

### Contas e regras

| Função antiga (arquivo) | Peça pronta nova | Arquivo novo (`R/models/…`) | Conferido em |
|---|---|---|---|
| Hora da folha e posição na janela (`build_passagem.py`) | macro SQL | `R/macros/numeros.sql` | C7:/duckdb/duckdb-web |
| Janela real de vitais e de balanço (`build_passagem.py`) | modelo SQL | `contas/contas_janela.sql` | idem |
| Máx - mín, série do Dx e flags (`build_passagem.py`) | modelo SQL + seeds | `contas/contas_sinais_vitais.sql` | idem |
| Dicionário do balanço, reclassificação (`CANON`) | seed + modelo SQL | `seeds/itens_do_balanco.csv`, `preparado/preparado_balanco.sql` | idem |
| Soma, BH, conferência com o rodapé | modelo SQL | `contas/contas_balanco.sql`, `regras/regras_avisos.sql` | idem |
| Débito urinário e KDIGO (`peso.py`) | modelo SQL + seed | `contas/contas_debito_urinario.sql`, `seeds/degraus_do_kdigo.csv` | idem |
| Peso predito, VC, IMC (`peso.py`) | modelo SQL | `contas/contas_peso.sql` | idem |
| Clearance de creatinina (`peso.py`) | modelo SQL | `contas/contas_clearance_de_creatinina.sql` | idem |
| Doses das bombas, tetos (`bic.py`) | modelo SQL + seeds | `contas/contas_bombas.sql`, `regras/regras_alertas_de_dose.sql` | idem |
| Dias de ATB (D0) e de UTI (D1) (`motor.py`) | macro + modelo SQL | `contas/contas_dias.sql`, `macros/textos.sql` | idem |
| Alergia, TEV, duplicidade, suspenso, com as bombas junto da prescrição (`checagens.py` l.281-292) | modelo SQL + seeds | `preparado/preparado_farmacos_prescritos.sql`, `regras/regras_alertas_de_seguranca.sql` | idem |
| Alertas clínicos escritos pelo leitor (`leito.alertas`, `entrega.py` l.96) | leitura (`alertas_do_plantao.json`) + modelo SQL | `regras/regras_alertas_novos.sql` | idem |
| Linhas livres do balanço (`outros_balanco`, `build_passagem.py` l.679) | leitura (`linhas_extras_do_balanco.json`) + modelo SQL | `documentos/documento_evolucao_linhas.sql` | idem |
| Interpretar frase ("suspender se…", "nega", ACM, selo) (`checagens.py`, regex) | Claude lê e marca em campo estruturado; o SQL só junta | `P/modelos_da_leitura.py` | C7:/pydantic/pydantic |
| Limpeza do exame físico e do plano (`motor.py`) | modelo SQL | `documentos/documento_evolucao_linhas.sql` | C7:/duckdb/duckdb-web |
| Limites de sanidade dos vitais (skill `controles-vitais-janela`) | seed + modelo de avisos | `seeds/faixas_plausiveis.csv` | idem |
| Heurística de "vermelho" do leito (skill `controles-vitais-janela`, "Heurística de flag crítico") | não era código, era prosa de skill: continua como orientação de leitura, sem virar regra calculada (decisão do Claude) | `skills/ler-folha-de-controle/SKILL.md` | não se aplica |
| SOFA, ingest e export para o SASI, saídas A a D (`skills/sasi-ingest-export`) | deixam de existir: são de outro sistema, nada do plantão as usa, e a regra 2 do dono põe o banco no caminho do dado (decisão do Claude) | não há | não se aplica |

### Documentos e entrega

| Função antiga (arquivo) | Peça pronta nova | Arquivo novo | Conferido em |
|---|---|---|---|
| Word da evolução (`gerar_docx.py`, `estilo.py`) | docxtpl + modelo `.docx` | `modelos_word/evolucao.docx`, `P/preencher_documentos_word.py` | C7:/elapouya/python-docx-template |
| Word da ficha-cola (`ficha_cola.py`) | docxtpl + modelo `.docx` | `modelos_word/ficha_cola.docx` | idem |
| Quadro EXAME FÍSICO da ficha | deixa de existir: as entregas de 19/12 e 20/12 não têm (decisão do Claude, D7). `docs/formato-entrega.md` ("Faixa de baixo") ainda manda o quadro e não é alterado: a contradição é ponto aberto para o dono no relatório final | não há | arquivos entregues |
| Ajuste a 1 folha (`ficha_cola.py ajustar`) | laço docxtpl → LibreOffice → pymupdf, com a seed `variantes_do_ajuste` | `P/ajustar_ficha_a_uma_folha.py` | C7:/elapouya/python-docx-template, /pymupdf/pymupdf |
| Word para PDF (`office.py`) | LibreOffice `--headless --convert-to pdf` | `P/converter_word_em_pdf.py` | C7:/libreoffice/core |
| Admissão (`gerar_admissao.py`) | docxtpl + modelo `.docx` | `modelos_word/admissao.docx` | C7:/elapouya/python-docx-template |
| Mensagem do chat (`entrega.py`) | Jinja2 | `modelos_texto/mensagem_do_chat.md.j2`, `P/escrever_mensagem_do_chat.py` | já instalado com dbt e docxtpl |
| Alerta já dado não repete, diferença por leito (`entrega.py`) | dlt grava o que foi entregue; modelo SQL compara | `regras/regras_alertas_novos.sql`, `regras/regras_mudancas_desde_a_entrega.sql` | C7:/dlt-hub/dlt |
| Nome do arquivo e sufixo -v2/-v3 (`gerar_docx.py`) | dlt `filesystem` lista a pasta de saída; modelo SQL calcula a próxima versão de cada documento | `P/listar_arquivos_do_plantao.py`, `documentos/documento_nomes_dos_arquivos.sql` | † C7:/dlt-hub/dlt, /duckdb/duckdb-web |
| Pasta `saida/historico/` (`entrega.py`) | deixa de existir: a versão tem nome novo, nada é sobrescrito, e o texto entregue fica no banco (decisão do Claude) | não há | não se aplica |
| Conferir fonte, tamanho e cor a cada entrega (`conferir.py` l.53, código 4) | python-docx tira os fatos do Word gravado, dlt carrega, modelo do dbt decide; roda dentro do `gerar` | `P/conferir_formato_dos_word.py`, `R/models/documentos/documento_conferencia.sql`, `R/seeds/formato_permitido.csv` | † C7:/python-openxml/python-docx, /dlt-hub/dlt, /dbt-labs/docs.getdbt.com |
| Conferir 1 folha por leito (`conferir.py`) | pymupdf conta as páginas do PDF | `P/ajustar_ficha_a_uma_folha.py` | C7:/pymupdf/pymupdf |
| Texto proibido (`conferir.py`, `validar.py`) | dbt test + seed, sobre o texto já montado dos documentos | `R/models/documentos/documento_textos_finais.sql`, `R/tests/erro_texto_proibido.sql`, `R/seeds/textos_proibidos.csv` | C7:/dbt-labs/docs.getdbt.com |
| Larguras, cores e textos fixos da planilha (script avulso) | seeds lidas pelas tabelas finais | `R/seeds/colunas_da_planilha.csv`, `formato_da_planilha.csv`, `grupos_de_exames.csv` | idem |
| Comparar o gerado com o entregue (não havia) | pymupdf (`search_for`, `get_text` com `clip`), python-docx, openpyxl e `difflib` da biblioteca padrão | `testes/comparar_com_a_entrega.py` | † C7:/pymupdf/pymupdf, /python-openxml/python-docx |
| PNG das páginas para olhar (`conferir.py`) | pymupdf | `P/transformar_pdf_em_imagens.py` | C7:/pymupdf/pymupdf |
| Linha de comando (`argparse` em cada script) | Typer | `P/comandos.py` | C7:/fastapi/typer |
| Dependências (`requirements.txt`) | uv (`pyproject.toml`, `uv.lock`) | raiz | C7:/astral-sh/uv |
| Testes com paciente fictício (`tests/`, `gerador/exemplo`) | pytest com plantão real | `testes/` | regra do dono |
| CI (`testes.yml`) | GitHub Actions + `astral-sh/setup-uv` + `dbt seed`/`compile` | `.github/workflows/testes.yml` | C7:/astral-sh/uv, /astral-sh/setup-uv |

### Trocas de peça em relação às decisões D1 a D10

- **dbt pelo `dbtRunner` com `build`, não pelo runner do dlt** (D1 deixava os dois). O runner do dlt executa `run`, não `build`: os testes rodam em chamada separada e não barram os modelos seguintes; ele também ignora o `profiles.yml` do projeto. `build` roda seed, modelo e teste na ordem do grafo, e teste com erro pula o que vem depois. É isso que substitui o "erro = não gera".
- **`rest_api` do dlt serve para o site** (D3), com a `session` autenticada pelo `Client` do dlt e paginação no corpo. O PDF em base64 volta como texto e não como lista JSON; ele é buscado num `dlt.resource` com o mesmo `RESTClient`. Sem credencial, isto não foi provado contra o site.
- **XlsxWriter para a planilha**, não pandas nem o `COPY … TO xlsx` do DuckDB: a planilha entregue tem cores por grupo, células mescladas, larguras e painel congelado, que só o XlsxWriter grava direto.

---

## 2. Árvore de arquivos nova

```
pyproject.toml                     dependências, script `plantao`, configuração do pytest
uv.lock                            versões travadas
.python-version                    3.13
.gitignore                         + *.duckdb, regras_em_sql/target/, regras_em_sql/logs/, .dlt/secrets.toml, leitura/, !modelos_word/*.docx
.dlt/config.toml                   destinos nomeados `local` (duckdb) e `nuvem` (motherduck), sem segredo
.github/workflows/testes.yml       CI sem dado real

pipeline_do_plantao/
  escolher_banco.py                lê ALVO_DO_BANCO (padrão nuvem) e abre o pipeline do dlt no destino certo
  modelos_da_leitura.py            modelos Pydantic, um por arquivo da leitura
  conferir_leitura.py              valida os JSON de uma pasta e lista os erros com arquivo, linha e campo
  listar_arquivos_do_plantao.py    dlt filesystem + pymupdf: arquivos da entrada, arquivos da saída, texto dos laudos
  carregar_leitura_no_banco.py     dlt: um resource por arquivo da leitura, mais os da listagem
  buscar_laudos_no_site.py         dlt rest_api: Banco de Resultados, lista bruta e PDF
  calcular_regras_com_dbt.py       chama o dbt build e devolve erros com a mensagem de cada regra
  ler_tabelas_finais.py            SELECT no esquema `documentos` → listas de dicionários
  preencher_documentos_word.py     docxtpl: evolução e admissão, e a função comum de texto com negrito
  ajustar_ficha_a_uma_folha.py     docxtpl + LibreOffice + pymupdf até 1 folha por leito
  converter_word_em_pdf.py         LibreOffice headless
  transformar_pdf_em_imagens.py    pymupdf: página ou recorte em PNG/JPEG
  gravar_planilha_de_exames.py     XlsxWriter
  escrever_mensagem_do_chat.py     Jinja2
  conferir_formato_dos_word.py     python-docx: fonte, tamanho e cor de cada trecho do Word gravado → dlt
  comandos.py                      Typer: formulario, conferir-leitura, paginas, criar-tabelas, buscar-laudos, gerar, registrar-entrega

regras_em_sql/
  dbt_project.yml, profiles.yml    projeto e alvos `local` e `nuvem`
  macros/nomes_dos_esquemas.sql    generate_schema_name sem prefixo
  macros/linhas_da_ultima_carga.sql  só a última carga do plantão
  macros/numeros.sql               número lido, número BR, arredondar, exame, posição da hora
  macros/textos.sql                parte de texto, dias de antibiótico, sem acento, junção
  seeds/*.csv + seeds/seeds.yml    dicionários e limiares (seção 3)
  models/preparado/                um modelo por arquivo da leitura
  models/contas/                   contas clínicas
  models/regras/                   alertas, avisos, mudanças
  models/documentos/               tabelas finais
  tests/erro_*.sql                 o que impede gerar

modelos_word/{evolucao,ficha_cola,admissao}.docx   modelos do docxtpl, sem dado de paciente
modelos_texto/mensagem_do_chat.md.j2               modelo da mensagem

testes/__init__.py                 permite `python -m testes.comparar_com_a_entrega`
testes/conftest.py                 PASTA_DOS_PLANTOES obrigatória; roda cada plantão uma vez
testes/comparar_com_a_entrega.py   texto por leito e seção (pymupdf, python-docx, openpyxl) e diferenças (difflib)
testes/test_plantao_real.py        os testes

skills/rodar-plantao/, ler-folha-de-controle/, ler-prescricao-e-bombas/, ler-exames-do-laboratorio/,
       escrever-evolucao/, escrever-admissao-uti/, trocar-arquivos-com-onedrive/   (SKILL.md em cada)
```

Ficam, só com comandos e caminhos atualizados: `CLAUDE.md`, `README.md`, `docs/BRIEFING.md`, `docs/DECISOES.md`, `docs/formato-entrega.md`, `docs/PENDENTE.md`, `docs/instrucoes-projeto.md`, `docs/reescrita-andamento.md`.

Fora do repositório, por plantão: `<plantao>/inputs/` (os laudos em PDF em `inputs/laudos/`), `<plantao>/leitura/*.json` e `<plantao>/outputs/` (o que já foi entregue: só leitura). O que o comando gera fica na pasta de saída (`--saida`): os documentos na raiz dela e, em `conferencia/`, os PNG das páginas, a mensagem e os relatórios.

---

## 3. Seeds (esquema `referencia`)

Separador vírgula, UTF-8, tipos declarados em `seeds/seeds.yml` com `+column_types`. Onde diz "transcrever", o conteúdo é o do código antigo na linha citada, sem mudança.

| Seed | Colunas | Conteúdo |
|---|---|---|
| `sinais_vitais` | codigo, rotulo, unidade, casas, ordem, coluna_na_ficha, linha_na_ficha, sufixo_na_ficha | pas PAS mmHg 0 (col 1, lin 1); pad PAD mmHg 0 (1,2); pam PAM mmHg 0 (1,3); fc FC bpm 0 (1,4); fr FR rpm 0 (2,1); spo2 SpO2 % 0 (2,2, sufixo " %"); tax TAX ºC 1 (2,3); dx Dx mg/dl 0 (fora da grade) |
| `limiares_dos_sinais_vitais` | codigo, ordem, operador, limite, texto | pas menor 90 "< 90"; pad menor 50; pam menor 65; fc maior 100; fr maior 20; spo2 menor 92; tax menor 35.5 "< 35,5"; tax maior 37.8 "> 37,8"; dx maior 180; dx menor 70. Comparação estrita |
| `faixas_plausiveis` | grandeza, minimo, maximo, efeito, origem | efeito `aviso`: pas 50-260, pam 30-200, fc 20-250, fr 4-80, spo2 50-100, tax 30-43, dx 20-800, diurese 0-5000, bh -5000 a 5000 (skill `controles-vitais-janela` l.204-206). Efeito `erro`: peso_kg 30-250, altura_cm 120-230, ampolas 0,1-50, ml 0-1000, ml_por_hora 0-999 (`validar.py`) |
| `itens_do_balanco` | radical, lado, categoria, palavra_inteira | transcrever `CANON` (`build_passagem.py` l.64-91), sem as variantes acentuadas. `palavra_inteira` = radical com até 3 letras. categoria: diurese (diur, diurese, urin, svd); evacuacao (evacuac, fezes); dialise (uf, cvvhdf, hemodiafil, ultrafiltr, hemodial, dialise); outros |
| `rotulos_curtos_do_balanco` | rotulo, rotulo_curto | Resíduo gástrico→Resíduo; UF (CVVHDF)→UF; Débito SNG→SNG; Evacuação→Evac.; Hemodiálise→Diálise |
| `drogas_em_bomba` | droga, nome, mg_por_ampola, ml_por_ampola, unidade_da_concentracao, unidade_da_dose, teto, fonte_do_teto, grupo, ordem | transcrever `TABELA` (`bic.py` l.28-56), 15 drogas; grupo DVA, SEDAÇÃO ou BNM; `teto` vazio em midazolam e morfina |
| `avisos_de_dose_em_bomba` | droga, limite, efeito, texto | nitroprussiato 2 alerta "acima de 2 mcg/kg/min o cianeto passa da depuração"; vasopressina 0.04 aviso "acima de 0,04 UI/min é terapia de resgate" |
| `marcas_das_bombas` | marca, droga | transcrever `MARCAS` (`bic.py` l.57-58), 15 marcas, com a droga de cada uma pelos apelidos de `TABELA`: a ficha imprime a marca quando a prescrição a traz |
| `apelidos_das_bombas` | apelido, droga | nome curto e outras grafias da droga nos textos do leitor ("Nora"), só para `regras_doses_citadas`; sem as siglas ambíguas NA e NE; lista do Claude (decisões 107 e 122) |
| `grafias_das_unidades` | grafia, parte, unidade | cada jeito de escrever a unidade da dose ("ug", "gama", "U", "minuto"), só para `regras_doses_citadas`; lista do Claude (decisões 109 e 122) |
| `farmacos` | farmaco, classe | transcrever `DROGAS` (`checagens.py` l.31-104): genérico e classe; as marcas não entram, porque o leitor grava o genérico. Acrescentar o que estava só em `ficha_cola.py` l.450 e `validar.py` l.49: rabeprazol (ibp), ranitidina e famotidina (antagonista_h2), sucralfato (protetor_da_mucosa). A tabela não cobre toda a farmácia (sinvastatina, prednisona e salbutamol, dos três plantões, não estão nela): fármaco fora dela é aviso, nunca erro |
| `classes_de_alergia` | termo, classe | cada classe consigo mesma, mais beta_lactamico → penicilina, cefalosporina, carbapenemico |
| `reacoes_cruzadas` | classe_da_alergia, classe_do_farmaco | penicilina → cefalosporina; penicilina → carbapenemico |
| `analitos` | codigo, nome_na_planilha, unidade_na_planilha, grupo, ordem_na_planilha, rotulo_na_evolucao, linha_na_evolucao, ordem_na_evolucao, unidade_na_evolucao, em_serie, rotulo_na_ficha, ordem_na_ficha, divisor_na_ficha, sufixo_na_ficha, casas_minimas_na_evolucao, casas_minimas_na_ficha, decimal_obrigatorio, casas_fixas_na_ficha, e_da_gasometria, sempre_na_planilha | ver abaixo; `sempre_na_planilha` = a linha sai mesmo sem resultado (25 exames, os das planilhas de 19/12 e 20/12) |
| `grupos_de_exames` | grupo, ordem, cor_do_titulo, cor_da_faixa | HEMOGRAMA C2185B/FCE4EC; GASOMETRIA 1565C0/E3F2FD; FUNÇÃO RENAL 00695C/E0F2F1; ELETRÓLITOS 2E7D32/E8F5E9; HEPATO F9A825/FFF8E1; COAGULAÇÃO 6A1B9A/F3E5F5; INFLAMATÓRIOS D84315/FBE9E7; MARCADORES CARDÍACOS B71C1C/FFEBEE; OUTROS 546E7A/ECEFF1; URINA TIPO I 9E9D24/FFFDE7; SOROLOGIAS 546E7A/ECEFF1 |
| `unidades_em_outra_escala` | codigo, padrao | transcrever `OUTRA_ESCALA` (`labs.py` l.70-73) com os códigos novos, 5 linhas, padrão com `(?i)` na frente: hb `(?i)g\s*/\s*l\b\|mmol` (não casa g/dL); ureia e creatinina `(?i)m?mol\|[µu]mol\|mg\s*/\s*l\b`; plaquetas e leucocitos `(?i)x\s*10\|10\s*\^\|10\s*[³3]\s*/\|mil\b` |
| `colunas_da_planilha` | aba, ordem, titulo, largura, colunas_ocupadas | resumo: Leito 7, Paciente 36, DIH 12, Coletas 9, Primeira 15, Última 15, Culturas 10, Pendentes 11; paciente: Exame 16, Unid. 8, coleta 8.5 (título calculado); culturas (bloco do fim da aba, cada coluna ocupa várias): Coleta 1, Liberado 2, Exame 4, Resultado 14 |
| `formato_da_planilha` | elemento, fonte, tamanho, negrito, italico, cor_da_letra, cor_do_fundo, cor_do_fio, alinhamento, alinhamento_vertical, quebra_de_linha, altura, celula_do_painel | titulo Calibri 14 negrito FFFFFF sobre 263238; nota 9 555555; cabecalho 10 negrito FFFFFF sobre 455A64, altura 30 (só na aba do paciente); secao 10 negrito FFFFFF (fundo = cor do grupo); exame 11 negrito; unidade 9 666666; celula 11; gaso_arterial negrito B71C1C, gaso_venosa negrito 0D47A1; os do Resumo (leito 1565C0) e os das culturas (15 pontos por linha de texto); fio BDBDBD; painel_do_resumo A5; painel_do_paciente C5 |
| `formato_permitido` | documento, fonte, tamanho_em_pontos | Times New Roman em tudo; evolucao 10; admissao 10; ficha 2, 6, 8, 8.5, 9, 9.5, 10, 13, 20 (`conferir.py` l.37-39, com os tamanhos do `estilo.py`) |
| `pares_de_exames_da_ficha` | primeiro, segundo | transcrever `PARES` (`labs_72h.py` l.39), 13 pares |
| `rotulos_da_prescricao` | codigo, texto, bloco, ordem | bloco infusoes: dva DVA, sedacao SEDAÇÃO, bnm BNM, atb ATB, vm VM, o2 O2, dieta DIETA, npt NPT, trs TRS; bloco sistemas: neuro NEURO, cv CV, resp RESP, tgi TGI, renal RENAL, endocrino ENDÓCRINO, hemato HEMATO, analgesia ANALGESIA, profilaxia PROFILAXIA, outros OUTROS, pele PELE, sn SN; bloco direita: sn SE NECESSÁRIO, acm "ACM  ·  a princípio suspenso", suspenso SUSPENSOS; bloco esquerda: cuidado CUIDADOS (sem uso enquanto valer a decisão 53) |
| `secoes_da_evolucao` | secao, titulo, ordem, sai_vazia | laboratorio "Laboratório:" 2; exame_fisico "Exame físico:" 3; eventos "Evolução / Eventos 24 h:" 4 (sai vazia); impressao "Impressão / Problemas ativos:" 5; plano "Plano terapêutico e Condutas:" 6. A seção 1 tem título calculado |
| `campos_da_admissao` | campo, secao, rotulo, ordem, prefixo | rótulos e ordem de `skills/admissao-uti/SKILL.md` ("Modelo"), mais "PowerPICC - " entre SNE/SNG e Outros (está nas duas admissões entregues). Seções: texto_corrido, dispositivos, uso, sinais_vitais, exame_fisico. Coluna `sai_vazio` false em PowerPICC e Outros (só saem com dado); nos demais, campo sem dado sai só com o rótulo |
| `variantes_do_ajuste` | ordem, grupo, denso, se_necessario_na_direita, corpo_em_meios_pontos, rotulo_em_meios_pontos, linhas_de_anotacao, linhas_de_intercorrencia | 84 linhas: os 4 grupos de `VARIANTES` (`ficha_cola.py` l.722), nesta ordem de (denso, se_necessario_na_direita): (false, false), (true, false), (false, true), (true, true); em cada um, para corpo/rótulo em (20/18, 19/17, 18/16), para (anotação, intercorrência) em (14,6), (10,6), (7,6), (4,6), (2,6), (0,6), (0,4) |
| `degraus_do_kdigo` | estagio, horas_minimas, limite | 3, 24, 0.3; 2, 12, 0.5; 1, 6, 0.5. Vale o primeiro que casar, do 3 para o 1 |
| `parametros_das_regras` | parametro, valor, origem | horas_do_exame_atual 36; dias_da_serie_da_ficha 3; tolerancia_do_rodape_ml 0.5; posicao_maxima_do_inicio_de_24h 1; posicao_minima_do_fim_de_24h 22; largura_da_linha_de_exames_cm 7.9; cm_por_caractere_por_ponto 0.0146 (0.0148 do `labs_72h.py` quebrava uma linha que a entrega de 20/12 traz inteira; com 0.0146 as 78 linhas duplas e as 3 separadas das 16 fichas entregues saem como na entrega); imc_que_avisa 30; fator_feminino_do_clearance 0.85; base_do_peso_predito_m 50; base_do_peso_predito_f 45.5; peso_predito_por_cm 0.91; altura_de_referencia_cm 152.4; vc_minimo 6; vc_maximo 8; po2_que_separa_arterial 60; dias_maximos_de_uti 365; dias_da_pendencia_antiga 7; maximo_para_conferir 5; maximo_de_alertas_do_leitor 3; dias_de_antibiotico_que_avisa 60 (`build_passagem.py` l.894-898); tolerancia_da_dose_citada 0.1 (decisão 107); letras_da_pagina_com_texto 100 (decisão 117) |
| `textos_proibidos` | padrao, onde, efeito, motivo | efeito `erro`, sobre o texto montado: `(?i)\(revisar\)` em tudo; `\d\s*[–—]\s*\d` na evolução; `[↑↓]` na evolução; `(?i)ileg[ií]ve(l\|is)\|rasurad\|n[ãa]o\s+registrad` na evolução (`conferir.py` l.45: pega "rasurada" e "ilegíveis"); `(?i)(^\|[^\pL\pN_])\?([^\pL\pN_]\|$)\|\.\.\.\|…\|\[ \]\|não informado` na admissão. Efeito `aviso`, sobre o texto da leitura: `(^\|[^\pL\pN_])\?([^\pL\pN_]\|$)\|\d\?\|\?\d\|(^\|[^\pL\pN_])D\?` ("?" solto, colado a número ou "D?"; `validar.py` l.52). A barra antes do `\|` é só do Markdown: não vai para o CSV |

**`analitos`** (código: planilha [unidade] · evolução · ficha):

- HEMOGRAMA: hb: Hb [g/dL] · HB, linha 1, série, "g/dl" · Hb 1; ht: Ht [%] · HT, linha 1, série, "%" · fora; leucocitos: Leucócitos [/mm³] · LEUCO, linha 2, série, "/mm3" · Leuco 3; bastoes_pct e bastoes_abs: Bastões [% e /mm³] · só o parêntese do LEUCO usa o _pct; segmentados_pct e segmentados_abs; neutrofilos_pct e neutrofilos_abs; plaquetas: Plaquetas [/mm³] · PLAQ, linha 1, série, "/mm3" · Plaq 2, divisor 1000, sufixo " mil".
- GASOMETRIA (`e_da_gasometria`): gaso_tipo (calculado, "A"/"V"); gaso_ph pH · linha Gaso 1 · pH 13, casas fixas 2; gaso_pco2 pCO2 · 2 · pCO2 14; gaso_po2 pO2 · 3; gaso_hco3 HCO3 · 4 · HCO3 15; gaso_be BE · 5; gaso_so2 SO2 na planilha, SatO2 na evolução · 6; gaso_lactato Lactato · 7 · Lac 16. O `Lac` da ficha vem só daqui.
- FUNÇÃO RENAL: ureia Ureia · UR, linha 3, série, "mg/dl" · Ur 4; creatinina Creatinina · CR, linha 3, série, "mg/dl" · Cr 5.
- ELETRÓLITOS (só atual, sem unidade na evolução): sodio Na [mmol/L] · NA · Na 6; potassio K · K · K 7; magnesio Mg [mg/dL] · MG · Mg 8; calcio_ionico Ca iônico · CAI · CaI 11; calcio_total Ca total · fora da evolução · Ca 10; fosforo Fósforo · P · P 9. Ordem na linha 3: UR, CR, NA, K, MG, CAI, P.
- HEPATO: tgo, tgp, ggt, fosfatase_alcalina FA, bt, bd, bi, albumina (ficha Alb 12), globulina, proteinas_totais, relacao_ag. Rótulo na evolução só para uso em `exames_a_mais_na_evolucao`: TGO, TGP, GGT, FA, BT, BD, BI, Albumina.
- COAGULAÇÃO: inr INR · Outros 4 · INR 19; tp TP [s]; ttpa TTPA [s] · Outros 5, em série, " s" · TTPA 20; d_dimero D-dímero [µg/mL] · Outros 3; atividade_de_protrombina "Ativ. protromb." [%].
- INFLAMATÓRIOS: pcr PCR [mg/L] · Outros 1 · PCR 17; vhs VHS [mm/h]. MARCADORES CARDÍACOS: troponina · Outros 2 "Troponina" · Trop 18; ck_mb; cpk; nt_probnp.
- OUTROS: glicose, lactato_serico, amilase, lipase, ldh, ferritina, ferro, reticulocitos, vitamina_b12. URINA TIPO I e SOROLOGIAS: um código por linha da planilha entregue (`urina_ph`, `urina_leucocitos`, …, `influenza_a`, `influenza_b`, `h1n1`); nunca na evolução nem na ficha.
- `casas_minimas_na_evolucao`: 1 em creatinina, potassio e magnesio (com `decimal_obrigatorio`); vazia (= as casas do laudo) na gaso, em INR, D-dímero, PCR, troponina e no HEPATO com rótulo; 0 no resto. `casas_minimas_na_ficha`: 1 nesses três e, só se o laudo trouxe decimal, em hb e ureia; vazia em P, Ca, CaI, Alb, Lac, PCR, Trop e INR; 0 no resto (decisão 26).
- Unidades, nomes e ordem que faltarem aqui: copiar da coluna A/B dos três `*-exames-internacao*.xlsx` entregues (a -v3 no de 15/12).

---

## 4. Contrato da leitura (`<plantao>/leitura/`)

Cada arquivo é uma lista JSON. Vale `nome.json` e também `nome.<parte>.json` (um por leito ou por leitor): o carregador junta. Arquivo sem linhas pode faltar, menos `plantao`, `pacientes` e `sinais_vitais` (o CI, que não tem plantão, usa `plantao criar-tabelas` e não passa por esta regra).

Tipos comuns: `NumeroLido` = texto com padrão `^(\?|[<>]?\d{1,6}(,\d{1,3})?)$` (vírgula decimal, sem ponto de milhar nem sinal de menos; `?` = ilegível); `SaldoLido` = o mesmo com sinal de menos e sem "<" nem ">", só no `bh_ml` do rodapé; `Identificacao` = `^\d+$` (atendimento e prontuário; ilegível fica nulo); `NumeroDaAdmissao` = `^[<>≥≤]? ?-?\d{1,6}(,\d{1,3})?$` (a admissão transcreve o valor como está, sem conta: "≥ 38" vale; ilegível fica nulo e vai para `itens_para_conferir`); `Leito` = `^\d{2}$` (leito de saída, o da evolução); `Hora` = inteiro 0 a 23 (a folha escreve 24 → 0); `DataHora` = texto `AAAA-MM-DD HH:MM` ou `AAAA-MM-DD` quando o laudo não traz hora (texto, não `datetime`, para o fuso nunca deslocar a coleta; data que não existe no calendário é recusada). Duas classes base, com `extra='forbid'`: `LinhaDaLeitura` tem `chave_plantao: SkipJsonSchema[str] = ""` (preenchida pelo carregador), `fonte: Literal['folha_de_controle','prescricao','admissao','evolucao_anterior','laudo','anotacao','ditado','entrega'] | None` e `pagina: int | None`; `LinhaDoLeito(LinhaDaLeitura)` acrescenta `leito: Leito`. `Plantao`, `ArquivoDaEntrada` e `LaudoLido` herdam da primeira (não têm leito); todos os outros, da segunda.

| Arquivo → modelo | Campos além da base |
|---|---|
| `plantao.json` → `Plantao` (1 linha, sem leito) | unidade int; data date; turno 'diurno'\|'noturno'; data_da_prescricao date; exames_ate DataHora com hora (corte dos exames nos Word); janela_pedida '24h'\|'diurno'\|'noturno' = '24h'; consulta_de_exames_em DataHora\|None |
| `arquivos_da_entrada.json` → `ArquivoDaEntrada` (sem leito) | arquivo str (nome em `inputs/`); tipo 'controles'\|'prescricao'\|'laudo'\|'evolucao_anterior'\|'admissao'\|'anotacao'\|'copia'. O número de páginas não é escrito aqui: é contado pelo pymupdf |
| `pacientes.json` → `Paciente` | numero_de_atendimento str\|None; prontuario str\|None; nome str; idade_anos int\|None; sexo 'M'\|'F'\|None; internado_em date\|None; admitido_na_uti_em date\|None; peso_kg, altura_cm NumeroLido\|None; folha_escaneada_em data e hora\|None (hora do arquivo da folha no OneDrive, em Brasília; corta o que foi anotado para depois, decisão 75); suporte_de_o2 str\|None; tipo_de_suporte 'ar_ambiente'\|'cateter'\|'mascara'\|'cnaf'\|'vni'\|'vm'\|None (BiPAP/CPAP e intermitente = vni); dieta str\|None; evacuacao str\|None; leito_na_folha, leito_na_prescricao, leito_na_evolucao_anterior str\|None; justificativa_sem_tev str\|None; exames_a_mais_na_evolucao list[str] = []; documentos list['evolucao'\|'ficha'\|'admissao'] = ['evolucao','ficha'] |
| `situacoes_da_alergia.json` → `SituacaoDaAlergia` (uma linha por leito e por fonte que tem o campo de alergia; `fonte` obrigatória) | situacao 'nega'\|'tem'\|'sem_registro' (campo vazio ou ilegível = 'sem_registro'; nunca escrever 'nega' sem a fonte dizer) |
| `alergias.json` → `Alergia` (`fonte` obrigatória) | como_escrita str; farmacos list[str]; classes list[str] (códigos das seeds; vazios se não for remédio) |
| `sinais_vitais.json` → `SinalVital` | hora Hora; minuto int 0 a 59\|None (vazio na hora cheia, decisão 97); pas, pad, pam, fc, fr, spo2, tax, dx NumeroLido\|None |
| `balanco_celulas.json` → `CelulaDoBalanco` | lado 'ganho'\|'perda'; item str (como escrito na coluna); hora Hora; valor_ml NumeroLido (texto como "jejum" ou "-" não vira linha; "++P" vai para `evacuacao`; coluna de perda que só tem "-" no período inteiro: cada "-" vira uma célula "0") |
| `rodape_do_balanco.json` → `RodapeDoBalanco` | ganhos_ml, perdas_ml, diurese_ml, bh_ml NumeroLido\|None |
| `linhas_extras_do_balanco.json` → `LinhaExtraDoBalanco` | ordem int; rotulo str; texto str (dado do balanço que não é célula da folha e não entra na conta, como a UF programada da diálise: rótulo "UF programada (SLED 03/02)", texto "1.730 ml"; o antigo `outros_balanco`) |
| `bombas_de_infusao.json` → `BombaDeInfusao` | droga str; nome_na_prescricao str; ampolas NumeroLido; miligramas_por_ampola, mililitros_por_ampola NumeroLido\|None; diluente_ml, volume_final_ml NumeroLido\|None. `model_validator`: exatamente um dos dois últimos (volume_final "0" = puro) |
| `vazoes_das_bombas.json` → `VazaoDaBomba` | droga str; coluna str\|None (só com mais de uma coluna da mesma droga, decisão 100); hora Hora; ml_por_hora NumeroLido |
| `prescricao.json` → `ItemDaPrescricao` | ordem int; rotulo str; nome str (sai em negrito); complemento str\|None; farmacos list[str] = []; situacao 'em_uso'\|'se_necessario'\|'acm'\|'suspenso'; tipo 'medicamento'\|'dieta'\|'agua_pela_sonda'\|'suporte_ventilatorio'\|'dialise'\|'afericao_de_glicemia'\|'correcao_de_glicemia'\|'profilaxia_mecanica'\|'heparina_de_selo'\|'cuidado'; dieta_por_sonda bool = False; inicio_do_antibiotico date\|None; dia_final_do_antibiotico int\|None (só com situacao 'suspenso': o D que a fonte traz, copiado; não é recontado) |
| `suspensoes_do_plano_anterior.json` → `SuspensaoDoPlanoAnterior` | farmaco str; trecho str (só ordem incondicional de suspender) |
| `exames_de_laboratorio.json` → `ExameDeLaboratorio` | coletado_em DataHora; liberado_em DataHora\|None; analito str; nome_no_laudo str\|None; valor str; unidade str\|None; amostra int = 1; identificador_do_laudo str\|None; amostra_da_maquina_de_dialise bool = False |
| `culturas.json` → `Cultura` | coletado_em DataHora; liberado_em DataHora\|None; exame str; resultado str; identificador_do_laudo str\|None |
| `exames_pendentes.json` → `ExamePendente` | solicitado_em DataHora; exames str; identificador_do_laudo str\|None |
| `laudos_lidos.json` → `LaudoLido` (sem leito; uma linha por laudo aberto, inclusive o que só tem cultura ou pendência) | identificador_do_laudo str (id do site ou, em PDF solto, o nome do arquivo sem extensão); incluido_em str\|None e pendente bool\|None, copiados de `inputs/laudos/laudos.json` |
| `textos_da_evolucao.json` → `TextoDaEvolucao` | secao 'exame_fisico'\|'eventos'\|'impressao'\|'plano'; numero_do_tema int\|None; tema str\|None (nulo quando o item do plano é uma frase só, sem "Tema:"); ordem int; texto str (uma ordem do plano por linha). Antibiótico em uso: "(I: dd/mm/aaaa)", nunca com D. Antibiótico suspenso: "(D7 final, I: dd/mm/aaaa)", com o D que a fonte traz |
| `quadros_da_ficha.json` → `ItemDoQuadro` | quadro 'hipotese'\|'dispositivo'\|'pendencia'\|'exame_de_imagem'; ordem int; texto str (antibiótico escrito como em `textos_da_evolucao`) |
| `itens_para_conferir.json` → `ItemParaConferir` | ordem int; texto str |
| `alertas_do_plantao.json` → `AlertaDoPlantao` | ordem int; texto str (alerta clínico que o leitor vê no material, frase curta, até 3 por leito, sem "ALERTA:" na frente; o antigo `leito.alertas`). Sai em **Alertas** da mensagem, não no Conferir |
| `admissoes.json` → `Admissao` | descritor str\|None; reinternacao bool = False; chegada, historia, antecedentes, medicamentos_de_uso_domiciliar, alergias str\|None; iot, cvc, cateter_arterial, svd, sne_sng, powerpicc, outros_dispositivos str\|None; drogas_vasoativas, sedacao, antibioticos, npt, tne str\|None; pas, pad, pam, fc, spo2, fr, dx, temperatura NumeroDaAdmissao\|None; suporte_de_o2 str\|None; exame_geral, exame_neurologico, exame_cardiovascular, exame_respiratorio, exame_digestorio, exame_das_extremidades str\|None |
| `textos_da_admissao.json` → `TextoDaAdmissao` | parte 'problema'\|'subproblema'\|'exame'\|'subexame'\|'plano'; numero_do_tema int\|None; tema str\|None; ordem int; texto str\|None (nulo só no plano: tema que é a frase inteira, "6. Fisioterapia respiratória e motora."); na_linha_do_tema bool = False (true = "5. Nutrição: Dieta geral." e Profilaxias, na mesma linha do tema; false = item "- …", mesmo que seja um só) |

Tabelas do esquema `bruto`: o nome do arquivo (`bruto.sinais_vitais`, …; `plantao` vira `bruto.plantoes`), todas com `chave_plantao` (`AAAA-MM-DD-utiN-turno`).

Mais as que o próprio pipeline grava, todas criadas vazias na Tarefa 1 para o dbt achá-las na primeira rodada:

| Tabela | Colunas | Quem grava |
|---|---|---|
| `bruto.arquivos_de_entrada` | chave_plantao, arquivo, paginas (nulo se não é PDF) | `listar_arquivos_do_plantao`, na carga da leitura |
| `bruto.arquivos_na_pasta_de_saida` | chave_plantao, arquivo (só o nome, sem a pasta) | idem: a pasta de saída como está antes de gerar, inclusive `conferencia/` (a mensagem fica lá) |
| `bruto.textos_dos_laudos` | chave_plantao, identificador_do_laudo, pagina, texto | idem: `get_text` do pymupdf em cada PDF de `inputs/laudos/`; laudo escaneado fica com texto vazio, ou só com a marca d'água |
| `bruto.documentos_gerados` | chave_plantao, documento, leito, versao, arquivo, gerado_em | `gerar`, no fim (registro do que saiu; a versão não é contada aqui) |
| `bruto.formato_dos_documentos` | chave_plantao, documento, arquivo, elemento ('estilo_normal','trecho','fundo','fio'), fonte, tamanho_em_pontos, cor, quantidade | `conferir_formato_dos_word`, depois de gravar os Word |
| `bruto.folhas_da_ficha` | chave_plantao, arquivo, leito, variante, folhas, coube_com_folga | `ajustar_ficha_a_uma_folha`, depois de gravar a ficha |
| `bruto.textos_entregues` | chave_plantao, versao, tipo ('alerta','evolucao'), leito, secao, texto | `registrar-entrega` |

Esquema `site_de_exames`, gravado só por `buscar-laudos`, bruto como o site devolve (tudo texto, `max_table_nesting=0`): `pacientes_pesquisados` (chave_plantao, leito, nome, internado_em, pesquisado_em); `laudos` (nome_pesquisado, id_doc, nm_doc_titulo, dt_doc_real, dt_doc_incl, ds_doc_exames); `pdfs_dos_laudos` (id_doc, resposta_do_site).

---

## 5. Macros e modelos dbt

### Macros

- `numero_lido(col)`: nulo ou `?` → nulo; `<x` → x − 0,1; `>x` → x + 0,1; troca vírgula por ponto e faz `try_cast` para `decimal(12,3)`.
- `posicao_da_hora(col)`: `(hora - 7 + 24) % 24` (07 h = 0, 06 h = 23); `hora_da_posicao(posicao)` faz o contrário, com dois dígitos ("07").
- `parametro(nome)`: o valor da seed `parametros_das_regras`.
- `arredondar(expr, casas)`: `round` do DuckDB com `expr` em decimal; no meio, afasta do zero (decisão 80).
- `numero_br(expr, casas)`: casas fixas quando dado; sem `casas`, inteiro sem casa e, se houver decimal, 1 casa. Milhar com ponto (`replace(format('{:,}', n), ',', '.')`), decimal com vírgula.
- `sem_zeros(texto)`: tira zeros à direita do decimal (dose de bomba).
- `valor_de_exame(texto, casas_minimas, decimal_obrigatorio, casas_fixas)`: tira zeros à direita até `casas_minimas` (nula = não tira nenhum); com `decimal_obrigatorio`, inteiro ganha ",0"; com `casas_fixas`, arredonda como o `round` do Python ("7,305" → "7,30"), como na entrega; milhar com ponto a partir de 1.000; texto não numérico passa como está; `<` e `>` saem com um espaço antes do número.
- `minuto_escrito(minuto)`: ":30" para juntar à hora; vazio na hora cheia.
- `valor_comparado(texto)`: valor de exame para comparar duas transcrições ("4,10" = "4,1"; "21.700" = "21700").
- `unidade_comparada(texto)` e `resultado_comparado(texto)`: o mesmo para a unidade ("mg/dL" = "mg/dl", "/mm³" = "/mm3") e para o resultado da cultura (só palavras, números e sinais).
- `numeros_com_virgula(texto)`: os números de um texto corrido só com a vírgula decimal ("1.450 ml" → "1450 ml"; "9.8 L" → "9,8 L").
- `sinal_com_espaco(texto)`: "<20" → "< 20", como o motor imprime (`build_passagem.py` l.186). Usada em todo valor lido com `<` ou `>` que vai para documento (vitais, Dx, exames).
- `contem_o_nome(texto, nome)`: o nome está no texto com as palavras inteiras, comparados por `so_palavras` (`sem_acento`, com espaço no lugar do que não é letra nem número). `nome_comparado` não serve para remédio: tira o número, e "vitamina B1" casaria com "vitamina B12".
- `numeros_do_texto(texto)`: lista dos números de um texto, em decimal: `regexp_extract_all(texto, '\d+(?:[.,]\d+)*')`; "21.700" é milhar (1 a 3 dígitos, sem zero na frente, + grupos de 3 depois de ponto), "1.7", "0.125" e "12,3" são decimais.
- `parte(texto, negrito=false, caixa=false, tamanho='corpo')`: `struct_pack(texto, negrito, caixa, tamanho)`; `tamanho` 'corpo' ou 'rotulo'. As colunas `partes` são listas desse struct.
- `dias_do_antibiotico(texto, data)`: parte o texto em `'(I: '` com `string_split`; cada pedaço a partir do segundo vira `'(D' || date_diff('day', <10 primeiros caracteres como data>, data) || ', I: ' || <5 primeiros> || <do 11º em diante>`; junta com `array_to_string`. Início depois do plantão sai "(I: dd/mm)", sem D (nunca D negativo). Antibiótico suspenso não é recontado: "(D7 final, I: 10/12/2026)" vira "(D7, I: 10/12)" por `regexp_replace(x, '\(D(\d+) final, I: (\d{2}/\d{2})/\d{4}', '(D\1, I: \2', 'g')`. Todo texto que vai para documento passa por ela: eventos, impressão e plano da evolução, pendências e exames da ficha (os `TEXTOS_LEITO` e `TEXTOS_FICHA` de `build_passagem.py` l.855-856).
- `linhas_da_ultima_carga(tabela, todos_os_plantoes=false)`: linhas de `source('bruto', tabela)` cujo `_dlt_load_id` é o mesmo da linha do plantão em `bruto.plantoes`; por padrão só `var('chave_plantao')`.

- `linhas_do_site(tabela, colunas)`: tabela de `site_de_exames`, ou as mesmas colunas com 0 linhas se ela não existe (`adapter.get_relation`). `nome_comparado(col)` e `data_do_site(col)`: o nome e a data como o nó "Documentos" do n8n os lê.

O `dbt build` recebe `--vars {"chave_plantao": "…"}`: as tabelas finais têm só o plantão em foco; o histórico fica em `bruto`.

### `preparado` (views, uma por arquivo)

| Modelo | Grão | Regra |
|---|---|---|
| `preparado_plantao` | 1 linha | datas convertidas; `exames_ate` como timestamp sem fuso; `primeira_posicao_pedida` e `ultima_posicao_pedida` = o recorte de `janela_pedida` (0 a 23; diurno 0 a 11; noturno 12 a 23); `data_da_folha` = o dia em que a folha começa às 07 h: `data` no noturno, a véspera no diurno (salvo só o diurno pedido) |
| `preparado_pacientes` | leito | números convertidos; `chave_paciente` vem de `preparado_todos_os_pacientes`; `ultima_posicao_escaneada` = horas inteiras de `data_da_folha` 07 h até `folha_escaneada_em` |
| `preparado_todos_os_pacientes` | plantão × leito | todos os plantões do banco, com a data e o turno de cada um. `chave_paciente` é a mesma para quem tem atendimento ou prontuário em comum, direto ou por uma leitura que traz os dois; sem número nenhum, é o nome sem acento e minúsculo |
| `preparado_leituras_do_paciente` | leito × leitura | as leituras do paciente que contam no plantão em foco: a dele e as anteriores, por data e turno. `vale_desde` = a data mais antiga entre internação e UTI, só na leitura com outro atendimento; sem as duas datas, nada dessa leitura vale (decisão 99). A macro `linhas_do_historico` lê por aqui exames, culturas e pendentes |
| `preparado_situacao_da_alergia` | leito | junta as fontes: 'tem' se alguma diz que tem (ou há linha em `alergias`); senão 'nega' se alguma nega; senão 'sem_registro' (também sem linha nenhuma). Coluna `situacao_por_fonte` (lista de fonte e situação) para o aviso `alergia_diverge` |
| `preparado_alergias` | leito × escrita | explode farmacos e classes; classe do fármaco pela seed `farmacos`, classe agrupada pela `classes_de_alergia` |
| `preparado_sinais_vitais` | leito × hora × minuto × codigo | UNPIVOT; valor, texto lido, ilegivel, posicao (a da hora cheia), horario ("13 h", "13:30 h") |
| `preparado_balanco_da_folha` | leito × lado × item × hora | todas as células escritas; `depois_do_escaneamento` = a hora ainda não tinha começado quando a folha foi escaneada; item sem acento e minúsculo casa com `itens_do_balanco` (palavra inteira se `palavra_inteira`, senão trecho; vence o radical mais longo); lado = o da seed; `reclassificado`; `no_dicionario`; `nome_impresso` = primeira letra maiúscula |
| `preparado_leituras_dos_laudos` | leito × leitura × arquivo × coleta × coluna | valor e unidade dos exames, culturas e exames pendentes do laudo escaneado nas duas leituras; da primeira, só os laudos que a segunda também leu (decisões 101 e 111) |
| `preparado_textos_dos_laudos` | plantão × laudo | o texto de todas as páginas do PDF; `escaneado` = nenhuma página chega a `letras_da_pagina_com_texto` letras e números (decisão 117) |
| `preparado_leituras_da_folha` | leito × leitura × arquivo × coluna × hora × minuto | cada valor das folhas de controle nas duas leituras, `primeira` e `segunda` (`bruto.segunda_leitura_*`), com o nome da coluna sem acento e minúsculo |
| `preparado_balanco`, `preparado_vazoes` | os de `preparado_balanco_da_folha` e `preparado_vazoes_da_folha` | sem o que é de depois do escaneamento; são os que as contas leem |
| `preparado_rodape_do_balanco`, `preparado_linhas_extras_do_balanco`, `preparado_bombas`, `preparado_vazoes_da_folha`, `preparado_suspensoes`, `preparado_textos_da_evolucao`, `preparado_quadros_da_ficha`, `preparado_itens_para_conferir`, `preparado_alertas_do_plantao`, `preparado_admissoes`, `preparado_textos_da_admissao`, `preparado_laudos_lidos` | o do arquivo | conversão de número e data. Exceção: os números de `preparado_admissoes` ficam como texto lido (com `sinal_com_espaco`), porque a admissão não faz conta. `preparado_bombas` guarda também o texto lido das ampolas, do volume e do conteúdo da ampola |
| `preparado_arquivos_de_entrada` | arquivo | `bruto.arquivos_de_entrada` (páginas contadas) junto do tipo dado em `arquivos_da_entrada`; o que está em `laudos/` é 'laudo' sem precisar de linha; arquivo sem tipo fica com tipo nulo |
| `preparado_prescricao` | leito × ordem | explode nada; `rotulo_impresso` = 'sn' se se_necessario, 'acm' se acm, 'suspenso' se suspenso, 'profilaxia' se algum fármaco é ibp ou antagonista_h2, senão `rotulo`; `fora_da_ficha` = aferição de glicemia, correção de glicemia e cuidado (decisão 53) |
| `preparado_farmacos_prescritos` | leito × origem ('prescricao','bomba') × item × farmaco | união dos `farmacos` de cada item da prescrição (com situacao e tipo) e da `droga` de cada linha de `bruto.bombas_de_infusao` (situacao 'em_uso', tipo 'medicamento'), com a classe da seed `farmacos` quando existe. É a única fonte dos alertas de segurança: sem a bomba, alergia a opioide × fentanil em bomba passaria calada |
| `preparado_exames` | chave_paciente × coletado_em × analito × amostra | este plantão e os anteriores, por data e turno, pela macro `linhas_do_historico`; fica a liberação mais recente e, no empate ou se alguma das leituras não traz a liberação, a do plantão mais recente e só depois a carga; fora: amostra_da_maquina_de_dialise e a coleta só com a data que outra repete com a hora. `em_outra_escala` = `unidade` casa com o padrão do analito em `unidades_em_outra_escala` |
| `preparado_culturas` | leito × coleta × exame | este plantão e os anteriores, pela mesma macro; a de um plantão anterior sai quando um seguinte traz o mesmo laudo ou, sem o identificador, o mesmo exame da mesma coleta |
| `preparado_exames_pendentes` | leito × pedido | idem; o pedido antigo sai quando um plantão seguinte releu o mesmo laudo ou, sem o identificador, trouxe a mesma coleta entre os pendentes ou o resultado de todos os exames do pedido (decisão 104) |
| `preparado_laudos_do_site` | leito × id_doc | de `site_de_exames.laudos`, sem repetir id_doc. `nome_no_laudo` = nm_doc_titulo sem o prefixo `^.*?\d{6,}\s*-\s*`, sem acento, maiúsculo, só letras e espaço simples; `nome_exato` = igual ao nome pesquisado normalizado do mesmo jeito; `nome_parecido` = não exato, mas todas as palavras de um estão no outro (`list_has_all`). coletado_em = milissegundos de dt_doc_real (`-?\d{10,}`) menos 3 h (Brasília); incluido_em idem de dt_doc_incl; `depois_da_internacao` = coletado_em ≥ internado_em; exames e pendentes do JSON de ds_doc_exames (SL_EXAMES.EXAME, objeto ou lista; PENDENTE diferente de 'N'); `e_do_paciente` = nome_exato e depois_da_internacao. Sem o esquema `site_de_exames` (testar com `adapter.get_relation`), devolve 0 linhas |

### `contas` (tables)

| Modelo | Grão | Entradas | Regra |
|---|---|---|---|
| `contas_paciente` | leito | preparado_pacientes, preparado_balanco, preparado_prescricao | em_vm = tipo 'vm'; em_suporte_proprio = 'vm' ou 'vni'; em_dialise = item de balanço da categoria dialise ou prescrição tipo 'dialise' em_uso; imc = kg / (cm/100)² |
| `contas_janela` | leito × parte ('vitais','balanco') | preparado_sinais_vitais, preparado_balanco | inicio = menor posição, fim = maior (balanço: última célula + 1). `buracos` = trechos sem nada escrito com 6 h ou mais (o menor `horas_minimas` de `degraus_do_kdigo`, decisão 72). Completa se inicio ≤ 1, fim ≥ 22 (`de_ponta_a_ponta`) e sem buraco → rótulo "24 h" (na ficha "dd/mm  ·  07 - 05 h" nos vitais, com a data do plantão, e "07 - 05 h" no balanço); senão "HH - HH h" nos dois, sem data; com buraco, os trechos ("07 - 09 h e 04 - 07 h"). Leito sem nenhum vital: na ficha, só "dd/mm" (`ficha_cola.py` l.274-280). Com `janela_pedida` de turno, filtra antes: diurno = posições 0 a 11, noturno = 12 a 23. Sempre 2 linhas por leito; parte sem dado: início, fim e `rotulo_da_janela` nulos, e o `rotulo_na_ficha` do balanço é o dos vitais, sem data |
| `contas_sinais_vitais` | leito × codigo | preparado_sinais_vitais, seeds | máximo e mínimo dos legíveis; `texto_do_valor` "max - min" (1 casa em tax); dx = todos em ordem decrescente com " / "; valor lido com `<` ou `>` sai com o sinal e um espaço ("< 20", `sinal_com_espaco`), também quando é o máximo ou o mínimo; flags = lista "Nx < 90" para cada limiar com N ≥ 1; ilegiveis = contagem |
| `contas_itens_do_balanco` | leito × lado × item | preparado_balanco | soma dos legíveis (nula se nenhuma célula se lê), células ilegíveis, menor e maior posição. Item fora do dicionário soma no lado lido, com `no_dicionario` falso e categoria 'outros' (decisão 23) |
| `contas_balanco` | leito | contas_itens_do_balanco | ganhos, perdas, diurese, bh = ganhos − perdas; `texto_do_bh` "+ N ml" se ≥ 0, "- N ml" se < 0; `diurese_ilegiveis` = células de diurese com "?"; diurese nula = nenhuma célula legível. Ganhos ou perdas nulos = há célula ilegível no lado e nenhum volume que se leia: bh nulo e `texto_do_bh` "?" (decisão 74) |
| `contas_debito_urinario` | leito | contas_balanco, contas_janela, contas_paciente, degraus_do_kdigo | horas = 24 se janela completa, senão maior − menor posição + 1 das células do balanço; debito = `arredondar(diurese / horas / kg, 2)`. Nulo sem peso, com célula de diurese ilegível, diurese ≤ 0 ou buraco no balanço. KDIGO sobre o valor arredondado, comparação `<`; nulo em diálise |
| `contas_peso` | leito | contas_paciente | predito = base do sexo + 0,91 × (altura − 152,4); VC = round(6 × predito) a round(8 × predito). Predito e VC só se em_vm |
| `contas_bombas` | leito × droga | preparado_bombas, preparado_vazoes, contas_paciente, drogas_em_bomba | volume = ampolas × ml_por_ampola + diluente, ou volume_final (0 = ampolas × ml_por_ampola); concentração = ampolas × mg / volume (× 1000 se mcg/ml). mg e ml por ampola da leitura vencem a seed. Vazões na ordem 07 → 06 h, só as mudanças. Dose por unidade: mcg/kg/min = c·v/kg/60; mcg/kg/h e mg/kg/h = c·v/kg; mcg/h e mg/h = c·v; mcg/min e UI/min = c·v/60. Casas: UI/min 3, por kg 2, resto 1, meio para cima, sem zeros à direita. `ultima_dose` é a que corre agora (vai na ficha); `maior_dose` é a maior do período, já arredondada, e é a que os alertas usam (`bic.py` l.241). `nome_na_ficha` = a marca de `marcas_das_bombas` que está em `nome_na_prescricao`, senão o genérico; `ordem` = a da seed; `vazoes_ilegiveis` = células "?"; sem_peso só com vazão. Só as vazões da janela pedida. Droga que corre sem linha em `bombas_de_infusao` entra com `sem_diluicao` verdadeiro, com a vazão e sem dose, e sai no alerta `bomba_sem_diluicao` (decisão 77). Mais de uma diluição da mesma droga fica numa linha só: `diluicao` e `concentracao` trazem todas, com " ou "; `diluicoes_prescritas` conta; com concentrações diferentes, `concentracao_unica` é falso e as doses são nulas (decisão 31) |
| `contas_dias` | leito | contas_paciente, preparado_plantao | dia_de_uti = data − admitido_na_uti_em + 1; nulo e aviso se ≤ 0 ou > 365. internado_desde = a mais antiga de internado_em e admitido_na_uti_em (a DIH da planilha) |
| `contas_dias_do_antibiotico` | leito × origem ('evolucao','quadro_da_ficha','prescricao') × início | preparado_textos_da_evolucao, preparado_quadros_da_ficha, preparado_prescricao, preparado_plantao | cada "(I: dd/mm/aaaa" achado nos textos (`regexp_extract_all`) e cada `inicio_do_antibiotico`; dia = data − início; suspenso = "final" no texto ou situacao 'suspenso' (dia = o copiado da fonte, sem conta). Início depois do plantão: dia nulo; data que não existe: inicio nulo. `trecho` = "(I: dd/mm/aaaa)" como lido. Serve aos três avisos de antibiótico e à prova que cruza a evolução com a ficha |
| `contas_exames_por_coleta` | leito × coleta × analito | preparado_exames, analitos | só coletas ≤ exames_ate e sem `em_outra_escala`; uma amostra por `coleta_de` (a gasometria inteira, o LEUCO com seg e bast, ou o próprio analito) e hora: a que tem pH ou LEUCO, depois a de liberação mais recente, depois a primeira (decisão 73) |
| `contas_exames_da_evolucao` | leito × analito | contas_exames_por_coleta, analitos | atual = última coleta; vale se coletado_em ≥ exames_ate − 36 h; anterior = coleta anterior do mesmo analito, qualquer idade. Gaso: todos os 7 da coleta de gaso mais recente. seg e bast só se da mesma coleta do LEUCO atual. `texto_da_serie` = o que vai depois do rótulo, com a unidade e, no LEUCO, com "(seg X% / bast Y%)"; `coleta_com_hora` falso = "?" no lugar da hora do rótulo da gaso. Leito sem linha = sem seção Laboratório |
| `contas_clearance_de_creatinina` | leito | contas_exames_da_evolucao, contas_paciente | round((140 − idade) × kg / (72 × CR) × 0,85 se F); nulo em diálise, sem peso, idade, sexo ou CR atual. `creatinina_subindo` só com clearance calculado |
| `contas_exames_72h` | leito × analito | contas_exames_por_coleta, analitos | só analitos com `rotulo_na_ficha` (como o `SIGLAS_72H` do `navegador.js`); datas com coleta de algum deles em que 0 ≤ data(exames_ate) − data < 3 (dia só com urina ou sorologia não vira coluna de "—"); por data vale a última coleta do analito, e a gasometria do dia sai inteira de uma coleta só; dia sem o analito = "—"; série toda "—" some; valor / divisor + sufixo |
| `contas_linhas_de_exames_da_ficha` | leito × linha | contas_exames_72h, pares_de_exames_da_ficha | lista ordenada; CTE recursiva: o item e o seguinte ficam na mesma linha se formam par e `length("A   |   B") × 10 × cm_por_caractere_por_ponto ≤ largura_da_linha_de_exames_cm` (0,0146 e 7,9: 54 caracteres cabem, 55 não); senão, um por linha |

### `regras` (tables)

| Modelo | Grão | Regra e texto exato |
|---|---|---|
| `regras_alertas_de_seguranca` | leito × alerta | Lê `preparado_farmacos_prescritos` (itens da prescrição e bombas; n de (3) conta os dois). {nome} é o que está na prescrição e na ficha (decisão 79). Fármacos de itens em_uso e se_necessario; `acm` só conta na alergia; `suspenso` não conta. (1) "ALERTA: alergia a {como_escrita} e {nome} prescrito ({classe})" se a classe coincide; "ALERTA: alergia a {como_escrita} e {nome} prescrito: reação cruzada possível, conferir a reação prévia" pela `reacoes_cruzadas`. Além da classe, vale o próprio nome (`contem_o_nome`): o fármaco marcado na alergia, o genérico escrito nela, ou a alergia escrita no nome do item (marca); fora da seed, o texto termina em "(mesmo remédio)". A droga que só corre na folha (`preparado_vazoes_da_folha`) entra na alergia com "em bomba na folha" no lugar de "prescrito" (decisão 29). (2) "ALERTA: sem profilaxia de TEV nem anticoagulação prescrita, e o plano não diz por quê" se não há anticoagulante (fora tipo heparina_de_selo), nem profilaxia_mecanica, nem `justificativa_sem_tev`. (3) "ALERTA: {nome} aparece em {n} itens da prescrição", ou, com nomes diferentes, "ALERTA: o mesmo remédio ({farmaco}) em {n} itens da prescrição: {a} e {b}"; "ALERTA: dois IBP prescritos ({a, b})"; "ALERTA: dois anticoagulante prescritos ({a, b})". (4) "ALERTA: o plano anterior mandou suspender {nome} e ele continua na prescrição" |
| `regras_alertas_de_dose` | leito × droga | {dose} = `maior_dose` do período (pico no meio também alerta). "ALERTA: {nome} {dose} {unidade} acima do teto de {teto} ({fonte}): conferir diluição e vazão"; se não passou do teto, os textos de `avisos_de_dose_em_bomba` com "{nome} {dose} {unidade}: " na frente. `efeito` 'alerta' leva "ALERTA: " no texto; 'aviso', não (`bic.py` l.245-247) |
| `regras_exames_sem_fonte_no_laudo` | leito × coletado_em × analito | exames cujo `identificador_do_laudo` tem texto em `bruto.textos_dos_laudos` e cujo valor não está nele: os números do valor, comparados com `numeros_do_texto` de todas as páginas do laudo ("7.297" no laudo conta como 7297 e como 7,297); texto ("AUSENTE"), procurado sem acento e em minúsculo. Laudo sem camada de texto não entra: a segunda leitura é que o confere, e sem ela sai `laudo_sem_segunda_leitura` |
| `regras_avisos_do_site` | leito × aviso (codigo, texto) | os códigos `site_*` do quadro abaixo, de `preparado_laudos_do_site`, `pacientes_pesquisados` e `pdfs_dos_laudos`; vazio se o esquema não existe |
| `regras_avisos` | leito × aviso (codigo, texto, depende_do_medico, e_alerta, prioridade) | todos os avisos do quadro abaixo, mais os de `regras_avisos_do_site`. Aviso da entrada, que não é de um leito, sai com leito nulo |
| `regras_medidas_da_impressao` | leito × medida × citação | diurese, débito urinário ("DU", "ml/kg/h" ou "ml/kg/hr") e BH que a Impressão cita com número (`regexp_extract` sobre `preparado_textos_da_evolucao`), ao lado do calculado; volume em litros vira ml, e o decimal vale com vírgula ou ponto; `diverge` = o citado não é o calculado arredondado às casas do texto. Meta, alvo e valor acumulado ou de outro dia ficam fora |
| `regras_itens_para_conferir` | leito × ordem | itens da leitura primeiro, depois avisos com `depende_do_medico` e sem `e_alerta`, por prioridade; os 5 primeiros. `rodape_diverge` e `balanco_depois_do_escaneamento` têm lugar garantido: se ficariam de fora, sai o último dos outros |
| `regras_doses_citadas` | leito × texto × frase × droga em bomba da folha | a frase da Impressão, do Plano ou das pendências que cita a droga e tem número, ao lado da dose de `contas_bombas`; `diverge`: o número com a unidade da folha não é a última dose (tolerância da decisão 107); `sem_comparacao`: qualquer outro número na frase (decisões 122 a 124 e 129 a 133) |
| `regras_alertas_novos` | leito × alerta | união de alertas de segurança, alertas de dose, `preparado_alertas_do_plantao` e avisos com `e_alerta` (`janela_sem_comeco` e `bomba_sem_diluicao`), sem repetir; coluna `ja_dado`: o mesmo texto está na última entrega registrada do mesmo plantão. A mensagem mostra os que não são `ja_dado` e conta os outros |
| `regras_mudancas_desde_a_entrega` | leito × seção | `linhas`: quantas linhas da evolução, títulos e cabeçalho incluídos, são diferentes da última entrega registrada do mesmo plantão (a trocada conta uma vez; a que só entrou ou só saiu também). Sem entrega registrada, nenhuma linha |
| `regras_pacientes_a_pesquisar_no_site` | leito | o pedido de `buscar-laudos`: nome sem acento e em maiúsculas e `contas_dias.internado_desde` como data de início, em texto; `erro_busca_sem_nome_ou_internacao` (etiqueta `antes_de_buscar`) barra a busca de quem não tem os dois |
| `regras_laudos_ainda_nao_lidos` | laudo | laudos com `e_do_paciente` em `preparado_laudos_do_site` que: não estão em `laudos_lidos` de nenhum plantão; ou têm `incluido_em` diferente do que foi lido; ou `pendente` diferente do que foi lido; ou não deram nenhuma linha em `exames_de_laboratorio` nem em `culturas` (as quatro condições do nó "A baixar" do n8n). Laudo só de cultura que já foi lido não volta. Vazio se o esquema não existe |
| `documento_laudos_para_ler` | leito × laudo | os de `regras_laudos_ainda_nao_lidos` com PDF em `preparado_pdfs_dos_laudos`: o que `buscar-laudos` grava em `inputs/laudos/` (PDF) e em `laudos.json` (as outras colunas) |

Avisos (D = depende do médico, na coluna `depende_do_medico`; A = `e_alerta`: sai em Alertas, não no Conferir). Os sem D são para o Claude resolver antes de entregar e não vão para o médico:

| Codigo | Texto |
|---|---|
| vital_ilegivel (D) | "{rótulo}: {n} aferição(ões) ilegível(is) fora do Máx - Mín ({horas})" |
| vital_fora_da_faixa, balanco_fora_da_faixa (D) | "{rótulo} {valor}: fora da faixa plausível ({mín} a {máx}), conferir na folha" |
| balanco_reclassificado | "RECLASSIFICADO: '{item}' veio como {lado lido}, é {lado} — corrigido" |
| balanco_fora_do_dicionario | "'{item}' fora do dicionário: somado como {lado lido}, a coluna em que está na folha" |
| balanco_ilegivel (D) | "'{item}': {n} célula(s) ilegível(is) — soma pode estar subestimada" |
| balanco_sem_volume | "'{item}' sem volume legível — fora da conta" |
| balanco_lado_ilegivel (D) | "BH saiu \"?\": nenhum volume de {ganho ou perda} se lê na folha"; o `balanco_ilegivel` desse lado não sai |
| balanco_lado_vazio (D) | "nenhum ganho anotado no balanço: o BH saiu só com as perdas"; "nenhuma perda anotada no balanço: o BH saiu só com os ganhos", só com 6 h ou mais de balanço e nenhuma célula de diurese |
| balanco_com_buraco (D) | "balanço sem nada anotado das {hh} às {hh} h: o BH é só das horas anotadas; débito urinário e KDIGO não calculados" |
| balanco_depois_do_escaneamento (D) | "a folha foi escaneada às {hh:mm} de {dd/mm} e já trazia volume das {hora} h em diante ({horas}): {n} ml de ganho e {n} ml de perda fora do balanço" |
| vazao_depois_do_escaneamento | "a folha foi escaneada às {hh:mm} de {dd/mm} e já trazia a vazão de {nome} das {horas}: fora da sequência" |
| folha_sem_hora_do_escaneamento | "folha_escaneada_em vazio em pacientes.json: volume anotado para depois do escaneamento entrou no balanço, se houver" |
| folha_sem_segunda_leitura | "folha de controle lida uma vez só: nenhuma linha dela em leitura/segunda-leitura/" |
| laudo_sem_segunda_leitura | "laudo escaneado {identificador} lido uma vez só: nenhuma linha dele em leitura/segunda-leitura/, e sem texto o banco não confere os valores"; sem leito, "laudo escaneado {identificador} sem nenhuma linha na leitura: …" |
| laudo_fora_da_pasta | "{arquivo}: laudo fora de inputs/laudos/, sem conferência dos valores. Copiar para lá" (PDF de tipo 'laudo') |
| rodape_diverge (D) | "CONFERÊNCIA — {Ganhos, Perdas, Diurese ou BH}: folha diz {a}, células somam {b}" se a diferença passa de 0,5 ml; lado ou diurese sem célula legível não se compara. Um aviso por leito, com os totais separados por " \| " |
| rodape_ilegivel | "CONFERÊNCIA — {x}: rodapé ilegível (\"{texto}\"), não conferido" |
| diurese_ilegivel (D) | "débito urinário em ml/kg/h não calculado: diurese com célula ilegível (a soma sairia subestimada)" |
| diurese_zero (D) | "diurese 0 ml: confirmar se é anúria (SVD) ou diurese não quantificada (fralda); KDIGO pelo débito não calculado" |
| janela_com_falha | "janela 24 h com aferição faltando às {horas}" (horas ímpares das 07 às 05 sem PAS, PAM nem FC), só se o leito tem ao menos uma aferição em hora ímpar: folha de hora par não é conferida (`build_passagem.py` l.823) |
| janela_sem_comeco (D, A) | "ALERTA: janela pedida é 24 h, mas só há dados de {x} a {y} h (faltou o diurno): o título saiu {x} - {y} h" se o início é a posição 12 ou mais; "faltou o começo do diurno" se entre 2 e 11. Não sai para quem entrou na UTI no dia da folha (decisão 78) |
| janela_sem_fim | "janela real {x} - {y} h: a folha não tem dados depois das {y} h (faltou o noturno)" se o fim é a posição 12 ou menos; senão "(faltou o fim do noturno)" |
| vm_sem_altura (D) | "em VM sem `altura_cm`: peso predito e VC alvo (6 - 8 ml/kg) não calculados" |
| bomba_sem_vazao (D), bomba_sem_peso (D) | "{nome}: sem vazão na folha"; "{nome}: sem peso, dose por kg não calculada" |
| bomba_vazao_ilegivel (D) | "{nome}: {n} célula(s) de vazão ilegível(is), fora da sequência" (vazão `?`) |
| bomba_sem_diluicao (D, A) | "ALERTA: {nome} corre na folha das {hh} às {hh} h sem diluição na prescrição: dose não calculada": droga com vazão maior que zero ou ilegível e sem linha em `bombas_de_infusao` |
| bomba_com_duas_diluicoes (D) | "{nome}: {n} diluições na prescrição ({a} ou {b}): dose não calculada, confirmar qual está correndo"; com a mesma concentração, "{nome}: {n} diluições na prescrição ({a}), mesma concentração: conferir se é repetição" |
| clearance_cr_subindo | "ClCr por Cockcroft-Gault com creatinina em ascensão ({a} => {b}): superestima a função renal" |
| clearance_imc | "IMC {n}: o ClCr por Cockcroft-Gault com o peso real superestima a função renal (considerar o peso ajustado)" se IMC ≥ 30 |
| clearance_dialise | "em TRS: ClCr por Cockcroft-Gault não calculado (não serve para ajustar dose; vale a modalidade de TRS)" |
| uti_implausivel (D) | "admissão na UTI {data}: dia de UTI fora do plausível" |
| antibiotico_inicio_depois (D) | "ATB com início depois do plantão: {trecho}" (sai sem D) |
| antibiotico_ha_muito_tempo (D) | "ATB há {n} dias ({trecho}): conferir a data de início" se n > 60 |
| antibiotico_inicio_diverge (D) | "ATB com início {dd/mm} na {evolução ou ficha} e {dd/mm, … ou nenhum} na prescrição: conferir" quando um início não suspenso dos textos não é igual a nenhum `inicio_do_antibiotico` do leito: sem isto, a evolução e a ficha dariam D diferente sem ninguém ver |
| alergia_sem_registro (D) | "alergia sem registro em nenhuma fonte: a ficha saiu com \"?\"" |
| alergia_diverge (D) | "alergia diverge: {fonte a} diz {x}, {fonte b} diz {y}", de `situacao_por_fonte`, quando há 'tem' e 'nega', ou 'tem' e 'sem_registro' ("não traz registro"); 'nega' com 'sem_registro' não é divergência |
| farmaco_fora_da_tabela | "{farmaco}: fora da tabela de fármacos, alergia conferida só pelo nome e duplicidade não conferida" (não impede gerar) |
| leito_diverge | "leito diverge: folha {a}, prescrição {b}, evolução {c}" |
| paciente_com_outro_nome | "mesmo atendimento ou prontuário de {plantão}, leito {n}, com outro nome: …" (nomes comparados sem acento, em maiúscula) |
| paciente_com_outro_numero | "mesmo nome em {plantão}, leito {n}, sem atendimento nem prontuário em comum: o que foi lido lá não entrou no histórico. …" |
| paciente_sem_atendimento | "sem número de atendimento em pacientes.json: os plantões se ligam só pelo {prontuário ou nome …}" |
| gaso_sem_hora (D) | "Gaso de {dd/mm} sem hora no laudo" |
| exame_fora_da_tabela | "{nome no laudo}: exame fora da tabela, saiu só na planilha em OUTROS" |
| exame_em_outra_escala (D) | "{analito} {valor} com unidade \"{unidade do laudo}\" (o bloco escreve {unidade da seed}): sem valor na evolução e na ficha, ler no laudo" |
| exame_com_unidade_diferente | "{analito}: unidade do laudo \"{a}\", a planilha usa \"{b}\"", quando a unidade lida, sem acento, espaço nem maiúscula, não é a `unidade_na_planilha` da seed e não caiu na linha de cima |
| exame_fora_do_texto_do_laudo (D) | "{analito} {valor} de {dd/mm hh:mm} não aparece no texto do laudo {identificador}: conferir", de `regras_exames_sem_fonte_no_laudo` |
| exame_nenhum (D) | "nenhum valor de laboratório desde {dd/mm/aaaa}" (internado_em) |
| exame_sem_coleta_recente (D) | "nenhuma coleta nas 36 h antes de {dd/mm hh:mm} (última: {dd/mm hh:mm}); seção Laboratório vazia" (vale também pelo antigo "sem laboratório do dia no laudo" do `preparar.py`) |
| site_sem_laudo (D) | "nenhum laudo com o nome exato desde {dd/mm/aaaa}", com ": {n} laudo(s) com nome parecido, conferir a grafia" no fim se houver `nome_parecido` |
| site_sem_pdf (D) | "laudo colhido em {dd/mm hh:mm}: o site não devolveu o PDF" (`preparado_pdfs_dos_laudos.pdf` nulo: `resposta_do_site`, sem as aspas, não começa por `JVBERi0` ou não é base64) |
| duvida_no_texto (D) | "\"?\" em {onde}: {70 primeiros caracteres}", pelo padrão de efeito `aviso` da seed `textos_proibidos`, em textos da evolução, quadros da ficha, prescrição, alergia, dieta, suporte de O2 e evacuação |
| profilaxia_sem_tev_lamg | "PROFILAXIA só tem TEV e LAMG; \"{nome}\" vai em outro sistema": item com `rotulo_impresso` 'profilaxia' sem fármaco das classes anticoagulante, ibp, antagonista_h2 ou protetor_da_mucosa e que não é profilaxia_mecanica |
| alertas_demais | "{n} alertas do leitor (até 3, frases curtas)" |
| entrada_paginas_impares | "{arquivo}: {n} páginas (ímpar): o par sinais vitais + balanço de algum leito está incompleto ou há página repetida" (tipo 'controles') |
| entrada_sem_tipo | "{arquivo}: está em inputs/ e não foi classificado em arquivos_da_entrada.json" |
| entrada_faltando | "nenhum arquivo de {controles, prescrição, evolução anterior ou laudo} na entrada" |
| entrada_pares_diferentes | "{n} par(es) de folhas de controle para {m} leito(s) com evolução" (n = páginas dos arquivos 'controles' divididas por 2, sem o resto) |
| sonda_sem_agua | dieta_por_sonda sem item agua_pela_sonda; texto do aviso equivalente de `validar.py` |
| prescricao_fora_da_ficha | "{n} item(ns) da prescrição fora da ficha: {n} cuidado(s) de enfermagem, {n} correção(ões) de glicemia, {n} aferição(ões) de glicemia" (decisão 53) |
| glicemia_ilegivel_com_alerta | o texto de `vital_ilegivel` do Dx, mais "fora do Conferir, porque um alerta do leito já cita essa hora" (decisão 113) |
| dose_citada_diverge | "{a Impressão, o Plano ou a pendência da ficha} diz {nome} {a} {unidade} e a folha dá {b} {unidade} ({sequência}): conferir na folha e corrigir quem errou" (`regras_doses_citadas`) |
| dose_citada_sem_comparacao | "{a Impressão, o Plano ou a pendência da ficha} cita {nome} com número que o banco não comparou, e a folha dá {b} {unidade} ({sequência}): conferir à mão em "{frase}"" (`regras_doses_citadas`); sem dose na folha, "e a folha não dá a dose" |
| bomba_em_duas_colunas | "{nome}: {n} colunas de vazão na folha, somadas hora a hora ({vazões} ml/h). …" |
| historico_de_outro_atendimento | "{n} coleta(s) de {data} a {data}, lida(s) em plantão anterior com outro número de atendimento, fora do histórico: …" (sem as datas desta internação, ou de antes da entrada) |
| glicemia_ilegivel_sem_alerta | "Dx ilegível às {horas}, e nenhum alerta da leitura cita a glicemia dessa hora: reler em recorte de 300 dpi; se um dos valores possíveis passa do limiar, escrever o alerta, com a hora, em alertas_do_plantao.json" |
| impressao_diverge_do_balanco | "a Impressão diz {medida} {a} e o balanço dá {b}: reescrever a Impressão" (`regras_medidas_da_impressao`) |
| plano_sem_profilaxias, plano_com_menos_temas, impressao_com_seta, pendencias_fora_de_3_a_7 | textos dos avisos equivalentes de `validar.py` l.32-63 |
| pendencia_antiga | exame pendente com mais de 7 dias entra só como contagem |

### Testes que impedem gerar (`tests/erro_*.sql`, severidade `error`, `store_failures` no esquema `falhas`, coluna `mensagem`)

Penduram-se em `preparado_*`, para o `build` pular os documentos (código 2, nada gravado):

`erro_leito_repetido`; `erro_segunda_leitura_diverge` (valor diferente entre as duas leituras da folha de controle ou do laudo escaneado, uma linha por leito, arquivo e coluna; só nos leitos e laudos que têm segunda leitura); `erro_exame_repetido` (dois valores para o mesmo leito, coleta, analito e amostra na mesma leitura); `erro_folha_escaneada_fora_do_plantao` (`folha_escaneada_em` antes das 07 h de `data_da_folha` ou depois do dia seguinte ao plantão); `erro_paciente_em_dois_leitos` (`chave_paciente` repetida no plantão); `erro_leito_sem_paciente` (linha de qualquer arquivo com leito que não está em `pacientes.json`); os de linha repetida, que são o `unique` do dbt com a mensagem como expressão (`preparado.yml` e `fontes.yml`): `erro_celula_do_balanco_repetida`, `erro_hora_repetida_nos_sinais_vitais`, `erro_vazao_de_bomba_repetida`, `erro_ordem_repetida_na_prescricao`; três testes separados para o leito com documento 'ficha', como o `validar.py` exige cada campo: `erro_ficha_sem_prescricao`, `erro_ficha_sem_hipotese`, `erro_ficha_sem_dispositivos`; `erro_alergia_sem_texto` (situacao 'tem' sem linha em `alergias`; 'sem_registro' não é erro: a ficha sai com "?" e o aviso `alergia_sem_registro`); `erro_droga_em_bomba_fora_da_tabela`; `erro_rotulo_da_prescricao_desconhecido`; `erro_bomba_repetida_na_prescricao`; `erro_peso_ou_altura_fora_da_faixa`; `erro_bomba_fora_da_faixa` (faixas de efeito `erro`, volume_final < ampolas × ml, e miligramas ou mililitros por ampola ilegíveis ou zero); `erro_antibiotico_sem_ano_ou_com_dia_escrito` (tirado o padrão "(D7 final, I: dd/mm/aaaa)", sobra "(D" + número ou "?", ou "I:" sem dd/mm/aaaa).

Rodam sobre as tabelas finais, antes de qualquer Word ser escrito (código 2, nada gravado): `erro_exame_sem_a_casa_decimal` (CR, K, MG sem 1 casa em `documento_evolucao_linhas`; Tarefa 8) e `erro_texto_proibido` (padrões de efeito `erro` da seed, sobre `documento_textos_finais`: o texto já montado dos três documentos; Tarefa 12, porque só então os três existem).

Roda depois de os Word serem gravados, com a etiqueta `depois_de_gerar`, que o primeiro `build` exclui: `documento_conferencia`, uma linha por erro, com o código de saída (3: `bruto.folhas_da_ficha` com leito em mais de 1 folha; 4: `bruto.formato_dos_documentos`), e `documento_mensagem`, que começa por esses erros. O código 4 é fonte ou tamanho fora de `formato_permitido`, letra com cor, fundo ou fio que não seja cinza, preto, branco ou `auto` (R = G = B, comparado com `substr`, porque o RE2 não tem retro-referência).

### `documentos` (tables): as tabelas que os modelos consomem

| Modelo | Grão | Colunas e texto |
|---|---|---|
| `documento_nomes_dos_arquivos` | documento × leito (leito só na admissão) × extensão | documento, leito, extensao, versao, nome. Base: evolucao `DD-MM-AA-utiN-evolucoes-<turno>` (docx); ficha `…-ficha-cola-<turno>` (docx e pdf, mesma versão); planilha `…-exames-internacao` (xlsx); admissao `…-admissao-leitoLL` (docx); mensagem `mensagem` (md). Versão por documento, da lista `bruto.arquivos_na_pasta_de_saida`: nenhum nome casa com `^<base>(-v\d+)?\.(docx\|pdf\|xlsx\|md)$` → 1; senão, 1 + o maior N achado (sem sufixo vale 1). nome = base + '' ou '-vN' + extensão. Banco novo não recomeça a contagem, porque ela vem da pasta |
| `documento_evolucao_cabecalho` | leito | titulo "LEITO 02  NOME"; subtitulo "NNM  ·  Dn UTI  ·  Evolução noturna UTI 2  ·  dd/mm/aaaa" (parte sem fonte sai fora) |
| `documento_evolucao_linhas` | leito × seção × ordem | titulo_da_secao, tipo ('normal','numerada','item_do_plano','item_do_exame','em_branco' = seção sem fonte que sai só com o título), partes, texto (as partes juntas, para teste e entrega) |
| `documento_ficha_cabecalho` | leito | leito, nome (iniciais maiúsculas), identificacao (partes: "Dn UTI     Idade:  N anos     Sexo:  masculino     Peso:  N kg     Altura:  N cm", "?" se falta), hipoteses (junta com "  ·  "), dispositivos, alergia_em_caixa bool, alergia, turno_e_data. Alergia por `preparado_situacao_da_alergia`: 'nega' → "Alergia:  nega", sem caixa; 'tem' → "ALERGIA:  " + escritas em maiúsculas, em caixa; 'sem_registro' → "ALERGIA:  ?", em caixa. `titulos`: os títulos das seções do leito, para a seção sem linha não perder o título (decisão 39) |
| `documento_ficha_controles` | leito × grade × linha | grade ('vitais', 4 linhas; 'glicemia', 1), rotulo_1, valor_1, destaque_1, rotulo_2, valor_2, destaque_2; título "CONTROLES  " + `rotulo_na_ficha`: "CONTROLES  20/12  ·  07 - 05 h" na janela completa (com a data, como na entrega de 20/12) e "CONTROLES  07 - 19 h" na parcial; flag sem espaço ("Nx>100"), em caixa; valor com flag em negrito |
| `documento_ficha_balanco` | leito × linha | tipo ('par': dois rótulos; 'larga': um), rotulo_1, valor_1, rotulo_2, valor_2; sem Ganhos; Diurese, perdas com `rotulo_curto` (Evac. sem " ml"), BH "+N ml" (sinal colado) em negrito e caixa, "Débito X ml/kg/h em N h", "KDIGO n"; titulo "BALANÇO  J" |
| `documento_ficha_exames` | leito × linha | partes; título "LABORATÓRIO 13/12 => 14/12", com " (dd/mm sem coleta)" só se o último dia não tem coleta; última linha "ClCr N ml/min (Cockcroft-Gault)" |
| `documento_ficha_prescricao` | leito × bloco × ordem | itens (lista das chaves que a linha traz: a `ordem` de `bruto.prescricao` ou `bomba-<droga>`; a mesma chave nos dois blocos do SN; a linha da dieta traz também a da água da sonda), bloco ('infusoes','sistemas','direita','esquerda'), ordem_do_rotulo (o modelo agrupa por ela), rotulo, partes (nome em negrito + complemento; suporte, diálise e cuidado sem negrito). Bombas no topo: "Hyponor 16 mg/250 ml · 2 ml/h · 0,03 mcg/kg/min". ATB com "(Dn, I: dd/mm)" de `contas_dias_do_antibiotico`; ATB suspenso com o `dia_final_do_antibiotico` copiado, ou só "(I: dd/mm)" se não há. VM ganha "VC 6 - 8 ml/kg (PP N kg): a - b ml". Fora: afericao e correcao de glicemia e cuidado de enfermagem (decisão 53). SN sai nos blocos 'sistemas' e 'direita' com a coluna `se_necessario_na_direita`; o modelo Word mostra um dos dois conforme a variante, e toda contagem de itens é pelos distintos de `itens` |
| `documento_ficha_quadros` | leito × quadro × ordem | pendencia, exame_de_imagem; texto, já com `dias_do_antibiotico` (pendência com ATB sai com o mesmo D da evolução) |
| `documento_ficha_variantes` | ordem | a seed `variantes_do_ajuste` no esquema final, do jeito que o preenchimento usa: grupo, sufixo_do_estilo ('' ou 'Denso'), tamanhos {corpo, rotulo}, se_necessario_na_direita, linhas_de_anotacao, linhas_de_intercorrencia, folga_da_medicao_em_cm |
| `documento_textos_finais` | documento × leito × seção × ordem | texto corrido de cada linha de `documento_evolucao_linhas`, das tabelas `documento_ficha_*` e de `documento_admissao_linhas`, já montado; é o que `erro_texto_proibido` lê (Tarefa 12) |
| `documento_admissao_cabecalho` | leito | arquivo (de `documento_nomes_dos_arquivos`); linha_1 "LL - NOME"; linha_2 "ADMISSÃO UTI N - DD/MM/AA TURNO"; abertura "Paciente de N anos, em 1º dia de internação em UTI por quadro de:" ("reinternação" se marcado) |
| `documento_admissao_linhas` | leito × bloco × ordem | bloco, titulo_do_bloco, tipo, partes. Um bloco por seção, e um por campo de texto corrido; tipo 'normal', 'do_plano' (manter com o próximo) ou 'em_branco' = bloco sem linha, que sai só com o título. Problemas "1. …" e "   => …"; campos da seed, com o rótulo em negrito só no texto corrido e nos sinais vitais, e campo sem dado só com o rótulo (os de `sai_vazio` false, PowerPICC e Outros, somem); número como lido, "≥ 38 °C"; PA "{pas} x {pad} ({pam}) mmHg"; exames "- {tema}: {texto}" com o tema inteiro em negrito. Plano, três formas: "N. {tema}:" em negrito + "- …;" (a última com "."); "N. {tema}:" em negrito + " {texto}" na mesma linha, com `na_linha_do_tema`; "N. {tema}." toda em negrito, sem dois-pontos, com texto nulo. Texto passa por `dias_do_antibiotico` |
| `documento_planilha_abas` | aba | ordem, aba ("Resumo" e "L02 " + primeiro nome), leito (nulo no Resumo), titulo, nota, celula_do_painel |
| `documento_planilha_resumo`, `_exames`, `_culturas`, `_pendentes` | aba × linha × coluna (contam do zero) | uma linha por célula, com as mesmas colunas: ultima_coluna (mesclada), texto ou numero, elemento, cor_do_fundo, formato_do_numero, altura. Todas as coletas da internação, sem o corte `exames_ate`; número quando numérico, com as casas do laudo no formato; duas amostras no mesmo horário = duas colunas de mesmo título; texto com a unidade do laudo quando `em_outra_escala`; o que não é número sai como texto; gaso_tipo "A" se pO2 > 60, senão "V". Leito sem cultura ou sem pendência tem 1 linha com "sem registro" ou "nenhum" |
| `documento_planilha_colunas`, `documento_planilha_formato` | aba × faixa de colunas; elemento × cor do fundo × formato do número | largura_em_pixels da seed `colunas_da_planilha`; `propriedades` da seed `formato_da_planilha`, com os nomes do `add_format` do XlsxWriter |
| `documento_mensagem` | bloco × ordem | ordem_do_bloco, bloco (nao_entregar, abertura, mudancas, alertas, conferir, conduta), titulo do bloco, leito, texto da linha inteira. O modelo Jinja só põe o título e o travessão |
| `documento_avisos` | leito × aviso | o que o comando mostra ao Claude e a mensagem não leva: aviso que não depende do médico e o que passou de `maximo_para_conferir`; o mesmo aviso de vários itens vira uma linha |
| `documento_textos_a_registrar` | linha | o que `registrar-entrega` copia para `bruto.textos_entregues`: alertas e evolução da rodada que saiu conferida depois da última carga da leitura; senão, vazio |

**Linhas da evolução, em ordem** (rótulo até ":" em negrito; flags "[…]" em negrito):

1. Título: "Sinais vitais + balanço J:" se as janelas são iguais; "Sinais vitais J1 + balanço J2:" se diferem; "Sinais vitais J:" ou "Balanço J:" se só há um.
2. "PAS: max - min mmHg [Nx < 90]" e as outras; "SpO2: max - min % (suporte) [flags]" (o suporte só se não é próprio); "Dx: a / b mg/dl [flags]"; "Sup O2: …" se em_suporte_proprio.
3. "Peso: k kg | Altura: a cm | Peso predito: p kg (VC 6 - 8 ml/kg: x - y ml)", só as partes que existem.
4. "Dieta: …"; "Evacuação: …" (+ ", N ml"); "Diurese: N ml | Débito urinário: X ml/kg/h em N h [KDIGO n pelo débito]"; outras perdas "Nome: N ml"; bombas "Noradrenalina: 16 mg/250 ml (64 mcg/ml), 3 => 2 ml/h (0,05 => 0,03 mcg/kg/min)" na ordem DVA, SEDAÇÃO, BNM; as `linhas_extras_do_balanco`, "{rótulo}: {texto}" como "UF programada (SLED 03/02): 1.730 ml" (só na evolução, fora da soma); "BH: + N ml".
5. Laboratório: linha 1 HB | HT | PLAQ; linha 2 "LEUCO: a => b /mm3 (seg X% / bast Y%)"; linha 3 UR | CR | NA | K | MG | CAI | P; "Gaso (dd/mm hh:mm): pH … / pCO2 … / pO2 … / HCO3 … / BE … / SatO2 … / Lactato …" ("dd/mm ?" sem hora); "Outros: PCR x / Troponina x / D-dímero x / INR x / TTPA a => b s" + `exames_a_mais_na_evolucao`; "CLCR (Cockcroft-Gault): N ml/min". Sem coleta atual, a seção some.
6. Exame físico: espaços colapsados, " // " espaçado, ponto no fim se não termina em `. ; : !`. Eventos: linhas como estão, só com `dias_do_antibiotico`; vazia, sai só o título.
7. Impressão: "1. texto" com só o número em negrito. Plano: "N. Tema:" em negrito; tema com 1 ordem na mesma linha, com o texto e o ponto final como lidos; com 2 ou mais, "- Ordem;" e a última com "."; primeira letra maiúscula; "Profilaxias" sempre numa linha. Item com `tema` nulo sai "N. texto" inteiro sem negrito, nem no número, com a pontuação como lida ("5. Sintomáticos para náusea e dor;", v3 de 15/12, leito 06; `gerar_docx.py`, ramo sem "Tema:"). Texto passa por `dias_do_antibiotico`.

### Desenho dos modelos Word

Montados do zero, uma vez, pelo executor (script descartável em `/tmp/claude-0/s/944017952390/scratchpad`, com python-docx, a partir de documento em branco). Nunca a partir de um arquivo entregue: propriedades, revisões e XML do original podem levar dado de paciente. As medidas estão abaixo. Fonte TNR em todos os estilos, `docDefaults` e tema; sem propriedade de autor.

- **Função comum** (`preencher_documentos_word.py`): `texto_com_negrito(partes: list[dict], tamanhos: dict[str, int]) -> RichText`, um `RichText.add(texto, bold=negrito, size=tamanhos[tamanho], style='Caixa' se caixa)` por parte. `Caixa` = estilo de caractere com borda de 0,5 pt.
- **evolucao.docx**: A4 retrato, margens laterais 2,0 e verticais 1,8 cm, entrelinha 1,08, corpo 10. Sem fio, sem quebra de página e sem recuo: um leito depois do outro, com um parágrafo vazio entre eles (decisão 52). `{%p for paciente in pacientes %}` → parágrafo estilo `Leito` (negrito, manter com o próximo) `{{ paciente.titulo }}` → estilo `Identificacao` (6 pt depois, manter com o próximo) `{{ paciente.subtitulo }}` → `{%p for secao in paciente.linhas|groupby('ordem_da_secao') %}` → estilo `Secao` (negrito, 7 pt antes, 2 depois, manter com o próximo) → uma `Linha` (0,5 pt depois) por linha, com `{{r linha.partes }}`; 'em_branco' não imprime nada: a seção sai só com o título.
- **ficha_cola.docx**: A4 paisagem, margens laterais 1,0, topo 0,8, pé 0,7 cm. Dois jogos de estilos de parágrafo no mesmo modelo: normal (entrelinha 1,05, espaços como no `ficha_cola.py`) e denso (entrelinha 1,0, no máximo 0,5 pt depois e 2 pt antes; `ficha_cola.py` l.166-168), escolhidos por leito: o modelo chama `{{p paragrafo(l.partes, 'Item', v) }}`, e `paragrafo` (`ajustar_ficha_a_uma_folha.py`) soma ao nome do estilo o `sufixo_do_estilo` da variante, com `RichTextParagraph` (provado no experimento da Tarefa 9). Laço `{%p for p in pacientes %}`; parágrafo-âncora de 2 pt com quebra de página antes; tabela de cabeçalho 2,0 | 21,3 | 4,4 cm (caixa do leito com fio 1,5 pt, "LEITO" 8 negrito, número 20 negrito, nome 13 negrito; alergia em caixa de 1,5 pt por `{%p if p.alergia_em_caixa %}`); tabela do corpo 8,3 | 11,0 | 8,4 cm com fio vertical 0,5 pt e tabelas aninhadas por `{%tr for … %}`: controles 1,0|1,72|1,295 ×2, Dx 1,0|4,88|2,15, balanço 1,7|2,315 ×2, exames 8,03, prescrição 2,35|8,12 (as grades têm a largura das faixas de título; compatibilidade 15). Títulos com faixa D0D0D0, subtítulos E0E0E0, zebra por `{% cellbg loop.cycle('EFEFEF', 'FFFFFF') %}`, rótulo da prescrição EFEFEF, fios A6A6A6. Coluna 1, embaixo do laboratório: CUIDADOS. Coluna 3: PENDÊNCIAS "□  ", SE NECESSÁRIO (se a variante manda), ACM, SUSPENSOS, EXAMES "– ", ANOTAÇÕES / NOVOS EXAMES (linhas 8C8C8C, `{%p for _ in range(v.linhas_de_anotacao) %}`), INTERCORRÊNCIAS, CONDUTAS E PASSAGEM (`v.linhas_de_intercorrencia`). Tamanhos fixos do modelo só onde não variam; o resto vem da variante por `RichText`.
- **admissao.docx**: A4, margens esquerda 1,25, direita 1,34, superior e inferior 2,5 cm, espaçamento simples, linha em branco entre blocos (parágrafo vazio, para colar no prontuário igual), plano e títulos com "manter com o próximo". Três estilos: `Titulo`, `Linha` e `LinhaDoPlano`. Um arquivo por leito: o contexto é o cabeçalho do leito mais `linhas`.

---

## 6. Tarefas

Ordem e paralelismo:

| Onda | Na árvore dbt (uma por vez) | Em paralelo (não toca `regras_em_sql/`) | Depende de |
|---|---|---|---|
| 1 | (nenhuma) | 1, sozinha | nada |
| 2 | 3 | 2, 14a | 1 (o passo 5 da 3 espera a 2) |
| 3 | 4 | | 2 e 3 (a prova usa a leitura dos três plantões) |
| 4 | 5 | | 2 e 3; depois da 4 |
| 5 | 6 | | 2 e 3; depois da 5 |
| 6 | 7 | 13 (só Python; pode seguir até a onda 10) | 7: 4, 5 e 6. 13: 1 e 6 (lê o modelo de laudos não lidos) |
| 7 | 8 | | 4, 5, 6 e 14a; depois da 7 |
| 8 | 9 | | 8 |
| 9 | 10 | | 8; depois da 9 |
| 10 | 11 | | 6 e 14a; depois da 10 |
| 11 | (nenhuma) | 11b, conferente das diferenças | 2, 8, 9, 10, 11 e 14a |
| 12 | 12 | | 7, 8, 9, 10, 11, 11b e 13 |
| 13 | (nenhuma) | 14b | 2, 11b, 12 e 14a |
| 14 | 15, depois 16, 17, 18, 19, uma por vez | | a anterior (a 18 só precisa da 14b) |

Por que em sequência: um modelo pela metade quebra o parse do projeto dbt inteiro, e o `build` das outras tarefas para junto. Só começa a próxima tarefa da coluna do dbt quando a anterior fez o commit com `dbt parse` limpo. Os modelos de `documentos` (8 a 12) seguem a mesma regra.

Toda tarefa que roda o pipeline usa o seu `ARQUIVO_DO_BANCO` em `/tmp/claude-0/s/944017952390/scratchpad/bancos/tarefa-N.duckdb`. Só as tarefas 1 e 12 editam `comandos.py`; só a 1 edita `.gitignore` antes da 16.

Prefixo dos comandos: `export ALVO_DO_BANCO=local` (as provas nunca usam a nuvem, menos a Tarefa 18); `export PASTA_DOS_PLANTOES=/tmp/claude-0/s/944017952390/scratchpad/plantoes`; `export PASTA_DAS_SAIDAS=/tmp/claude-0/s/944017952390/scratchpad/saidas`; `P15=$PASTA_DOS_PLANTOES/15-12-26-uti2-not`, `P19=$PASTA_DOS_PLANTOES/19-12-26-uti2-not`, `P20=$P19/20-12-26-uti2-diurno`. O que a Tarefa N gera vai para `$PASTA_DAS_SAIDAS/tarefa-N/`.

Guarda das entregas: antes da onda 2, `mkdir -p $PASTA_DAS_SAIDAS` e `(cd $PASTA_DOS_PLANTOES && find . -path '*/outputs/*' -type f -exec sha256sum {} + | sort -k2 > $PASTA_DAS_SAIDAS/entregas.sha256)`. As Tarefas 8 a 12, 14b e 19 terminam com `(cd $PASTA_DOS_PLANTOES && sha256sum -c --quiet $PASTA_DAS_SAIDAS/entregas.sha256)` sem nenhuma linha de erro e com o mesmo número de arquivos em `outputs/`.

O que a prova cobre, e o que é circular (vai igual para o relatório de diferenças e para o relatório final):

| Parte | Entrada da prova | O que fica provado |
|---|---|---|
| Vitais, flags, janela, balanço, BH, débito, KDIGO, doses de bomba, dia de UTI | lidos do escaneado, com segunda leitura às cegas | a leitura e a conta, contra a entrega |
| Dia de antibiótico | data de início; o D é calculado | a conta |
| Laboratório da evolução e da ficha, ClCr | coletas copiadas da planilha entregue | a série, o corte de 36 h, as 72 h, o pareamento e o ClCr, contra os Word; não a leitura do laudo |
| Planilha de exames | a própria planilha entregue | **circular**: só layout, ordem, formato e contagem |
| Exame físico, eventos, impressão, plano, HD, dispositivos, pendências, texto da prescrição, admissão | texto copiado da entrega | **circular**: só numeração, negrito, pontuação, quebra e encaixe em 1 folha |
| Leitura de laudo em PDF, comparação com o texto do laudo, site, avisos do site | não há laudo em PDF nos três plantões, nem credencial | **nada**: implementado e não provado |

### Task 1: Projeto uv, formulário da leitura e carga no banco

**Files:**
- Create: `pyproject.toml`, `uv.lock`, `.python-version`, `.dlt/config.toml`, `pipeline_do_plantao/{__init__,escolher_banco,modelos_da_leitura,conferir_leitura,listar_arquivos_do_plantao,carregar_leitura_no_banco,transformar_pdf_em_imagens,comandos}.py`
- Modify: `.gitignore`

**Interfaces:**
- Produces:
  - `escolher_banco.abrir_pipeline(esquema: str = "bruto") -> dlt.Pipeline` (destino `local` ou `nuvem`; nome do pipeline = esquema; no `local`, estado do dlt na pasta do arquivo do banco; no `nuvem` sem `MOTHERDUCK_TOKEN`, levanta `FaltaTokenDoMotherDuck` com a mensagem das Global Constraints, antes de abrir conexão)
  - `escolher_banco.alvo() -> str` (`ALVO_DO_BANCO`, padrão `nuvem`)
  - `modelos_da_leitura.ARQUIVOS_DA_LEITURA: dict[str, type[BaseModel]]` (nome do arquivo → modelo)
  - `conferir_leitura.ler_pasta(pasta: Path) -> LeituraConferida` (`.linhas: dict[str, list[BaseModel]]`, `.erros: list[str]` no formato `arquivo[indice].campo: mensagem`, `.chave_plantao: str`)
  - `listar_arquivos_do_plantao.arquivos_de_entrada(pasta_do_plantao)`, `.arquivos_na_pasta_de_saida(pasta_de_saida)` e `.textos_dos_laudos(pasta_do_plantao)`: três resources do dlt, com as colunas da seção 4
  - `carregar_leitura_no_banco.carregar(pipeline, leitura, pasta_do_plantao: Path, pasta_de_saida: Path) -> None` (a leitura e os três resources da listagem no mesmo `pipeline.run`, para terem o mesmo `_dlt_load_id`)
  - `carregar_leitura_no_banco.criar_tabelas(pipeline) -> None` (todas as tabelas de `bruto`, vazias, sem ler pasta nenhuma)
  - `transformar_pdf_em_imagens.gravar_paginas(pdf: Path, destino: Path, dpi: int = 150, paginas: list[int] | None = None, recorte: tuple[float, float, float, float] | None = None) -> list[Path]`
  - comandos `plantao formulario PASTA`, `plantao conferir-leitura PASTA`, `plantao paginas PDF DESTINO --dpi --pagina --recorte`, `plantao criar-tabelas [--alvo local|nuvem]`

- [ ] **Passo 1:** `pyproject.toml` com `requires-python = ">=3.13"`, dependências `dlt[duckdb,motherduck]`, `pydantic>=2`, `dbt-core>=1.12,<2.0`, `dbt-duckdb[md]`, `pyarrow`, `docxtpl`, `XlsxWriter`, `Jinja2`, `pymupdf`, `python-docx`, `typer`; grupo `dev` com `pytest`, `openpyxl`; `[project.scripts] plantao = "pipeline_do_plantao.comandos:app"`. `uv sync`. Esperado: resolve sem conflito, com um só `duckdb`.
- [ ] **Passo 2:** `modelos_da_leitura.py` com a seção 4 inteira (as duas classes base, com e sem `leito`). `plantao formulario <pasta>` grava um JSON Schema por arquivo em `<pasta>/leitura/formularios/`.
- [ ] **Passo 3:** `escolher_banco.py`: `os.environ.setdefault` de `ALVO_DO_BANCO` (`nuvem`), `ARQUIVO_DO_BANCO` e `BANCO_NA_NUVEM`; daí `DESTINATION__LOCAL__CREDENTIALS`, `DESTINATION__NUVEM__CREDENTIALS__DATABASE` e `…__PASSWORD` (de `MOTHERDUCK_TOKEN`). `.dlt/config.toml`: `[destination.local] destination_type="duckdb"`, `[destination.nuvem] destination_type="motherduck"`.
- [ ] **Passo 4:** `carregar_leitura_no_banco.py`: um `dlt.resource` por arquivo, com `columns=<modelo>`, `schema_contract={"tables":"evolve","columns":"freeze","data_type":"freeze"}` (campo novo do modelo entra pelo `is_authoritative_model`, decisão 65), `write_disposition={"disposition":"merge","strategy":"delete-insert"}`, `merge_key="chave_plantao"`; todos no mesmo `pipeline.run`. Arquivo vazio ou ausente: `dlt.mark.materialize_table_schema()`. Campo de lista vira coluna `json`, sem tabela filha. As tabelas que o pipeline grava (quadro da seção 4) são criadas vazias aqui, para o dbt achá-las na primeira rodada. `listar_arquivos_do_plantao.py`: `dlt.sources.filesystem.filesystem(bucket_url="file://…", file_glob="**/*")` dá a lista (pasta que não existe = lista vazia); `pymupdf.open(...).page_count` dá as páginas; `page.get_text()` dá o texto dos PDF de `inputs/laudos/`. `criar-tabelas` chama `criar_tabelas` e não exige leitura.
- [ ] **Passo 5 (prova em plantão real):** o próprio executor lê o leito 13 de 20/12 (`$P20/inputs/20-12-2026-uti2-diurno-controles.pdf`, páginas 1 e 2; imagens por `plantao paginas`), grava `plantao`, `pacientes`, `sinais_vitais`, `balanco_celulas` em `/tmp/claude-0/s/944017952390/scratchpad/leitura-de-teste/leitura/` e roda `uv run plantao conferir-leitura <pasta>`. Esperado: "0 erros". Numa cópia temporária, trocar a vírgula por ponto em uma temperatura tem de listar `sinais_vitais[i].tax`.
- [ ] **Passo 6:** carregar duas vezes e contar. Esperado: `select count(*) from bruto.sinais_vitais` igual ao número de linhas do JSON depois da primeira e da segunda carga. Com `$P20` como pasta do plantão, `bruto.arquivos_de_entrada` tem 6 linhas, com 11, 11, 8, 8 e 5 páginas nos PDF e nulo no .docx. `plantao criar-tabelas` num banco novo cria todas as tabelas de `bruto` com 0 linhas. Com `ALVO_DO_BANCO` ausente e sem `MOTHERDUCK_TOKEN`, `plantao criar-tabelas` sai com código 2 e a mensagem que ensina `--alvo local`; com `--alvo local`, sai com 0.
- [ ] **Passo 7:** commit `feat(leitura): formulário Pydantic e carga pelo dlt`.

### Task 2: Leitura de prova dos três plantões

Depende da 1. Paralela com 3 e 14a. Nada é versionado: tudo vai para `<plantao>/leitura/`; `inputs/` e `outputs/` são só leitura.

**Files:** fora do repositório: `$P15/leitura/`, `$P19/leitura/`, `$P20/leitura/`.

**Interfaces:**
- Consumes: `plantao formulario`, `plantao conferir-leitura`, `plantao paginas`.
- Produces: os JSON da seção 4. As diferenças aceitas não saem daqui: ainda não há documento gerado para comparar (Tarefa 11b).

Regra: o que é número vem do escaneado ou da planilha, sem olhar a entrega; o que é texto humano (exame físico, eventos, impressão, plano, HD, dispositivos, pendências, exames de imagem, itens da prescrição da ficha, admissão) é copiado da entrega. Por isso a prova é circular nos textos e na planilha de exames: ali ela só prova formato (quadro do começo da seção 6). O D escrito na entrega não é copiado: antibiótico vai com a data de início. Alerta e aviso da mensagem entregue não foram preservados: `alertas_do_plantao.json` fica sem linhas. Imagem a 150 dpi; célula duvidosa, recorte a 300 dpi. O verso (balanço) não tem identificação: vale o par com a frente. O leito gravado é o de saída.

`plantao.json`: 15/12 noturno, `exames_ate` 2026-12-15 23:59; 19/12 noturno, 2026-12-19 23:59; 20/12 diurno, 2026-12-20 11:02 (hora em que o PDF da ficha entregue foi gravado, antes da coleta das 11:14; era 23:59 até a Tarefa 6) (com esse corte e as 36 h, o leito 04 de 15/12 fica sem Laboratório, como na entrega).

14 agentes de leitura + 3 de conferência:

| Agente | Arquivo e páginas | Grava |
|---|---|---|
| 15-A | `15-12-2026-uti2-not-controles.pdf` p1-2 (leito 02), p3-4 (03; a folha diz 10), p5-6 (04) | sinais_vitais, balanco_celulas, rodape_do_balanco, vazoes_das_bombas, situacoes_da_alergia e alergias pela folha (`.a.json`) |
| 15-B | o mesmo, p7-8 (05), p9-10 (06; a folha diz 08), p11-12 (09), p13-14 (13) | idem (`.b.json`) |
| 15-C | `15-12-2026-uti2-not-prescricoes.pdf` p1-2 (02), p3-6 (03; imprime 08), p7-9 (04), p10-12 (05) | bombas_de_infusao, pacientes (atendimento, prontuário, leito em cada papel, internação), situacoes_da_alergia e alergias pela prescrição, tipo/farmacos/situacao da prescrição, inicio_do_antibiotico |
| 15-D | o mesmo, p13-14 (06), p15-18 (09), p19-22 (13) | idem |
| 15-E | `outputs/…evolucoes-noturno-v3.docx`, `…ficha-cola-noturno.docx`, `inputs/Evolucoes-anteriores.docx` | textos_da_evolucao, quadros_da_ficha, prescricao (texto), suspensoes_do_plano_anterior, linhas_extras_do_balanco (a UF programada do leito 09), situacoes_da_alergia pela evolução anterior, peso, altura, admissão na UTI, plantao |
| 15-F | `outputs/…exames-internacao-v3.xlsx`, 7 leitos | exames_de_laboratorio, culturas, exames_pendentes (ano pela data de internação; o número volta com vírgula) |
| 19-A | `19-12-2026-uti2-not-controles.pdf` p1-2 (02; a folha diz 12), p3-4 (04), p5-6 (06), p7-8 (13) | como 15-A |
| 19-B | `19-12-2026-UTI2-not-prescricoes.pdf` p1-2 (02), p3-6 (04), p7-9 (06), p10-14 (13) | como 15-C |
| 19-C | evolução, ficha e planilha de `outputs/` | como 15-E e 15-F; leito 03 com documentos ['admissao'] |
| 19-D | PDF de admissão do leito 03 em `inputs/` (4 p) + `outputs/…admissao-leito03.docx` | admissoes, textos_da_admissao |
| 20-A | `20-12-2026-uti2-diurno-controles.pdf` p1-2 (13), p3-4 (04), p5-6 (06), p7 e p9 (02; a folha diz 12; p8 repete p7), p10-11 (03) | como 15-A |
| 20-B | `20-12-2026-uti2-prescricoes.pdf` p1-2 (02), p3-5 (03), p6-7 (04), p8-9 (06), p10-11 (13); anotações p1 a p5 (02, 03, 04, 06, 13) | como 15-C |
| 20-C | evolução, ficha e planilha de `outputs/` | como 19-C; leito 09 com documentos ['admissao'] |
| 20-D | PDF de admissão do leito 09 em `inputs/` (8 p; o arquivo com " 1" é cópia) + `outputs/…admissao-leito09.docx` | admissoes, textos_da_admissao |
| 15-Z, 19-Z, 20-Z | todas as folhas de controle do plantão, às cegas | segunda leitura de vitais, células e vazões; compara com a primeira e resolve cada diferença por recorte |

- [ ] **Passo 1:** disparar os 14 leitores com o formulário, a tabela acima e as páginas em imagem.
- [ ] **Passo 2:** juntar C e E do mesmo leito em `prescricao.json` e `pacientes.json` (o texto é da entrega; fármaco, tipo e situação, da prescrição); gravar `arquivos_da_entrada.json` dos três plantões (em 20/12, o PDF de admissão com " 1" no nome é 'copia').
- [ ] **Passo 3:** disparar os 3 conferentes; gravar em `leitura/conferencia-da-leitura.md` cada célula corrigida com página e hora.
- [ ] **Passo 4 (prova):** `uv run plantao conferir-leitura $P15` (e `$P19`, `$P20`). Esperado: "0 erros" nos três; 7, 4 e 5 leitos com 'evolucao' e 'ficha', mais 1 admissão em 19/12 e 1 em 20/12.

### Task 3: Projeto dbt, seeds, macros e camada `preparado`

Depende da 1 (o passo 5 espera a 2). Primeira da fila do dbt; em paralelo só com 2 e 14a, que não tocam `regras_em_sql/`.

**Files:** Create: `regras_em_sql/dbt_project.yml`, `profiles.yml`, `macros/*.sql`, `seeds/*.csv`, `seeds/seeds.yml`, `models/preparado/*.sql`, `models/preparado/fontes.yml`, `models/contas/contas_paciente.sql`, `tests/erro_*.sql` (os que dependem só de `preparado`), `pipeline_do_plantao/calcular_regras_com_dbt.py`

**Interfaces:**
- Consumes: `bruto.*` da Tarefa 1.
- Produces: macros, seeds e modelos `preparado_*` e `contas_paciente` das seções 3 e 5; `calcular_regras_com_dbt.calcular(chave_plantao: str, selecao: str | None = None) -> ResultadoDasRegras` (`.ok: bool`, `.erros: list[str]` lidos de `falhas.*`.mensagem, `.excecao`).

- [ ] **Passo 1:** `profiles.yml` com alvos `local` (`path: "{{ env_var('ARQUIVO_DO_BANCO') }}"`) e `nuvem` (`path: "md:{{ env_var('BANCO_NA_NUVEM') }}"`, `motherduck_token: "{{ env_var('MOTHERDUCK_TOKEN', '') }}"`), os dois `type: duckdb`, `schema: main`, `keep_open: false`. `dbt_project.yml`: esquemas por pasta (`referencia`, `preparado`, `contas`, `regras`, `documentos`), `vars: {chave_plantao: ''}`, testes com `+store_failures: true` e `+schema: falhas`.
- [ ] **Passo 2:** seeds da seção 3. Conferir por contagem contra o código antigo: `drogas_em_bomba` 15 linhas; `pares_de_exames_da_ficha` 13; `variantes_do_ajuste` 84 (4 grupos de 21); `unidades_em_outra_escala` 5; `colunas_da_planilha` 11; `farmacos` = genéricos de `DROGAS` + rabeprazol, ranitidina, famotidina e sucralfato; cada padrão das seeds com regex roda uma vez em `regexp_matches` sem erro do DuckDB; `itens_do_balanco` = chaves de `CANON` sem as repetidas por acento.
- [ ] **Passo 3:** macros e modelos `preparado_*` (menos `preparado_laudos_do_site`, da Tarefa 6); `fontes.yml` declara todas as tabelas de `bruto`.
- [ ] **Passo 4:** `calcular_regras_com_dbt.py` com `dbtRunner().invoke(["build", "--project-dir", …, "--profiles-dir", …, "--target", alvo(), "--vars", …])`. Se o DuckDB recusar a segunda conexão no mesmo processo, trocar por `subprocess` do comando `dbt` e registrar no commit.
- [ ] **Passo 5 (prova):** carregar `$P15`, `$P19` e `$P20` num banco (a leitura da Tarefa 2; até ela terminar, a do passo 5 da Tarefa 1) e rodar `calcular` para cada chave. Esperado: 0 erros; `select count(*) from preparado.preparado_pacientes where list_contains(documentos,'ficha')` = 7, 4 e 5; `preparado_balanco` sem linha `no_dicionario = false`; em `preparado_farmacos_prescritos`, cada `droga` de `bruto.bombas_de_infusao` aparece com origem 'bomba'; `preparado_situacao_da_alergia` com uma linha por paciente e 'tem' nos leitos 03, 05 e 06 de 15/12; nenhum exame com `em_outra_escala` (a planilha entregue já traz as unidades da seed).
- [ ] **Passo 6:** commit `feat(regras): projeto dbt, dicionários e camada preparada`.

### Task 4: Vitais, janela, balanço, débito e peso

Depende de 2 e 3. Roda sozinha na árvore dbt, antes da 5.

**Files:** Create: `models/contas/contas_{janela,sinais_vitais,itens_do_balanco,balanco,debito_urinario,peso}.sql`, `models/contas/contas_da_folha.yml`

**Interfaces:** Consumes: `preparado_sinais_vitais`, `preparado_balanco`, `preparado_plantao`, `contas_paciente`, seeds. Produces: os seis modelos com as colunas da seção 5 e `texto_do_valor`, `flags` (lista de texto), `rotulo_da_janela`, `rotulo_na_ficha`.

- [ ] **Passo 1:** escrever os modelos na ordem janela → vitais → itens → balanço → débito → peso.
- [ ] **Passo 2:** `dbt build --select contas_janela contas_sinais_vitais contas_itens_do_balanco contas_balanco contas_debito_urinario contas_peso` com a chave de 15/12. Esperado: tudo `success`.
- [ ] **Passo 3 (prova):** pôr lado a lado, por leito, as linhas PAS a Dx, Diurese, débito e BH do texto entregue (`/tmp/claude-0/s/944017952390/scratchpad/abrir/15-12-26-uti2-evolucoes-noturno-v3.txt`) e as colunas dos modelos. Esperado: iguais nos 7 leitos, ou diferença explicada por célula da folha (vai para a Tarefa 2 corrigir ou aceitar).
- [ ] **Passo 4:** o mesmo para 19/12 e 20/12 contra `19-12-26-uti2-evolucoes-noturno.txt` e `20-12-26-uti2-evolucoes-diurno.txt`. A janela de vitais e a de balanço têm de sair separadas onde a ficha de 19/12 traz "CONTROLES 07 - 19 h" e "BALANÇO 07 - 20 h"; na janela completa, `rotulo_na_ficha` dos vitais traz a data ("20/12  ·  07 - 05 h") e o do balanço não.
- [ ] **Passo 5 (Review Focus 1):** listar as células `ilegivel` das três leituras: nenhuma entra na soma; todo leito com `?` na diurese tem `debito` nulo.
- [ ] **Passo 6:** commit `feat(regras): vitais, janela, balanço, débito e peso em SQL`.

### Task 5: Bombas e dias

Depende de 2 e 3. Roda sozinha na árvore dbt, depois da 4 e antes da 6.

**Files:** Create: `models/contas/{contas_bombas,contas_dias,contas_dias_do_antibiotico}.sql`, `models/regras/regras_alertas_de_dose.sql`, `models/contas/bombas_e_dias.yml`

**Interfaces:** Produces: `contas_bombas` (leito, droga, grupo, ordem, nome, nome_na_prescricao, nome_na_ficha, diluicao "16 mg/250 ml", concentracao "64 mcg/ml", vazoes "3 => 2", doses "0,05 => 0,03", unidade_da_dose, ultima_vazao, ultima_dose, maior_dose, sem_vazao, sem_peso, vazoes_ilegiveis, diluicoes_prescritas, concentracao_unica); `contas_dias` (leito, dia_de_uti, internado_desde); `contas_dias_do_antibiotico` (leito, origem, inicio, dia, suspenso, trecho); `regras_alertas_de_dose` (leito, droga, efeito, texto).

- [ ] **Passo 1:** escrever os modelos pela seção 5.
- [ ] **Passo 2 (prova):** nos leitos com bomba dos três plantões (`select distinct leito, droga from bruto.bombas_de_infusao`), comparar diluição, vazão e dose com a linha DVA/SEDAÇÃO da ficha entregue e com a linha da bomba da evolução. Esperado: iguais.
- [ ] **Passo 3:** comparar `dia_de_uti` de todos os leitos com o cabeçalho "Dn UTI" entregue. Esperado: iguais.
- [ ] **Passo 4 (prova do D):** por leito dos três plantões, cruzar em `contas_dias_do_antibiotico` as origens 'evolucao' e 'quadro_da_ficha' com 'prescricao': todo início em uso nos textos tem o mesmo início na prescrição, logo o mesmo D na evolução e na ficha; e o D é igual ao impresso na entrega. Início sem par = corrigir a leitura pela página ou listar com o motivo.
- [ ] **Passo 5:** `ultima_dose` ≤ `maior_dose` em toda bomba, e nenhuma linha de `regras_alertas_de_dose` cita dose diferente da `maior_dose`.
- [ ] **Passo 6:** commit `feat(regras): doses das bombas e dias em SQL`.

### Task 6: Exames

Depende de 2 e 3. Roda sozinha na árvore dbt, depois da 5 e antes da 7. A Tarefa 13 espera esta, porque lê `regras_laudos_ainda_nao_lidos`.

**Files:** Create: `models/contas/contas_{exames_da_evolucao,clearance_de_creatinina,exames_72h,linhas_de_exames_da_ficha}.sql`, `models/contas/exames.yml`, `models/preparado/preparado_laudos_do_site.sql`, `models/regras/{regras_laudos_ainda_nao_lidos,regras_avisos_do_site,regras_exames_sem_fonte_no_laudo}.sql`

**Interfaces:** Produces: `contas_exames_da_evolucao` (leito, analito, atual, anterior, coletado_em, coleta_com_hora, texto_da_serie); `contas_clearance_de_creatinina` (leito, clearance, creatinina_subindo); `contas_exames_72h` (leito, analito, rotulo, ordem, serie, dias list, ultimo_dia_sem_coleta bool); `contas_linhas_de_exames_da_ficha` (leito, linha, texto); `regras_laudos_ainda_nao_lidos` (chave_plantao, leito, id_doc, coletado_em, incluido_em, pendente); `regras_avisos_do_site` (leito, codigo, texto); `regras_exames_sem_fonte_no_laudo` (leito, analito, valor, coletado_em, identificador_do_laudo).

- [ ] **Passo 1:** escrever os modelos pela seção 5.
- [ ] **Passo 2 (prova):** comparar com a seção Laboratório da evolução v3 de 15/12 e com a coluna LABORATÓRIO das 16 folhas de ficha (7 + 4 + 5). Diferenças aceitas de antemão: INR com ponto na entrega; prefixo "Gaso V:/Gaso A:" em 20/12; zero à direita da gaso perdido na planilha. As linhas duplas da ficha saem pareadas como na entrega nas 16 folhas (78 juntas, 3 separadas), com `cm_por_caractere_por_ponto` 0,0146; nenhuma coluna de data só com "—".
- [ ] **Passo 3:** leito 04 de 15/12 sem seção Laboratório (última coleta com mais de 36 h) e com o título da ficha terminado em "(15/12 sem coleta)".
- [ ] **Passo 4:** `preparado_laudos_do_site`, `regras_laudos_ainda_nao_lidos` e `regras_avisos_do_site` compilam e devolvem 0 linhas sem o esquema `site_de_exames` (testar a existência com `adapter.get_relation`); `regras_exames_sem_fonte_no_laudo` devolve 0 linhas nos três plantões, porque não há laudo em PDF na entrada. O resultado com laudo de verdade fica "não provado" no relatório final: não inventar laudo para testar.
- [ ] **Passo 5 (Review Focus 5):** em 19/12, as coletas de 20/12 às 00:2x não aparecem em `contas_exames_da_evolucao` e aparecem em `preparado_exames` com data 2026-12-20 e a mesma hora da planilha.
- [ ] **Passo 6:** commit `feat(regras): exames da evolução, de 72 h e clearance em SQL`.

### Task 7: Alertas, avisos e o que impede gerar

Depende de 4, 5 e 6. Roda sozinha na árvore dbt, antes da 8; em paralelo só a 13 (Python).

**Files:** Create: `models/regras/{regras_alertas_de_seguranca,regras_avisos,regras_itens_para_conferir}.sql`, `models/regras/regras.yml`, `tests/erro_*.sql` restantes (menos `erro_exame_sem_a_casa_decimal`, da Tarefa 8, e `erro_texto_proibido` e `erro_formato_dos_documentos`, da 12)

**Interfaces:** Produces: `regras_alertas_de_seguranca` (leito, ordem, texto), `regras_avisos` (leito ou nulo, codigo, texto, depende_do_medico, e_alerta, prioridade), `regras_itens_para_conferir` (leito, ordem, texto).

- [ ] **Passo 1:** alertas de segurança com os textos da seção 5.
- [ ] **Passo 2:** avisos; textos que a seção 5 remete a `validar.py` são copiados de lá.
- [ ] **Passo 3 (prova):** rodar os três plantões. Esperado: `dbt build` sem erro nos três; no máximo 5 itens por leito em `regras_itens_para_conferir`; os leitos cuja folha e prescrição divergem na alergia (03 e 06 de 15/12) aparecem em `alergia_diverge`; os leitos com número diferente em cada papel (03 e 06 de 15/12, 02 de 19/12 e 20/12) em `leito_diverge`; `entrada_paginas_impares` sai em 20/12 (11 páginas de controles) e não sai em 15/12 (14) nem em 19/12 (8); nenhum código com `e_alerta` em `regras_itens_para_conferir`; todo fármaco fora da seed sai como `farmaco_fora_da_tabela` e o `build` continua verde.
- [ ] **Passo 4:** conferir cada alerta de segurança dos três plantões na prescrição escaneada (e na folha de controle, quando o fármaco vem da bomba); alerta falso = corrigir a regra ou a leitura, com a página citada no commit sem nome de paciente.
- [ ] **Passo 5:** commit `feat(regras): alertas, avisos e testes que barram a entrega`.

### Task 8: Evolução em Word

Depende de 4, 5, 6 e 14a. Roda sozinha na árvore dbt, depois da 7 e antes da 9.

**Files:** Create: `models/documentos/{documento_nomes_dos_arquivos,documento_evolucao_cabecalho,documento_evolucao_linhas}.sql`, `models/documentos/evolucao.yml`, `tests/erro_exame_sem_a_casa_decimal.sql`, `pipeline_do_plantao/{ler_tabelas_finais,preencher_documentos_word,converter_word_em_pdf}.py`, `modelos_word/evolucao.docx`; Modify: (nenhum; o `.gitignore` da Tarefa 1 já libera `modelos_word/*.docx`)

**Interfaces:**
- Produces:
  - `ler_tabelas_finais.ler(pipeline, tabela: str) -> list[dict]` (`select * from documentos.<tabela>` pelo `pipeline.sql_client()`, `cursor.arrow().to_pylist()`, com `order by all`: as colunas da tabela vêm na ordem da impressão, a que ordena antes da que descreve)
  - `preencher_documentos_word.texto_com_negrito(partes, tamanhos) -> RichText`
  - `preencher_documentos_word.preencher_evolucao(pipeline, destino: Path) -> Path`
  - `converter_word_em_pdf.converter(docx: Path, pasta: Path) -> Path`

- [ ] **Passo 1:** os três modelos SQL, com as linhas na ordem da seção 5.
- [ ] **Passo 2:** `evolucao.docx`; checar que abre e que `get_undeclared_template_variables()` devolve só `pacientes`.
- [ ] **Passo 3:** preencher e converter 15/12. Esperado: 7 leitos, um depois do outro, sem quebra de página (decisão 52).
- [ ] **Passo 4 (prova):** `uv run python -m testes.comparar_com_a_entrega $P15/outputs/15-12-26-uti2-evolucoes-noturno-v3.docx <gerada.docx> --gravar $PASTA_DAS_SAIDAS/tarefa-8/diferencas-evolucao-15-12.json`. Diferença que é erro de regra ou de formato, corrigir aqui; a que sobra fica no JSON com a causa provável, para a Tarefa 11b julgar. O implementador não aceita diferença. Repetir com 19/12. Conferir de propósito: item do plano sem tema (leito 06 de 15/12) sem negrito, e a linha "UF programada" do leito 09 antes do BH.
- [ ] **Passo 5:** olhar as páginas em PNG e comparar com a entrega (negrito, fio, espaçamento).
- [ ] **Passo 6:** commit `feat(documentos): evolução pelo docxtpl`.

### Task 9: Ficha-cola em Word e PDF

Depende da 8. Roda sozinha na árvore dbt, antes da 10.

**Files:** Create: `models/documentos/documento_ficha_{cabecalho,controles,balanco,exames,prescricao,quadros,variantes}.sql`, `models/documentos/ficha.yml`, `modelos_word/ficha_cola.docx`, `pipeline_do_plantao/ajustar_ficha_a_uma_folha.py`

**Interfaces:**
- Consumes: `texto_com_negrito`, `converter`, `ler`.
- Produces: `ajustar_ficha_a_uma_folha.preencher_ficha(pipeline, destino: Path) -> FichaAjustada` (`.docx`, `.pdf`, `.variante_por_leito: dict[str, int]`, `.nao_couberam: list[str]`).

- [ ] **Passo 1 (experimento curto):** modelo mínimo com tabela aninhada, `{%tr for %}` na tabela interna e `{% cellbg %}`; render e conversão. Se a linha interna não repetir, trocar as tabelas aninhadas por parágrafos com tabulação e `{%p if %}` para o fundo; registrar no commit. No mesmo modelo mínimo, provar os dois jogos de estilos (normal e denso) no mesmo documento, um leito em cada.
- [ ] **Passo 2:** os sete modelos SQL.
- [ ] **Passo 3:** `ficha_cola.docx` pela seção 5.
- [ ] **Passo 4:** o ajuste, com as 84 linhas de `documento_ficha_variantes`. Escolha do grupo como o `ajustar` do `ficha_cola.py`: a última linha de cada grupo é a mais apertada; o leito que não cabe nela pula para o grupo seguinte. Dentro do grupo, todos começam na primeira linha; a cada volta: preenche tudo com a margem de baixo aumentada em 1,5 cm, uma conversão, pymupdf lê as páginas; página cujo texto não começa por "LEITO" é sobra do leito anterior, e esse leito passa à variante seguinte. Para quando páginas = leitos. Depois preenche com a margem normal e confere de novo. Leito que esgota as variantes entra em `nao_couberam`.
- [ ] **Passo 5 (prova):** `python -m testes.comparar_com_a_entrega … --gravar $PASTA_DAS_SAIDAS/tarefa-9/diferencas-ficha-<data>.json` com os três `*-ficha-cola-*.pdf` entregues e os gerados. Esperado: 7, 4 e 5 páginas; texto por seção igual ao PDF entregue, título de CONTROLES com a data inclusive. Diferenças conhecidas, que a comparação acusa e a Tarefa 11b registra: o bloco EXAME FÍSICO da ficha de 15/12, o prefixo "Gaso V:/A:", o INR com ponto e o lugar do SN.
- [ ] **Passo 6 (Review Focus 4):** por leito, a contagem dos distintos de `itens` de `documento_ficha_prescricao` (o SN está em dois blocos e conta uma vez) é igual ao de linhas de `bruto.prescricao` menos aferição e correção de glicemia, mais as bombas; e cada `nome` aparece no texto do PDF.
- [ ] **Passo 7:** olhar as 16 páginas em PNG ao lado das entregues.
- [ ] **Passo 8:** commit `feat(documentos): ficha-cola pelo docxtpl, 1 folha por leito`.

### Task 10: Admissão em Word

Depende da 8. Roda sozinha na árvore dbt, depois da 9 e antes da 11.

**Files:** Create: `models/documentos/documento_admissao_{cabecalho,linhas}.sql`, `models/documentos/admissao.yml`, `modelos_word/admissao.docx`; Modify: `pipeline_do_plantao/preencher_documentos_word.py`

**Interfaces:** Produces: `preencher_documentos_word.preencher_admissoes(pipeline, pasta: Path) -> list[Path]`.

- [ ] **Passo 1:** os dois modelos SQL. Campo sem dado sai só com o rótulo; PowerPICC e Outros sem dado não saem. As três formas do plano (itens, texto na linha do tema, tema inteiro em negrito).
- [ ] **Passo 2:** `admissao.docx`.
- [ ] **Passo 3 (prova):** `python -m testes.comparar_com_a_entrega … --gravar` contra `…admissao-leito03.docx` (19/12) e `…admissao-leito09.docx` (20/12). Têm de sair iguais: "PowerPICC - ", a temperatura com "≥", "5. Nutrição:" com o texto na mesma linha e "6. Fisioterapia respiratória e motora." toda em negrito. Diferença conhecida, para a 11b: na entrega o negrito dos exames para no primeiro ":" do horário.
- [ ] **Passo 4:** commit `feat(documentos): admissão pelo docxtpl`.

### Task 11: Planilha de exames

Depende de 6 e 14a. Roda sozinha na árvore dbt, depois da 10.

**Files:** Create: `models/documentos/documento_planilha_{abas,resumo,exames,culturas,pendentes,colunas,formato}.sql`, `models/documentos/planilha.yml`, `pipeline_do_plantao/gravar_planilha_de_exames.py`

**Interfaces:** Produces: `gravar_planilha_de_exames.gravar(pipeline, destino: Path) -> Path`.

- [ ] **Passo 1:** os seis modelos. `resumo` traz título "EXAMES DA INTERNAÇÃO · UTI 2 · plantão <turno> <data>", nota com `consulta_de_exames_em` e as colunas Leito, Paciente, DIH, Coletas, Primeira, Última, Culturas, Pendentes.
- [ ] **Passo 2:** gravar: aba "Resumo" e uma por paciente ("L02 " + primeiro nome); painel, larguras, fontes, cores e altura lidos de `documento_planilha_colunas`, `documento_planilha_formato` e das cores de `documento_planilha_exames`, sem nenhum desses valores escrito no Python; "CULTURAS" e "PENDENTES NO SITE" no fim, com "sem registro" e "nenhum" vindos das tabelas finais.
- [ ] **Passo 3 (prova):** `python -m testes.comparar_com_a_entrega … --gravar` com os três `*-exames-internacao*.xlsx` (a -v3 em 15/12): por aba e analito, cada célula e cada cabeçalho de coleta, mais larguras, painel e cor do cabeçalho. Esperado: iguais nas 7 + 5 + 6 abas de paciente. Prova circular: as coletas da leitura de prova vêm desta mesma planilha, então isto só prova layout, ordem, formato e contagem; não prova a leitura do laudo.
- [ ] **Passo 4:** commit `feat(documentos): planilha de exames pelo XlsxWriter`.

### Task 11b: Conferente das diferenças

Depende de 2, 8, 9, 10, 11 e 14a. Agente que não implementou nenhuma delas. Não toca no repositório: escreve só em `<plantao>/leitura/`.

**Interfaces:**
- Consumes: os JSON de diferenças de `$PASTA_DAS_SAIDAS/tarefa-{8,9,10,11}/`, os documentos gerados e os entregues, as páginas de `inputs/`.
- Produces: `<plantao>/leitura/diferencas_aceitas.json`, lista de `{documento, leito, secao, na_entrega, no_gerado, motivo, fonte}`, com motivo em `editado_a_mao`, `regra_mudou_depois`, `entrega_leu_errado`, `celula_duvidosa`, `formato_completo_do_medico`, `diferenca_conhecida` (decidida neste plano: quadro EXAME FÍSICO da ficha de 15/12, prefixo "Gaso V:/A:", INR com ponto, lugar do SN, zero à direita da gaso, negrito dos exames da admissão).

- [ ] **Passo 1:** para cada diferença, abrir a página ou a célula de origem e dar um destino: erro de leitura (corrigir o JSON da leitura), erro de regra ou de formato (devolver à tarefa dona, com leito, seção e valor certo; não aceitar), ou aceita, com motivo e fonte (arquivo e página, ou aba e célula).
- [ ] **Passo 2:** depois das correções, gerar de novo os documentos afetados e repetir a comparação.
- [ ] **Passo 3 (prova):** `python -m testes.comparar_com_a_entrega … --aceitas $P/leitura/diferencas_aceitas.json` dá "0 diferenças" em todos os documentos dos três plantões, e nenhuma aceita está sem `fonte`. Devolver o número de aceitas por documento e por motivo, separando o que é prova de verdade do que é circular (quadro do começo da seção 6).

### Task 12: Mensagem, versões e comandos completos

Depende de 7, 8, 9, 10, 11, 11b e 13.

**Files:** Create: `models/regras/{regras_alertas_novos,regras_mudancas_desde_a_entrega}.sql`, `models/documentos/{documento_mensagem,documento_textos_finais}.sql`, `tests/{erro_texto_proibido,erro_formato_dos_documentos}.sql`, `modelos_texto/mensagem_do_chat.md.j2`, `pipeline_do_plantao/{escrever_mensagem_do_chat,conferir_formato_dos_word}.py`; Modify: `pipeline_do_plantao/comandos.py`

**Interfaces:** Produces:
- `comandos.gerar_documentos(pasta_do_plantao: Path, pasta_de_saida: Path) -> ResultadoDaRodada` (`.codigo`, `.arquivos`, `.erros`, `.avisos`, `.mensagem: Path`), usada pelo comando e pelo pytest;
- `conferir_formato_dos_word.carregar_formato(pipeline, chave_plantao: str, documento_do_arquivo: Mapping[Path, str]) -> None` (python-docx percorre estilos, trechos, tabelas, fundos e fios e grava os fatos em `bruto.formato_dos_documentos`; não decide nada);
- comandos `plantao gerar PASTA [--saida PASTA_DE_SAIDA] [--alvo nuvem|local]`, `plantao registrar-entrega PASTA [--alvo …]`, `plantao buscar-laudos PASTA [--alvo …]`. Padrões: saída `~/plantao-ao-vivo-dados/saidas/<chave_plantao>/`; alvo `nuvem`.

- [ ] **Passo 1:** `gerar`: recusa `--saida` igual a `PASTA/outputs` ou dentro dela ("a entrega real é só lida; escolha outra --saida", código 2) → confere a leitura → carrega, com a lista do que já existe na pasta de saída → `dbt build --exclude tag:depois_de_gerar` → grava evolução, ficha, admissões e planilha na raiz da pasta de saída, com os nomes de `documento_nomes_dos_arquivos`, abrindo cada arquivo só se o nome não existe → `carregar_formato` e `dbt test --select tag:depois_de_gerar` → PNG e mensagem em `<pasta de saída>/conferencia/` → registra em `bruto.documentos_gerados`. Códigos: 0 certo; 2 leitura, regra ou alvo sem token barrou (nada gravado); 3 leito que não coube (lista os leitos); 4 formato fora do permitido (os arquivos ficam, e a mensagem começa por "Não entregar ainda: a conferência achou erro.", como no `entrega.py`).
- [ ] **Passo 2:** mensagem: primeira linha "Saíram a evolução e a ficha-cola de N leitos (arquivos); K itens para conferir."; **Alertas** (só os novos; "(N alerta(s) já dado(s) na entrega anterior, não repetidos)"); **Conferir** por leito; **Conduta (metas)** = linhas do plano que casam `\bmeta\b|\balvo\b|[<>]=?\s*\d|[≥≤]\s*\d`, como "L02 Tema: …"; "Mudou:" com leito e número de linhas quando há entrega anterior.
- [ ] **Passo 3:** `registrar-entrega` copia alertas e linhas da evolução da última versão para `bruto.textos_entregues`. Só aceita a rodada que saiu com código 0 depois da última carga da leitura; senão, código 2 e manda gerar.
- [ ] **Passo 4 (prova):** com `S=$PASTA_DAS_SAIDAS/tarefa-12/15-12`, vazia: `uv run plantao gerar $P15 --alvo local --saida $S` → código 0 e arquivos sem sufixo; de novo → `-v2`, com o sha256 dos primeiros sem mudar; `registrar-entrega` e `gerar` outra vez → `-v3`, seção Alertas sem os já entregues e "Mudou: nada".
- [ ] **Passo 5 (prova da versão):** numa pasta de saída com cópia dos arquivos entregues de 15/12 e um banco novo, `gerar` dá evolução `-v5` (docx), ficha `-v2` (docx e pdf) e planilha `-v4` (já existem a sem sufixo, a -v2 e a -v3), sem mudar o sha256 de nenhuma cópia.
- [ ] **Passo 6 (prova das travas):** `--saida $P15/outputs` → código 2 e nada gravado; sem `--alvo`, com `ALVO_DO_BANCO` e `MOTHERDUCK_TOKEN` ausentes → código 2, a mensagem que ensina `--alvo local` e nada gravado; Word de teste com um trecho em Arial 11 (cópia da evolução gerada, na pasta de scratch) passado por `carregar_formato` → `erro_formato_dos_documentos` falha. Depois, a guarda das entregas (`sha256sum -c`).
- [ ] **Passo 7:** commit `feat(entrega): comandos, versões e mensagem do chat`.

### Task 13: Laudos do Banco de Resultados

Depende de 1 e 6 (lê `regras_laudos_ainda_nao_lidos`, que é modelo dbt da 6). Só Python: pode rodar junto com 7, 8, 9, 10 e 11. Nenhum arquivo SQL é tocado aqui; se faltar regra de escolha de laudo, pedir à fila do dbt.

**Files:** Create: `pipeline_do_plantao/buscar_laudos_no_site.py`; Modify: `.dlt/config.toml` (endereço, sem segredo)

**Interfaces:**
- Consumes: `calcular_regras_com_dbt.calcular(chave, selecao)`, `regras.regras_laudos_ainda_nao_lidos`.
- Produces: `buscar_laudos_no_site.buscar(chave_plantao: str, pacientes: list[dict], pasta: Path) -> list[Path]`: confere a credencial antes de tudo, chama `criar_tabelas` (banco novo ainda não tem `bruto`) e segue em três passos: (1) com `abrir_pipeline("site_de_exames")`, carrega bruto `pacientes_pesquisados` e `laudos`, com as colunas da seção 4, sem filtrar nada em Python; (2) `calcular(chave, "+regras_laudos_ainda_nao_lidos")` e lê o modelo; (3) busca o PDF só desses, carrega `pdfs_dos_laudos` (resposta do site inteira) e grava os que são PDF em `pasta/inputs/laudos/<id_doc>.pdf`, mais `pasta/inputs/laudos/laudos.json` (id_doc, incluido_em, pendente), que o leitor copia para `laudos_lidos.json`. Se o arquivo já existe, não regrava.

- [ ] **Passo 1:** `rest_api_source` com `RESTClient` em `https://www.resultados.com.br`, `AuthConfigBase` próprio que faz POST em `/Autenticacao/Auth` (formulário, sem seguir redirecionamento) e guarda o cookie; credenciais `[sources.banco_de_resultados] usuario, senha` em `.dlt/secrets.toml` ou variável de ambiente, nunca no repositório.
- [ ] **Passo 2:** recurso `laudos`: POST `/Lista/PesquisarResultados/`, cabeçalho `X-Requested-With: XMLHttpRequest`, corpo `{tipo:'di', titulo, data_ini, data_fim, pasta:1, pagina}`, `data_selector='lista_docs'`, `PageNumberPaginator(base_page=1, page_body_path='pagina', total_path='total_pages', maximum_page=30)`; `primary_key='id_doc'`. O que a pesquisa devolve entra inteiro, inclusive homônimo e laudo antigo: nome exato, data de internação e nome parecido são decididos em `preparado_laudos_do_site` (Tarefa 6).
- [ ] **Passo 3:** recurso `pdfs_dos_laudos`: para cada id_doc do modelo, POST `/Lista/GetBase64/` com `{id_doc}`; guarda a resposta como veio (às vezes entre aspas, como JSON). Só vira arquivo a que, sem as aspas, começa por `JVBERi0`; a outra fica na tabela e vira o aviso `site_sem_pdf`.
- [ ] **Passo 4 (prova possível sem credencial):** chamar `buscar` com os pacientes de 20/12 e sem credencial levanta `FaltaCredencialDoSite` com a mensagem "falta a credencial do Banco de Resultados; siga skills/ler-exames-do-laboratorio". A falta aparece antes de qualquer chamada ao dbt, então esta prova não depende da árvore dbt que as outras tarefas estão mexendo. O comando `buscar-laudos` (Tarefa 12) mostra essa mensagem e sai com código 2, sem afetar o `gerar`. A sessão segue sem a credencial: a busca fica implementada e **não provada**, e entra assim no relatório final (lista bruta, filtro por nome e data, avisos `site_*` e gravação do PDF). Não pedir a senha ao médico nem gravá-la.
- [ ] **Passo 5:** commit `feat(exames): busca de laudos pelo rest_api do dlt`.

### Task 14a: Comparador do documento gerado com o entregue

Depende da 1. Paralela com 2 e 3.

**Files:** Create: `testes/__init__.py`, `testes/conftest.py`, `testes/comparar_com_a_entrega.py`

**Interfaces:** Produces: comando `python -m testes.comparar_com_a_entrega ENTREGUE GERADO [--aceitas JSON] [--gravar JSON]` (.docx, .pdf da ficha ou .xlsx; imprime as diferenças e "N diferenças"; `--gravar` põe as diferenças no JSON, no formato de `diferencas_aceitas.json` com `motivo` vazio; saída 1 se sobrar alguma fora das aceitas); `texto_por_leito_e_secao(arquivo: Path) -> dict[tuple[str, str], list[str]]` (.docx e .pdf da ficha), `diferencas(entregue, gerado, aceitas) -> list[Diferenca]`. Abre o entregue só para leitura.

- [ ] **Passo 1:** `conftest.py`: sem `PASTA_DOS_PLANTOES` ou sem uma das três pastas com `leitura/`, o teste falha na fixture (não na coleta, para o `--collect-only` do CI passar) com "defina PASTA_DOS_PLANTOES com 15-12-26-uti2-not, 19-12-26-uti2-not e 19-12-26-uti2-not/20-12-26-uti2-diurno (inputs, outputs, leitura); baixe pelo conector, ver skills/trocar-arquivos-com-onedrive". Uma rodada por plantão por sessão, em banco temporário e pasta temporária, com `ALVO_DO_BANCO=local` forçado na fixture (o pytest nunca toca a nuvem, mesmo com token no ambiente).
- [ ] **Passo 2:** extração, só com peça pronta. `.docx`: python-docx `iter_inner_content()`, leito por "LEITO NN", seção pelos títulos. PDF da ficha: pymupdf; em cada página, `page.search_for(<título>)` acha os títulos de coluna e de seção, e o retângulo de cada seção vai do título dela ao seguinte da mesma coluna (`"EXAMES"` também aparece dentro de "ANOTAÇÕES / NOVOS EXAMES": usar o achado que está na coluna de exames); `page.get_text("words", clip=<retângulo>, sort=True)` dá as palavras. `.xlsx`: openpyxl, célula a célula, larguras, painel e cor do cabeçalho. Comparação: `difflib.SequenceMatcher` da biblioteca padrão, por linha no Word e por palavra no PDF (a fonte muda a quebra). Sem normalizador próprio: o único ajuste é aparar espaços nas pontas e juntar espaços repetidos. O que difere e é conhecido (ponto final, zero à direita, "SE NECESSÁRIO", EXAME FÍSICO, prefixo da gaso) aparece na lista e é aceito, com motivo, pela Tarefa 11b.
- [ ] **Passo 3 (prova do comparador):** entrega contra ela mesma = 0 diferenças nos três plantões; v3 contra v4 de 15/12 = diferenças listadas (a v4 foi editada à mão); a ficha de 15/12 contra a de 19/12 acusa o bloco EXAME FÍSICO.
- [ ] **Passo 4:** commit `test: comparador com a entrega`.

### Task 14b: Testes com os três plantões reais

Depende de 2, 11b, 12 e 14a.

**Files:** Create: `testes/test_plantao_real.py`

**Interfaces:** Consumes: `comandos.gerar_documentos`, o comparador da 14a, `leitura/` da Tarefa 2 e `diferencas_aceitas.json` da 11b. Tudo o que o pytest gera vai para `PASTA_DAS_SAIDAS` ou pasta temporária.

- [ ] **Passo 1:** testes, todos parametrizados por plantão onde couber:
  - `test_evolucao_bate_com_a_entrega` (15-12 v3; 19-12; 20-12 só vitais, balanço e exames)
  - `test_ficha_bate_com_a_entrega`, `test_admissao_bate_com_a_entrega` (leito 03 de 19/12, leito 09 de 20/12), `test_planilha_bate_com_a_entrega`
  - `test_formato_dos_word`: a rodada sai com código 0, `documentos.documento_conferencia` tem 0 linhas e `bruto.formato_dos_documentos` tem trechos dos três documentos; páginas da ficha = leitos
  - `test_a_entrega_real_nao_muda`: sha256 e lista de `<plantao>/outputs/` iguais antes e depois de `gerar`, e `gerar` com `--saida <plantao>/outputs` devolve código 2
  - `test_versao_continua_a_da_pasta`: com cópia da entrega de 15/12 na pasta de saída, a evolução sai -v5 e nenhum arquivo da pasta muda
  - `test_recarregar_o_plantao_substitui_a_leitura`: gera 15/12, tira as linhas de um leito numa cópia temporária da `leitura/`, recarrega e gera de novo; o leito some das tabelas finais e as contagens dos outros não mudam (Review Focus 2)
  - `test_historico_de_exames_junta_os_plantoes`: carrega 15/12, 19/12 e 20/12 no mesmo banco; `preparado_exames` sem chave repetida e o número de coletas do leito 04 em 20/12 igual ao da planilha entregue (Review Focus 3)
- [ ] **Passo 2:** relatório por documento em `$PASTA_DAS_SAIDAS/<chave_plantao>/conferencia/diferencas-<documento>.md`, que começa dizendo o que esta comparação prova e o que é circular (o quadro do começo da seção 6, na linha do documento); o teste passa só se toda diferença está em `diferencas_aceitas.json`. Quem inclui diferença aceita é o conferente da Tarefa 11b, com página ou célula como fonte, nunca o implementador; diferença nova aqui volta para a 11b.
- [ ] **Passo 3 (prova):** `uv run pytest testes -q`. Esperado: tudo verde, e a guarda das entregas (`sha256sum -c`) sem erro. Commit `test: comparação dos documentos com o plantão real`.

### Task 15: Skills e documentos do repositório

Depende da 12. Usa a skill `superpowers:writing-skills`.

**Files:** Create: as 7 `skills/*/SKILL.md`; Modify: `CLAUDE.md`, `README.md`, `docs/{BRIEFING,DECISOES,formato-entrega,PENDENTE,instrucoes-projeto}.md`

- [ ] **Passo 1:** `rodar-plantao`: baixar (inclusive os `outputs/` que já existem no OneDrive, copiados para a pasta de saída antes de gerar, para a versão continuar de onde parou) → `formulario` → classificar cada arquivo em `arquivos_da_entrada.json` → leitores (um por leito) → `conferir-leitura` → `gerar` → resolver os avisos que não dependem do médico (os sem D da seção 5) → olhar os PNG → mandar os arquivos e a mensagem → `registrar-entrega` → subir só os arquivos novos. Diz os códigos de saída (0, 2, 3, 4), que o banco padrão é o da nuvem e quando usar `--alvo local`. O médico não roda comando.
- [ ] **Passo 2:** `ler-folha-de-controle`: traz o mapa da folha e as regras de leitura da skill antiga (150 dpi, recorte da célula duvidosa, verso sem identificação, suporte de O2 em coluna errada, FR × FC, PAM do monitor), sem conta. A heurística de "vermelho" da skill antiga ("Heurística de flag crítico") vai como orientação do que olhar primeiro e do que pôr em `alertas_do_plantao.json`; a skill diz que ela não é regra calculada. `ler-prescricao-e-bombas`: um item por linha, inclusive pele, tópicos e sintomáticos; ACM, SN, selo, suspenso; diluição da prescrição. `ler-exames-do-laboratorio`: `buscar-laudos` e, sem credencial, Claude in Chrome na sessão do médico; só os 7 da gaso; `identificador_do_laudo` em todo exame, cultura e pendência, e uma linha em `laudos_lidos.json` por laudo aberto; laudo escaneado, sem camada de texto, tem segunda leitura às cegas (o aviso `exame_fora_do_texto_do_laudo` não o alcança). `escrever-evolucao`: regras do BRIEFING para eventos, impressão, plano e pendências, com o campo certo do formulário; linha livre do balanço em `linhas_extras_do_balanco.json`; ATB suspenso como "(D7 final, I: dd/mm/aaaa)". `escrever-admissao-uti`: regras da skill atual, campo a campo.
- [ ] **Passo 3:** `trocar-arquivos-com-onedrive`, com os nomes confirmados: `ONE_DRIVE_LIST_FOLDER_CHILDREN`, `ONE_DRIVE_GET_ITEM_BY_PATH`, `ONE_DRIVE_DOWNLOAD_FILE` (URL em `data.content.s3url`), `ONE_DRIVE_ONEDRIVE_CREATE_FOLDER`, `ONE_DRIVE_ONEDRIVE_UPLOAD_FILE` (`conflict_behavior: fail`, nunca `replace`), `ONE_DRIVE_MOVE_ITEM`. Sobe os arquivos novos da pasta de saída para `outputs/` do plantão, e a `leitura/`; se o nome já existe lá, o `fail` barra e o arquivo sai com a versão seguinte. A regra das 12 h e a pasta `Plantao-ao-vivo-historico/` ficam como estão no CLAUDE.md; mover pede "prosseguir".
- [ ] **Passo 4:** nos documentos do dono, trocar só comando e caminho; nenhuma frase de regra muda. `docs/formato-entrega.md` continua mandando o quadro EXAME FÍSICO na ficha: não mexer nesse ponto, é aberto para o dono (Tarefa 19). Linha nova em `DECISOES.md`, marcada "decisão do Claude", para cada item da seção 8.
- [ ] **Passo 5 (prova):** agente sem contexto, só com o repositório, roda `rodar-plantao` em 20/12 a partir de `inputs/` numa pasta de cópia, um leito, com `--alvo local`. Esperado: chega a `gerar` com código 0 sem perguntar nada. Baixar um arquivo de um plantão pelo conector e conferir o tamanho.
- [ ] **Passo 6:** `grep -rnE "gerador/|sasi-ingest|n8n/|sync/|preparar.py|unittest" --include=*.md .` só acha histórico em `DECISOES.md` e `PENDENTE.md`. Commit `docs: skills e instruções do pipeline novo`.

### Task 16: Apagar o antigo

Depende de 14b e 15.

**Files:** Delete: `gerador/`, `skills/{sasi-ingest-export,controles-vitais-janela,plantao,admissao-uti,exames-lab,exames-navegador}/`, `n8n/`, `sync/`, `tests/`, `PROJECT_ANATOMY.md`; Modify: `.gitignore` (tirar as exceções do exemplo antigo)

- [ ] **Passo 1:** `git rm -r` dos caminhos acima.
- [ ] **Passo 2 (prova):** `uv run pytest testes -q` verde e `git ls-files | grep -vE "^(\.|docs/|skills/|pipeline_do_plantao/|regras_em_sql/|modelos_|testes/|CLAUDE|README|pyproject|uv.lock)"` vazio.
- [ ] **Passo 3:** as amostras de OCR apagadas (`skills/controles-vitais-janela/references/amostras/`) têm nome de paciente e continuam no histórico do git. Não reescrever o histórico: anotar para o relatório final (Tarefa 19), com o caminho e sem o nome.
- [ ] **Passo 4:** commit `refactor: remove o gerador, o motor e os testes antigos`.

### Task 17: CI

Depende da 16.

**Files:** Modify: `.github/workflows/testes.yml`

- [ ] **Passo 1:** `ubuntu-24.04`; `actions/checkout`, `astral-sh/setup-uv` (ações fixadas por SHA, como na documentação do uv); `uv sync --locked`; `uv run plantao formulario /tmp/plantao-vazio`; com `ALVO_DO_BANCO=local` e `ARQUIVO_DO_BANCO=/tmp/ci.duckdb`, `uv run plantao criar-tabelas` (as tabelas vazias de `bruto`, sem leitura), `uv run dbt seed` e `uv run dbt compile`; `uv run pytest --collect-only -q`; busca de `.xlsx`, `.pdf`, `.duckdb` e `.docx` fora de `modelos_word/` no `git ls-files`, que tem de ser vazia. Sem plantão real no CI.
- [ ] **Passo 2 (prova):** os mesmos comandos verdes localmente e, depois do push, o CI verde no PR em rascunho.
- [ ] **Passo 3:** commit `ci: uv, dbt compile e checagem de arquivos`.

### Task 18: Prova no MotherDuck

Depende da 14b. Roda em sessão com o conector MotherDuck.

- [ ] **Passo 1:** token curto por `mcp__MotherDuck__get_short_lived_token`, só em variável de ambiente do comando; nunca em arquivo, log ou mensagem.
- [ ] **Passo 2 (prova):** com `ALVO_DO_BANCO` ausente, para provar o padrão: `env -u ALVO_DO_BANCO BANCO_NA_NUVEM=plantao_ao_vivo_prova uv run plantao gerar $P20 --saida $PASTA_DAS_SAIDAS/tarefa-18`. Esperado: código 0 e o texto da evolução e da ficha idêntico ao da rodada `local` (comparador da Tarefa 14a, 0 diferenças), sem mudar nenhum arquivo do repositório.
- [ ] **Passo 3:** apagar o banco `plantao_ao_vivo_prova` (criado neste passo) e confirmar com `list_databases`. Se a rede do contêiner barrar o MotherDuck, ou se o token curto não servir ao driver, registrar o erro e deixar a prova como não feita, na lista de "não conferido".

### Task 19: Verificador final

Depende de todas. Agente que não implementou nada.

- [ ] **Passo 1:** banco novo, `uv sync --locked`, `uv run pytest testes -q`; colar a saída. Guarda das entregas (`sha256sum -c`) sem erro.
- [ ] **Passo 2:** percorrer a tabela da seção 1 linha a linha: arquivo novo existe e faz o que diz.
- [ ] **Passo 3:** procurar conta ou regra em Python: `grep -nE "[*/]|round|< ?[0-9]|> ?[0-9]|#?[0-9A-Fa-f]{6}" pipeline_do_plantao/*.py`; cada ocorrência tem de ser caminho, medida de página ou contagem de folhas (cor, largura e filtro de laudo em Python = reprovado).
- [ ] **Passo 4:** procurar dado de paciente no `git diff main...HEAD` (nomes da leitura de prova, atendimentos) e nas propriedades dos `.docx` de `modelos_word/`. Esperado: nada.
- [ ] **Passo 5:** ler cada item de `diferencas_aceitas.json` e abrir a página citada em pelo menos 10 sorteados.
- [ ] **Passo 6:** veredito por tarefa (passou, falhou, não provado), com o quadro do que a prova cobre e do que é circular (começo da seção 6).
- [ ] **Passo 7:** lista "não conferido": busca no site do laboratório, comparação com o texto do laudo, MotherDuck se a 18 não rodou, subida ao OneDrive, altura da ficha no Word do médico.
- [ ] **Passo 8:** lista "pontos abertos para o dono": (a) `docs/formato-entrega.md` manda o quadro EXAME FÍSICO na ficha e as entregas de 19/12 e 20/12 não têm, qual vale; (b) nome de paciente nas amostras de OCR apagadas continua no histórico do git, limpar ou não (reescreve a `main`); (c) o banco padrão é o MotherDuck, com dado real de paciente na nuvem.
- [ ] **Passo 9:** PR em rascunho com esse texto; merge só com o "prosseguir" do dono.

---

## 7. Riscos e o que não foi conferido

A execução segue sem as credenciais que faltam; o que depende delas fica implementado e sai no relatório final como "não conferido".

- **Busca no site do laboratório:** o login, a paginação e o `GetBase64` pelo `rest_api` não foram testados; a credencial não existe na sessão. O desenho vem dos fluxos do n8n e da documentação do dlt. Os modelos `preparado_laudos_do_site`, `regras_laudos_ainda_nao_lidos` e `regras_avisos_do_site` só foram provados vazios.
- **Laudo em PDF:** nenhum dos três plantões tem laudo na entrada. A extração do texto e o aviso `exame_fora_do_texto_do_laudo` ficam sem prova com dado real.
- **MotherDuck:** não se sabe se a rede do contêiner alcança o serviço nem se o token curto do conector serve ao driver do DuckDB. A prova manda dado real de paciente para a nuvem; o banco de prova é apagado no fim. Como a nuvem é o padrão do comando, sem token o plantão só roda com `--alvo local`.
- **Prova em parte circular:** o texto humano e as coletas de exame da leitura de prova são copiados da entrega. O quadro do começo da seção 6 diz o que fica provado; "0 diferenças" na planilha e nos textos não prova leitura.
- **Peças que entraram depois da crítica (linhas † da seção 1):** testadas só na versão instalada, não no Context7: `filesystem` local do dlt 1.34 (lista a pasta, pasta ausente dá lista vazia), `search_for` e `get_text` com `clip` do pymupdf 2.3, os regex e os trechos de SQL no DuckDB 2.0.1. A etiqueta `depois_de_gerar` com `--exclude`/`--select` no dbt e a extração do formato pelo python-docx foram conferidas no Context7 e provadas na Tarefa 12. Quem executar as Tarefas 1, 9, 12 e 14a confere antes de escrever.
- **Nome de paciente no histórico do git:** as amostras de OCR em `skills/controles-vitais-janela/references/amostras/` saem na Tarefa 16, mas o histórico as guarda. Vai ao relatório final como aberto para o dono.
- **docxtpl com tabela aninhada:** `{%tr %}` em tabela dentro de célula não aparece na documentação, mas funciona na 0.20.2: a Tarefa 9 provou no LibreOffice, com `{% cellbg %}` e os dois jogos de estilos. `cellbg` escreve o fundo (`w:shd`) antes da largura da célula, fora da ordem do esquema do Word; abrir a ficha no Word do médico ainda não foi conferido.
- **LibreOffice × Word:** a altura da folha é medida no LibreOffice com a Liberation Serif. A folga de 1,5 cm vem do código antigo; no Word do médico não foi conferida.
- **dlt e dbt no mesmo processo:** o DuckDB pode recusar duas conexões com configuração diferente; alternativa na Tarefa 3.
- **Extras do dlt** (`duckdb`, `motherduck`) e a convivência com o `duckdb` fixado pelo `dbt-duckdb[md]`: só se confirmam no `uv sync`.
- **Leitura por visão:** letra de mão continua sujeita a erro. A segunda leitura às cegas reduz, não elimina; e a planilha só guarda o que a sessão anterior leu do site.
- **Edição à mão nas entregas:** 19/12 e 20/12 foram mexidas depois de geradas; por isso existe `diferencas_aceitas.json`, e ele é o ponto a vigiar na revisão.
- **Subir arquivo local pelo Composio:** a ferramenta pede um arquivo já no armazenamento dele (`s3key`) ou um `source_url`; a saída foi a sessão de envio do próprio OneDrive, com os bytes direto do contêiner. A subida da `leitura-v2/` foi feita na onda 17 sem o aval dele, por decisão do Claude (121).
- **Leitura de prova:** a atual está no OneDrive, na subpasta `leitura-v2/` de cada um dos 3 plantões (`leitura/` é a versão anterior). Para o pytest rodar em outra sessão, baixar a `leitura-v2/` e gravá-la como `leitura/` na pasta do plantão.

## 8. Decisões do Claude

Do orquestrador (D1 a D10): fluxo único leitura → dlt → DuckDB → dbt → docxtpl, sem conta em Python; leitura por Claude com visão e formulário do Pydantic; exame em linha por coleta e analito; paciente pelo atendimento, com leito como atributo; janela saída das células; um destino por ambiente; modelos Word versionados e ficha sem o quadro de exame físico; prova com 15/12, 19/12 e 20/12; saída de todo o código antigo; mensagem por Jinja e conferência dividida entre dbt e pytest.

Do orquestrador, depois da crítica independente (o número é o do achado):

- #1: nenhum comando nem teste grava em `<plantao>/outputs/` de um plantão entregue; a saída vai para pasta própria, por opção, com padrão fora do repositório.
- #6: o comando usa a nuvem (MotherDuck) por padrão; os testes forçam o local; sem token, para com a mensagem que ensina `--alvo local`.
- #7: nunca sobrescrever; a versão sai da lista de arquivos da pasta de saída, carregada pelo dlt e calculada por documento no dbt.
- #15: o texto do laudo com camada de texto é extraído pelo pymupdf e carregado bruto; um modelo avisa quando o valor transcrito não aparece nele.
- #27: a ficha segue as entregas de 19/12 e 20/12, sem EXAME FÍSICO; `docs/formato-entrega.md` não muda nesse ponto, e a contradição é aberta para o dono.
- #37 e #38: a lista do site entra bruta; o filtro por nome e data é modelo dbt; a Tarefa 13 depende da 6.
- #40: a heurística de "vermelho" era prosa de skill, não código: fica como orientação na skill reescrita.
- #41: o comparador usa pymupdf, `difflib` e python-docx, sem normalizador próprio além de aparar espaços.
- #44: a parte circular da prova é declarada aqui e no relatório de diferenças.
- #45: o conferente das diferenças roda depois das Tarefas 8 a 11 (Tarefa 11b).
- #47: as tarefas da árvore dbt rodam em sequência; em paralelo só o que não a toca.
- #49: seguir sem credencial: site implementado e não provado, MotherDuck pelo token curto do conector, subida ao OneDrive no fim.
- #50: só as regras 1 e 2 são citação do dono; a stack e o resto são resumo.
- #52: a variante "denso" da ficha fica.
- #56: o nome de paciente no histórico do git vai para o relatório final.
- #57: os modelos Word são montados do zero.

Deste plano:

1. `dbtRunner` com `build`, e não o runner do dlt (motivo na seção 1).
2. Uma variável, `ALVO_DO_BANCO`, escolhe o destino do dlt e o alvo do dbt.
3. JSON planos, um por tabela, número como texto com vírgula, data e hora de coleta como texto.
4. Só a última carga do plantão vale (`_dlt_load_id`), para um arquivo que ficou vazio não deixar linha velha.
5. O dbt calcula só o plantão em foco; o histórico fica em `bruto` e serve aos exames.
6. O que era interpretação por regex (suspensão, ACM, SN, alergia negada, selo, suporte) vira campo que o leitor marca.
7. Vazão da bomba é sempre transcrita; acaba o aproveitamento da coluna de ganhos do balanço.
8. Um só modelo de ficha; a fonte varia por `RichText` e a entrelinha por dois jogos de estilos (normal e denso).
9. A ficha é medida em lote (uma conversão por volta), não leito a leito.
10. Versão contada pela pasta de saída, não pelo registro do banco: banco novo ou apagado não faz o nome recomeçar; `historico/` e `labs_72h --por-coleta` deixam de existir.
11. Gaso da ficha sem o prefixo "V:/A:" e INR com vírgula, como manda o BRIEFING, embora as entregas de 19/12 e 20/12 divirjam.
12. Os limites de plausibilidade são os que já estavam na skill e no `validar.py`; nenhum novo.
13. Sem teste unitário de dbt com exemplo inventado; só teste sobre a carga real.
14. Diferença aceita na comparação fica fora do repositório, com motivo e fonte, e só o conferente inclui.
15. SOFA e as saídas do SASI saem, porque não são do plantão.
16. Alergia sem registro e fármaco fora da tabela são aviso, não erro: antes também não impediam gerar, e a tabela não cobre toda a farmácia.
17. Alergia é lida por fonte (`situacoes_da_alergia.json`), porque um campo só por paciente não deixava ver a divergência entre a folha e a prescrição.
18. Data de início de antibiótico diferente entre texto e prescrição é aviso (D), não erro.
19. `cm_por_caractere_por_ponto` passa de 0,0148 para 0,0146, calibrado nas 16 fichas entregues.
20. PowerPICC é campo da admissão que só sai com dado.
21. O laudo em PDF é lido pelo Claude, não por regex; o texto extraído pelo pymupdf só confere o valor transcrito.
22. O `manifest.json` acaba: a lista de arquivos e a contagem de páginas vão para o banco, e o tipo de cada arquivo é dado em `arquivos_da_entrada.json`.
23. Item de balanço fora do dicionário (Suco, AFF, H2O, Med., med. SNE, Encrise, milrinone, morfina) soma no lado da coluna em que está na folha e vira aviso; `erro_item_do_balanco_fora_do_dicionario` sai, e com ele o "sem linha `no_dicionario = false`" do passo 5 da Tarefa 3. O motor antigo não somava (`build_passagem.py` l.237-240), mas o `validar.py` (l.305-308) barrava o plantão até o leitor trocar o nome do item por um conhecido, e aí ele somava (que as entregas saíram assim é inferência: o JSON delas não existe mais aqui). Nos 11 leitos com item desses, somar dá o BH entregue exato em 4 e, em mais 5, só com uma hipótese sobre quais células a entrega usou; em 2 sobra diferença sem célula achada. Não somar não acerta nenhum dos 11, nem com essas hipóteses. Nenhuma das duas regras reproduz todas as entregas ao pé da letra.
24. Volume anotado na folha para depois da hora do escaneamento (água da madrugada numa folha escaneada antes das 22 h) não é célula de balanço: o leitor não transcreve. Sem isto o balanço vira "24 h" e o débito sai dividido por 24. **Derrubada pela 75: o leitor transcreve, o banco corta.**
25. A marca que a ficha imprime ("Hyponor") sai de uma seed nova, `marcas_das_bombas`, porque o leitor grava em `nome_na_prescricao` o texto inteiro do papel. Bomba sem marca na prescrição sai pelo genérico, como no `bic.py`.
26. Zero à direita do exame: sai só do que o código antigo limpava (`lab_limpo` e `labs_72h.py _valor`); gaso, INR, PCR, troponina e D-dímero, e na ficha também P, Ca, CaI, Alb e Lac, ficam com as casas do laudo ("90,0" fica "90,0"), como nas entregas. O BRIEFING diz "sem zero à direita no laboratório", sem essa exceção escrita: ponto aberto para o dono.
27. A ficha também obedece ao corte `exames_ate`, como diz o formulário da leitura; antes a série de 72 h olhava só a data.
28. `preparado_laudos_do_site` só tem linha de laudo com nome exato ou parecido; nome parecido não conta quando o laudo é, pelo nome exato, de outro paciente do plantão (como no nó "Documentos" do n8n).
29. Alergia a remédio fora da seed `farmacos`, com o mesmo remédio prescrito ou em bomba, gera o alerta de alergia pelo nome (decisão do Claude orquestrador, na Tarefa 7b). Do executor da 7b, também Claude: vale o genérico, a marca escrita no item e a droga que só corre na folha.
30. Conteúdo da ampola ilegível ou zero barra o plantão, como no `validar.py`; vazio continua valendo o da seed.
31. Duas diluições da mesma droga não barram mais: viram aviso do médico. Se a concentração não é a mesma, a dose não é calculada, porque a folha não diz qual bolsa corria em cada hora; o código antigo calculava uma dose para cada.
32. Droga que corre na folha sem diluição prescrita é aviso do médico. `bomba_sem_diluicao` e `bomba_com_duas_diluicoes` têm a prioridade de `dose_em_bomba_alta`, logo depois dos avisos de alergia. **Derrubada em parte pela 77: a droga sem diluição é alerta e sai nos documentos.**
33. Tabela do esquema `documentos` é lida com `order by all`, que a documentação do DuckDB descreve, e não com `order by columns('^ordem')`, que ela não mostra. Consequência: a coluna que ordena vem antes da que descreve (`leito, ordem_da_secao, …, ordem`) (decisão do Claude, Tarefa 8).
34. No Laboratório só o primeiro rótulo de cada linha vai em negrito, como nas três entregas; no bloco de sinais vitais e balanço, todos os rótulos da linha, como em 15/12 e 19/12 (decisão do Claude, Tarefa 8).
35. A linha do Peso sai sem fonte e data, como está no BRIEFING, embora as entregas de 15/12 e 19/12 tragam "(evolução (peso aprox.), 15/12/2026)" (decisão do Claude, Tarefa 8).
36. O modelo da evolução tem o fio sob os títulos e os recuos de `docs/formato-entrega.md` e da v3 de 15/12; a entrega de 19/12, regravada no Word da web, está sem os dois (decisão do Claude, Tarefa 8). **Derrubada pela 52.**
37. CNAF sozinho continua entre parênteses na SpO2, como no código antigo; o BRIEFING não o cita, e as entregas de 19/12 e 20/12 (leito 13) o põem em linha própria. Fica para o dono decidir; se for linha própria, é acrescentar 'cnaf' a `em_suporte_proprio` em `contas_paciente.sql` (decisão do Claude, Tarefa 8). **Derrubada: a conferência da 11b devolveu, e desde a Tarefa 12 o CNAF sai em "Sup O2:".**
38. Os cuidados de enfermagem da prescrição (tipo `cuidado`: decúbito, monitor, fisioterapia) entram na ficha, no quadro CUIDADOS, embaixo do laboratório, porque a regra é a prescrição inteira; as três entregas não os traziam. Na coluna 2 eles apertavam a letra e as linhas de anotação, e o leito 13 de 19/12 não cabia em 1 folha. Para tirar, é acrescentar 'cuidado' aos tipos excluídos em `documento_ficha_prescricao.sql` (decisão do Claude, Tarefa 9; fica para o dono confirmar). **Derrubada pela 53.**
39. Os títulos das seções da ficha ficam em `documento_ficha_cabecalho.titulos`, a zebra é do modelo Word (`loop.cycle`) e a chave do item é a lista `itens`, porque a água da sonda sai na linha da dieta (decisão do Claude, Tarefa 9).
40. INTERCORRÊNCIAS, CONDUTAS E PASSAGEM fica no pé da coluna 3, como na seção 5; nas entregas é uma faixa separada embaixo da folha. Sem o bloco EXAME FÍSICO, a faixa só ocupava altura (decisão do Claude, Tarefa 9).
41. A alergia escrita mais de uma vez sai uma vez, em maiúsculas e ordem alfabética: a leitura não guarda a ordem dela (decisão do Claude, Tarefa 9).
42. Na admissão, o rótulo vai em negrito só nos campos de texto corrido e nos sinais vitais; em Dispositivos, Uso e Exame Físico só o título do bloco, como nas duas entregas e na skill `admissao-uti` (decisão do Claude, Tarefa 10).
43. A data de "Admissão (dd/mm/aa):" é a da admissão na UTI (`admitido_na_uti_em`) e, sem ela, a do plantão: quem chega depois da meia-noite no plantão noturno sai com o dia certo. A segunda linha do topo continua com a data do plantão (decisão do Claude, Tarefa 10).
44. Leito que pede admissão e não tem leitura dela sai com a nota em branco, só com títulos e rótulos, em vez de sumir calado (decisão do Claude, Tarefa 10).
45. O D do antibiótico também é calculado na admissão, a partir de "(I: dd/mm/aaaa)"; `erro_antibiotico_sem_ano_ou_com_dia_escrito` continua sem olhar esses textos (decisão do Claude, Tarefa 10).
46. As quatro tabelas de células da planilha trazem posição, valor, elemento e altura prontos, e `documento_planilha_abas` é um modelo a mais: assim o Python só percorre as linhas e chama o XlsxWriter (decisão do Claude, Tarefa 11).
47. Duas amostras na mesma hora saem em duas colunas de mesmo título, como nas planilhas de 19/12 e 20/12, no lugar do "a / b" de 15/12: o valor continua número e cada gasometria fica com o seu A ou V. "Coletas" conta o horário uma vez (decisão do Claude, Tarefa 11).
48. A DIH da planilha é a mais antiga entre `internado_em` e `admitido_na_uti_em`, porque o atendimento pode ser reaberto no meio da internação. O rótulo é "DIH:", sem "(censo)" nem "busca desde", que a leitura não tem (decisão do Claude, Tarefa 11).
49. `preparado_exames` só usa a leitura deste plantão e dos anteriores: refazer o de 15/12 com o de 20/12 já no banco trazia para a planilha coletas de dias depois (decisão do Claude, Tarefa 11).
50. No bloco CULTURAS a largura é fixa (o resultado não corre até a última coleta, que no leito 04 é a 132ª coluna) e a altura da linha é calculada pelo tamanho do texto, porque o Excel não ajusta a de célula mesclada. O Resumo fica sem zebra, como em 19/12 e 20/12, e sai em paisagem, como as outras abas (decisão do Claude, Tarefa 11).
51. Sem `consulta_de_exames_em`, a nota do Resumo é só "Data e hora = coleta."; coleta sem hora no laudo sai com "?" no lugar da hora (decisão do Claude, Tarefa 11).
52. A evolução sai sem fio, sem quebra de página e sem recuo, um leito depois do outro. É como estão as entregas de 19/12 e 20/12, e o commit `18d0642` (só no ramo `claude/compassionate-darwin-p2ohrr`) registra que foi pedido do dono em 19/12/2026, cobrado em 23/12/2026; `docs/formato-entrega.md` ainda diz "1 leito por página". O título e a segunda linha ficam presos ao começo do leito, para não sobrarem no pé da folha (decisão do Claude, Tarefa 12, a partir da conferência da 11b).
53. Os cuidados de enfermagem ficam fora da ficha: nenhuma das três fichas entregues os tem. Para voltarem, é tirar 'cuidado' da lista de excluídos de `documento_ficha_prescricao.sql`; o quadro CUIDADOS continua na seed e no modelo Word. O dono ainda não confirmou, e a regra dele é "a prescrição inteira" (decisão do Claude, Tarefa 12).
54. O "se necessário" da pele fica em PELE, não em SN, e OUTROS vem antes de PELE, como nas fichas entregues (decisão do Claude, Tarefa 12, a partir da conferência da 11b).
55. Linha do plano que acaba em ":" não ganha ";" nem ".": ela anuncia a linha seguinte. Vale na evolução e na admissão (decisão do Claude, Tarefa 12).
56. "Entrega anterior" é a última registrada do mesmo plantão: `bruto.textos_entregues` e `bruto.documentos_gerados` guardam só a última rodada de cada plantão. Alerta que saiu numa rodada e voltou depois é novo de novo; alerta com número diferente também (decisão do Claude, Tarefa 12).
57. `registrar-entrega` não tem `--saida`: o banco já sabe qual rodada saiu conferida. Rodada com código 3 ou 4 não entra em `documentos_gerados` e não pode ser registrada; carregar a leitura de novo, até pelo `buscar-laudos`, também pede um `gerar` novo antes de registrar (decisão do Claude, Tarefa 12).
58. `gerar` monta tudo numa pasta temporária e só copia para a pasta de saída no fim, tudo ou nada: rodada barrada ou interrompida não deixa arquivo pela metade (decisão do Claude, Tarefa 12).
59. A primeira linha da mensagem diz também a admissão ("… e a admissão do leito 03"), quando há, e a lista de arquivos inclui a planilha (decisão do Claude, Tarefa 12).
60. A largura das colunas da planilha continua comparada pelo número do Excel, não em pixels: a diferença de 8,5 para 8,43 já está aceita com motivo, e trocar a régua do comparador mudaria a lista de aceitas (decisão do Claude, Tarefa 12).
61. A evolução de 20/12 é comparada inteira no pytest, e não só vitais, balanço e exames: o que o médico reescreveu já está nas aceitas da 11b, e assim uma mudança no resto do texto também reprova (decisão do Claude, Tarefa 14b).
62. O teste que tenta gravar em `outputs/` usa uma cópia da entrega: se a trava quebrar, quem ganha arquivo é a cópia (decisão do Claude, Tarefa 14b).
63. `test_historico_de_exames_junta_os_plantoes` confere todos os leitos de 20/12, não só o 04, e repete a conta com uma cópia da leitura de 20/12 sem os exames do leito 04. A leitura de 20/12 já traz o histórico inteiro dele, então só a contagem não provaria que os plantões se juntam (decisão do Claude, Tarefa 14b).
64. `test_recarregar_o_plantao_substitui_a_leitura` tem um passo a mais: antes de tirar o leito 09 inteiro, esvazia só o arquivo das linhas extras do balanço. Sem o paciente, a junção esconde qualquer linha velha, e o teste passava mesmo com o filtro da última carga quebrado (decisão do Claude, Tarefa 14b).
65. O contrato do dlt continua `columns: freeze`, e os modelos Pydantic levam `dlt_config = {"is_authoritative_model": True}`: campo novo do modelo vira coluna no banco que já existe, e campo que o modelo não tem continua recusado, o que `columns: evolve` afrouxaria. O campo novo tem de ser opcional (`| None`), porque as linhas antigas não o têm. A documentação do dlt marca o recurso como em desenvolvimento (decisão do Claude, onda 15).
66. Linha repetida é barrada pelo `unique` do dbt, com a mensagem do erro como expressão. A chave do balanço usa o item sem acento, minúsculo e com espaço simples; duas colunas com o mesmo nome na folha precisam de nomes diferentes na leitura. O leito sem paciente é um teste singular sobre o esquema bruto, porque os modelos `preparado_*` já não mostram a linha órfã (decisão do Claude, onda 15).
67. Dois plantões são do mesmo paciente quando têm atendimento ou prontuário em comum. Leitura feita com outro atendimento só conta a partir da entrada nesta internação, para um prontuário antigo não trazer exames de uma internação anterior. Só o nome igual não junta: vira aviso (decisão do Claude, onda 15).
68. Pendência de plantão anterior continua na planilha até alguém reler aquele laudo ou aquela coleta. Cultura de plantão anterior só sai quando o mesmo exame é relido: na dúvida, aparece duas vezes em vez de sumir (decisão do Claude, onda 15).
69. Os avisos de identificação são do grupo que o Claude resolve na leitura e não vão ao Conferir do médico. Além dos dois pedidos, há o do mesmo número com outro nome, que é o erro oposto: juntar os exames de duas pessoas (decisão do Claude, onda 15).
70. As datas da leitura continuam texto, com um validador que recusa a que não existe: o tipo `datetime` mudaria a coluna no banco e o texto como está no laudo. O sinal de menos só é aceito no BH do rodapé. Atendimento e prontuário só aceitam algarismo, para um "?" não juntar dois pacientes (decisão do Claude, onda 15).
71. O teste do histórico (decisão 63) passa a carregar cada plantão só com as coletas que o anterior não trazia, no lugar de tirar os exames do leito 04, e confere também culturas e pendentes. O leito 13 de 15/12, com outro atendimento, prova a ligação pelo prontuário (decisão do Claude, onda 15).
72. Buraco na folha é um trecho sem nada escrito tão longo quanto o menor período de `degraus_do_kdigo` (6 h): não é limiar novo, é o tempo em que o débito já define KDIGO. Com buraco no balanço, o título traz os trechos, o débito e o KDIGO não saem e o médico é avisado. O débito também não é dividido pelas horas anotadas, porque a diurese do buraco pode estar somada na célula seguinte. Nos vitais, muda só o título, e a hora que falta é aviso para reler (decisão do Claude, onda 15).
73. De cada coleta sai uma amostra só, também na série de 72 h. Entre duas na mesma hora, vale a que tem o exame principal (pH na gasometria, LEUCO no hemograma), depois a de liberação mais recente, depois a primeira (decisão do Claude, onda 15).
74. Lado do balanço com célula ilegível e nenhum volume que se leia não vale zero: o BH sai "?" nos documentos e vai ao Conferir. Se ao menos um volume se lê, a soma sai, com o aviso de que pode estar subestimada, como antes. O aviso de nenhuma perda, simétrico ao de nenhum ganho, não foi pedido (decisão do Claude, onda 15).
75. A leitura traz toda célula escrita, e o banco corta o que é de depois de `folha_escaneada_em`. O campo é por leito, porque a folha de uma admissão tardia é escaneada em outra hora. A célula da hora em que a folha foi escaneada ainda conta. Sinal vital não é cortado: aferição não se anota adiantada. O teste de célula repetida e o de faixa olham todas as células, também as cortadas (decisão do Claude, onda 15).
76. `prescricao_fora_da_ficha`, `impressao_diverge_do_balanco` e `glicemia_ilegivel_sem_alerta` são do grupo que o Claude resolve, fora do Conferir: o médico não tem como responder nenhum dos três (decisão do Claude, onda 15).
77. Droga que corre na folha sem diluição prescrita sai nas infusões da evolução e da ficha com a vazão e "sem diluição", e é alerta (decisão do Claude orquestrador, onda 15). Vazão toda ilegível sai "? ml/h" (do executor, também Claude). Na v4 da evolução de 15/12, editada à mão, a linha da milrinone não existe: fica para o dono confirmar.
78. Quem foi admitido na UTI no dia em que a folha começa, ou depois, não gera "faltou o começo do diurno": as horas de antes não existem. O título continua com a janela real (decisão do Claude, onda 15).
79. O alerta traz o nome escrito na prescrição; na bomba, o da ficha (a marca, ou o genérico). O genérico só aparece entre parênteses quando o mesmo remédio está com dois nomes, para se ver por que são o mesmo (decisão do Claude, onda 15).
80. O arredondamento é o `round` do DuckDB sobre decimal, a junção de textos é `concat_ws` e a hora do site é `timezone('America/Sao_Paulo', ...)`. Nos três plantões a saída não mudou. A hora do site só muda em data com horário de verão, até fevereiro de 2019 (decisão do Claude, onda 15).
81. A skill da folha não manda mais o leitor aplicar limiar: aponta para as seeds. Quatro critérios que ela trazia não estão em seed nenhuma e saíram dela: PAM ≤ 55 em uma aferição, PAM < 65 em três, BH acima de +1000 com diurese baixa e Dx > 250 repetida. Vinham da skill antiga, não de uma regra escrita pelo dono (decisão do Claude, onda 15).
82. O erro do Pydantic sai em português pelo pydantic-i18n 0.4.5, com a linha contada a partir de 1. A biblioteca só procura a tradução: as frases, em `modelos_texto/erros_da_leitura/pt_BR.json`, são do Claude, porque nenhuma biblioteca achada as traz prontas para o Pydantic 2 (pydantic-translations só aceita o 1). A última versão é de 09/2024 e o último commit de 06/2025; funciona com o Pydantic 2.14.4. O erro de JSON usa `{1}` e `{2}`, que o README não documenta, para deixar de fora a causa em inglês (decisão do Claude, onda 15).
83. O que reprova os documentos já gravados é o modelo `documento_conferencia`, no lugar do teste `erro_formato_dos_documentos`: teste que reprova pula o que vem depois dele, e a mensagem precisa trazer o erro. As folhas de cada leito entram em `bruto.folhas_da_ficha`, e `documento_mensagem` passa a rodar depois de gerar. O aviso "Não entregar ainda" sai em negrito, como os outros títulos. Com os dois erros, continua valendo o código 3 (decisão do Claude, onda 15).
84. `laudos.json` é a cópia de `documento_laudos_para_ler`, trocada inteira a cada busca: laudo já lido sai da lista, e cada linha ganhou o leito e a coleta. Antes o arquivo só crescia (decisão do Claude, onda 15).
85. Paciente sem nome completo ou sem data de internação é barrado antes da busca por um teste do dbt, com o leito na frase, e não mais por um modelo Pydantic em `buscar_laudos_no_site.py`. O teste não roda no `gerar` (decisão do Claude, onda 15).
86. O dbt roda com `--log-level none` e `--log-level-file debug`, e não com `--quiet`, que ainda mostraria cada falha em inglês: a mensagem da regra já sai em português, e o registro inteiro fica em `regras_em_sql/logs/` (decisão do Claude, onda 15).
87. Token recusado é reconhecido pelo texto do erro do MotherDuck ("authenticat"); outra falha de conexão sai com o texto original dentro da frase. Site de exames fora do ar ou sessão encerrada também sai com código 2, o que não foi pedido (decisão do Claude, onda 15).
88. PASTA tem de existir em todos os comandos, também em `formulario`, que antes a criava; o CI cria a dele. O ruff usa 120 colunas, a largura que o código já tinha (decisão do Claude, onda 15).
89. A segunda leitura das folhas de controle entra pelo dlt, em tabelas próprias (`bruto.segunda_leitura_*`), com os mesmos modelos Pydantic, e um teste do dbt barra o `gerar` enquanto houver valor diferente. Quem errou é corrigido, primeira ou segunda; o que cada um tinha lido fica anotado em `conferencia-da-leitura.md`. Cobre só os quatro arquivos da folha; prescrição e laudo ficam fora (decisão do Claude, onda 15).
90. Leito sem segunda leitura não barra: sai o aviso `folha_sem_segunda_leitura`, do grupo do Claude, porque há sessão sem ferramenta de agente. Nesse caso a mensagem ao médico leva uma linha, fora do Conferir, e a skill proíbe copiar a primeira leitura para a pasta da segunda (decisão do Claude, onda 15).
91. `rodape_diverge` é um item por leito, com todos os totais, e tem lugar garantido entre os 5 do Conferir, porque a regra do dono manda a divergência para lá. O leitor escreve até 3 itens por leito: o 3 é do Claude, para sobrar lugar aos avisos do banco. Ponto final de item some na junção (decisão do Claude, onda 15).
92. `exames_ate`, quando ninguém diz a hora: a da busca dos exames no plantão em andamento, a do último escaneamento da folha no plantão passado. Evacuação só com traço ou em branco é "ausente" e não vira célula 0, como nas três leituras de prova (decisão do Claude, onda 15).
93. Bomba com vazão na folha está em uso, mesmo prescrita ACM. Droga ditada e fora do papel entra na ficha com a fonte `ditado` ou `anotacao` e só com o que ele disse; em bomba e sem diluição, vai em `prescricao` com "a iniciar" (decisão do Claude, onda 15).
94. Regra que o dono não escreveu não foi inventada: peso ou altura em conflito é gravado `?`, com os dois valores no Conferir; risco e caixinha na ficha anotada vão ao Conferir como pergunta. O que é impresso na ficha anotada não é fonte. As três perguntas estão em `docs/PENDENTE.md` (decisão do Claude, onda 15).
95. Os avisos saíram de `rodar-plantao/SKILL.md` para `references/avisos-do-gerar.md`, que só se abre depois do `gerar`. A skill da admissão ficou sem exemplo preenchido, e os casos do BRIEFING e do DECISOES perderam leito e data, mas não a conta (decisão do Claude, onda 15).
96. O `CLAUDE.md` não foi editado: as quatro frases que citam peças antigas estão em `docs/PENDENTE.md`, com o texto pronto, para o dono trocar (decisão do Claude, onda 15).
97. A aferição fora da hora cheia tem o campo `minuto` (0 a 59, vazio na hora cheia), na chave do `unique` e na comparação das duas leituras. Entra no Máx - Mín e nas flags como qualquer outra; na janela conta a hora cheia. Aceita qualquer minuto, e não só o 30, porque a pressão pode ser anotada de 15 em 15 (decisão do Claude, onda 16).
98. O volume em litros na Impressão é comparado em ml, com a folga da casa que o texto usa: "1,2 L" vale de 1.150 a 1.250 ml. "2 L/min" é fluxo de cateter e não conta (decisão do Claude, onda 16).
99. Sem a data da internação e sem a da UTI, a leitura feita com outro número de atendimento não entra no histórico: melhor série curta do que exame de outra internação. O que fica de fora, por isso ou por ser de antes da entrada, sai contado em `historico_de_outro_atendimento`, do grupo do Claude (decisão do Claude, onda 16).
100. Duas colunas da mesma droga na folha: o leitor preenche `coluna`, e a dose sai da soma das vazões da mesma hora. Uma ilegível deixa a hora ilegível. Como a troca de bolsa também aparece em duas colunas, sai o aviso `bomba_em_duas_colunas`, do grupo do Claude (decisão do Claude, onda 16).
101. A segunda leitura cobre também `exames_de_laboratorio`, para o laudo escaneado. Compara só o valor, e só dos laudos que a segunda leu; cultura, pendente e unidade ficam para o olho. Substitui, para os exames, a última frase da 89 (decisão do Claude, onda 16).
102. Dois valores para o mesmo exame, coleta e amostra na mesma leitura barram, mesmo com liberações diferentes: o banco não sabe se é outra amostra (`amostra` 2) ou laudo retificado. Entre plantões continua valendo a liberação mais recente (decisão do Claude, onda 16).
103. Entre plantões, sem a liberação, vence a leitura do plantão mais recente, e a hora da carga só desempata no mesmo plantão. A coleta só com a data sai quando há, no mesmo dia, o mesmo exame com o mesmo valor e a hora; com valor diferente, ficam as duas (decisão do Claude, onda 16).
104. Pedido pendente sem identificador só sai se um plantão seguinte listar a mesma coleta entre os pendentes ou trouxer o resultado de todos os exames dele. O nome é comparado inteiro no analito; no painel (hemograma, gasometria, urina I) e na cultura, um nome dentro do outro basta. Nome que o site abrevia de outro jeito deixa o pedido na lista até ser relido (decisão do Claude, onda 16).
105. `balanco_depois_do_escaneamento` tem lugar garantido no Conferir, junto de `rodape_diverge`, porque muda o BH. O texto diz "das 22 h em diante", para combinar com o título "balanço 07 - 22 h": a célula das 21 h vai até as 22 h. A janela e o débito não mudaram (decisão do Claude, onda 16).
106. A glicemia ilegível de leito que já tem alerta de glicemia não vai ao Conferir: vira `glicemia_ilegivel_com_alerta`, do grupo do Claude, porque o alerta pode ser de outra hora (decisão do Claude, onda 16; substituída pela 113).
107. A dose ou a vazão de bomba citada com número e unidade na Impressão, no Plano e nas pendências é comparada com a última da folha: tem de ser a mesma nas casas do texto, e o arredondamento não pode mudar mais de 10% ("0,6" por 0,58 passa; "0,1" por 0,07, não). A tolerância e a lista de apelidos são do Claude. Limite com "<" ou ">", meta, condição ("se nora…") e ordem de mudar a dose não são comparados. Nos 3 plantões reais, 8 citações: 2 divergências que existem no texto e nenhum aviso falso (decisão do Claude, onda 16; a tolerância vale, e o resto foi substituído pela 122).
108. A pasta e o PDF que não existem são conferidos por `callback` do Typer, porque a mensagem do `exists=True` sai em inglês (decisão do Claude, onda 16).
109. A dose citada é procurada pelo número com unidade, e não mais pelo nome da droga: acha primeiro toda dose por tempo do texto e depois a droga dela, antes ou depois ("9,2 mcg/kg/min de nora"). As grafias da unidade estão na seed `grafias_das_unidades`, e o decimal vale com ponto. A dose que não dá para comparar (sem unidade, unidade que não é a da folha, droga fora das bombas do leito, droga que não se reconhece) vira o aviso `dose_citada_sem_comparacao`, do grupo do Claude. Não se converte unidade: "mcg/min" contra "mcg/kg/min" avisa. Quantulum3 e Pint foram vistos no Context7: o primeiro lê unidade em texto livre só em inglês, o segundo só converte a expressão já isolada; ficaram as expressões regulares do DuckDB e a seed (decisão do Claude, onda 17; substituída pela 122).
110. Ponto seguido de 3 algarismos só é milhar se o número não começa por zero: "0.125" é decimal. Na Impressão, volume em litros com ponto é sempre decimal ("1.250 L" = 1.250 ml), porque ninguém tem mil litros de balanço (decisão do Claude, onda 17).
111. A segunda leitura do laudo escaneado cobre valor e unidade dos exames, culturas e exames pendentes, e barra o `gerar` como as outras. Da cultura contam palavras, números e sinais; dos pendentes, a lista de exames, em qualquer ordem. O que uma leitura trouxe e a outra não também diverge. Substitui o fim da 101 (decisão do Claude, onda 17).
112. Laudo sem texto e sem linha na segunda leitura não barra: sai `laudo_sem_segunda_leitura`, do grupo do Claude, pelo mesmo motivo da 90. Foto de laudo conta como escaneado. O PDF de laudo fora de `inputs/laudos/` não é lido pelo banco e sai em `laudo_fora_da_pasta` (decisão do Claude, onda 17).
113. A glicemia ilegível só sai do Conferir se um alerta do leito cita a glicemia da mesma hora, na mesma frase ("21 h", "21:00", "13h30", "13 e 21 h"). Alerta de outra hora, ou sem hora, não a tira. Substitui a 106 (decisão do Claude, onda 17; as formas da hora estão na 125).
114. Todo número até 60 letras depois do nome de uma droga em bomba, ou em "9,9 de nora", é classificado, e a dúvida vira aviso. Compara-se o que se liga à droga e tem a unidade da folha. Sai em `dose_citada_sem_comparacao` o número solto ("Nora 9,9 em desmame"), a unidade incompleta ("9,9 mcg"), "para" sem verbo no passado ("desmame para 9,9"), a vazão com palavra desconhecida no meio e a dose com outro nome no meio; um aviso por menção da droga. Ficam em silêncio, como na onda 17, limite, meta, ordem de mudar a dose e valor de outro dia, e também o número que se reconhece como outra coisa (PAM, exame, diurese, dieta, soro, outro remédio, data, tempo, contagem, diluição, dose avulsa): sem isso, cada PAM ao lado da droga daria aviso. As palavras estão na seed `palavras_da_dose_citada`, somadas a `sinais_vitais`, `analitos`, `farmacos` e às perdas de `itens_do_balanco`; a que falta vira aviso, não silêncio. O medspaCy, visto no Context7, não tem regras em português; ficaram o RE2 do DuckDB e a seed (decisão do Claude, onda 18; substituída pela 122).
115. "NA" e "NE" só são noradrenalina em maiúsculas, coladas ao número ou logo depois da dose ("9,9 mcg/kg/min de NA"), e com unidade de droga vasoativa da seed `drogas_em_bomba` (mcg/kg/min, mcg/min, UI/min). Em ml/h, sem unidade ou em "NA DOSE DE", não são. Vazão em ml/h só é da droga se entre as duas houver só palavras de ligação ou o soro em que ela está diluída ("diluída em SF a 99 ml/h"); em "nora com SF 100 ml/h" não dá para saber, e avisa. Substitui essa parte da 109 (decisão do Claude, onda 18; substituída pela 122).
116. Para tirar o Dx ilegível do Conferir, o alerta precisa trazer hora de relógio: "às", "das" ou "da" antes da hora ("às 21 h", "das 13 e 21 h"), ou hora com minuto ("21:00", "13h30"). "A cada 2 h", "há 2 h", "em 2 h", "após 2h30", "2/2 h" e "Dx 2 h", sem o "às", não contam: na dúvida, o Dx fica no Conferir. Restringe a 113 (decisão do Claude, onda 18; substituída pela 125).
117. O laudo em PDF conta como escaneado quando nenhuma página chega a 100 letras e números: a marca d'água do aplicativo de escanear não é texto do laudo. O 100 é do Claude: uma marca com nome, data e página tem menos, e o cabeçalho de um laudo tem mais. Nenhum dos 3 plantões tem PDF de laudo para conferir o limite (decisão do Claude, onda 18).
118. Cultura sem a data da liberação sai na planilha com essa célula vazia, como "Primeira" e "Última" no resumo, porque o campo é opcional na leitura (decisão do Claude, onda 18).
119. Na Impressão, "DU" e "débito urinário" valem como a diurese, e "ml/kg/hr" como "ml/kg/h". Volume por hora ("DU 100 ml/h") não se compara: não é o volume da janela nem o débito por quilo (decisão do Claude, onda 18; substituída pela 126).
120. Número de exemplo em comentário, documento ou teste é inventado, nunca copiado da leitura. Saiu o BH real que estava na 110 e em `regras_medidas_da_impressao`; por precaução saíram também três números de milhar que coincidiam com valores das leituras (decisão do Claude, onda 18).
121. A `leitura-v2/` dos 3 plantões subiu ao OneDrive na onda 17 por decisão do Claude, sem aval do dono. Só acrescentou arquivos; desfaz-se apagando as três subpastas (decisão do Claude, onda 17, registrada na 18).
122. A dose citada não é mais classificada por palavra. Três conferências seguidas acharam frase que escapava, e o classificador (357 linhas de SQL e 361 palavras escritas à mão) feria a regra 1 do dono, a da peça pronta. Fica uma regra curta: para cada droga em bomba da folha do leito, na frase que a cita (até o ponto, o ponto e vírgula ou a quebra de linha), o número com a unidade da folha é comparado com a última dose e, se não bate, sai em `dose_citada_diverge`; qualquer outro número na frase sai em `dose_citada_sem_comparacao`, com a frase e a dose da folha. Nenhuma palavra cala (meta, PAM, alvo, limite, volume, outra droga): o ruído é aceito, porque o aviso não vai ao Conferir. A vazão em ml/h não é mais comparada. NA e NE saem dos apelidos, e a seed `palavras_da_dose_citada` foi apagada. Substitui a 109, a 114 e a 115, e a 107 menos a tolerância (decisão do Claude, onda 19; o ponto que acaba a frase está na 129).
123. Na frase com duas drogas em bomba, o número é da droga citada mais perto antes dele. A dose com unidade que vem antes das duas ("9,9 mcg/kg/min de nora e 9 mg/h de morfina") não tem dono certo e deixa as duas sem comparação; a droga que ficou sem número dela também sai sem comparação. Se a mesma frase traz a dose da folha e outra dose da mesma droga na mesma unidade ("9 mg/h => 7 mg/h"), não se sabe qual é a de agora, e ela sai sem comparação. A faixa ("0,45-0,71") bate como na decisão 107 (decisão do Claude, onda 19; a faixa está na 130, e o número antes das duas drogas, na 131).
124. O que a regra da 122 não vê, por definição: droga que não está nas bombas da folha do leito, que antes avisava, e dose escrita em outra frase ("Mantenho nora. Atual 9,9 mcg/kg/min"). Limite com a unidade da folha ("nora > 9,9 mcg/kg/min") sai em `dose_citada_diverge`, porque nem o sinal nem a palavra contam (decisão do Claude, onda 19).
125. Tiram o Dx ilegível do Conferir só a hora depois de "às", com crase; a hora depois de "das" ou "da" junto da palavra glicemia, dextro, Dx ou HGT ("glicemia das 21 h", "Dx 35 das 9 e 21 h"); e a hora com minuto ("21:00", "13h30") nesses lugares, no começo da frase, depois de vírgula, de dois-pontos ou de data, ou entre parênteses. "As 21 h" sem crase, "durante as 2 h", "ao longo das 2 h" e "há quase 2h00" não tiram: na dúvida, o Dx fica no Conferir. Substitui a 116 (decisão do Claude, onda 19).
126. Na Impressão, "DU" e "débito urinário" valem como a diurese, e "ml/kg/hr" como "ml/kg/h", também colado ao número ("9,75ml/kg/hr"). Volume por hora ou por quilo ("DU 100 ml/h", "5 ml/kg") não se compara: não é o volume da janela. Substitui a 119 (decisão do Claude, onda 19).
127. Os números de exemplo dos arquivos escritos no ramo foram comparados com as leituras e as contas dos 3 plantões, e os que coincidiam com valor de mesmo rótulo foram trocados por fictícios, como manda a 120. Ficaram os que são padrão e não de um paciente (enoxaparina 40 mg, pantoprazol 40 mg, SF 0,9%, glicose 50%, Glasgow 15) e os textos anteriores a esses plantões (decisão do Claude, onda 19).
128. O teste da recarga do plantão parte de uma cópia da primeira geração que os outros testes já fizeram, em vez de gerar o mesmo plantão de novo. O que ele prova é igual (decisão do Claude, onda 19).
129. Na dose citada, o ponto só acaba a frase quando vem antes de letra maiúscula ou no fim da linha. Antes de minúscula, número, parêntese ou sinal, é ponto de abreviatura ("Nora aprox. 0,5 mcg/kg/min", "Noradr. 0,5", "aprox. ~0,5"), e a frase continua. Frases de verdade que recomeçam em minúscula ou em número ficam juntas, e o número da segunda conta para a droga da primeira: é o preço de não calar a dose (decisão do Claude, onda 20).
130. Faixa é só entre dois números sem letra colada no primeiro: em "D2 a 7 mg/h" vale o 7, e em "nora0,5-0,9" o nome da droga não conta como letra colada. Na faixa, bate também quando a última dose da folha é uma das pontas. A faixa que contém a última dose e não bate, em qualquer sentido ("12 a 5 mg/h" com a folha em 7), sai sem comparação, e só diverge a que deixa a última de fora (decisão do Claude, onda 20).
131. Na frase com duas drogas em bomba, qualquer número antes da primeira, com unidade ou sem ("9,9 de propofol e 0,9 mcg/kg/min de nora"), deixa as duas sem comparação. O preço é um aviso a mais em "PAM 65 com nora … e vaso …" (decisão do Claude, onda 20).
132. O decimal que começa pela vírgula ou pelo ponto ganha o zero depois de espaço, parêntese, dois-pontos, barra, hífen, mais, til e sinal de comparação (" ,9", "(.9", "0,5-,9"). Colado à letra ("nora,9"), não: a vírgula pode ser da frase. Vale também para os volumes da Impressão e para as culturas, que usam a mesma macro (decisão do Claude, onda 20).
133. O que a regra da dose citada continua sem acertar. Fica muda: abreviatura seguida de maiúscula ("NORADR. MÁX. 0,5 MCG/KG/MIN"); abreviatura da droga que não está em `apelidos_das_bombas` ("Vasop."); e "aumentada de 0,9 a 1,5 mcg/kg/min" com a folha em 0,9, porque a ponta da faixa bate (130). Diverge com a dose certa: a droga citada antes, sem dose dela, em "nora mantida e 33 mcg/kg/min de propofol", se as duas têm a mesma unidade, porque o número é da droga mais perto antes dele (123); e o decimal partido por espaço ("0, 9 mcg/kg/min"). Nenhum desses casos apareceu nos 3 plantões (decisão do Claude, onda 20).
