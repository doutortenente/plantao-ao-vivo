# Eco no JSON do banco SASI

Contrato do JSON: `skills/gravar-no-banco-sasi/references/contrato-do-banco-e-do-json.md`. Gravação pelo MCP:
`skills/gravar-no-banco-sasi/SKILL.md`, seção "Gravação". Aqui fica só o que é próprio do eco.

## Onde vai cada valor

| Valor | No JSON |
|---|---|
| medida do eco ou resultado do script (débito, IC, RVS, PSAP, VCI, FEVE) | um item em `laudos_imagem[].achados` e o mesmo texto, com a data, em `source.warnings` |
| FC e PAM medidas na hora do eco | `eventos_clinicos`, com `tipo` `fc` e `pam` |
| leitura do eco em uma frase | `laudos_imagem[].conclusao` |

As medidas do eco estão sem código no vocabulário de `tipo`
(`skills/gravar-no-banco-sasi/references/tabelas-do-banco-e-codigos-de-tipo.md`): ficam no JSON e entram na tabela
quando o banco tiver o código delas.

## Como montar

1. **Um achado por número**: nome, valor, unidade e, entre parênteses, a origem. Só número da fonte ou da saída do script.
2. **Estimativa escrita no achado**: quando a saída do script trouxer `lvot_estimado: true`, o achado diz "diâmetro da
   VSVE estimado"; quando trouxer `pvc_fonte` "PAD estimada VCI", diz "PVC estimada pela VCI".
3. **Avisos do script** (`flags` e `warnings`): vão para `source.warnings`.
4. **`confidence_overall`**: medida direta limpa, perto de 0,95; estimativa ou janela ruim, perto de 0,7; valor inferido,
   abaixo de 0,6.
5. **Data e hora**: as do eco. Sem hora, a hora atual em America/Sao_Paulo, com aviso.
6. **Leito e UTI** vêm da conversa; faltando um deles, perguntar antes de montar o `target`.

## Exemplo

```json
{
  "$schema": "sasi-ocr-ingest/v1",
  "extracted_at": "2026-06-29T08:05:00-03:00",
  "source": {
    "type": "laudo_imagem",
    "fonte": "claude_ocr",
    "confidence_overall": 0.7,
    "warnings": [
      "sem código no banco, eco de 29/06/2026: Débito cardíaco 5,63 L/min (VTI 18 cm, FC 92 bpm, diâmetro da VSVE estimado)",
      "sem código no banco, eco de 29/06/2026: RVS 711 dynes·s·cm⁻⁵ (PVC estimada pela VCI)"
    ]
  },
  "target": {"uti": "UTI2", "leito": "4", "paciente_id": null},
  "paciente_upsert": null,
  "evolucao_snapshot": null,
  "eventos_clinicos": [
    {"ts": "2026-06-29T08:00:00-03:00", "tipo": "fc", "valor_num": 92, "unidade": "bpm", "fonte": "claude_ocr",
     "confidence": 0.95, "source_text": "FC 92", "requires_review": false},
    {"ts": "2026-06-29T08:00:00-03:00", "tipo": "pam", "valor_num": 65, "unidade": "mmHg", "fonte": "claude_ocr",
     "confidence": 0.95, "source_text": "PAM 65", "requires_review": false}
  ],
  "laudos_imagem": [
    {
      "tipo_exame": "EcoTT",
      "data": "2026-06-29",
      "achados": [
        "Débito cardíaco 5,63 L/min (VTI 18 cm, FC 92 bpm, diâmetro da VSVE estimado)",
        "RVS 711 dynes·s·cm⁻⁵ (PVC estimada pela VCI)"
      ],
      "conclusao": "Débito normal com RVS baixa, semiquantitativa."
    }
  ],
  "pendencias": []
}
```

Eco dentro da evolução do plantão: `skills/interpretar-ecocardiograma/SKILL.md`, seção "Escrever a nota".
