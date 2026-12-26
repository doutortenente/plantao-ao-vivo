# Reescrita do plantao-ao-vivo com peças prontas: plano e andamento

> Arquivo de retomada. A sessão que continuar lê isto primeiro. Ramo: `claude/epic-cannon-qm7c6m`.
> Pedido do dono (26/12/2026): repositório refeito por inteiro com peças prontas; testes nos plantões reais do
> OneDrive (pelo Composio) comparando com o que ele entregou; nomes que dizem o que a coisa faz; PR em rascunho;
> fora do repositório: plantão, documento gerado, `extracao-web` e todo exemplo inventado; SASI só leitura.

## Andamento

- [x] 1. Levantamento do repositório e do OneDrive (26/12, 7 leitores). Resumo na seção "Levantamento".
- [x] 2. Peça pronta de cada parte conferida no Context7 (seção "Peças prontas") e plantão vigente baixado em
      `/home/user/plantoes-reais/19-12-26-uti2-not/` (19 arquivos, tamanhos conferidos; fora do git).
- [x] 3. Plano de construção (seção "Plano").
- [ ] 4. Construção parte por parte (teste antes, commit quando passa). Marcar cada parte na seção "Plano".
- [ ] 5. Revisão, PR em rascunho, relatório.

## Levantamento (fatos conferidos em 26/12/2026)

### Repositório hoje

- 113 arquivos. `python3 -m pytest -q`: 418 passam, 1 pulado (sem rclone). Nenhum teste usa plantão real; todos
  usam `gerador/exemplo/plantao-exemplo.json` (leito 99 inventado) ou dado feito no teste.
- Ambiente daqui: Python 3.13, LibreOffice 24.2.7, poppler, node; sem rclone. CI: unittest, Python 3.12,
  ubuntu-24.04.
- `gerador/` (12 .py): `gerar_docx.py` (evolução, python-docx + XML), `ficha_cola.py` (771 linhas: regra clínica +
  ~200 linhas de XML OOXML à mão + laço de ajuste a 1 folha), `validar.py` (483 linhas de if/isinstance/regex),
  `conferir.py` (fonte, cor, texto proibido, páginas por pdfinfo), `entrega.py` (orquestra, mensagem.md, histórico),
  `gerar_admissao.py`, `labs_72h.py`, `preparar.py`, `evolucao_anterior.py`, `office.py`, `estilo.py`, `motor.py`
  (fachada com sys.path).
- O motor clínico mora em `skills/sasi-ingest-export/scripts/`: `build_passagem.py` (1092 linhas: vitais Máx - Mín
  com flags, balanço = soma das células, conferência do rodapé, débito urinário e KDIGO, TRS, ClCr, peso predito e
  VC, bombas, janela real, dias de ATB D0 e de UTI D1, texto da evolução), `checagens.py` (alergia, TEV,
  duplicidade, suspenso ainda prescrito, ACM), `bic.py` (15 drogas, doses, tetos), `peso.py`, `labs.py`.
- Exames: três leitores do mesmo laudo PDF (`labs.py` em Python; `n8n/exames/ler_laudo.js`; o mesmo JS na aba do
  navegador com pdf.js) e o JS copiado dentro do fluxo n8n exportado.
- `sync/plantao_sync.py`: 428 linhas em volta do rclone.
- `extracao-web/`: página HTML que refaz as contas do motor; dependem dela `tests/test_pagina.py`,
  `tests/pagina/`, `tests/test_doutrina.py`. Sai do repositório.
- Dado real versionado hoje (tem de sair): `skills/controles-vitais-janela/references/amostras/` (3 .md com nome de
  paciente), nomes e valores em `tests/test_peso_integracao.py`, `tests/test_bic.py`, `tests/exames_n8n.test.js`.
- Inventado versionado (tem de sair): `gerador/exemplo/`, `tests/fixtures/`, DEMO em `build_passagem.py`,
  `skills/sasi-ingest-export/assets/payload-example.json`.
