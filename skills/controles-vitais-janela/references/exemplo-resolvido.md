# Exemplo: da folha ao JSON

Folha fictícia do leito 05, de 31/12/25, janela de 24 h. Os campos seguem `gerador/schema-plantao.md`.

## A folha

Página 1, como está escrita:

| Hora | T | FR | FC | PA :00h | PA :30h | Glicemia | Sat. | Suporte |
|---|---|---|---|---|---|---|---|---|
| 07 | 36,4 | 18 | 88 | 118/62 (80) | | 142 | 96 | 2L |
| 09 | 36,6 | 92 | 19 | 122/64 (83) | | | 96 | 2L |
| 11 | 36,8 | 20 | 94 | 110/58 (75) | | 168 | 95 | 2L |
| 13 | 37,2 | 22 | 98 | 96/52 (66) | 88/46 (60) | | 94 | 2L |
| 15 | 37,9 | 24 | 104 | borrão (62) | | | 93 | 3L |
| 17 | 37,4 | 22 | 102 | 104/56 (72) | | 196 | 94 | 3L |
| 19 | 37,0 | 20 | 98 | 108/58 (74) | | | 95 | 3L |
| 21 | 36,8 | 19 | 94 | 112/60 (77) | | | 95 | 3L |
| 23 | 36,6 | 18 | 90 | 114/60 (78) | | 154 | 96 | 3L |
| 01 | 36,5 | 18 | 88 | 116/62 (80) | | | 96 | 3L |
| 03 | 36,4 | 17 | 86 | 118/62 (80) | | | 96 | 3L |
| 05 | 36,4 | 18 | 86 | 120/64 (82) | | 138 | 96 | 3L |

Página 2:

- Ganhos. SNE: 100 em cada uma das 12 linhas. Bomba "NORA": 5 às 13, 15 e 17 h; 3 de 19 a 05 h. Dil.: 50 às 07 e 19 h.
- Perdas. Diurese: 120, 100, 80, 60, 40, 50, 90, 110, 120, 130, 140, 150. Resíduo gástrico: 80 às 05 h.
  Evacuação: L ++ às 11 h.
- Rodapé de 24 h: `Ganhos hídrico 24h` 1.333, `D:` 1.190, `BH:` + 143.

Prescrição: Hyponor 4 ampolas em 234 ml de SG 5%.

## O JSON

```json
{
  "vitais": {
    "PAS": {"07": 118, "09": 122, "11": 110, "13": [96, 88], "15": "?", "17": 104,
            "19": 108, "21": 112, "23": 114, "01": 116, "03": 118, "05": 120},
    "PAD": {"07": 62, "09": 64, "11": 58, "13": [52, 46], "15": "?", "17": 56,
            "19": 58, "21": 60, "23": 60, "01": 62, "03": 62, "05": 64},
    "PAM": {"07": 80, "09": 83, "11": 75, "13": [66, 60], "15": 62, "17": 72,
            "19": 74, "21": 77, "23": 78, "01": 80, "03": 80, "05": 82},
    "FC": {"07": 88, "09": 92, "11": 94, "13": 98, "15": 104, "17": 102,
           "19": 98, "21": 94, "23": 90, "01": 88, "03": 86, "05": 86},
    "FR": {"07": 18, "09": 19, "11": 20, "13": 22, "15": 24, "17": 22,
           "19": 20, "21": 19, "23": 18, "01": 18, "03": 17, "05": 18},
    "SpO2": {"07": 96, "09": 96, "11": 95, "13": 94, "15": 93, "17": 94,
             "19": 95, "21": 95, "23": 96, "01": 96, "03": 96, "05": 96},
    "TAX": {"07": 36.4, "09": 36.6, "11": 36.8, "13": 37.2, "15": 37.9, "17": 37.4,
            "19": 37.0, "21": 36.8, "23": 36.6, "01": 36.5, "03": 36.4, "05": 36.4},
    "Dx": {"07": 142, "11": 168, "17": 196, "23": 154, "05": 138}
  },
  "sup_o2": "cateter O2 3 L/min",
  "dieta": "enteral por SNE",
  "evacuacao": "1x líquida (++)",
  "ganhos": [
    {"nome": "dieta SNE", "serie": {"07": 100, "09": 100, "11": 100, "13": 100, "15": 100, "17": 100,
                                    "19": 100, "21": 100, "23": 100, "01": 100, "03": 100, "05": 100}},
    {"nome": "NORA (bomba)", "serie": {"13": 5, "15": 5, "17": 5, "19": 3, "21": 3, "23": 3,
                                       "01": 3, "03": 3, "05": 3}},
    {"nome": "diluição", "serie": {"07": 50, "19": 50}}
  ],
  "perdas": [
    {"nome": "diurese", "serie": {"07": 120, "09": 100, "11": 80, "13": 60, "15": 40, "17": 50,
                                  "19": 90, "21": 110, "23": 120, "01": 130, "03": 140, "05": 150}},
    {"nome": "resíduo gástrico", "serie": {"05": 80}}
  ],
  "conferencia_enfermagem": {"ganhos": 1333, "diurese": 1190, "bh": 143},
  "infusoes_continuas": [{"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234}],
  "fontes": {"vitais": {"documento": "folha de controle", "data": "31/12/25"}}
}
```

## Por que cada escolha

- **09 h, FR 92 e FC 19 na folha:** colunas trocadas; pela fisiologia, FC 92 e FR 19.
- **13 h:** as leituras de :00h e :30h entram as duas, em lista.
- **15 h:** a PAM 62 é legível e fica; sistólica e diastólica são `"?"`.
- **Suporte:** o atual, 3 L/min. A mudança das 15 h, se importar, é evento do período.
- **NORA (bomba):** a série fica em `ganhos`, porque o volume entra no balanço, e o motor a usa como vazão do Hyponor.
- **Rodapé:** a enfermagem deixou o resíduo gástrico fora do `BH:`. As células somam ganhos 1.333, perdas 1.270 e
  balanço + 63 ml; o motor escreve + 63 e aponta a diferença no Conferir.
- **`avisos` fica de fora:** as células `"?"` e o rodapé já viram aviso no motor.
