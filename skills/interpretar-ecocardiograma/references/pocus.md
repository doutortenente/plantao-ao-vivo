# Modo A: POCUS à beira-leito

Medidas que o próprio intensivista faz: qualitativas ou semiquantitativas, com velocidade acima da precisão. Fonte de
cada número e pedido de eco formal: "Regras da leitura" em `skills/interpretar-ecocardiograma/SKILL.md`. A conta de VCI,
débito, PSAP, E/e' e fluido-responsividade sai do `calcular-hemodinamica.py` (passo 4 do `SKILL.md`).

## 1. Função sistólica do VE

### Olhômetro

A estimativa visual da FEVE por operador treinado concorda bem com o Simpson (diferença média < 2%).

- Hiperdinâmico (> 70%): a cavidade quase oblitera na sístole ("kissing walls"); pensar em hipovolemia ou vasoplegia.
- Normal (52 a 72%).
- Reduzido (~35 a 50%).
- Gravemente reduzido (< 35%): emergência.

### EPSS (separação entre o septo e o ponto E), modo M no PLAX

Distância entre o ponto E da mitral (abertura máxima) e o septo interventricular.

- EPSS > 7 mm: FEVE reduzida (< 50%).
- EPSS ≥ 13 mm: FEVE gravemente reduzida (< 35%).
- Perde a validade com estenose mitral, insuficiência aórtica (o jato empurra o folheto) e HVE grave.

Fonte: McKaigney CJ et al. Am J Emerg Med 2014;32:493-497.

### MAPSE (excursão do plano anular mitral), adjunto

Normal > 10 mm; < 8 mm sugere disfunção sistólica longitudinal.

## 2. Débito: VTI da VSVE

O intensivista mede o VTI (apical 5C, Doppler pulsado); sem o diâmetro medido, o script o estima (Leye-Cox).

- VTI normal: 18 a 22 cm.
- VTI < 18 cm: débito tende a baixo (volume ou contratilidade).
- VTI > 22 cm: débito tende a alto (vasoplegia ou hiperdinâmico).
- A tendência do VTI seriado é a melhor medida do POCUS, mais confiável que o débito absoluto.

## 3. Volume: veia cava inferior (VCI)

Medir 1 a 2 cm distal à junção com o AD (ou logo caudal às veias hepáticas), subcostal longitudinal, modo M ou B.

- Colapsabilidade (respiração espontânea) = (máx − mín) / máx × 100.
- Distensibilidade (ventilado) = (máx − mín) / mín × 100.

| VCI | PAD estimada |
|---|---|
| < 2,1 cm e colapso > 50% | baixa (~3 mmHg), tende a responsivo |
| situação intermediária | ~8 mmHg |
| > 2,1 cm e colapso < 50% | alta (~15 mmHg) |

Cortes de fluido-responsividade: distensibilidade > 18% (ventilado, Barbier); colapsabilidade > 40 a 50% (espontâneo).

PEEP alta, pressão intra-abdominal alta, VD insuficiente, volume corrente baixo e respiração espontânea ativa reduzem a
acurácia. VCI pletórica e fixa no tamponamento ou no cor pulmonale é sinal de emergência, e não de hipervolemia.

## 4. Função do VD

- TAPSE (modo M no anel tricúspide lateral, apical 4C focada no VD): normal > 17 mm; < 17 mm, disfunção do VD.
- S' tricúspide (Doppler tecidual): normal > 9,5 cm/s.
- VD/VE (apical 4C, diástole): normal ~0,67; > 0,9 a 1,0, dilatação patológica: pensar em sobrecarga aguda (TEP) ou
  crônica.

## 5. Pressão pulmonar

PSAP = 4 × (VRT)² + PAD, com VRT = pico do jato de regurgitação tricúspide (Doppler contínuo, m/s) e PAD estimada pela
VCI. PSAP > 35 mmHg: hipertensão pulmonar provável.

## 6. Diástole simplificada: E/e'

E pelo Doppler pulsado na ponta dos folhetos mitrais; e' pelo Doppler tecidual no anel septal, lateral ou nos dois.

- E/e' médio > 14: pressão de enchimento do VE elevada (congestão).
- e' septal < 7 cm/s ou lateral < 10 cm/s: disfunção diastólica.

## 7. Fluido-responsividade

- Elevação passiva das pernas (PLR) e novo VTI: ΔVTI ≥ 10% = responsivo. Vale em FA e em respiração espontânea; é o
  teste mais robusto à beira-leito.
- ΔVpeak aórtico > 12%: VM passiva e ritmo sinusal.
- Distensibilidade da VCI > 18%: ventilado.

## O que o POCUS responde em 2 minutos

1. A bomba funciona? FEVE no olhômetro e EPSS.
2. O tanque está cheio ou vazio? VCI e responsividade.
3. O VD aguenta? TAPSE e VD/VE.
4. Há ameaça imediata? `emergencias-no-eco.md`.

A força do POCUS é a triagem e a tendência; a precisão fina vem do eco formal (`laudo-formal.md`).