- Docs vencidos: `PROJECT_ANATOMY.md`, `docs/PENDENTE.md` (PR #21 e #22 já entraram), `docs/PLANO-N8N.md`,
  `README.md` ("7 blocos"), `skills/controles-vitais-janela` (usa "->", "Terapias vigentes", IBP em TGI),
  `docs/agents/domain.md` (cita CONTEXT.md e docs/adr que não existem).
- Banco SASI: é Supabase; nenhum .py do repositório toca nele; só instrução ao LLM (MCP). Não foi acessado.

### Contrato do JSON do plantão (regra clínica, manter os nomes)

- `meta{unidade, data dd/mm/aaaa, turno, data_prescricao, janela?, horas_balanco?, recorte?}` + `leitos[]`.
- leito: `leito, nome, iniciais, idade_sexo, dia_uti, admissao_uti, hd, alergia, dieta, sup_o2, peso_kg, altura_cm,
  dispositivos, evacuacao, plano_anterior[]`; `vitais{PAS,PAD,PAM,FC,FR,SpO2,TAX,Dx: {hora: valor|"?"} | lista |
  {max,min,flag}}`; `ganhos[]/perdas[]{nome, serie|ml}`; `conferencia_enfermagem{ganhos,perdas,diurese,bh}`;
  `outros_balanco[]`; `infusoes_continuas[]{droga, ampolas, diluente_ml|volume_final_ml, ml_h, mg_por_ampola,
  ml_por_ampola}`; listas de texto `laboratorio, terapias, exame_fisico, evolucao, impressao, conduta, alertas,
  avisos`; `ficha{janela_controles, janela_balanco, infusoes[[rótulo,[itens]]], sistemas[[rótulo,[itens]]],
  vigiar[], exames[], lab_titulo, lab[], hd?, alergia?, disp?, lado_direito?, denso?}`.

### Regras clínicas que os testes atuais fixam (a reescrita tem de continuar cumprindo)

Estão em `CLAUDE.md`, `docs/BRIEFING.md`, `docs/formato-entrega.md` e nos 30 `tests/test_*.py`. As principais:
limiares das flags (PAS<90, PAD<50, PAM<65, FC>100, FR>20, SpO2<92, TAX<35,5 e >37,8, Dx>180 e <70); balanço = soma
das células, rodapé só confere; janela real; gaso só 7 itens com data e hora; ATB D0, UTI D1; ficha 1 folha por
leito, prescrição inteira, IBP em PROFILAXIA, ACM na coluna 3; Times New Roman 10, sem cor; códigos de saída
0/2/3/4; arquivo refeito nunca sobrescreve; nomes `DD-MM-AA-utiN-<classe>-<turno>.docx`; admissão A4 margens
1,25/1,34/2,5 cm.

### OneDrive (pelo Composio, conta do dono, só leitura)

- `000_PLANTÂO_AO_VIVO/` tem 1 plantão: `19-12-26-uti2-not` (id `C8BC137115BEA61A!sfb79dc29eb374f379af962623a82ac1a`),
  com o noturno de 19/12 (`inputs/`, `outputs/`) e o diurno de 20/12 (`20-12-26-uti2-diurno/inputs|outputs`).
  18 arquivos, todos abertos.
- `Plantao-ao-vivo-historico/` (id `C8BC137115BEA61A!sb399a76d9c52430e935744c7cc58c417`): 19 plantões, 772 arquivos.
  Formato atual da evolução vale de 21/11 (v3) em diante: 21/11, 22/11, 28/11, 05/12, 12/12, 15/12.
- **Não existe em lugar nenhum o JSON de entrada do gerador.** Controles e prescrições são PDF escaneado sem texto
  ou foto: quem lê é o Claude, a cada plantão. Legível por máquina: evoluções anteriores (.docx), laudos de
  laboratório em PDF com texto (05/12 e 12/12), admissão escaneada com texto (parcial).
- Entregas do noturno 19/12: evolução .docx (A4, margens 1,8/1,8/2,0/2,0 cm, TNR 10, 4 leitos 02, 04, 06, 13, sem
  quebra de página manual), ficha-cola .pdf (4 páginas A4 paisagem, com texto; sem os 6 quadros de exame físico no
  texto da p.1), admissão leito 03 .docx (A4, 2,5/2,5/1,25/1,34), exames-internacao.xlsx (aba Resumo + 1 por leito).
- Entregas do diurno 20/12: ficha-cola .pdf (5 páginas), admissão leito 09 .docx, exames .xlsx; a evolução .docx foi
  muito editada por ele no Word (12 versões, Letter, formato longo): não serve de gabarito do gerador.
- `inputs/...evolucoes-anteriores.docx` do noturno foi sobrescrito depois (2 versões); a v1 é a entrada verdadeira.
- A planilha `exames-internacao.xlsx` é entregue em todo plantão, mas não há código no repositório que a gere.
- Receita Composio salva: `one-drive-ler-e-baixar-os-arquivos-de-um-plantao-000-plantao-ao-vivo-70bd11bf76dc`.

## Decisões já tomadas (Fable, 26/12)

1. Gabarito dos testes reais = plantão vigente (noturno 19/12 e diurno 20/12). O JSON de cada turno é lido dos
   escaneados por subagente com visão (é assim que o plantão funciona de verdade) e fica fora do git, em
   `/home/user/plantoes-reais/`. O teste roda o gerador nesse JSON e compara com o entregue.
2. Os nomes dos campos do JSON não mudam (é o contrato clínico); muda quem valida (biblioteca de schema).
3. O motor sai de dentro da skill do SASI e vira pacote Python instalável.

## Peças prontas (conferidas no Context7 em 26/12/2026)

| O que o repositório faz | Peça pronta | Sobra como código próprio |
|---|---|---|
| Contrato do JSON do plantão (tipo, obrigatório, faixa, campo desconhecido) | pydantic 2.14 (`model_validate`, `Field(ge, le)`, `extra="forbid"`, `model_json_schema`) | regras clínicas cruzadas (erro x aviso) em funções puras |
| Número brasileiro (ler e escrever) | Babel 2.19 (`parse_decimal(strict=True)`, `format_decimal`, locale pt_BR) | qual padrão cada exame usa; arredondar meio para cima na dose |
| Datas e fuso | stdlib `datetime` + `zoneinfo` | ano do "dd/mm", D0 do ATB, D1 da UTI |
| Linha de comando e pacote | Typer 0.30 + `pyproject.toml` com `uv_build`; `uv run plantao ...` | subcomandos e códigos de saída 0/2/3/4 |
| Word da evolução e da admissão | python-docx 1.2 sobre modelo .docx com estilos nomeados | ordem das seções, rótulos em negrito |
| Word da ficha-cola | docxtpl 0.20 (modelo .docx desenhado uma vez + Jinja2) | montar o contexto (ACM, SN, profilaxia), laço de 1 folha |
| .docx para PDF | LibreOffice (`soffice --headless --convert-to pdf`, em lote) | ~10 linhas de chamada |
| Contar página, extrair texto e virar imagem de PDF | pypdfium2 5.16 (+ Pillow) | nomes dos arquivos |
| Conferir o Word pronto | python-docx (estilos e runs) | listas aprovadas, texto proibido |
| Laudo de laboratório | pdf.js (`pdfjs-dist`, já usado) + um leitor JS só, nos 3 lugares (aba do Chrome, n8n, node) | regras do laudo (âncora na coleta, gaso, diálise) |
| Planilha exames-internacao.xlsx | XlsxWriter 3.3 | o que vai no Resumo e a ordem dos exames |
| Série de 72 h | stdlib (dict + sorted) | janela e rótulos |
| OneDrive (baixar material, subir entrega, arquivar) | conector Composio `one_drive`, descrito em skill | regra dele: 12 h quieta, nunca apagar, nunca sobrescrever |
| Leitura da folha escaneada | o próprio Claude lendo a imagem (nenhum OCR serve para manuscrito) | regra "ilegível = ?" |
| Testes | pytest 9.2 (marcador `real`, variável `PLANTOES_REAIS`) | comparação com o entregue |
| Lint e tipos | ruff 0.17 (inclui regra de import no lugar do lint AST próprio) + mypy | — |
| CI | `astral-sh/setup-uv` + `uv run --locked pytest`, ubuntu-24.04 | — |
| Diff entre versões | stdlib `difflib` | separar por leito |
| Drogas de infusão, marca -> genérico -> classe, Cockcroft-Gault, peso predito, KDIGO | não há pacote confiável (clincalc arredonda e usa outra fórmula) | regra clínica própria, em tabela de dados |

Descartados com motivo: PyMuPDF (AGPL e dependências pesadas), unoserver (exige servidor), Jinja2 para o texto da
evolução (quase toda linha é condicional), pandas (um dict resolve), rclone e script de sync (o conector cobre),
OCR (docling, tesseract: não leem manuscrito; Unstructured/Firecrawl mandariam dado de paciente a serviço novo),
leitor de laudo em Python (seria um 2º leitor: o JS é o calibrado em 227 laudos e roda nos 3 lugares).

## Plano

> Execução: subagentes (um por parte), teste antes do código, commit pelo agente de git quando o teste passa.
> Comando dos testes: `uv run pytest` (unitários) e `PLANTOES_REAIS=/home/user/plantoes-reais uv run pytest -m real`.

### Restrições globais

- Python >= 3.12. Pacote `plantao` em `src/plantao/`. Nomes em português que dizem o que a coisa faz.
- Os nomes dos campos do JSON do plantão não mudam.
- Nada de plantão real, documento gerado ou exemplo inventado em arquivo no git. Teste unitário usa valor mínimo
  escrito dentro do próprio teste; teste `real` lê `PLANTOES_REAIS` e pula com motivo se a pasta faltar.
- Nenhuma regra clínica muda de comportamento. Rede de segurança: nos JSON reais, o texto novo da evolução tem de
  ser igual ao do gerador antigo (`referencia-gerador-antigo/evolucoes.txt`, fora do git).
- Times New Roman 10, sem cor; ficha 1 folha por leito; códigos de saída 0 ok, 2 recusado, 3 não coube, 4 reprovado.
- SASI: só leitura. OneDrive: só leitura nesta sessão.
- Commit `tipo(escopo): o que mudou`; sem nome de modelo em nada que vá ao git.

### Árvore de destino

```
pyproject.toml, uv.lock
src/plantao/
  linha_de_comando.py            Typer: plantao gerar | validar | admissao | organizar-material | serie-72h | planilha-exames
  contrato_do_plantao.py         modelos pydantic: Plantao, Meta, Leito, Ficha, InfusaoContinua, ItemDeBalanco
  numeros_e_datas.py             Babel + datetime: ler_numero, escrever_numero, ler_data, hora_da_folha
  clinica/
    sinais_vitais.py             Máx - Mín, flags, limiares
    balanco_hidrico.py           classificar ganho/perda, soma das células, conferência do rodapé
    janela_da_folha.py           janela real de vitais e de balanço
    funcao_renal_e_peso.py       peso predito, VC, ClCr, débito urinário, KDIGO, TRS
    bombas_de_infusao.py         tabela de drogas, dose, teto, texto da linha
    dias_de_tratamento.py        ATB D0, UTI D1
    alertas_da_prescricao.py     alergia, TEV, duplicidade, suspenso ainda prescrito, ACM
    linhas_do_laboratorio.py     gaso só 7 itens, zeros, séries
    regras_do_plantao.py         regras cruzadas -> list[Achado(nivel, leito, texto)]
    calcular_leito.py            calcular_leito(leito, meta) -> LeitoCalculado; preparar_plantao(plantao)
  evolucao/
    texto_da_evolucao.py         secoes_do_leito(), texto_do_plantao()
    word_da_evolucao.py          gerar_word_da_evolucao(plantao, caminho)
  ficha_cola/
    contexto_da_ficha.py         contexto_do_leito() para o modelo
    word_da_ficha.py             gerar_word_da_ficha(plantao, caminho, ajuste)
    caber_em_uma_folha.py        ajustar_para_uma_folha(plantao) -> (ajuste, nao_coube)
  admissao/word_da_admissao.py   gerar_word_da_admissao(nota_txt, pasta)
  documentos/
    converter_para_pdf.py        converter_para_pdf(arquivos, pasta)
    paginas_do_pdf.py            contar_paginas, texto_das_paginas, paginas_em_imagem
    conferir_documentos.py       conferir_word(), conferir_entrega()
    formato_do_papel.py          constantes: fonte, tamanhos, margens
  material/
    organizar_material.py        pasta de entrada -> imagens, inventário
    ler_evolucao_anterior.py     .docx/.txt -> por leito: exame físico, plano, peso
  exames/
    serie_de_72h.py              painel JSON -> lab da ficha
    planilha_de_exames.py        painel JSON -> exames-internacao.xlsx
  entrega/
    gerar_entrega.py             orquestra: preparar, validar, gerar, conferir, histórico, código de saída
    mensagem_do_chat.py          rascunho do chat (alertas, Conferir, conduta)
  modelos/                       modelo-evolucao.docx, modelo-ficha-cola.docx, modelo-admissao.docx
exames-laboratorio/              JS: ler_laudo.js, montar_painel.js, buscar_no_site.js, ler_pasta_de_laudos.js (node +
                                 pdfjs-dist), montar_fluxo_n8n.js (gera o .json do n8n a partir da fonte única)
.claude/skills/                  gerar-evolucao-e-ficha, escrever-admissao-uti, transcrever-folha-de-controle,
                                 buscar-exames, arquivos-do-plantao-onedrive, gravar-no-sasi,
                                 calcular-hemodinamica-eco, interpretar-ecocardiograma
tests/                           unitários por módulo + tests/plantoes_reais/ (marcador real)
docs/                            texto-clinico.md (ex-BRIEFING), formato-dos-documentos.md, decisoes.md
```

Saem: `gerador/`, `skills/` (vai para `.claude/skills/`), `sync/`, `extracao-web/`, `n8n/`, `tests/fixtures/`,
`tests/pagina/`, `gerador/exemplo/`, `skills/controles-vitais-janela/references/amostras/`,
`PROJECT_ANATOMY.md`, `docs/PLANO-N8N.md`, `docs/PENDENTE.md` (o que ainda vale vai para o relatório do PR).

### Partes (marcar ao concluir; só marca quem viu o teste passar)

- [x] P0. JSON real dos 2 turnos lido dos escaneados + saída do gerador antigo guardada (fora do git):
      `/home/user/plantoes-reais/19-12-26-uti2-not/noturno-19-12/plantao.json` e `.../diurno-20-12/plantao.json`,
      cada um com `referencia-gerador-antigo/`. Vitais, balanço, bombas e prescrição vêm do escaneado; os textos
      que o médico dita (laboratório, exame físico, eventos, impressão, plano, HD, pendências) vêm do entregue.
- [x] P1. Esqueleto: `pyproject.toml` (uv_build, typer, pydantic, babel, python-docx, docxtpl, pypdfium2, pillow,
      xlsxwriter; dev: pytest, ruff, mypy, openpyxl), `src/plantao/__init__.py`, `tests/conftest.py` (fixture
      `plantoes_reais`), CI novo. Teste: `uv run pytest` roda e `uv run plantao --help` responde.
- [x] P2. `numeros_e_datas.py` e `contrato_do_plantao.py`. Teste real: os 2 JSON reais validam.
- [x] P3. `clinica/*` + `evolucao/texto_da_evolucao.py`. Testes: os dos `tests/test_{motor,janela,dias,bic,peso,
      peso_integracao,checagens,evolucao_formato,evolucao_compacta,labs}.py` portados (sem arquivo de exemplo) +
      real: texto igual ao do gerador antigo nos 2 turnos.
- [x] P4. `clinica/regras_do_plantao.py` (ex-validar). Testes de `test_validar.py`, `test_ficha_agua.py` portados.
- [x] P5. `documentos/*`. Teste real: páginas e texto dos PDF entregues; conferência do Word entregue.
- [x] P6. `evolucao/word_da_evolucao.py` + modelo. Teste real: texto por leito igual ao entregue do noturno 19/12;
      margens 1,8/1,8/2,0/2,0; TNR 10.
- [x] P7. `ficha_cola/*` + modelo. Teste real: texto de cada página igual ao da ficha entregue (noturno e diurno);
      1 folha por leito.
- [x] P8. `admissao/word_da_admissao.py` + modelo. Teste real: admissões dos leitos 03 e 09.
- [x] P9. `entrega/*` + `linha_de_comando.py`. Teste real: `plantao gerar` nos 2 turnos sai 0 e gera os arquivos.
- [x] P10. `material/*`. Teste real: `evolucoes-anteriores.v1.docx` e as páginas dos escaneados.
- [x] P11. `exames-laboratorio/` (um leitor JS, fluxo n8n gerado) + `exames/serie_de_72h.py` +
      `exames/planilha_de_exames.py`. Teste real: planilha entregue relida e regerada célula a célula.
- [x] P12. Skills em `.claude/skills/` com nomes novos; skill do OneDrive pelo Composio; apagar o que sai; docs e
      `CLAUDE.md` com os caminhos novos.
- [ ] P13. Revisão (código limpo, testes de borda), verificação final, PR em rascunho.

### Pontos de atenção da revisão

1. JSON com chave extra que hoje é aceita passa a ser recusado (`extra="forbid"`): rodar nos reais antes.
2. Número em texto com ponto decimal ("66.5") hoje é aceito; decidir no contrato e testar.
3. Word pode partir a marca Jinja do modelo da ficha ao ser editado: teste de render pega.
4. A medida de 1 folha é do LibreOffice (sem Times New Roman aqui, sai Liberation Serif): o Word dele pode quebrar
   diferente. Não conferido no Word.
5. Erro de uso do Typer também sai com código 2, igual a "recusado".

## Diário

- 26/12, P0-P2 concluídas e verificadas (commits 8fbfc52 e f4da805, já no remoto). `uv run pytest`: 155 passam;
  `PLANTOES_REAIS=/home/user/plantoes-reais uv run pytest -m real`: 2 passam; antigos: 418 passam.
- Os testes novos moram em `tests_novos/` até os antigos serem portados; no fim a pasta vira `tests/`.
- JSON reais: `/home/user/plantoes-reais/19-12-26-uti2-not/{noturno-19-12,diurno-20-12}/plantao.json`, cada um com
  `referencia-gerador-antigo/` (noturno saiu 0; diurno saiu 3: leitos 04 e 13 não couberam em 1 folha) e
  `diferencas-contra-o-entregue.md`.
- Diferenças do entregue já vistas (vão para o relatório, não se forçam no teste): o médico parou o balanço do
  leito 02 nas 19 h e a folha tem células às 20 e 21 h; leito 13 no diurno com peso 35 kg na ficha e 55 kg na
  evolução anterior; morfina corrigida à mão; BH de 4 leitos com 20-100 ml de diferença de leitura.
- Mudanças de comportamento do contrato novo (aceitas): campo desconhecido é recusado; "-0,5" mantém o sinal;
  série de balanço em max/min/flag é recusada.
- Interfaces fixadas para P3 em diante: `plantao.clinica.calcular_leito.calcular_leito(leito, meta) ->
  LeitoCalculado`, `preparar_plantao(plantao) -> (Plantao, avisos)`,
  `plantao.evolucao.texto_da_evolucao.texto_do_plantao(plantao) -> (texto, avisos)`.
- 26/12, P3, P4, P5, P10, P11 escritas (ainda SEM commit: a verificação reprovou pontos pequenos). Texto da
  evolução novo == gerador antigo nos 2 turnos reais (diff 0). Planilhas reais regeradas com 0 diferença.
  Reprovado e mandado consertar: test_comando_validar desatualizado; 3 testes antigos não portados;
  `#Evolução:` não reconhecido como título em `ler_evolucao_anterior.py` (erro herdado); cabeçalho/rodapé do Word
  não conferidos; `node --test <pasta>` não funciona no Node 22; ml negativo e item repetido no balanço sem aviso.
- Workflow em curso `wf_30cd4cd7-a14`: consertos + P6 (Word da evolução) + P7 (ficha-cola com docxtpl) + P8
  (admissão) em paralelo; depois P9 (entrega e comando), 2 verificações e 5 commits com push.
- Regra dos testes contra o entregue: diferença de código se conserta; diferença de entrada (leitura do escaneado,
  edição do médico) fica em `<turno>/diferencas-explicadas.json`, fora do git, e só essas são toleradas.
- Falta depois: P12 (skills em `.claude/skills/` com nomes novos, skill do OneDrive pelo Composio, apagar
  `gerador/ skills/ sync/ extracao-web/ n8n/ tests/` antigos, `tests_novos/` vira `tests/`, docs e CLAUDE.md),
  P13 (revisão de código limpo e de testes, verificação final, PR em rascunho, relatório).
- 26/12, P3 a P11 concluídas, com commit no ramo: 4d1ee0c (clínica), 37ff176 (documentos e material), a7a3ff0 (exames),
  2135c28 (Word), 0e24a13 (entrega e linha de comando). Testes: 1009 comuns e 46 reais passam.
- 26/12, P12, metade de texto (ainda sem commit): 8 skills em `.claude/skills/`; `docs/texto-clinico.md`,
  `docs/formato-dos-documentos.md` e `docs/decisoes.md` (juntou o antigo `docs/DECISOES.md`, que só diferia na caixa das
  letras); README novo. O contrato do JSON explicado foi para
  `.claude/skills/gerar-evolucao-e-ficha/references/contrato-do-json.md`. Falta retirar as pastas antigas.
- Em aberto para o dono (detalhe em `docs/decisoes.md`):
  - o entregue saiu sem os 6 quadros do exame físico, sem fios, sem recuos e sem 1 leito por página; o gerador põe;
  - o limite de 5 itens no Conferir não é cortado pelo código;
  - (resolvido na rodada de baixo) `lado_direito` com rótulo fora de SN, ACM e SUSPENSOS: o item sumia da ficha.
- 26/12, rodada de regras e código limpo (sem commit), depois da P12:
  - regras: gaso só com os 7 itens em qualquer separador e com data e hora no rótulo; IBP e anti-H2 numa lista só; item da
    prescrição não some da ficha;
  - módulos novos: `texto_sem_acento.py`, `clinica/{rotulos_da_prescricao,protetores_gastricos,avisos}.py`,
    `documentos/nome_do_arquivo.py`, `exames/painel_de_exames.py` (painel lido por pydantic, recusa em português);
  - `gerar_entrega.py` em funções com nome; aviso como dataclass; o contrato usa as faixas e os tipos do pydantic (contrato
    antigo e novo comparados em 11 mil JSON estragados: mesmas mensagens);
  - saiu o código morto: `por_coleta`, `pagina_tem_texto`, `ler_plantao` e as constantes do papel sem leitor;
  - `.claude/skills` entrou no ruff do CI. Falta a P13.
