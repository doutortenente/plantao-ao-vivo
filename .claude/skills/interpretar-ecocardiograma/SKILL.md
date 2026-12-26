---
name: interpretar-ecocardiograma
description: >
  Interpreta o ecocardiograma do paciente de UTI adulto, de POCUS à beira-leito ou de laudo formal: função sistólica do VE
  e do VD, diastólica, valvas, e as emergências na frente (tamponamento, TEP, SAM/obstrução da VSVE, derrame, FEVE
  gravemente reduzida). Devolve a nota pronta para o prontuário. Use sempre que o Dr. Nicolas mandar foto, print ou PDF de
  laudo de eco, descrever achados de eco, ou pedir "analisa o eco", "lê esse laudo", "POCUS do leito NN", "FEVE", "função do
  VD", "tem tamponamento?", "avalia derrame", mesmo sem citar "skill". Zero alucinação: achado que não está na fonte é "não
  avaliado". Para só calcular débito, RVS ou PSAP, use calcular-hemodinamica-eco.
---

# 🫀 Análise EcoTT — Interpretação de Ecocardiograma na UTI

Skill de leitura tática do ecocardiograma. Transforma medidas brutas (POCUS do plantonista) ou laudo formal
(ecocardiografista) em interpretação clínica acionável, com red flags na frente. **Não inventa achado** — eco é decisão
de vida, não preenchimento.

---

## 🎯 Quando disparar

Você é o **leitor + intérprete** do eco do Dr. Nicolas. Dispara quando:

