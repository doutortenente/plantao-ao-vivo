# Modo B: laudo formal do ecocardiograma transtorácico

Dados quantitativos do ecocardiografista. Fonte e campo ausente: "Regras da leitura" em
`skills/interpretar-ecocardiograma/SKILL.md`.

## 1. Função sistólica do VE

### FEVE por Simpson biplano (método dos discos)

Padrão-ouro de superfície: endocárdio traçado em diástole e sístole nas apicais 4C e 2C, sem os músculos papilares.

Valores (ASE/EACVI 2015):

- FEVE normal: 53 a 73% (homens 52 a 72%; mulheres 54 a 74%).
- Disfunção sistólica: < 52% (H) ou < 54% (M).
- Reduzida: 41 a 51% leve; 30 a 40% moderada; < 30% grave, emergência.

Volumes indexados:

- VDF normal até 74 mL/m² (H) e 61 mL/m² (M).
- VSF normal até 31 mL/m² (H) e 24 mL/m² (M).

Teichholz assume geometria simétrica: vale no VE sem alteração segmentar. Laudo só com Teichholz em paciente com IAM ou
alteração segmentar: a nota aponta essa limitação.

Strain longitudinal global (GLS): detecta disfunção subclínica com FEVE ainda normal. Normal mais negativo que −18% a
−20%; quanto menos negativo, pior.

Fonte: Lang RM, Badano LP, Mor-Avi V, et al. ASE/EACVI Chamber Quantification. J Am Soc Echocardiogr 2015;28:1-39.

## 2. Função diastólica: algoritmo ASE/EACVI 2016

### Passo 1 (FEVE normal): quatro variáveis

1. e' septal < 7 cm/s ou e' lateral < 10 cm/s.
2. E/e' médio > 14.
3. Velocidade da regurgitação tricúspide > 2,8 m/s.
4. Volume do AE indexado (VAEi) > 34 mL/m².

Menos de 50% positivas: diástole normal. Exatamente 50%: indeterminada. Mais de 50%: disfunção diastólica.

### Passo 2: grau e pressão de enchimento

- Grau I (relaxamento prejudicado): E/A < 0,8 e E ≤ 50 cm/s; pressão de enchimento normal.
- Grau II (pseudonormal): E/A 0,8 a 2,0 com 2 critérios positivos ou mais; pressão elevada.
- Grau III (restritivo): E/A > 2,0; pressão elevada.

Limitação: correlação modesta com a PCP invasiva (r ~0,17 a 0,46) e ~30% de indeterminados em alguns estudos. Em caso
complexo, o cateter segue como referência.

Fonte: Nagueh SF et al. ASE/EACVI Diastolic Function. J Am Soc Echocardiogr 2016;29:277-314.

## 3. Ventrículo direito e acoplamento VD-AP

- TAPSE < 17 mm: disfunção.
- S' tricúspide < 9,5 cm/s: disfunção.
- FAC (variação fracional de área) < 35%: disfunção.
- RIMP/Tei > 0,40 (pulsado) ou > 0,55 (tecidual): disfunção global do VD.
- TAPSE/PSAP < 0,36 mm/mmHg: desacoplamento VD-AP (pior prognóstico em IC e HP).
- Sinal 60/60 (tempo de aceleração pulmonar < 60 ms e gradiente da RT < 60 mmHg): cor pulmonale agudo ou TEP.

Fonte: Rudski LG et al. ASE Right Heart. J Am Soc Echocardiogr 2010;23:685-713.

## 4. Pressão pulmonar

- PSAP normal ≤ 35 mmHg. A fórmula pelo jato tricúspide e a PAD pela VCI (3, 8 ou 15 mmHg) estão em `pocus.md`; a
  conta sai do `calcular-hemodinamica.py`.
- A pressão média e a diastólica da AP podem constar no laudo formal.

## 5. Valvas

Estenose aórtica (EA) e insuficiência aórtica (IAo) significativas invalidam o débito pelo VTI da VSVE. Com uma delas no
laudo, a nota aponta a limitação e fica sem o valor do débito.

- EA: gradiente médio, área valvar (AVA) e velocidade máxima; leve, moderada ou grave.
- IM e IT: leve, moderada ou grave, por área do jato, PISA ou vena contracta.
- SAM: obstrução dinâmica em `emergencias-no-eco.md`.

## 6. RVS e perfil (laudo mais dado invasivo)

RVS = (PAM − PVC) / DC × 80, normal de 800 a 1200 dynes·s·cm⁻⁵. O `calcular-hemodinamica.py` calcula a partir das
medidas:

- VTI, diâmetro da VSVE e FC do laudo: DC.
- Mais PAM e PVC: RVS. PVC invasiva com cateter; sem cateter, o script a estima pela VCI máxima e mínima
  (semiquantitativa).
- Mais peso e altura: IC, que entra no perfil junto com a RVS.

O DC pronto do laudo não é campo do script: sem o VTI, a nota cita o DC com a fonte e fica sem a RVS.

## O que o laudo formal entrega

1. FEVE quantificada (Simpson) e volumes indexados.
2. Diástole graduada, com a pressão de enchimento.
3. VD completo: TAPSE, S', FAC, RIMP e acoplamento.
4. Valvopatias graduadas, inclusive as que invalidam o VTI.
5. PSAP medida pelo jato tricúspide.

O laudo tem a precisão e chega depois; o POCUS do plantão completa a foto hemodinâmica do momento.
