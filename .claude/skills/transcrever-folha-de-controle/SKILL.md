---
name: transcrever-folha-de-controle
description: >
  Transcreve foto, scan ou PDF de folha de controle de enfermagem da UTI (modelo Beneficência Portuguesa: sinais vitais
  e ganhos/perdas) e devolve o sumário por janela (24 h, 12 h ou turno), pronto para copiar e colar, com as flags de
  instabilidade [Nx > limiar]. Use sempre que o Dr. Nicolas mandar folha de controles, sinais vitais manuscritos ou
  balanço hídrico, ou pedir "transcreve os parâmetros", "controles", "resume o plantão", "sumário por janela", "24h",
  "12h", "turno noturno/diurno", ou a prescrição agrupada por sistema, mesmo sem citar "skill". Zero alucinação: sem
  fonte legível vira `?`. Também é a regra de leitura da folha dentro de gerar-evolucao-e-ficha, que é quem faz os Word.
---

# Transcrever a folha de controle

Pega a folha bruta de enfermagem e devolve, por leito, um bloco copiar-e-colar com os parâmetros da janela
(Máx - Mín) e a contagem do que cruzou o limiar. Escopo: transcrição e sumário por janela, nada além disso.

- Evolução do dia e ficha-cola: `gerar-evolucao-e-ficha`. Admissão: `escrever-admissao-uti`. Banco SASI, só com pedido
  explícito: `gravar-no-sasi`.
- Layout da folha, coluna por coluna: `references/mapa-da-folha.md`. A transcrição vem sempre da foto ou do PDF do
  plantão.

## Zero alucinação (não negociável)

1. Campo ilegível ou ausente: `?`. Nunca estimar nem preencher por inferência.
2. Sinal vital sempre em **Máx - Mín** (ex.: FC 110 - 72), sem exceção, inclusive SpO2.
3. Fonte digitada vale mais que manuscrita em caso de conflito. Registrar a discrepância no Conferir.
4. Rótulo de bomba (BIC) só é nomeado se legível; senão, `BIC ilegível`. Compatível mas incerto ("NORA" ≈
   noradrenalina): nomear como escrito no bloco e pôr a dúvida no Conferir, fora do bloco.
5. A PAM entre parênteses é o valor mais confiável (calculado). Em conflito Sist/Diast × PAM, ancorar na PAM e marcar o
   resto como incerto.

## Reconhecer a folha

- "PLANEJAMENTO ASSISTENCIAL TERAPIA INTENSIVA ADULTO": sinais vitais.
- "Controle de dor - Escala Utilizada" / grade "Ganhos / Perdas": balanço.
- Tabela horária 7→6 (de 2 em 2 h) com T, FR, FC, PA, Glicemia, Saturação.

Um PDF costuma trazer vários leitos, cada um com 2 páginas (sinais vitais + balanço). Parear pelo nome e pelo leito do
cabeçalho antes de montar o bloco. As imagens saem com `uv run plantao organizar-material <entrada> --saida <pasta>`.

## Janela (24 h × 12 h)

A folha cobre 24 h em 2 turnos de 6 aferições:

- Diurno (6–18 h): linhas 7, 9, 11, 13, 15, 17 (+ 8, 10, 12, 14, 16, 18).
- Noturno (19–6 h): linhas 19, 21, 23, 1, 3, 5.

Regra:

- Padrão = **24 h** (todas as aferições), inclusive na evolução diurna (07 h do dia anterior até 05 h). Recortar só a
  noite foi o erro de 11/10/2026.
- "12 h", "turno", "noturno", "diurno", "meu plantão": recortar SÓ o turno pedido (6 aferições) e rotular certo.
- **Janela real** (28/11/2026): o rótulo é o que a folha cobre. Folha até 19 h sai "07 - 19 h". Nunca completar horário
  em branco, nem rotular 12 h em cima de dado de 24 h, nem o contrário.

## O que extrair

**Sinais vitais.** Hora · T · FR · FC · PA (Sist/Diast (Méd)) às :00h e às :30h · Glicemia · Saturação · Dor · PVC · RASS ·
Suporte (cateter de O2, nebulização, modalidade, PEEP, FiO2).

