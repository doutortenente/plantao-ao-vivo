# Pendente

O que ficou em aberto entre sessões. Quem continuar o trabalho lê isto primeiro e risca o que fechar.

Estado em 27/12/2026: o repositório foi reescrito como pipeline de dados (`docs/reescrita-andamento.md`,
`docs/reescrita-plano.md`). As seções A e B valem agora. Da seção 1 em diante é histórico do código antigo.

## A. Aberto para o Dr. Nicolas

O código segue as entregas de 19/12 e 20/12. Onde um documento dele diz outra coisa, o documento ficou como estava.

- [ ] **EXAME FÍSICO na ficha:** `docs/formato-entrega.md` manda o quadro; as fichas de 19 e 20/12 não têm. Qual vale?
- [ ] **"1 leito por página" na evolução:** o documento diz isso no título da seção; as entregas de 19 e 20/12 saíram
  corridas, um leito depois do outro. Qual vale?
- [ ] **"Filete" sob os títulos da evolução:** está no documento; não está nas entregas. Qual vale?
- [ ] **Cuidados de enfermagem, aferição e correção de glicemia na ficha** (decúbito, monitor, fisioterapia, dextro,
  insulina e glicose conforme o dextro): a regra é "a prescrição inteira"; nenhuma das três fichas entregues os traz, e o
  código os deixa fora. O Claude recebe um aviso com a contagem. Entram ou ficam fora?
- [ ] **Zero à direita no laboratório:** o BRIEFING manda tirar; as entregas deixam gaso, INR e PCR como no laudo, e o
  código fez como elas.
- [ ] **D escrito à mão:** o `CLAUDE.md` diz que é corrigido e vira aviso. Agora ele barra: `gerar` sai com código 2 e pede a
  data de início; início sem o ano também barra. Trocar a frase (texto pronto abaixo) ou o comportamento?
- [ ] **Banco na nuvem como padrão, com dado real:** sem `--alvo local`, a leitura inteira do paciente (nome, atendimento,
  exames) vai para o MotherDuck. É o que guarda a série entre plantões. Manter, ou deixar o arquivo local como padrão?
- [ ] **O Claude reescreveu trechos do `docs/BRIEFING.md`**, que é dele, na reescrita de 26 e 27/12/2026. Mudou onde o texto
  citava o código antigo: o motor (`regras_em_sql/`), a fonte do laboratório, os nomes dos campos de peso, bombas e datas, a
  quebra do plano em tópicos, a bomba que não se repete na prescrição. Na gaso, saiu "linha sem a hora no rótulo é erro" e
  entrou "quem escreve o rótulo é o motor". Os exemplos da urina, da UF de CVVHDF e da diurese ficaram sem leito e sem data, e
  o da diurese, sem o BH. Nenhuma regra clínica foi trocada de propósito. Ver tudo: `git diff 5961578 -- docs/BRIEFING.md`.
  Aprova, ou volta algum trecho?
- [ ] **Quatro frases do `CLAUDE.md`** citam peças ou comportamento do código antigo. O arquivo é dele e não foi mexido. Texto
  pronto:

  | Está | Passa a ser |
  |---|---|
  | "O gerador move sozinho IBP e anti-H2 escritos em outro sistema." | "O banco move sozinho IBP e anti-H2 escritos em outro sistema." |
  | "nada roda sozinho a cada 2 min; o sync só roda quando o Claude chama." | "nada roda sozinho a cada 2 min; a troca com o OneDrive só acontece quando o Claude chama." |
  | "a cada rodada do sync, os anteriores com 12 h sem mexida vão para `Plantao-ao-vivo-historico/`." | "os anteriores com 12 h sem mexida vão para `Plantao-ao-vivo-historico/` (`skills/trocar-arquivos-com-onedrive`)." |
  | "D escrito à mão que diverge é corrigido e vira aviso." | "D escrito à mão, ou início sem o ano, barra o `gerar` (código 2): escrever a data de início." |
- [ ] **Peso ou altura diferentes em duas fontes:** qual vale? Hoje o Claude grava `?`, leva os dois valores ao Conferir, e
  nada sai por kg até ele dizer.
- [ ] **Ficha anotada à mão:** o que quer dizer um item riscado, sem frase (suspenso, já feito, já visto)? E uma caixinha com
  um nome do lado (prescrever, discutir, cobrar)? Hoje nenhum dos dois muda a prescrição: vão ao Conferir como pergunta.
