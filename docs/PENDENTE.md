# Pendente

O que ficou em aberto entre sessões. Quem continuar o trabalho lê isto primeiro e risca o que fechar.

Estado em 25/12/2026: a refatoração do bloco de skills clínicas (seção 11) está em branch, à espera da revisão e do
"prosseguir". Os números das seções são fixos: outros arquivos citam por eles.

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

## 3. Página de extração

- [ ] A página `extracao-web` não lê os blocos fixos da evolução: quem preenche é o `gerador/evolucao_anterior.py`.

## 4. Com o Dr. Nicolas (uma vez só)

- ~~Mandar 1 PDF real de laboratório, para calibrar o `labs.py`~~: o laboratório do plantão sai do site pelo leitor
  calibrado (ler-exames-pelo-n8n e ler-exames-pelo-chrome). O `labs.py` só fica para PDF solto; calibrar se voltar a ser
  usado.
- Apagar ou atualizar as skills da conta claude.ai que competem com as do repositório (`sasi-ingest-export`, com o
  nome antigo, e `admissao-uti`).
- O arquivo de tokens do design system se regenera ao abrir a página do artefato.
- Trocar o texto das instruções do projeto no claude.ai pelo de `docs/instrucoes-projeto.md`.
- Nome novo das skills (25/12/2026), no que está fora do repositório: as skills da conta claude.ai, o texto das
  instruções do projeto colado lá e os agentes de fora (Hermes, Grok, Gemini) que chamam uma skill pelo nome antigo
  precisam do nome novo. Tabela em `docs/DECISOES.md`, "Nomes das skills e dos arquivos de apoio".
- Decidir: lactato sérico e lactato da gasometria colhidos no mesmo minuto. Na série de 72 h, o painel do navegador
  entrega só um (o liberado por último); pela resposta do n8n chegam os dois, e a série por coleta mostra os dois. Qual
  vale na ficha?
- Decidir: leucócitos de 100 a 999 escritos em ×10³/µL passam sem aviso no script da ingestão do SASI
  (`gerador/motor/conversoes.py`). Baixar o limite é decisão clínica.
- Decidir: na ingestão do SASI, o script só confere a FiO2 (21 a 100%) na conta do P/F, com pO2 e gasometria arterial.
  Sem isso, a FiO2 fora da faixa sai sem marca do script.
- Decidir: o repositório é público e `skills/ler-folha-de-controle/references/amostras/` traz, desde 11/10/2026, a
  transcrição de folhas e de prescrição reais com campos de identificação. Tornar o repositório privado, ou trocar as
  amostras e limpar o histórico do git.

## 5. Peso e bombas (PR `claude/peso-doses-por-kg`, 01/11/2026)

- [x] Merge na `main`: feito em 01/11/2026 (PR [#4](https://github.com/doutortenente/plantao-ao-vivo/pull/4)),
  com o "manda bala" dele e o CI verde.
- [x] Visual da ficha com peso: prévia real (leito 11, 31/10) enviada; ele mandou seguir em 01/11/2026, sem
  ajuste.
- [ ] A página `extracao-web` não lê o peso nem monta `infusoes_continuas`. O Claude completa no chat; sem eles,
  tudo sai como antes (sem nada por kg).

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

## 8. Exames pelo n8n (12/11/2026, branch `feat/exames-n8n`)

Feito: o fluxo "Exames - Banco de Resultados" (detalhes em `n8n/exames/README.md`).
- Está publicado; aceita chamada do PC e de fora.
- Guarda tudo nas tabelas do n8n e lê só laudo novo.
- O Hermes chama pela skill `skills/ler-exames-pelo-n8n/SKILL.md`.
- O leitor foi calibrado em 227 laudos reais. O plano do resto está em `docs/PLANO-N8N.md`.

- [x] Ligar o fluxo no passo a passo do plantão (29/11/2026): passo 3 da `skills/plantao`. Os exames vêm do site
  (ler-exames-pelo-chrome no Chrome, ler-exames-pelo-n8n no Tijolão); o `labs.py` continua para o PDF que chegar em
  `entrada/`.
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

## 10. Exames no navegador (29/11/2026)

Feito: skill `skills/ler-exames-pelo-chrome` e `n8n/exames/navegador.js`, o fluxo de exames do n8n rodando na aba do
Chrome em que ele está logado (mesmo leitor e mesma resposta; sem senha, sem PDF baixado). `labs_72h.py --valores` monta
a série da ficha a partir do painel. Testado no site real: 8 leitos, 29 laudos, nenhum aviso, 14 s. Docs errados
corrigidos (vitais um item por linha, esteira desativada, PROJECT_ANATOMY, caminhos quebrados).

- [ ] Salvar a skill na conta do claude.ai (cartão desta sessão), para o Claude in Chrome achar fora do projeto.
- [ ] A página `extracao-web` não usa os exames do site.

## 11. Skills clínicas (25/12/2026)

Feito: evolução completa no motor e no Word, contrato versão 2, motor em `gerador/motor/`, leitor dos blocos fixos da
evolução e da admissão anterior, e uma regra por arquivo nos documentos e nas skills. Plano:
`docs/superpowers/plans/2026-12-25-skills-clinicas.md`.

- [ ] Merge na `main`, com o "prosseguir" dele.
- [ ] Depois do merge, republicar a página `extracao-web` no mesmo link (`extracao-web/README.md`), com o "prosseguir"
  dele: o link é público, e a versão no ar ainda é a do contrato anterior.
- [ ] Depois do merge, atualizar e publicar no n8n os nós `Ler laudo` e `Montar resposta`: `n8n/exames/README.md`, seção
  "Publicar uma mudança no leitor", passos 2 a 5.
- [ ] **Rodada seguinte: formatação visual do Word da evolução** (espaçamento e negrito, que ele chamou de "aleatório"
  em 24/12/2026).
- [ ] Os pontos em aberto da forma: `docs/DECISOES.md`, "Em aberto (esperam a palavra dele)".
- [ ] Rodar um plantão real inteiro com a evolução completa e comparar com a versão que ele salvar.
