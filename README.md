# plantao-ao-vivo

Material do plantão de UTI → evolução do dia e ficha-cola, em Word, prontos para imprimir.

Repositório independente: tudo que o fluxo precisa está aqui dentro, em arquivos reais (sem symlink).
Montado em 11/10/2026 a partir de `doutortenente/claude-workspace` (pastas `EXTRACAO-CLINICA-SASI/`,
`extracao-plantao/`, `skills-que-prestam/01-pacote-skills-medicas/` e `.github/workflows/plantao*`), com as
correções listadas em `docs/DECISOES.md`. Refeito em 11/12/2026: o código num pacote só de Python, com Kedro
(um comando por etapa), uv (bibliotecas travadas) e Pydantic (forma do JSON).

## O que entra e o que sai

| Entra | Sai |
|---|---|
| Evoluções anteriores (docx/txt) | `DD-MM-AA-utiN-evolucoes-<turno>.docx` (ex.: `11-10-26-uti2-evolucoes-diurno.docx`) — por leito, só os 7 blocos que mudam |
| Folhas de controle (scan PDF) | `DD-MM-AA-utiN-ficha-cola-<turno>.docx` — 1 folha paisagem por leito |
| Prescrições do dia (scan PDF) | Rodapé "Conferir" (ilegíveis e divergências) — no chat, fora do bloco |
| Laboratório: direto do Banco de Resultados (comando `exames`, skills `exames-navegador` e `exames-lab`) ou laudo em PDF | Alertas e bloco final de conduta — no chat |

## Fluxo

1. O preparo (`preparo/preparar.py`) arruma o material: inventário, recortes das folhas, labs em texto e evolução
   anterior. O laboratório vem do Banco de Resultados, com o leitor calibrado em laudos reais, por um de três
   caminhos: o comando `exames` (sem navegador, com o usuário e a senha do site no ambiente),
   `.claude/skills/exames-navegador` no Claude in Chrome ou `.claude/skills/exames-lab` pelo n8n. PDF solto vai pelo
   `labs.py`.
2. O Claude lê o material (skill `.claude/skills/plantao/SKILL.md`, doutrina em
   `.claude/skills/controles-vitais-janela/`), ou a página `extracao-web` exporta o JSON.
3. O Claude monta um JSON no contrato `docs/schema-plantao.md` com os números **crus** (células, séries). A forma
   de cada campo está em código (`contrato/modelos.py`, de onde sai o `docs/schema-plantao.json`).
   Hipóteses diagnósticas: campo `hd` no leito (`vitais.Dx` continua sendo glicemia).
4. O motor (`motor/build_passagem.py`) faz toda a conta e cruza a prescrição (`checagens.py`):
   - Máx - Mín, flags e balanço pela soma das células;
   - dias de ATB (início = D0) e de UTI (admissão = D1);
   - com peso: dose das bombas pela diluição prescrita (`bic.py`, tabela e contas do app
     calculadoras-uti), débito urinário em ml/kg/h com KDIGO pelo débito, ClCr de Cockcroft-Gault e, em VM, peso
     predito e VC alvo (`peso.py`).
5. O gerador (`gerador/gerar_docx.py`) gera os dois Word.
   - Antes de gerar, valida o JSON (`contrato/validar.py`).
   - Ajusta a ficha-cola para 1 folha por leito.
   - Depois confere os dois Word (`conferir.py`), guarda a versão anterior e rascunha a mensagem do chat
     (`entrega/entrega.py`).
6. Entrega aprovada, o plantão vai para o banco (`banco/`, um arquivo DuckDB ao lado das pastas dos plantões): cada
   leito inteiro, o texto do motor e os exames com a data da coleta. No plantão seguinte, o preparo busca ali a
   evolução anterior do leito que veio sem arquivo, e o histórico vira consulta em SQL.

Cada etapa é um comando, rodado na raiz do repositório. `<pasta>` é a pasta de trabalho do plantão: o material
preparado fica em `<pasta>/preparo/`, o JSON em `<pasta>/plantao.json` e a entrega em `<pasta>/saida/`.

```
uv run kedro run --pipelines=preparar --params=pasta=<pasta>,entrada=<material>   # arruma o material
uv run kedro run --pipelines=exames   --params=pasta=<pasta>                      # busca os exames no site do laboratório
uv run kedro run --pipelines=validar  --params=pasta=<pasta>                      # só confere o JSON
uv run kedro run --pipelines=calcular --params=pasta=<pasta>                      # só a conta (prévia do texto)
uv run kedro run --params=pasta=<pasta>                                           # valida, gera, confere e entrega
uv run kedro run --pipelines=guardar  --params=pasta=<pasta>                      # guarda o plantão no banco
uv run kedro run --pipelines=sasi     --params=pasta=<pasta>                      # números para o SASI (só arquivo)
uv run python -m plantao_ao_vivo.banco.consulta "SELECT plantao, leito, nome FROM leitos"   # consulta o banco (só lê)
uv run python -m plantao_ao_vivo.gerador.gerar_admissao nota.txt saida/           # admissão (A4)
```

Saída ≠ 0 = não entregar: 2 = JSON faltando, quebrado ou fora do contrato (ou sem LibreOffice); 3 = leito que não
coube em 1 folha; 4 = erro na conferência; 5 = o site de exames recusou a entrada ou não respondeu (só no
`exames`). Os comandos de antes continuam valendo, com outro jeito de chamar:
`uv run python -m plantao_ao_vivo.gerador.gerar_docx plantao.json --saida saida/` (e o mesmo para
`preparo.preparar`, `contrato.validar`, `exames.labs`, `exames.labs_72h` e `preparo.evolucao_anterior`).