- [ ] **Bomba prescrita ACM com vazão na folha:** o Claude a trata como em uso, porque está correndo. Confirma?
- [ ] **Credencial do Banco de Resultados:** só ele coloca (`skills/ler-exames-do-laboratorio/SKILL.md`). Sem ela, os
  exames vêm pelo Claude in Chrome.
- [ ] **Nome de paciente no histórico do git:** as amostras de OCR apagadas
  (`skills/controles-vitais-janela/references/amostras/` e, com nome abreviado e idade, `exemplo-resolvido.md` da mesma
  pasta `references/`) continuam lá. Limpar reescreve a `main`.
- [ ] **Instruções do projeto no claude.ai:** colar a v1.5 de `docs/instrucoes-projeto.md`.
- [ ] **Skills da conta com nome das antigas** (`sasi-ingest-export`, `admissao-uti`): apagar, para não competirem com as
  daqui.
- [ ] **No papel:** os cinzas da ficha aparecem na impressora do plantão? A ficha "densa" (menos ar entre as linhas) é
  legível para ele?
- [ ] **Exame pedido há semanas** e ainda pendente no site: o site marca exame cancelado como pendente?
- [ ] **Droga em bomba que corre sem diluição prescrita:** o código a põe nas infusões da evolução e da ficha, com a vazão
  e "sem diluição", e dá alerta. Na v4 da evolução de 15/12, que ele editou à mão, a linha dessa droga foi tirada. Qual vale?
- [ ] **Critérios que a skill da folha trazia sem regra escrita por ele:** PAM ≤ 55 numa aferição ou < 65 em três, BH acima
  de +1000 com diurese baixa e Dx > 250 repetida. Viram alerta do banco, ou ficam de fora?
- [ ] **Plaquetas baixas com anticoagulante prescrito:** não há alerta, porque não há regra escrita por ele. Quer um, e com que
  limiar?
- [ ] **Coluna da diurese em branco por muitas horas**, com o resto do balanço preenchido: a partir de quantas horas avisar?

- [ ] **Leitura de prova no OneDrive:** em 27/12/2026 o Claude subiu uma subpasta `leitura-v2/` em cada um dos plantões de 15/12,
  19/12 e 20/12, por decisão própria, sem o aval dele. São 84 arquivos, conferidos por listagem (tamanho e hash iguais), e
  nada foi trocado nem apagado. Ficam, ou apago as três `leitura-v2/`?

## B. Ainda não conferido

- [ ] As skills de 27/12/2026 nas mãos de um agente sem contexto: foram reescritas a partir das falhas do primeiro, e ninguém
  ainda rodou um plantão por elas.
- [ ] Busca no site de exames com a credencial real: login, páginas e PDF.
- [ ] Word e Excel abertos nos programas de verdade: só foi visto pelo LibreOffice.
- [ ] Clone do repositório no PC dele (`~/src/plantao-ao-vivo`): tem mudanças locais de 15/11 não versionadas. Perguntar
  o que fica antes de atualizar.
- [ ] **Limites conhecidos da conferência de dose citada** (decisão do Claude 133, em `docs/reescrita-plano.md`):
  - dose depois de abreviatura seguida de maiúscula ("Noradr. EV 0,5", texto todo em caixa alta) não gera aviso;
  - "Nora mantida. 33 mcg/kg/min de propofol." acusa a nora (número atribuído à droga citada antes);
  - sinais "≥ ≤ ≈ —" antes de ",9" ainda leem 9;
  - faixa decrescente com a última dose no meio sai "sem comparação";
  - droga citada que não está nas bombas do leito e dose escrita em outra frase não geram aviso.
- [ ] **Tempo da suíte de testes:** de 590 a 650 s.
- [ ] **Balanço real no histórico do git:** um valor de balanço real (sem nome nem leito) saiu dos arquivos, mas segue no
  histórico do commit 7e6d0ab. Squash no merge o tira da história da `main`; a decisão é do dono.

---

# Histórico do código antigo (até 29/11/2026)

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
- Apagar ou atualizar as skills da conta claude.ai com o mesmo nome das do repositório (`sasi-ingest-export`,
  `admissao-uti`), que competem com elas.
- O `api/tokens.md` do design system se regenera ao abrir a página do artefato.

## 5. Peso e bombas (PR `claude/peso-doses-por-kg`, 01/11/2026)