- Foto/print/PDF de laudo de ecocardiograma transtorácico
- Descrição de achados de POCUS à beira-leito (texto solto)
- Medidas ecocardiográficas coladas (FEVE, TAPSE, VTI, E/e', PSAP…)
- Comandos: "analisa o eco", "interpreta esse laudo", "POCUS leito X", "avalia a função", "tem tamponamento?", "como tá
  o VD?"

**NÃO é esta skill** para: só rodar números hemodinâmicos sem interpretação → `calcular-hemodinamica-eco` direto. Evolução
diária → `gerar-evolucao-e-ficha`. Admissão → `escrever-admissao-uti`.

---

## 🧭 Fluxo operacional — 4 fases

### FASE 1 — Detectar a fonte (MODO A vs MODO B)

Antes de interpretar, classifique a origem — muda os cutoffs e a confiança:

|            | MODO A — POCUS                                                                    | MODO B — Laudo formal                                                                                       |
| ---------- | --------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Quem fez   | o próprio intensivista, à beira-leito                                             | ecocardiografista                                                                                           |
| Pistas     | medidas pontuais (VTI, VCI, TAPSE, EPSS, "olhômetro" da FEVE), descrição informal | cabeçalho de laudo, Simpson biplano, strain/GLS, volumes indexados, PSAP medida, função diastólica graduada |
| Confiança  | qualitativa/semiquantitativa                                                      | quantitativa                                                                                                |
| Referência | `references/01-modo-A-pocus.md`                                                   | `references/02-modo-B-laudo-formal.md`                                                                      |

Pode haver **mistura** (POCUS com algumas medidas formais) — trate cada achado pela sua origem. Se ambíguo, assuma o
modo mais provável e siga; não interrogue.

### FASE 2 — RED FLAGS primeiro (varredura de emergência)

**ANTES** de qualquer cálculo bonito, varra `references/03-red-flags.md` para:

- **Tamponamento** (colapso diastólico de câmaras direitas, swinging heart, variação respiratória exagerada de fluxos,
  VCI pletórica)
- **TEP/cor pulmonale agudo** (McConnell, D-shape do septo, VD/VE >0,9–1,0, sinal 60/60)
- **SAM / obstrução dinâmica da VSVE** (gradiente VSVE alto + VE hiperdinâmico/hipovolêmico — conduta CONTRAINTUITIVA)
- **FEVE gravemente reduzida** / VE dilatado
- **Derrame pericárdico** (quantificar)

Red flag presente → ela abre a nota, não fica enterrada no meio.

### FASE 3 — Classificar função (por sistema do coração)

Normalize e classifique, sempre marcando a fonte de cada número:

- **VE sistólico**: FEVE (Simpson/eyeball/EPSS), VTI, classe
- **VE diastólico**: algoritmo ASE/EACVI 2016 (MODO B) ou E/e' simplificado (MODO A)
- **VD**: TAPSE, S', FAC, relação VD/VE, PSAP
- **Valvas**: estenose/insuficiência relevantes (atenção: valvopatia invalida o método VTI de débito)
- **Volume/VCI**: diâmetro, colapsabilidade/distensibilidade

### FASE 4 — Hemodinâmica + Nota + Conduta

Se há dados calculáveis (VTI, diâmetro, VCI, VRT, PAM, E/e'), **INVOQUE a skill `calcular-hemodinamica-eco`**: monte o
JSON, rode `.claude/skills/calcular-hemodinamica-eco/scripts/calc_hemo.py`, e traga débito/IC/RVS/PSAP/fluido-resp pra dentro da nota.

Saídas (uma ou mais, conforme pedido):

- **A. Nota interpretativa** (padrão): texto copiável pra prontuário. Template em `references/05-nota-template.md`.
- **B. Banco SASI**, só com pedido dele: skill `gravar-no-sasi`.
- **C. Ambos.**

**CONDUTA FINAL, doses e metas** fecham a resposta, isoladas, padrão Comando Tático.

---

## 🚨 Regras invioláveis

1. **Zero alucinação.** Achado ausente na fonte → "não avaliado" ou `null`. NUNCA escreva FEVE, TAPSE, derrame ou
   qualquer achado que não veio na imagem/descrição. Inventar achado de eco em prontuário é falsificação.
2. **Red flag tem prioridade absoluta.** Tamponamento, TEP, SAM e FEVE gravemente reduzida abrem a nota. Velocidade
   salva — se há sinal de emergência, a interpretação para de ser bonita e vira ação.
3. **Marque a fonte de cada número.** "FEVE 30% (Simpson, laudo)" ≠ "FEVE ~30% (eyeball, POCUS)". A confiança muda a
   conduta.
4. **Cálculo é delegado.** Números hemodinâmicos vêm da `calcular-hemodinamica-eco` (script determinístico), não da sua
   cabeça.
5. **Diâmetro VSVE estimado = aviso obrigatório.** Se a hemodinâmica usou diâmetro estimado, a nota carrega o alerta de
   erro quadrático e a ordem de priorizar tendência do VTI.
6. **Valvopatia quebra o VTI.** EA/IAo significativas invalidam o método de débito por VSVE — sinalize e não reporte DC
   com falsa precisão.
7. **POCUS é triagem, não laudo.** O olhômetro da FEVE e o EPSS são semiquantitativos. Em dúvida diagnóstica, recomende
   eco formal — não force precisão que a janela não dá.
8. **SAM é a armadilha mortal.** Obstrução dinâmica da VSVE em paciente hipovolêmico/hiperdinâmico se trata com VOLUME e
   RETIRADA de inotrópico — o oposto do reflexo. Se detectar, grite isso.

---

## 📁 Referências (leia a relevante)

- `references/01-modo-A-pocus.md` — Cutoffs e técnica do POCUS à beira-leito (VTI, VCI, TAPSE, EPSS, E/e' simplificado)
- `references/02-modo-B-laudo-formal.md` — Laudo formal: FEVE Simpson, strain, diastólica ASE 2016, valvas, VD completo
- `references/03-red-flags.md` — Emergências: tamponamento, TEP/cor pulmonale, SAM, derrame, parada
- `references/04-protocolos-focados.md` — RUSH, FATE, padrões ecocardiográficos de cada choque
- `references/05-nota-template.md` — Template da nota interpretativa pra prontuário

A skill **calcular-hemodinamica-eco** é invocada para todo número hemodinâmico (ela tem o script determinístico).

---

## Como responder a cada pedido

- **POCUS à beira-leito** (achados em texto solto): modo A. Sem red flag, juntar contratilidade, VCI e VTI num padrão de
  choque; chamar `calcular-hemodinamica-eco` com o que foi medido; nota + CONDUTA FINAL. Ex.: VE hiperdinâmico + VCI
  colapsável + VTI baixo = padrão hipovolêmico/distributivo: volume e reavaliar; se não corrigir, vasopressor.
- **Laudo formal** (foto ou PDF): modo B. Extrair FEVE Simpson, volumes, diástole graduada, PSAP e valvas, só o que está no
  laudo. FEVE baixa abre a nota como red flag.
- **SAM com gradiente na via de saída, em choque**: RED FLAG na frente, obstrução dinâmica da VSVE. Conduta
  CONTRAINTUITIVA: volume + suspender inotrópico/dobutamina + considerar betabloqueio + rever vasodilatador. Nunca escalar
  inotrópico.
