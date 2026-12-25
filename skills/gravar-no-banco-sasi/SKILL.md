---
name: gravar-no-banco-sasi
description: >
  Lê folha, laudo, prescrição ou texto e monta o JSON auditado do banco SASI (Supabase), grava com "deploy" e exporta
  a passagem de turno e a prescrição ordenada por sistema. SÓ com pedido explícito.
  Use quando ele pedir "ingerir leito X", "deploy", "salvar no Supabase", "exportar turno para o SASI", "passagem do
  SASI" ou "ordenar prescrição". Foto de folha, exame ou prescrição sem esse pedido é do plantão: skills plantao e
  ler-folha-de-controle; paciente novo, admissao-uti; evolução em Word, plantao.
---

# SASI: ingestão e exportação

Duas regras valem para toda saída:

- **Dado com fonte.** Campo ausente ou ilegível é `null`, com aviso em `source.warnings`. Valor estranho segue como
  está na fonte, com `requires_review: true`.
- **Conta no script.** Você lê e transcreve as células; máximo, mínimo, contagem, balanço e dose saem do motor.
  Conversão de unidade, P/F e conferência da PAM saem de `gerador/motor/conversoes.py`.

## Escolher a saída

| Pedido | Saída | Abrir |
|---|---|---|
| "ingerir leito X", ou material com pedido de ingestão | JSON `sasi-ocr-ingest/v1`, no chat | seção Ingestão |
| "deploy", "salvar no Supabase" | o mesmo JSON, gravado pelo MCP | seção Gravação |
| "exportar turno", "passagem" do SASI | passagem de um leito ou painel da UTI | `references/passagem-de-turno.md` |
| "ordenar prescrição", "exportar prescrição" | prescrição em 7 blocos, em texto, fora do banco | `references/prescricao-ordenada-por-sistema.md` |
| evolução do leito | é da skill `skills/plantao/SKILL.md` | - |

Exportação sem dado no chat: peça o JSON do painel ou a folha do leito.

## Ingestão

1. **Leito e UTI.** Sem eles na fonte, pergunte antes de extrair.
2. **Tipo do documento** (`source.type`). Em dúvida entre dois, diga o provável e faça uma pergunta curta.

   | `source.type` | Pistas |
   |---|---|
   | `folha_enfermagem` | grade horária com PA, FC, FR, TAX e balanço |
   | `lab_bioquimica` | ureia, creatinina, sódio, potássio, bilirrubina, TGO, TGP |
   | `lab_hemograma` | Hb, Ht, leucócitos, plaquetas |
   | `lab_gasometria` | pH, pCO2, pO2, HCO3, BE, SatO2, lactato |
   | `lab_coag` | INR, TP, TTPA |
   | `lab_cultura` | material, crescimento, antibiograma (S, I ou R) |
   | `laudo_imagem` | "TC de", "RX de", "Conclusão:" |
   | `prescricao` | droga, dose, via, frequência |
   | `texto_livre` | evolução digitada ou ditada |

3. **Extrair** pelo tipo: `references/o-que-extrair-de-cada-documento.md`. Valor e unidade em campos separados. Vírgula
   decimal da fonte vira ponto no JSON (`37,5` é `"37.5"`).
4. **Hora.** `ts` é a hora da coleta ou da aferição, em ISO com `-03:00`. Sem hora na fonte: hora atual,
   `ts_inferred: true` e aviso.
5. **Calcular** com o motor (seção abaixo) e com o script das conversões
   (`references/o-que-extrair-de-cada-documento.md`, seção "Conversões, P/F e PAM").
6. **Auditar** cada valor pelas faixas de `references/auditoria-dos-valores-extraidos.md`.
7. **Escrever `impressao` e `conduta`:** um item da lista por problema ou por ordem, como mandam as partes 11 e 12 de
   `docs/BRIEFING.md`, seção "As doze partes".
