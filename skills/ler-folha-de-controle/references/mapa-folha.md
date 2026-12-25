# Mapa da folha: Beneficência Portuguesa, UTI Adulto

Duas páginas por leito. O campo do JSON de cada coluna está no `SKILL.md`, seção Mapa de extração.

## Cabeçalho

- `Pac:` código e nome; `Idade`, `Sexo`, `Bloco: UTI ADULTO 2`, `Quarto`, `Leito`.
- `Data Int.`: data da internação. `Data`, manuscrita no topo: data da folha.
- Tarjas ALERGIA, DIABÉTICO e CONTATO: a alergia se confere com o campo `alergia` do leito.

## Página 1: sinais vitais

Grade por hora, com aferição a cada 2 h: 07, 09, 11, 13, 15 e 17 h no diurno; 19, 21, 23, 01, 03 e 05 h no noturno.
Folha preenchida nas horas pares usa as horas pares na chave.

Colunas, da esquerda para a direita:

1. Hora
2. T (ºC)
3. FR (rpm)
4. FC (bpm)
5. Pressão arterial em `:00h` e `:30h`, na forma `Sist/Diast (Méd)`
6. Glicemia (mg/dl); o amarelo destaca o pico
7. Saturação arterial (%)
8. Dor, PVC e RASS, quase sempre em branco
9. Suporte ventilatório: Cateter O2 (L/min), Nebulização, Modalidade, Peep, FiO2. "AA" é ar ambiente; "1L" e "2L",
   cateter nasal

O carimbo e a assinatura da enfermagem cruzam as linhas: leia o número da célula, por baixo deles.

## Página 2: ganhos e perdas

O "Controle de dor", no topo, costuma vir vazio.

**Ganhos** (as colunas mudam por leito: leia o cabeçalho manuscrito)

- Nutrição: VO, Dieta, SNE, Água, Med
- Endovenoso (bomba de infusão): rótulos à mão (NORA, HC, nome da droga)
- Infus. Rápida
- Dil.: volume de diluição, pela legenda impressa: + 10 ml, O 20 ml, * 50 ml, △ 100 ml, ▲ 250 ml

**Perdas**

- Diurese, SNG/SNE, Evacuação, Resíduo Gástrico, Dreno/SVD
- Dreno/SVD serve a duas perdas: o rótulo manuscrito diz se é sonda vesical ou dreno, e dele sai o nome do item
  (`SKILL.md`, Mapa de extração)
- A última célula da Diurese é uma célula como as outras; o total fica no rodapé

**Rodapés** (`conferencia_enfermagem`)

| Rodapé | Campo |
|---|---|
| `Ganhos 6h-18h` e `Ganhos 19h-6h`; `Ganhos hídrico 24h` | `ganhos` |
| `Perdas 6h-18h` e `Perdas 19h-6h` | `perdas` |
| `D:` | `diurese` |
| `Balanço 6h-18h` e `Balanço 19h-6h`; `BH:` | `bh` |

Janela de 24 h: o rodapé de 24 h. Recorte ou folha parcial: o do turno transcrito. Total que a folha não traz fica fora
do campo.

**Evacuação** (legenda impressa): P pastosa, L líquida, E endurecida, ME melena, SC sangue e coágulos; + pequena,
++ média, +++ grande.

## Faixa de releitura

Valor fora da faixa pede nova leitura na imagem ampliada. Se a célula diz isso mesmo, o valor fica e a dúvida vai para
`avisos`.

| Sinal | Faixa |
|---|---|
| PAS | 50 a 260 mmHg |
| PAM | 30 a 200 mmHg, entre a diastólica e a sistólica da mesma célula |
| FC | 20 a 250 bpm |
| FR | 4 a 80 rpm |
| SpO2 | 50 a 100 % |
| TAX | 30 a 43 ºC |
| Dx | 20 a 800 mg/dl |
| Diurese da janela | 0 a 5.000 ml |
| BH da janela | -5.000 a +5.000 ml |

Letra no meio do número ("12O"): releia; sem certeza, `"?"`.
