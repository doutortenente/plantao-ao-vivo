# Exames no navegador — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** o Claude in Chrome lê os exames do Banco de Resultados com o leitor do n8n e entrega a seção Laboratório
e a série de 72 h; os docs errados do repositório são corrigidos.

**Architecture:** `n8n/exames/navegador.js` roda na página do site (sessão do Dr.), busca e baixa pelos mesmos
endpoints do fluxo n8n, extrai o texto do PDF como o n8n e reaproveita `ler_laudo.js` e `montar_resposta.js` sem
mudança. O resultado vai para um painel lido por `get_page_text`. `labs_72h.py --valores` monta a série da ficha a
partir do JSON do painel.

**Tech Stack:** JavaScript de navegador (script clássico, sem build), pdfjs-dist 6.3.289 pelo jsDelivr, node --test
para os testes JS, Python 3 unittest.

**Spec:** `docs/superpowers/specs/2026-11-29-exames-navegador-design.md`

## Global Constraints

- pdfjs-dist **6.3.289** (`build/pdf.min.mjs` e `build/pdf.worker.min.mjs`), a versão do n8n 2.46.6.
- Texto do PDF = `parseText` do n8n: item com `str`; mesma linha se `lastY == transform[5] || !lastY`; senão
  `"\n" + str`; páginas unidas por `"\n\n"`.
- Endpoints: `POST /Lista/PesquisarResultados/` com `{tipo: 'di', titulo, data_ini, data_fim, pasta: 1, pagina}` e
  `POST /Lista/GetBase64/` com `{id_doc}`; cabeçalhos `Content-Type: application/json` e
  `X-Requested-With: XMLHttpRequest`; no máximo 30 páginas de busca.
- `ler_laudo.js` e `montar_resposta.js` não mudam (estão publicados no n8n).
- Dia de UTI: admissão = D1 (`desde = ate − (dia_uti − 1)` dias).
- Testes só com dado fictício; nada real no git.
- Commits `tipo(escopo): o que mudou`, em português.

## Review Focus

- Site deslogado: a busca devolve HTML, não JSON → erro claro "entre no site nesta aba", sem leitura parcial calada.
- Nome que não bate exato (acento, nome do meio): aviso com a contagem de nomes parecidos, como no n8n.
- GetBase64 que não devolve PDF: aviso "PDF não lido" no leito, e os outros laudos seguem.
- Página recarregada: o código some; rodar de novo o trecho da skill sem duplicar o painel.
- Leito sem coleta nas 36 h: seção vazia com o aviso do `montarResposta`, sem valor velho passando por atual.

---

### Task 1: núcleo do `navegador.js` (pedido, documentos, texto do PDF)

**Files:**
- Create: `n8n/exames/navegador.js`
- Test: `tests/exames_navegador.test.js`, `tests/test_exames_navegador.py`

**Interfaces:**
- Produces: `pedidoPacientes(corpo, hoje) -> [{leito, nome, desde, ini, ate}]` (lança Error como o nó
  "Pacientes"); `documentos(pacs, paginasJson) -> {docs, pacientes, paginas, falhas, minDesde}` (igual ao nó
  "Documentos"); `parseText(textContent) -> string`; `textoDoPdf(pdfjs, bytes) -> Promise<string>`;
  `base64ParaBytes(texto) -> Uint8Array | null`.

- [ ] Teste: `pedidoPacientes` e `documentos` dão o mesmo resultado que o código dos nós "Pacientes" e
  "Documentos" tirado de `fluxo-exames-banco-de-resultados.json` (rodado com `$`, `$input` e `$now` falsos).
- [ ] Teste: `dia_uti: 6` com `ate` 2030-01-10 dá `desde` 2030-01-05.
- [ ] Teste: `parseText` com itens falsos (Y repetido, Y novo, primeiro item com Y 0).
- [ ] Teste: `base64ParaBytes` aceita a string entre aspas (JSON) e recusa o que não começa com `JVBERi0`.
- [ ] Implementar; `node --test tests/exames_navegador.test.js` passa.
- [ ] Commit `feat(exames): núcleo do leitor no navegador`.

