# Estimativa do diâmetro da VSVE

O script faz duas estimativas, e as duas saem marcadas: o diâmetro da VSVE, tratado aqui, e a PAD pela VCI (`pad_fonte`;
regra em `references/01-formulas-cutoffs.md`, seção 5).

O diâmetro é estimado porque há fórmula validada e ele é mensurável em apenas ~73% dos pacientes críticos, enquanto o VTI
sai em >90%. A marca é `lvot_estimado: true`, com aviso em `warnings`.

## Peso do erro do diâmetro no débito

O diâmetro entra **ao quadrado** na área:

```
Área VSVE = 0.785 × D²
```

Logo, o erro do diâmetro é amplificado:

- erro de **5%** no diâmetro → ~**10%** de erro no VS
- erro de **10%** no diâmetro → ~**21%** de erro no VS

Com diâmetro estimado, a decisão segue a **tendência do VTI**: o VTI seriado no mesmo paciente é muito mais confiável que
o DC absoluto.

## Fórmula primária — Leye et al. 2009

```
D_VSVE (mm) = 5.7 × SC(m²) + 12.1
```

- Derivada em 382 pacientes sem doença valvar aórtica nem de aorta ascendente
- Independente do sexo após indexação à SC
- Validada em 173 pacientes com estenose aórtica (AVA calculada vs medida: r = 0,89)
- Os autores a descrevem como **salvaguarda** para "quando a medida é difícil ou impossível por TTE"

**Fonte:** Leye M et al. Size-adjusted LVOT diameter reference values. J Am Soc Echocardiogr 2009;22 (5):445-451.

## Recalibração para UTI — Cox/Wiersema 2022

Em 1177 pacientes críticos, a fórmula de Leye **superestimou** o diâmetro em média **+2,4 mm** (± 1,7; LoA −1,0 a +5,8
mm). O ajuste do intercepto para a população de UTI eliminou o viés.

```
D_VSVE_UTI (mm) = (5.7 × SC + 12.1) − 2.4        ← valor que o script usa
```

Diâmetro médio real na UTI: **21 ± 2 mm** (homens 22 ± 2; mulheres 20 ± 2). Determinantes: altura, peso, sexo.

**Fonte:** Cox EGM, Koeze J, van der Horst ICC, Wiersema R, et al. Calculated LVOT diameter for critically ill patients.
J Intensive Care 2022;10:31.

## Referência cruzada — mBSA capping (Murthi / protocolo FREE)

Usa a SC como diâmetro em cm, com teto:

```
SC ≤ 1.8       → D = 1.8 cm
1.8 < SC < 2.2 → D = SC (em cm)
SC ≥ 2.2       → D = 2.2 cm
```

O script traz este valor em `mbsa_referencia_mm`, para conferência rápida.

## Erro percentual dos outros métodos

Limite aceito na comparação com termodiluição: 30%.

| Método | Erro | Papel aqui |
|---|---|---|
| ε-SVR (Aligholizadeh 2020) | 33% | fora: exige variáveis extras |
| mBSA | 58% | conferência |
| SC crua como diâmetro | 91% | fora: os autores contraindicam a SC como substituta do diâmetro |

**Fonte:** Aligholizadeh E, Teeter W, Murthi S, et al. Cardiovasc Ultrasound 2020;18:37.

## O que o script faz

1. Com `lvot_diam_cm`: usa a medida e marca `lvot_diam_fonte: "MEDIDO"`.
2. Sem ele e com SC: estima por **Leye-Cox UTI**, marca `lvot_diam_fonte: "ESTIMADO (...)"` e `lvot_estimado: true`, e põe
   em `warnings` os três valores (Leye bruto, ajustado de UTI, mBSA).
3. Sem ele e sem SC: `lvot_diam_cm: null` e aviso; VS, DC e IC ficam sem valor.

## Limitação geométrica

A VSVE é **ovoide**, não circular (demonstrado por TC). Todo método de diâmetro 2D subestima a área verdadeira. Isso
vale para a medida e para a estimativa: a **tendência do VTI** é o parâmetro de confiança em UTI, e o DC absoluto é
ordem de grandeza.
