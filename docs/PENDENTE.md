# Pendente

O que ficou em aberto entre sessões. Quem continuar o trabalho lê isto primeiro e risca o que fechar.

Estado em 11/12/2026:
- PR [#27](https://github.com/doutortenente/plantao-ao-vivo/pull/27) (repositório refeito: pacote só, Kedro, uv,
  Pydantic), rascunho, à espera do "prosseguir". Ele parte do PR #26 (janela do noturno 07 - 19 h), que ainda não
  está na `main`: entrando o #27, o #26 entra junto. Ver a seção 11.

Estado em 29/11/2026:
- PR [#21](https://github.com/doutortenente/plantao-ao-vivo/pull/21) (janela real da folha, agentes de extração e
  clínico) aberto, à espera do "prosseguir".
- Branch `feat/exames-navegador`, em PR empilhado no #21 (entra depois dele): exames do Banco de Resultados no
  navegador e os docs errados corrigidos. Ver a seção 10.
- CI verde na `main` desde 28/11/2026 (runner fixo no ubuntu-24.04, LibreOffice 24.2, igual ao Tijolão).

Antes: o PR #18 (plantões de 21 e 22/11, sync do OneDrive) entrou na `main` em 22/11/2026; o contrato `hd` (#14) em
11/11/2026; o PR #2 (automações de 19/10) em 21/10/2026.

## 1. ~~Merge na `main`~~

~~Só com o "prosseguir" do Dr. Nicolas (decisão de 19/10/2026).~~ Feito em 21/10/2026, com o "prosseguir" dele e o
CI verde. Os achados da seção 2 ficam para um PR seguinte.

## 2. ~~Achados da revisão final ainda não conferidos (lente do gerador)~~

A revisão parou por falta de cota antes da etapa de verificação; ficaram 9 suspeitas. Conferidas em 11/11/2026: as 9
se confirmaram. Cada uma ganhou um teste que falhou antes do conserto e passa depois.

- [x] `labs.py`, média: resultado em texto virava o número da referência ("Potássio  HEMOLISADO  3,5 a 5,1" dava
  K 3,5; "Creatinina: Pendente (0,6 a 1,2)" dava CR 0,6). Agora: sem valor e aviso "ler no PDF".
- [x] `labs.py`, média: "1.7" virava 1 (e "7.31" virava 7). Agora decimal com ponto de 1 ou 2 casas vira vírgula;
  milhar ("150.000") continua milhar. Vale também para o laboratório da evolução anterior.
- [x] `labs.py`, baixa: unidade em outra escala saía com a unidade fixa ("16,2 x10³/µL" daria "LEUCO: 16,2 /mm3";
  "108 g/L" daria "HB: 108 g/dl"). Agora: sem valor e aviso com a unidade do laudo.
- [x] `preparar.py`, média: nome com ponto ("labs 11.11.26 leito 05.pdf") era cortado no último ponto; os laudos dos
  leitos 05 e 06 caíam no mesmo `.txt` e o do 05 apontava para o texto do 06. Agora o `.txt` leva o nome inteiro.
- [x] `preparar.py`, média: com um arquivo de evolução por leito, só o último ficava no `evolucao_anterior.json`.
  Agora ficam todos; leito repetido em dois arquivos vira aviso dizendo qual ficou.
- [x] `preparar.py`, média: página girada (/Rotate 90) era recortada com o tamanho da página 1: 2479 px de largura
  numa página de 3508 (perdia 29 %). Agora cada página usa o próprio tamanho, com a rotação.
- [x] `ficha_cola.py`, média: com só a noite nas séries, o motor rebaixava para "19 - 05 h" mas a ficha imprimia o
  "07 - 05 h" do bloco `ficha`. Agora, quando o motor rebaixa, vale a janela dele.
- [x] `evolucao_anterior.py`, baixa: `.txt` salvo no Windows (ANSI) derrubava a leitura; e o BOM do Bloco de Notas
  em UTF-8 escondia o primeiro leito ("﻿LEITO 05"). Agora lê os dois.
- [x] `gerar_admissao.py`, baixa: gerar de novo apagava a admissão anterior. Agora Word e PDF anteriores vão para
  `historico/`.

## 3. Lente da página de extração

Não rodou até o fim. Ainda falta revisar `extracao-web/extracao-controles-labs-prescricao.html` contra o motor:
mesma conta, mesmos limiares, nenhuma marca de dúvida no bloco. O teste `tests/test_pagina.py` cobre o caso do
exemplo e passa.