- [x] Merge na `main`: feito em 01/11/2026 (PR [#4](https://github.com/doutortenente/plantao-ao-vivo/pull/4)),
  com o "manda bala" dele e o CI verde.
- [x] Visual da ficha com peso: prévia real (leito 11, 31/10) enviada; ele mandou seguir em 01/11/2026, sem
  ajuste.
- [ ] A página `extracao-web` não lê o peso nem monta `infusoes_continuas`. O Claude completa no chat; sem eles,
  tudo sai como antes (sem nada por kg).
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
  **27/11/2026:** o CI roda os testes com LibreOffice, e esses testes conferem a ficha em 1 folha.
- [ ] Imprimir 1 folha na impressora do plantão e olhar os cinzas (`PAPEL_CINZA_FAIXA` D0D0D0, `_SUB` E0E0E0,
  `_ZEBRA` EFEFEF em `gerador/estilo.py`). Se a zebra sumir no papel, escurecer ali.
- [ ] Conferir num plantão real cheio: com o exame, a faixa de baixo ficou ~1 cm mais alta. No teste com um leito
  fictício pesado, o exame compacto manteve a mesma fonte do modelo antigo (9,5 pt), mas é um caso só.
- [ ] Design system "Plantão ao Vivo" (artefato do claude.ai, fora do repo): acrescentar `papel-cinza-faixa`,
  `papel-cinza-sub`, `papel-cinza-zebra` e `papel-folha` (borda); trocar `GradeControles` por `ExameFisico`; tirar
  `papel-faixa-controles`, `papel-faixa-intercorrencias`, `papel-grade-rotulo` e `papel-grade-celula`, que saíram de
  `gerador/estilo.py`.

## 7. Limites conhecidos (não são erro)

- O JSON da página `extracao-web` não monta o bloco `ficha`: quem monta é o Claude no chat, a partir de
  `prescricao_lida`.
- O teste da página precisa de node e playwright e é pulado no CI.

## 8. Exames pelo n8n (12/11/2026, branch `feat/exames-n8n`)

Feito: o fluxo "Exames - Banco de Resultados" (detalhes em `n8n/exames/README.md`).
- Está publicado; aceita chamada do PC e de fora.
- Guarda tudo nas tabelas do n8n e lê só laudo novo.
- O Hermes chama pela skill `skills/exames-lab/SKILL.md`.
- O leitor foi calibrado em 227 laudos reais. O plano do resto está em `docs/PLANO-N8N.md`.

- [x] Ligar o fluxo no passo a passo do plantão (29/11/2026): passo 2 da `skills/plantao`. Os exames vêm do site
  (exames-navegador no Chrome, exames-lab no Tijolão); o `labs.py` continua para o PDF que chegar em `entrada/`.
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
(`gerador/labs_72h.py`), evolução sem "Terapias vigentes", checagens com ACM e a sincronização com o OneDrive
(`sync/`, script instalado no Tijolão em 22/11; sem timer, roda quando o Claude chama).

- [x] Merge na `main`: ordem dele em 22/11/2026.
- [ ] O clone do PC (`~/src/plantao-ao-vivo`) está em `7bc895e` (15/11), com mudanças locais não versionadas em
  `CLAUDE.md`, `docs/BRIEFING.md` e `docs/instrucoes-projeto.md`. Perguntar a ele o que fica antes de atualizar.
- [ ] `labs_72h.py` é BETA como o `labs.py`: conferir contra o PDF nos próximos plantões. Leitura de cálcio total e
  albumina entrou no `labs.py` (siglas CA e ALB) só para a série da ficha.
- [ ] A página `extracao-web` não conhece o ACM na coluna 3 nem a série de 72 h.
- [ ] Ver no papel: o "denso" (menos ar entre as linhas) ainda é legível para ele?

## 10. Exames no navegador (29/11/2026, branch `feat/exames-navegador`)

Feito: skill `skills/exames-navegador` e `n8n/exames/navegador.js`, o fluxo de exames do n8n rodando na aba do Chrome
em que ele está logado (mesmo leitor e mesma resposta; sem senha, sem PDF baixado). `labs_72h.py --valores` monta a
série da ficha a partir do painel. Testado no site real: 8 leitos, 29 laudos, nenhum aviso, 14 s. Docs errados
corrigidos (vitais um item por linha, esteira desativada, PROJECT_ANATOMY, caminhos quebrados).

- [ ] Merge: depois do #21, com o "prosseguir" dele. Até lá a skill carrega o código pelo commit de reserva.
- [ ] Salvar a skill na conta do claude.ai (cartão desta sessão), para o Claude in Chrome achar fora do projeto.
- [ ] A página `extracao-web` não usa os exames do site.