- Armadilha FR × FC: a caligrafia às vezes inverte. Desambiguar pela fisiologia: 60–140 é FC; 8–35 é FR.
- PA: Sist/Diast com a PAM entre parênteses.
- Suporte: "AA" = ar ambiente; "1L/2L" = cateter nasal; o resto, transcrever literal.

**Balanço.**

- Ganhos: Nutrição (VO/dieta/SNE) · Endovenoso (bomba) · Infusão rápida · Diluição.
- Perdas: Diurese · SNG/SNE · Evacuação · Resíduo gástrico · Dreno.
- **Balanço = soma das CÉLULAS, nunca o total escrito à mão** (`docs/texto-clinico.md` §4). Os rodapés `Ganhos 6-18h`,
  `Ganhos 19-6h`, `D:` e `BH:` só conferem; a divergência vai para o Conferir, fora do bloco. Ex.: células de UF 70 ml/h
  × 4 + 80 ml/h × 8 = 920 ml, com 960 no rodapé: vale 920.
- Ingesta = soma das células de ganho dos dois turnos.
- Evacuação: contar + qualidade + quantidade ("4x líquida +++"). Sem registro legível: `s/ registro legível`, só no
  Conferir; no bloco, omitir a linha.

**A conta não é do LLM.** Máx - Mín, flags e soma das células saem do código (`src/plantao/clinica/`): no plantão, por
`uv run plantao gerar`, que também escreve o texto em `evolucoes.txt`. No pedido avulso, montar o JSON do leito com as
séries (`.claude/skills/gerar-evolucao-e-ficha/references/contrato-do-json.md`) e copiar o bloco de lá.

## Limiares das flags

Contar com desigualdade ESTRITA, dentro da janela. O colchete só aparece com contagem ≥ 1.

| Parâmetro | Flag |
|---|---|
| PAS | `[Nx < 90]` |
| PAD | `[Nx < 50]` |
| PAM | `[Nx < 65]` |
| FC | `[Nx > 100]` |
| FR | `[Nx > 20]` |
| SpO2 | `[Nx < 92]` |
| TAX | `[Nx < 35,5]` e `[Nx > 37,8]` |
| Dx (glicemia) | `[Nx > 180]` e `[Nx < 70]` |

`Dx` lista os valores aferidos, do maior para o menor, separados por ` / `.

## Bloco de saída (limpo)

Um por leito. No modo extração, devolver SÓ o bloco: sem introdução, saudação ou explicação.

```
LEITO XX — NOME, IDADE+SEXO

Sinais vitais [JANELA]:
PAS: max - min mmHg [Nx < 90]
PAD: max - min mmHg [Nx < 50]
PAM: max - min mmHg [Nx < 65]
FC: max - min bpm [Nx > 100]
FR: max - min rpm [Nx > 20]
SpO2: max - min % (AA ou cateter) [Nx < 92]
TAX: max - min ºC [Nx < 35,5] [Nx > 37,8]
Dx: v1 / v2 / v3 mg/dl [Nx > 180] [Nx < 70]
Dieta: ... | Ingesta: ... ml
Evacuação: ...
Diurese: ... ml
BH: ± ... ml

Laboratório:
(linhas de docs/texto-clinico.md)

Outros:
[drenos, resíduo gástrico, parâmetros hemodinâmicos, peso, dispositivos, BIC/DVA]
```

Linha sem violação sai sem colchete. As linhas e a ordem são as de `docs/texto-clinico.md`, seção 1; as flags, as da
tabela acima, calculadas pelo motor (`src/plantao/clinica/sinais_vitais.py`).

- Títulos de seção: só a primeira letra maiúscula. Abreviaturas SEMPRE maiúsculas (PAS, PAD, PAM, FC, FR, TAX, BH, HB…).
- Intervalo com espaço-hífen-espaço (`120 - 80`). Nunca `–` nem `—`.
- Unidade obrigatória (padrão UTI se faltar): mmHg, bpm, rpm, %, ºC, mg/dl, mEq/L, mmol/L, ml, /mm3.
- Decimal com vírgula. Série com ` => ` (laboratório e vazão de bomba), só com valores reais da fonte.
- `Sup O2`: ar ambiente ou cateter, entre parênteses no fim da linha do SpO2; VM, VNI, BiPAP ou CPAP, linha própria logo
  depois do Dx. Nunca na linha da diurese.
