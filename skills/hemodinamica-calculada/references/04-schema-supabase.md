# Eventos de eco no banco SASI

O evento de eco entra na tabela `eventos_clinicos` com `tipo: "custom"` e o subtipo em `valor_json`. A saída desta skill
é o payload; quem grava é a Edge Function.

Schema das tabelas (`eventos_clinicos`, `evolucoes`, `pacientes`): `skills/sasi-ingest-export/SKILL.md`. Aqui fica só o
que é próprio do eco.

## Evento

```json
{
  "ts": "2026-06-29T08:00:00-03:00",
  "tipo": "custom",
  "valor_num": 2.88,
  "valor_json": {
    "dominio": "ecocardiograma",
    "subtipo": "indice_cardiaco",
    "unidade": "L/min/m2",
    "fonte_medida": "vti_vsve",
    "lvot_estimado": true
  },
  "unidade": "L/min/m2",
  "fonte": "claude_ocr",
  "confidence": 0.7,
  "source_text": "VTI 18, FC 92, diâmetro estimado",
  "requires_review": true
}
```

- `valor_num`: o número principal do evento (ex: o IC, o DC, a PSAP).
- `valor_json.subtipo`: identifica a medida (lista abaixo).
- `valor_json.lvot_estimado`: obrigatório nos eventos derivados do débito com diâmetro estimado, junto com
  `requires_review: true`.
- `fonte`: `claude_ocr` quando extraído de imagem/laudo; `manual` quando digitado pelo Dr. Nicolas.

## Subtipos (`valor_json.subtipo`)

**Débito:**

- `volume_sistolico` (mL) · `debito_cardiaco` (L/min) · `indice_cardiaco` (L/min/m2) · `indice_sistolico` (mL/m2) ·
  `lvot_vti` (cm) · `lvot_diametro` (cm)

**Resistência / pressão:**

- `rvs` (dynes·s·cm-5) · `irvs` (dynes·s·cm-5·m2) · `psap` (mmHg) · `pad_estimada` (mmHg)

**VCI / fluido-resp:**

- `vci_max` (cm) · `vci_min` (cm) · `vci_colapsabilidade` (%) · `vci_distensibilidade` (%) · `delta_vpeak` (%) ·
  `delta_vti_plr` (%)

**Diástole / função:**

- `e_sobre_elinha` · `feve` (%) · `tapse` (mm) · `fac` (%)

## Como montar o payload

1. **Um evento por número relevante**, para a tendência de 72 h sair do banco (ex.: IC seriado).
2. **Flags clínicas do script** (RVS baixa, PSAP alta, IC baixo) viram `requires_review: true` no evento correspondente.
3. **`confidence`** reflete a qualidade do input: medida direta limpa ~0,95; estimativa/janela ruim ~0,7; valor
   inferido <0,6.
4. **`ts`** = hora em que o eco foi feito. Sem hora: a hora atual em America/Sao_Paulo e uma nota em `source.warnings`.
5. **Leito e UTI** vêm da conversa; faltando um deles, perguntar antes de montar o `target`.

## Payload completo (`sasi-ocr-ingest/v1`)

```json
{
  "$schema": "sasi-ocr-ingest/v1",
  "extracted_at": "2026-06-29T08:05:00-03:00",
  "source": {
    "type": "laudo_imagem",
    "fonte": "claude_ocr",
    "confidence_overall": 0.7,
    "warnings": ["diâmetro VSVE estimado (Leye-Cox) — débito absoluto com cautela"]
  },
  "target": { "uti": "UTI2", "leito": "4", "paciente_id": null },
  "paciente_upsert": null,
  "evolucao_snapshot": null,
  "eventos_clinicos": [
    { "ts": "...", "tipo": "custom", "valor_num": 5.63,
      "valor_json": {"dominio":"ecocardiograma","subtipo":"debito_cardiaco","unidade":"L/min","lvot_estimado":true},
      "unidade": "L/min", "fonte": "claude_ocr", "confidence": 0.7,
      "source_text": "VTI 18 / FC 92", "requires_review": true },
    { "ts": "...", "tipo": "custom", "valor_num": 711,
      "valor_json": {"dominio":"ecocardiograma","subtipo":"rvs","unidade":"dynes.s.cm-5","lvot_estimado":true,
                     "pvc_estimada":true},
      "unidade": "dynes.s.cm-5", "fonte": "claude_ocr", "confidence": 0.7,
      "source_text": "PAM 65, PAD VCI 15", "requires_review": true }
  ]
}
```

`evolucao_snapshot` é `null` quando o eco é evento isolado: os valores vão só em `eventos_clinicos`, ligados à evolução
ativa do dia. Quando o Dr. Nicolas pedir o eco dentro da evolução, a `analise-ecott` escreve a síntese no campo `hemo` do
snapshot.
