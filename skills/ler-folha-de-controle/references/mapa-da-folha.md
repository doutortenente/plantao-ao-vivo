# Mapa da folha de controle

Modelo `Mod . 0120-01 - G.I.Press`. Cada leito tem frente e verso, em páginas seguidas do PDF.

## Frente: "PLANEJAMENTO ASSISTENCIAL TERAPIA INTENSIVA ADULTO"

**Etiqueta**

| Na etiqueta | Campo em `pacientes` |
|---|---|
| Num. Atd. | `numero_de_atendimento` |
| Pac: número, depois o nome | `prontuario` e `nome` |
| Data Int. | `internado_em` |
| Idade, Sexo | `idade_anos`, `sexo` |
| Leito | `leito_na_folha` |

Embaixo dela: `Data` (a da folha, à mão), `Alergias` e `Recomendações`.

**Grade.** Linhas de 7 a 18 e de 19 a 6. As aferições costumam estar nas ímpares: 7, 9, 11, 13, 15, 17, 19, 21, 23, 1, 3, 5. Entre os dois blocos há carimbo e assinatura, que às vezes cortam uma linha.

| Coluna | Campo |
|---|---|
| T | `tax` |
| FR | `fr` |
| FC | `fc` |
| Pressão Arterial, :00h e :30h, "Sist/Diast (Méd)" | `pas`, `pad`, `pam`; a de :30h em outra linha, com `minuto` 30 |
| Glicemia mg/dl | `dx` |
| Saturação Arterial | `spo2` |
| Dor, PVC, RASS | Quase sempre em branco |
| Duas colunas sem título | Costumam trazer "AA" ou o suporte |
| Cateter O2, Nebulização, Modalidade, Peep, FiO2 | `suporte_de_o2` e `tipo_de_suporte` |

Barra ou "x" entre sistólica e diastólica é a mesma coisa. A vírgula da temperatura às vezes é um algarismo pequeno no alto.

## Verso: "Controle de dor" e "Ganhos / Perdas"

Não tem nome nem leito. No alto, a grade de dor (quase sempre vazia), `Última evacuação`, `Peso Seco` e `Peso`.

**Ganhos**

- Nutrição: 3 colunas com o título à mão (dieta, água, VO, SNE, suco)
- Endovenoso (bomba de infusão): 7 colunas com o nome da droga à mão. É daqui que sai `vazoes_das_bombas`; a mesma droga em duas colunas leva `coluna`
- Infus. Rápida: 2 colunas. Na segunda, `item` "Infus. Rápida 2"
- Dil.: símbolo ou número. Legenda impressa: + 10, ○ 20, * 50, △ 100, ▲ 250 ml

**Perdas**

- Diurese, SNG/SNE, Evacuação e colunas livres (dreno, resíduo gástrico, UF, hemodiálise)

**Evacuação.** P pastosa, L líquida, E endurecida, ME melena, SC sangue e coágulos. + pequena, ++ média, +++ grande. Mais de uma: contar as marcas e dizer as horas ("2x ++P (9 e 15 h)").

**Rodapés**

| Na folha | O que é |
|---|---|
| Faixa cinza depois das 18 h e depois das 6 h | Total de cada coluna. O da diurese vai em `diurese_ml` |
| Ganhos, Perdas e Balanço 6h - 18h; os mesmos de 19h - 6h | `ganhos_ml`, `perdas_ml`, `bh_ml` |
| Ganhos hídrico 24h, `D:`, `BH:` | O total do dia, quando preenchido |

`rodape_do_balanco` tem uma linha por folha, com o total do período que as células transcritas cobrem: o de 24 h, se está escrito; se só o diurno está fechado e a folha para nele, o do diurno. Total de outro período fica nulo, porque o banco o compara com a soma de todas as células. Os totais dos dois turnos não se somam à mão.