8. **Montar o JSON** pelo contrato de `references/contrato-do-banco-e-do-json.md`; exemplo inteiro em
   `assets/exemplo-do-json-de-ingestao.json`. Cultura vai em `culturas` e laudo de imagem, em `laudos_imagem`; o exemplo
   de documento só com eles está no contrato. Conferir que o arquivo abre: `python3 -m json.tool payload.json`.

Tarefa do próximo turno vai uma vez só, em `pendencias: [{tarefa, prioridade}]`; a passagem lê desse campo.

## Conta: o motor

`python3 gerador/motor/evolucao.py --file leito.json`, na raiz do repositório. O arquivo leva um leito, ou
`{"meta": ..., "leitos": [...]}`:

```json
{
  "leito": "07", "nome": "PACIENTE FICTÍCIO", "peso_kg": 70,
  "vitais": {"PAM": {"07": 90, "09": 60, "11": 70}, "FC": {"07": 80, "09": 112, "11": 100}},
  "ganhos": [{"nome": "dieta enteral", "serie": {"07": 50, "09": 50}}],
  "perdas": [{"nome": "diurese", "serie": {"07": 100, "09": 200}}],
  "infusoes_continuas": [{"droga": "Noradrenalina", "ampolas": 4, "diluente_ml": 234, "ml_h": {"07": 4, "09": 6}}],
  "conferencia_enfermagem": {"bh": -100}
}
```

- Saída: máximo e mínimo de cada sinal, com a contagem fora do limiar; diurese e BH pela soma das células; dose de
  cada bomba. O texto vem na forma da evolução: use os números.
- Os avisos saem à parte, no rodapé "conferir": leve para `source.warnings` os de leitura e de conta (célula ilegível,
  folha que diverge da soma, item fora do dicionário).
- Célula ilegível é `"?"`. O total escrito na folha vai em `conferencia_enfermagem`, que só confere.
- Campos: `gerador/schema-plantao.md`. Limiares: `docs/BRIEFING.md`, seção "Limiares".

## Gravação

Com "deploy" ou "salvar no Supabase", abra `references/tabelas-do-banco-e-codigos-de-tipo.md` e grave pelo MCP:

1. `sasi_deploy_ingest` recebe o JSON sem `culturas` e `laudos_imagem` e grava `eventos_clinicos`, `evolucoes` e
   `pendencias`. JSON só com cultura ou laudo de imagem pula este passo; o paciente é o ativo da UTI e do leito.
2. Pelo MCP do Supabase entram as outras tabelas: `janelas_24h` (sinais vitais do período), `atbs`, `culturas` e
   `antibiograma` (da chave `culturas`), `dispositivo_episodios`.
3. `laudos_imagem` fica no JSON: o contrato não tem tabela para laudo de imagem.
4. Responda com o que foi gravado por tabela, o que ficou só no JSON e os avisos.

Sem esse pedido, a entrega é o JSON.

## Referências

- `references/contrato-do-banco-e-do-json.md`: tabelas `pacientes`, `evolucoes` e `eventos_clinicos` e os campos do
  JSON. Abrir ao montar o payload.
- `references/o-que-extrair-de-cada-documento.md`: o que extrair de cada documento, o comando das conversões, os seis
  componentes do SOFA e o que é pendência. Abrir em toda ingestão.
- `references/auditoria-dos-valores-extraidos.md`: faixas possíveis, coerência entre valores e a marca de cada desvio.
  Abrir depois de extrair.
- `references/passagem-de-turno.md`: modelos da passagem de um leito e do painel. Abrir ao exportar turno.
- `references/prescricao-ordenada-por-sistema.md`: os 7 blocos, o formato da linha e a checagem de segurança. Abrir ao
  ordenar prescrição.
- `references/tabelas-do-banco-e-codigos-de-tipo.md`: antibiótico, cultura, dispositivo, janela de sinais vitais e os
  códigos de `tipo`. Abrir ao escolher o `tipo` de um evento e antes de gravar.