### Task 2: `PlantaoExames.ler()` e o painel

**Files:**
- Modify: `n8n/exames/navegador.js`
- Test: `tests/exames_navegador.test.js`

**Interfaces:**
- Consumes: Task 1; `lerLaudo`, `paraBanco`, `nomeChave` (`ler_laudo.js`); `montarResposta` (`montar_resposta.js`).
- Produces: `ler(pedido, deps) -> Promise<resposta>` com `deps = {post(url, corpo) -> Promise<string>, pdfjs,
  agora}`; resposta = a do `montarResposta` + `pacientes[i].valores = [[coleta, sigla, valor, grupo], …]` (4 dias);
  `textoDoPainel(resposta) -> string`; no navegador, `PlantaoExames.rodar(pedido)` (carrega dependências, chama
  `ler` com `fetch` e mostra o painel) e `PlantaoExames.json()`.

- [ ] Teste ponta a ponta: busca falsa em 2 páginas + GetBase64 falso + pdfjs falso que devolve o texto de
  `tests/fixtures/laudo-n8n-ficticio.txt` → `laboratorio` igual ao do teste do n8n (mesma referência).
- [ ] Teste: busca que devolve HTML → erro com "entre no site".
- [ ] Teste: GetBase64 sem PDF → aviso "PDF não lido" e os outros laudos lidos.
- [ ] Teste: `valores` só com sigla (e CA/ALB pelo nome), sem amostra da máquina, só dos 4 dias.
- [ ] Teste: `textoDoPainel` traz o leito, as linhas, os avisos e o JSON.
- [ ] Implementar; testes passam.
- [ ] Commit `feat(exames): leitura completa e painel no navegador`.

### Task 3: `labs_72h.py --valores`

**Files:**
- Modify: `gerador/labs_72h.py`
- Test: `tests/test_labs_72h.py`

**Interfaces:**
- Consumes: JSON de `PlantaoExames.json()` (Task 2).
- Produces: `ler_valores(dados: dict) -> (dict[leito, list[(datetime, dict, str)]], list[str])`; CLI
  `labs_72h.py --valores ARQ.json [--json]` (as pastas viram opcionais).

- [ ] Teste: valores fictícios de 3 coletas → `lab_titulo` e `lab` esperados (Hb, Plaq em mil, Ur | Cr, Na | K).
- [ ] Teste: gasometria não vence o laboratório central no mesmo dia.
- [ ] Implementar; `python3 -m unittest tests.test_labs_72h` passa.
- [ ] Commit `feat(labs): série de 72 h a partir do JSON do navegador`.

### Task 4: skill `exames-navegador` e teste real

**Files:**
- Create: `skills/exames-navegador/SKILL.md`

- [ ] Escrever a skill (quando usar, pedido, trecho, painel, uso no plantão, erros).
- [ ] Rodar o trecho da skill no site real e comparar com a leitura manual feita na tela em 29/11 (sem copiar valor de paciente para o repositório).
- [ ] Commit `feat(exames): skill exames-navegador`.

### Task 5: docs errados

**Files:** `docs/BRIEFING.md`, `docs/formato-entrega.md`, `docs/DECISOES.md`, `docs/PENDENTE.md`, `README.md`,
`PROJECT_ANATOMY.md`, `CLAUDE.md`, `skills/plantao/SKILL.md`, `skills/plantao/agentes/extracao.md`,
`skills/exames-lab/SKILL.md`, `n8n/exames/README.md`, `docs/PLANO-N8N.md`, `skills/sasi-ingest-export/SKILL.md`,
`skills/analise-ecott/SKILL.md`, `skills/sasi-ingest-export/scripts/labs.py`, `gerador/schema-plantao.md`.

- [ ] Corrigir cada item da lista da spec, com a data e a fonte.
- [ ] `python3 -m unittest tests.test_doutrina` passa.
- [ ] Commit `docs(plantao): corrige docs errados e liga os exames do site ao plantão`.

### Task 6: verificar e entregar

- [ ] `python3 -m unittest discover -s tests` passa inteiro.
- [ ] Push da branch e PR empilhado no #21.
- [ ] Skill da conta (cartão para salvar).