## 4. Com o Dr. Nicolas (uma vez só)

- ~~Mandar 1 PDF real de laboratório, para calibrar o `labs.py`~~: o laboratório do plantão sai do site pelo leitor
  calibrado (exames-lab e exames-navegador). O `labs.py` só fica para PDF solto; calibrar se voltar a ser usado.
- ~~Ligar a esteira (Airtable)~~: desativada em 27/11/2026 (`docs/DECISOES.md`).
- Apagar ou atualizar as skills da conta claude.ai com o mesmo nome das do repositório (`sasi-ingest-export`,
  `admissao-uti`), que competem com elas.
- O `api/tokens.md` do design system se regenera ao abrir a página do artefato.

## 5. Peso e bombas (PR `claude/peso-doses-por-kg`, 01/11/2026)

- [x] Merge na `main`: feito em 01/11/2026 (PR [#4](https://github.com/doutortenente/plantao-ao-vivo/pull/4)),
  com o "manda bala" dele e o CI verde.
- [x] Visual da ficha com peso: prévia real (leito 11, 31/10) enviada; ele mandou seguir em 01/11/2026, sem
  ajuste.
- [ ] A esteira (Airtable) leva o peso da evolução anterior, mas não monta `infusoes_continuas` (a prescrição
  lida não separa ampolas e diluente); a página `extracao-web` não lê nenhum dos dois. O Claude completa no chat;
  sem eles, tudo sai como antes (sem nada por kg).
- [ ] A nota de admissão (`gerar_admissao.py`) não escreve a linha "Peso:": o peso do 1º dia entra no JSON à mão.

## 6. Ficha-cola opção A (branch `claude/bold-thompson-sqdlc1`, 07/11/2026)

- [x] Merge na `main` em 08/11/2026, a pedido dele, com o CI vermelho (item seguinte).
- [x] **CI vermelho**: verde desde 28/11/2026, com o runner fixo no ubuntu-24.04 (`testes.yml`). Histórico: em 07/11/2026 o `ubuntu-latest` do GitHub virou Ubuntu 26.04 com
  LibreOffice 26.2.6. A `main` de 02/11 e esta sessão usavam o 24.2.7. Lá a ficha do exemplo, sem ajuste e com a
  folga de 1,5 cm, passa de 1 folha, e `tests/test_gerador.py` (`test_sem_ajuste_gera_os_dois`) falha. A `main`
  de antes passa no mesmo runner. Causa provável: o ☐ dos quadros do exame não existe na Times e vem de uma fonte
  de reserva. Simulado aqui com a DejaVu Sans no lugar da FreeSerif (8,1 pt contra 6,8 pt de largura a 9 pt), a
  linha "☐ AA ☐ CN ☐ VNI ☐ CNAF ☐ TOT/TQT" quebra em 2. A fonte de reserva do runner não foi conferida.
  Correção: trocar o ☐ do exame por □ (U+25A1, que a Times e a Liberation Serif têm, com a mesma largura em todo
  computador), deixar folga de largura nas linhas e conferir onde o plantão roda.
  **11/11/2026: consertado aqui, falta o CI confirmar.** Medido: o ☐ não está na Liberation Serif e saía em
  FreeSerif (aqui) ou DejaVu Sans (runner simulado sem a família Free*, onde a linha do RESPIRATÓRIO quebrava). Troca
  feita para □ (5,4 pt, da própria fonte) no exame e nas PENDÊNCIAS; o PDF não usa mais fonte reserva e a linha não
  quebra nas duas máquinas. Teste novo `GlifosDaFonte` (em `test_ficha_exame.py`) reprova qualquer caractere da
  ficha que a fonte do corpo não tenha. A folga extra nas linhas não foi preciso.
  **27/11/2026:** a esteira `plantao.yml` saiu do repo (no GitHub não roda processamento); o CI roda só os testes
  do repositório, com LibreOffice, e esses testes conferem a ficha em 1 folha.
- [ ] Imprimir 1 folha na impressora do plantão e olhar os cinzas (`PAPEL_CINZA_FAIXA` D0D0D0, `_SUB` E0E0E0,
  `_ZEBRA` EFEFEF em `src/plantao_ao_vivo/gerador/estilo.py`). Se a zebra sumir no papel, escurecer ali.
- [ ] Conferir num plantão real cheio: com o exame, a faixa de baixo ficou ~1 cm mais alta. No teste com um leito
  fictício pesado, o exame compacto manteve a mesma fonte do modelo antigo (9,5 pt), mas é um caso só.
- [ ] Design system "Plantão ao Vivo" (artefato do claude.ai, fora do repo): acrescentar `papel-cinza-faixa`,
  `papel-cinza-sub`, `papel-cinza-zebra` e `papel-folha` (borda); trocar `GradeControles` por `ExameFisico`; tirar
  `papel-faixa-controles`, `papel-faixa-intercorrencias`, `papel-grade-rotulo` e `papel-grade-celula`, que saíram de
  `src/plantao_ao_vivo/gerador/estilo.py`.

## 7. Limites conhecidos (não são erro)

- O JSON da página `extracao-web` não monta o bloco `ficha`: quem monta é o Claude no chat, a partir de
  `prescricao_lida`.
- O teste da página precisa de node e playwright e é pulado no CI.

## 8. Exames pelo n8n (12/11/2026, branch `feat/exames-n8n`)

Feito: o fluxo "Exames - Banco de Resultados" (detalhes em `n8n/exames/README.md`).
- Está publicado; aceita chamada do PC e de fora.
- Guarda tudo nas tabelas do n8n e lê só laudo novo.
- O Hermes chama pela skill `.claude/skills/exames-lab/SKILL.md`.
- O leitor foi calibrado em 227 laudos reais. O plano do resto está em `docs/PLANO-N8N.md`.

- [x] Ligar o fluxo no passo a passo do plantão (29/11/2026): passo 2 da `.claude/skills/plantao` e `agentes/extracao.md`.
  O orquestrador puxa os exames do site (exames-navegador no Chrome, exames-lab no Tijolão) antes de disparar os
  agentes; o `labs.py` continua para o PDF que chegar em `entrada/`.
- [ ] Antibiograma por disco-difusão: a tabela S/I/R vem em colunas, e o texto do PDF perde a coluna. Hoje sai
  "ler no PDF". Para ler sozinho seria preciso usar a posição de cada palavra na página.
- [ ] Há pedidos de semanas atrás ainda marcados como pendentes no site: perguntar a ele se o site marca exame
  cancelado como pendente. Hoje, pendência com mais de 7 dias vira só contagem nos avisos.
- [ ] `desde` = admissão na UTI (`admissao_uti`). Exame do PS de antes da UTI fica de fora, a menos que o pedido mande
  um `desde` mais cedo.
- [ ] Apagar, com o OK dele (são dados de paciente):
  - as execuções de teste do fluxo no n8n (17 a 25);
  - os PDFs e textos de teste na pasta temporária da sessão.

## 9. Plantões de 21 e 22/11/2026 (branch `feat/plantao-22-11-correcoes`)

Feito: prescrição inteira na ficha, ACM na coluna 3, LAMG em PROFILAXIA, variantes do ajuste, laboratório de 72 h
(`src/plantao_ao_vivo/exames/labs_72h.py`), evolução sem "Terapias vigentes", checagens com ACM e a sincronização com o OneDrive
(`sync/`, script instalado no Tijolão em 22/11; sem timer, roda quando o Claude chama).

- [x] Merge na `main`: ordem dele em 22/11/2026.
- [ ] O clone do PC (`~/src/plantao-ao-vivo`) está em `7bc895e` (15/11), com mudanças locais não versionadas em
  `CLAUDE.md`, `docs/BRIEFING.md` e `docs/instrucoes-projeto.md`. Perguntar a ele o que fica antes de atualizar.
- [ ] `labs_72h.py` é BETA como o `labs.py`: conferir contra o PDF nos próximos plantões. Leitura de cálcio total e
  albumina entrou no `labs.py` (siglas CA e ALB) só para a série da ficha.
- [ ] A página `extracao-web` e a esteira não conhecem o ACM na coluna 3 nem a série de 72 h.
- [ ] Ver no papel: o "denso" (menos ar entre as linhas) ainda é legível para ele?

## 10. Exames no navegador (29/11/2026, branch `feat/exames-navegador`)

Feito: skill `.claude/skills/exames-navegador` e `n8n/exames/navegador.js`, o fluxo de exames do n8n rodando na aba do Chrome
em que ele está logado (mesmo leitor e mesma resposta; sem senha, sem PDF baixado). `labs_72h.py --valores` monta a
série da ficha a partir do painel. Testado no site real: 8 leitos, 29 laudos, nenhum aviso, 14 s. Docs errados
corrigidos (vitais um item por linha, esteira desativada, PROJECT_ANATOMY, caminhos quebrados).

- [ ] Merge: depois do #21, com o "prosseguir" dele. Até lá a skill carrega o código pelo commit de reserva.
- [ ] Salvar a skill na conta do claude.ai (cartão desta sessão), para o Claude in Chrome achar fora do projeto.
- [ ] A página `extracao-web` não usa os exames do site.

## 11. Repositório refeito (11/12/2026, branch `claude/refazer-com-kedro`, PR #27)

Feito: o que está em `docs/DECISOES.md`, seção "Repositório refeito".

- [ ] Merge na `main`: só com o "prosseguir" dele. Depois do merge, o projeto do claude.ai passa a ler os caminhos
  novos; o texto colado nas instruções do projeto ainda é o v1.4 (cita `gerador/schema-plantao.md`) e precisa ser
  trocado pelo v1.5 (`docs/instrucoes-projeto.md`).
- [ ] No Tijolão, depois do merge: `uv sync` na pasta do repositório (as bibliotecas mudaram) e reinstalar o
  `plantao_sync.py` (`docs/sync-onedrive.md`, o arquivo mudou de pasta e ganhou o passo do banco). Só depois disso a
  cópia do banco no OneDrive começa a existir.
- [ ] Banco: começa vazio. Para já nascer com história, rodar o `guardar` na pasta `trabalho` de cada plantão antigo
  que ainda tem o `plantao.json` (o comando valida antes; JSON antigo fora do contrato de hoje não entra). O passo do
  banco no sync foi testado com o rclone entre duas pastas, não com o OneDrive de verdade.
- [ ] SASI: o comando `sasi` só escreve arquivo. Decidir com ele se quer um gravador automático (precisa da chave
  do Supabase colocada por ele e de um banco de teste, para não ensaiar no de verdade).
- [ ] SASI, plantão noturno: a evolução noturna conta 07 às 19 h, e a `janelas_24h` só tinha janelas de 24 h até
  11/12/2026. O comando escreve a linha com a janela real e avisa; falta ele decidir se essas linhas entram.
- [ ] Ambiente de nuvem dele (`Plantao-ao-vivo-workspace`): o preparo roda pelo gancho do repositório. Gravar o
  `scripts/preparar_nuvem.sh` como script de preparo do próprio ambiente deixa a sessão pronta mais cedo; ainda não
  foi feito (a sessão que refez o repositório não tinha como editar o ambiente).
- [ ] Conferir, numa sessão de nuvem de verdade, que o gancho rodou (`soffice --version` e `uv run pytest -q`).
- [ ] OneDrive na sessão de nuvem: ainda não ligado. Primeiro ver se a sessão tem um conector do OneDrive (aí o
  material desce por ele, sem chave). Se não tiver, o caminho é o rclone, que aceita o remoto `onedrive` só por
  variáveis de ambiente (conferido à mão na versão que o preparo instala, com um remoto de pasta; com o OneDrive de
  verdade, não): `RCLONE_CONFIG_ONEDRIVE_TYPE=onedrive`, `RCLONE_CONFIG_ONEDRIVE_TOKEN`, `RCLONE_CONFIG_ONEDRIVE_DRIVE_ID`
  e `RCLONE_CONFIG_ONEDRIVE_DRIVE_TYPE`, com os valores do bloco `[onedrive]` do rclone do Tijolão. O token é chave
  dele: é ele quem copia para as variáveis do ambiente, e o Claude não lê nem mostra. A conferir no dia: como a tela
  do ambiente quer o valor do token, que tem aspas dentro, e por quanto tempo ele vale sem o rclone poder gravar a
  renovação.
- [ ] Exames pelo comando `exames`: falta a primeira entrada de verdade no site. Ele põe no ambiente de nuvem
  (`Plantao-ao-vivo-workspace`, linha "Environment variables", uma por linha) `RESULTADOS_USUARIO=...` e
  `RESULTADOS_SENHA=...`; valor com `#` vai entre aspas, senão o resto da linha some. Numa sessão nova, o Claude
  roda `node n8n/exames/terminal.js --entrar` (só entra e faz uma busca que não acha ninguém). Código 5 dizendo
  que a página não mostrou o formulário = a entrada do site é montada por script: abrir a página de entrada, ver
  os nomes dos dois campos e pôr `RESULTADOS_CAMPOS=campoDoUsuario,campoDaSenha` no ambiente (são os mesmos nomes
  que estão na credencial "Banco de Resultados" do n8n). Depois, um plantão de verdade com o `exames` e as linhas
  conferidas contra o que a `exames-navegador` dá para o mesmo paciente.