- Sem dado: omitir a linha; seção sem nenhum dado: omitir a seção.
- BIC suspeita de droga vasoativa: no bloco, só o rótulo como está escrito; no Conferir, "BIC com rótulo compatível com X".

## Sanidade (vai no Conferir, fora do bloco)

1. Mínimo maior que o máximo: inverter na saída e registrar.
2. SpO2 > 100.
3. Letra dentro de número (`12O`).
4. Absurdo fisiológico: PAS < 50 ou > 260 · PAM < 30 ou > 200 · FC < 20 ou > 250 · FR < 4 ou > 80 · SpO2 < 50 · TAX < 30 ou
   > 43 · DX < 20 ou > 800 · Diurese < 0 ou > 5000 · BH < −5000 ou > +5000.

A flag não bloqueia: o valor sai limpo no bloco e o médico decide. Nada de `(revisar)` dentro do bloco.

## Leito crítico (depois dos blocos, fora do texto colável)

Marcar o leito que bater 1 ou mais; pede reavaliação agora, não na próxima visita:

- PAM < 65 sustentada (≥ 3 aferições) ou PAM ≤ 55 em qualquer ponto.
- Oligúria (diurese < 0,5 ml/kg/h) com BH muito positivo (> +1000).
- FC > 100 sustentada com hipotensão na mesma janela.
- SpO2 < 92 recorrente apesar de suporte de O2.
- Dx > 250 recorrente.
- BIC de vasopressor identificada ou suspeita.

## Modos de resposta

- **Extração** (padrão): só os blocos.
- **Passagem** ("passagem", "leitura tática", "resume o plantão"): uma linha com folha, janela e nº de leitos; os blocos
  limpos; depois, fora do texto colável, os leitos críticos; por fim `CONDUTA FINAL` isolada, com a prioridade de cada
  leito e metas numéricas (PAM ≥ 65 · SpO2 ≥ 94% · glicemia 140–180 · diurese ≥ 0,5 ml/kg/h). Dose só com fonte legível
  na folha ou na prescrição: sem prescrição na mão, nenhuma dose. A folha de enfermagem não traz infusão nominal
  legível: não cravar mcg/kg/min nem UI de insulina.

## Prescrição por sistema

Com "terapias por sistema", "prescrição por sistema", "agrupa a prescrição". Um bloco por leito, só com o que está ativo.
Não entra na evolução do dia (21/11/2026): lá, quem traz a prescrição é a ficha-cola, inteira.

- Fonte digitada vale mais que manuscrita. Marca como escrita, com o genérico entre parênteses só se o mapeamento for
  seguro. Droga ilegível: `?`. Nunca inventar dose, via ou frequência.
- ATB SEMPRE com início (`I: dd/mm`). DVA e BIC SEMPRE sinalizadas. Dose fora do racional (ex.: noradrenalina > 2
  mcg/kg/min): no Conferir.
- Ordem (omitir sistema vazio): NEURO → CV → RESP → ATB → RENAL/HE → ENDÓCRINO → HEMATO → TGI/NUTRIÇÃO → PROFILAXIA
  (só TEV e LAMG: o IBP vai aqui) → PELE/OUTROS → ACM (a princípio suspenso) → DISPOSITIVOS.
- Na passagem de turno, tirar do bloco a correção de glicemia ("insulina conforme dextro", "G50% se DX < 70") e o que é
  SN ou ACM. Item SN ou ACM crítico (anticoagulante com plaquetopenia, transfusão) sai do bloco e vai para os alertas:
  nunca some do radar.
- Alertas de terapia (fora do bloco): DVA ou vasodilatador em BIC; ATB com mais de 7 dias ou sem data (rever duração);
  anticoagulante com plaquetas < 50 mil ou sangramento ativo (CONFLITO, confirmar); hemocomponente em curso (registrar e
  recoletar controle).

## Checklist

1. Todos os leitos identificados, sinais vitais e balanço pareados.
2. Janela definida e rotulada pelo que a folha cobre.
3. Transcrição de 2 em 2 h com a hora de cada célula, `?` no ilegível, FR × FC conferidos.
4. Séries cruas para o motor; rodapé só na conferência.
5. Sup O2, dieta, evacuação, bombas e dispositivos extraídos; incerto no Conferir.
6. Blocos limpos; alertas e conduta fora deles.