O que falta e os achados ainda não conferidos: `docs/PENDENTE.md`.

## Estrutura

```
CLAUDE.md                       instruções para o Claude rodar o plantão (leia primeiro)
pyproject.toml / uv.lock        o projeto e as bibliotecas, com as versões travadas (uv)
src/plantao_ao_vivo/            o código, num pacote só
  motor/                        a conta: build_passagem.py, checagens.py, bic.py, peso.py
  contrato/                     forma do JSON do plantão (modelos.py, Pydantic) e validação antes de gerar (validar.py)
  preparo/                      preparar.py (material: inventário, recortes, labs em texto) e evolucao_anterior.py
  exames/                       labs.py (laudo em PDF, BETA), labs_72h.py (série de 72 h da ficha-cola) e site.py
                                (o comando exames: pedido, chamada do terminal.js e arquivos na pasta do plantão)
  gerador/                      gerar_docx.py (evolução + ficha-cola), ficha_cola.py, estilo.py, conferir.py,
                                gerar_admissao.py (admissão em A4) e office.py (LibreOffice)
  entrega/                      entrega.py (histórico, diff por leito e mensagem.md), plantao_sync.py (OneDrive)
                                e sasi.py (os números do plantão com os nomes de campo do SASI, em arquivo)
  banco/                        os plantões guardados num arquivo DuckDB: carga.py (guardar) e consulta.py (ler, SQL)
  etapas.py                     as etapas do plantão, uma função cada (ler, validar, gerar, calcular, conferir, entregar)
  pipelines/                    os comandos do Kedro: preparar, exames, validar, calcular, gerar, guardar e sasi
conf/                           configuração do Kedro: onde fica a pasta do plantão e o que cada comando lê e grava
data/exemplo/plantao.json       caso fictício para teste (data/plantao/ é a pasta padrão de trabalho, fora do git)
scripts/preparar_nuvem.sh       deixa a máquina pronta (LibreOffice, poppler, fonte, rclone, bibliotecas e o leitor
                                de PDF dos exames): nuvem e CI
docs/
  BRIEFING.md                   formato do texto clínico — fonte única
  formato-entrega.md            como ficam os dois Word
  schema-plantao.md / .json     contrato do JSON do plantão (o .json é gerado a partir do modelos.py)
  DECISOES.md                   decisões do operador e correções feitas neste repo
  PENDENTE.md                   o que ficou em aberto entre sessões (ler antes de continuar)
  instrucoes-projeto.md         texto das instruções do projeto no claude.ai (versionado)
  sync-onedrive.md              OneDrive ↔ Tijolão pelo rclone, rodado pelo Claude sob demanda
  superpowers/                  desenhos e planos de implementação (registro datado)
.claude/
  settings.json                 gancho que prepara a sessão na nuvem ao começar
  skills/
    plantao/                    orquestrador do plantão (agentes/: contrato dos agentes de extração e clínico)
    controles-vitais-janela/    transcrição das folhas de controle (+ referências e amostras)
    sasi-ingest-export/         ingest e export do SASI (só com pedido explícito) e os templates de texto
    hemodinamica-calculada/     calculadora hemodinâmica por eco (scripts/calc_hemo.py)
    admissao-uti/               nota de admissão
    analise-ecott/              leitura de ecocardiograma
    exames-lab/                 Hermes chama o fluxo n8n de exames (labs da internação, presos à data da coleta)
    exames-navegador/           o mesmo fluxo na aba do Chrome dele (Claude in Chrome), sem n8n e sem PDF baixado
  agents/                       agentes do Claude Code para o plantão (extração e clínico)
n8n/exames/                     fluxo "Exames - Banco de Resultados": leitor do laudo, resposta, fluxo exportado,
                                navegador.js (o fluxo rodando na página do site) e terminal.js (o mesmo fluxo sem
                                navegador, para o comando exames)
extracao-web/                   página-artefato que lê os scans no navegador e exporta o JSON (ver README dela)
.github/workflows/testes.yml    a cada push e PR: só os testes, sem processamento
tests/                          motor, checagens, dias, janela, contrato, conferir, gerador, comandos, página, doutrina…
```

## Requisitos

- [uv](https://docs.astral.sh/uv/) e Python 3.11+. `uv sync` instala as bibliotecas nas versões do `uv.lock`
  (Kedro, python-docx, Pillow, Pydantic).
- LibreOffice (`soffice`) e poppler-utils (`pdfinfo`, `pdftoppm`, `pdftotext`) para o ajuste da ficha-cola, a
  conferência e o preparo. Sem LibreOffice, `--sem-ajuste` (ou `--params=sem_ajuste=true`) gera os Word, mas a
  conferência dá erro: sem PDF não se contam as folhas.
- Na nuvem do Claude Code e no CI, `scripts/preparar_nuvem.sh` instala tudo isso sozinho (na nuvem, ao começar a
  sessão; à mão, `bash scripts/preparar_nuvem.sh --aqui`).
- Testes: `uv run pytest`. Erros de código: `uv run ruff check .`. Os testes em JavaScript do leitor de exames (n8n
  e navegador) precisam de node 18+; o da página `extracao-web`, de node e playwright. Sem eles, são pulados.

## Dados de paciente

Os plantões do dia não são versionados: a pasta de trabalho (`data/`, menos o exemplo; `entrada/`, `saida/`), os
Word e PDF gerados e os JSON de plantão estão no `.gitignore`, e um teste (`tests/test_doutrina.py`) barra o que
escapar. O único JSON versionado é o exemplo fictício. As amostras OCR em
`.claude/skills/controles-vitais-janela/references/amostras/` são folhas reais de 2026 (as mesmas do `claude-workspace`),
mantidas como referência de layout.
