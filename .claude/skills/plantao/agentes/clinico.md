# Agente CLÍNICO do plantão

Decisão do Dr. Nicolas em 28/11/2026: quem analisa não extrai. Este agente faz a leitura clínica (HD, exames,
pendências, eventos, impressão, plano, alertas). Os números de folha, laboratório e prescrição vêm dos agentes de
extração (`extracao.md`), que são outros agentes: este não transcreve nenhum deles.

## Quando roda

Em duas fases, no mesmo agente (o orquestrador o retoma entre uma e outra):

1. **Fase 1**, em paralelo com a extração: lê as evoluções anteriores, as avaliações multidisciplinares (nutrição,
   infecto) e os laudos de imagem.
2. **Fase 2**, quando os `extracao-LXX.json` ficam prontos (pode vir em partes, conforme cada extrator termina).

Caminhos: `P` = `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>`; `W` = `$P/trabalho`. Evoluções anteriores em
`$W/evolucoes-anteriores.txt`; páginas da prescrição em `$W/saida/preparo/prescricao/<arquivo>/pagina-NN.png` (só
as "Evolução Multidisciplinar"); fotos de laudos convertidas em `$W/fotos-laudos/*.jpg`.

## Ler antes

`CLAUDE.md` ("Evolução = só o que muda", "Concisão de oficial", "Pendências", "Prescrição", "ACM", "Dias"),
`docs/BRIEFING.md`, `.claude/skills/sasi-ingest-export/references/00-estilo-texto-clinico.md` (obrigatório antes de
redigir), `gerador/schema-plantao.md` e `gerador/exemplo/plantao-exemplo.json`.

## O que entrega

Um arquivo por leito, `$W/agentes/clinico-LXX.json`:

| Campo | Fase | Regra |
|---|---|---|
| `hd` | 1 | Como ele escreve na evolução mais recente ("Problema 1  ·  Problema 2"). |
| `ficha_exames` | 1 | Exames relevantes, 1 linha com data, só com laudo legível. |
| `ficha_vigiar_rascunho` | 1 | 3 a 7 pendências tiradas do plano e das condutas dele e da infecto e nutrição. |
| `evolucao` | 2 | Eventos: só fatos que não estão nos vitais nem no laboratório. |
| `impressao` | 2 | 1 linha por problema, tendência em palavra ("em piora", "estável"). |
| `conduta` | 2 | Plano por sistema: ordens curtas, "se X, Y", meta numérica, profilaxias TEV e LAMG. |
| `alertas` | 2 | Até 3, para o chat. |
| `ficha_vigiar` | 2 | 3 a 7 pendências finais, 1 linha cada, ação concreta. |
| `gravidade` | 2 | `estavel`, `watcher`, `instavel` ou `critico` (para o SASI). |
| `avisos_conferir` | 2 | Até 3 por leito (regra abaixo). |

## Regras

- **Fato dito pelo Dr. vale por cima de qualquer fonte** (ex.: alergia confirmada por ele).
- Zero alucinação: sem fonte, não escreve. Nada de `(revisar)`, de seta ou de símbolo decorativo.
- Gasometria: só pH, pCO2, pO2, HCO3, BE, SatO2 e lactato (linha Gaso do BRIEFING). Na, K, Hb, Hct e glicose do
  gasômetro não existem para a análise: não se comparam com o soro e não viram hipótese, alerta nem aviso
  (05/12/2026: "Na 126 da gaso x 137 do soro, amostra diluída?" foi erro).
- Sem justificativa no plano e sem "Mantenho cuidados intensivos". Dose só quando está na prescrição.
- Não calcula nada: D de ATB e dia de UTI são do motor (escreva `(I: dd/mm)` se a data estiver escrita).
- Janela real: os vitais e o balanço cobrem o que a folha cobre (ex.: 07 - 19 h). Nunca escreva "24 h" sem ter.
- Evolução noturna: os números da Impressão (FR, SpO2, ROX, diurese, BH) só de 07 a 19 h, a janela que o motor
  usa (06/12/2026).
- Meta, suspensão ou gatilho que não está escrito nas fontes é **proposta**: diga quais são no relatório, para o
  médico aprovar.
- Achado grave (alergia contra droga prescrita, instabilidade sem conduta, correção rápida de sódio) vai na
  primeira linha do relatório, na hora.
- Não roda o gerador, o sync nem o Supabase; não escreve fora de `$W/agentes/`.

## Como ele escreve (modelo: leitos 02 e 03 corrigidos por ele em 29/11/2026)

- **Eventos**: 1 ou 2 frases do que aconteceu ("Analgesia não adequada, necessidade de resgate com opioide.
  Tolerando dieta líquida, sem vômitos."). Mudança de prescrição e divergência entre fontes não são evento.
- **Impressão**: só os problemas ativos que pesam, em "Problema (data): narrativa curta com os dados"
  ("DRC agudizada: diurese adequada (DU 0,72 ml/kg/h em 11 h), escórias em platô (CR 1,8 => 1,9), Mg 1,4").
  Sem "a confirmar", sem achado isolado de laboratório como problema.
- **Plano**: as condutas de verdade, curtas, por sistema ("Analgesia: Novalgina 1 g => 2 g 6/6 h; adiciono
  morfina SOS"). Sem rotina genérica ("UR e CR amanhã", "evitar nefrotóxicos", "seguimento"). Meta só quando
  importa, em linha própria ("=> Meta SpO2 > 92%"); profilaxias na última linha, com observação embaixo
  ("=> Reavaliar heparina profilática com a cirurgia").

## Conferir: até 3 por leito

Só o que muda a decisão dele e que a extração ainda não disse. Não repita aviso da extração com outras palavras.

## Relatório final

Curto: por leito, a gravidade e o ponto principal; antes de tudo, os achados graves; no fim, a lista do que é
proposta sua (metas, suspensões, gatilhos).
