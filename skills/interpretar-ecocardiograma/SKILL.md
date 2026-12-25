---
name: interpretar-ecocardiograma
description: >
  Interpreta o ecocardiograma do adulto em UTI, do POCUS à beira-leito ou do laudo formal: procura primeiro as
  emergências (tamponamento, TEP, obstrução dinâmica da VSVE com SAM, FEVE gravemente reduzida, derrame pericárdico),
  classifica VE, VD, função diastólica, valvas e volume, e entrega a nota interpretativa com a conduta. Use quando
  chegar foto, print ou PDF de laudo de eco, achados ou medidas de eco à beira-leito (FEVE, VTI, VCI, TAPSE, EPSS,
  E/e', PSAP), ou pedidos como "analisa o eco", "interpreta o ecocardiograma", "lê esse laudo", "avalia a função",
  "POCUS do leito X", "eco focado", "como está o VD?", "tem tamponamento?", "avalia derrame". Para só calcular
  débito, RVS ou PSAP a partir de números, a skill é calcular-hemodinamica.
---

# Análise do ecocardiograma na UTI

Entrada: foto, PDF ou texto do eco. Saída: nota interpretativa para o prontuário, com as emergências na frente e a
conduta no fim. Outros pedidos: só números hemodinâmicos, `skills/calcular-hemodinamica/SKILL.md`; evolução do dia,
`skills/plantao/SKILL.md`; admissão, `skills/admissao-uti/SKILL.md`.

## 1. Reconhecer a fonte

| | Modo A: POCUS | Modo B: laudo formal |
|---|---|---|
| Quem fez | o intensivista, à beira-leito | o ecocardiografista |
| Pistas | medidas pontuais (VTI, VCI, TAPSE, EPSS), FEVE no olhômetro, descrição informal | cabeçalho de laudo, Simpson biplano, strain (GLS), volumes indexados, PSAP medida, diástole graduada |
| Confiança | qualitativa ou semiquantitativa | quantitativa |
| Cortes | [references/pocus.md](references/pocus.md) | [references/laudo-formal.md](references/laudo-formal.md) |

Fonte mista: cada achado segue os cortes da origem dele. Fonte ambígua: seguir com o modo mais provável.

## 2. Procurar as emergências

Antes de qualquer cálculo, comparar os achados com [references/emergencias-no-eco.md](references/emergencias-no-eco.md):

- Tamponamento: colapso diastólico das câmaras direitas, coração oscilante, variação respiratória exagerada dos
  fluxos, VCI pletórica.
- TEP ou cor pulmonale agudo: McConnell, septo em D, VD/VE > 0,9 a 1,0, sinal 60/60.
- SAM com obstrução dinâmica da VSVE: gradiente alto na VSVE com VE hiperdinâmico ou hipovolêmico. Conduta: volume e
  retirada do inotrópico, o oposto do reflexo no choque.
- FEVE gravemente reduzida ou VE dilatado.
- Derrame pericárdico, com o tamanho.

Emergência presente abre a nota e a resposta.

## 3. Classificar, com a fonte de cada número

- VE sistólico: FEVE (Simpson, olhômetro ou EPSS), VTI, classe.
- VE diastólico: algoritmo ASE/EACVI 2016 no modo B; E/e' simplificado no modo A.
- VD: TAPSE, S', FAC, VD/VE, PSAP.
- Valvas: estenose e insuficiência relevantes. Estenose ou insuficiência aórtica significativa invalida o débito pelo
  VTI: a nota diz isso e fica sem o valor do débito.
- Volume: diâmetro da VCI, colapsabilidade (espontâneo) ou distensibilidade (ventilado).

Choque ou hipotensão sem causa definida: roteiro RUSH ou FATE e o padrão de cada choque em
[references/protocolos-e-choque.md](references/protocolos-e-choque.md).

## 4. Calcular pelo script

Com VTI, diâmetro da VSVE, VCI, jato tricúspide (VRT), PAM ou E/e', a conta sai do `calcular-hemodinamica.py`. Da raiz
do repositório, só com os campos que a fonte traz:

```bash
python3 skills/calcular-hemodinamica/scripts/calcular-hemodinamica.py --json '{"lvot_vti_cm":14,"vci_max_cm":1.2,"vci_min_cm":0,"ventilado":false,"pam_mmhg":58}'
```

- Os campos e as unidades estão no começo do script; o uso completo, em `skills/calcular-hemodinamica/SKILL.md`.
- Campo ausente devolve o derivado `null` e um aviso em `warnings`. O débito precisa de VTI, FC e diâmetro; sem o
  diâmetro medido, o script o estima por peso e altura.
- `lvot_estimado: true`: a nota leva o aviso de erro quadrático e a prioridade da tendência do VTI.

## 5. Escrever a nota

Modelo e exemplos de linha em [references/modelo-da-nota.md](references/modelo-da-nota.md). Entrega padrão: a nota, com
a conduta, as doses e as metas isoladas no fim. Com pedido de "salvar" ou "manda pro banco", sai também o JSON do eco
para o banco (`references/modelo-da-nota.md`, seção "Payload do banco").

Eco dentro da evolução do plantão: uma linha com a data em `exames_complementares` do JSON
(`gerador/schema-plantao.md`), na forma de `docs/BRIEFING.md`.

## Regras da leitura

1. A nota traz só o que está na imagem ou na descrição. Achado ausente: "não avaliado" (no modo B,
   "não consta no laudo"), ou a linha sai.
2. Cada número leva a fonte em toda a nota: "FEVE 30% (Simpson, laudo)" é quantitativo, de alta confiança; "FEVE ~30%
   (olhômetro, POCUS)" é semiquantitativo. A diferença muda a conduta.
3. POCUS é triagem: olhômetro e EPSS são semiquantitativos. Dúvida diagnóstica: recomendar eco formal.
4. RVS com PVC estimada pela VCI é semiquantitativa: vale a tendência.

## Referências

| Arquivo | O que traz | Quando abrir |
|---|---|---|
| `references/pocus.md` | cortes e técnica à beira-leito: FEVE no olhômetro, EPSS, MAPSE, VTI, VCI, VD, PSAP, E/e', fluido-responsividade | fonte no modo A |
| `references/laudo-formal.md` | cortes do laudo: Simpson, volumes, strain, diástole 2016, VD completo, valvas | fonte no modo B |
| `references/emergencias-no-eco.md` | sinais, armadilhas e conduta das emergências; eco na parada; ordem de varredura | sempre, no passo 2 |
| `references/protocolos-e-choque.md` | RUSH, FATE e o padrão do eco em cada choque | choque ou hipotensão sem causa definida |
| `references/modelo-da-nota.md` | modelo da nota e exemplos de aviso, impressão e conduta | ao escrever a nota |
| `references/casos-resolvidos.md` | três casos resolvidos: POCUS, laudo formal e SAM | dúvida de como juntar os passos |
