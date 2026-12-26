---
name: gravar-no-sasi
description: >
  Lê e grava dados clínicos no banco SASI (Supabase). Use só com pedido explícito do Dr. Nicolas: "ingerir leito NN",
  "salvar no Supabase", "deploy", "manda pro banco", "o que tem no SASI do leito NN". Foto de folha de enfermagem,
  controles, laboratório ou prescrição, sozinhos, NÃO são esse pedido: plantão vai para gerar-evolucao-e-ficha, folha de
  controle para transcrever-folha-de-controle, admissão para escrever-admissao-uti.
---

# Gravar no SASI

**Ler o banco à vontade. Gravar, alterar ou apagar linha, só com ordem dele** ("deploy", "salvar no Supabase"). Ordem vale
para o que foi mostrado, não para o próximo leito. Apagar: mostrar antes quais linhas saem e esperar "prosseguir".

O acesso é pelo MCP do Supabase. Nenhum código deste repositório toca no banco.

## Referências

- `references/tabelas-do-banco.md`: tabelas, regras de gravação e formato do payload. **Ler antes de gravar.**
- `references/o-que-extrair-por-documento.md`: campos e armadilhas por tipo de documento.
- `references/faixas-de-sanidade.md`: faixas fisiológicas e incoerências que pedem revisão.

## Passo a passo

1. **Classificar o documento**: folha de enfermagem, bioquímica, hemograma, gasometria, coagulação, cultura, laudo de
   imagem, prescrição ou texto livre. Ambíguo: dizer o tipo provável e fazer uma pergunta só. Leito e UTI são
   obrigatórios; sem eles não há gravação.
2. **Extrair** com valor, unidade, horário da coleta, confiança e o trecho de origem.
3. **Conferir** com as faixas. A faixa sinaliza (`requires_review: true` e aviso), nunca corrige nem bloqueia.
4. **Mostrar** o que vai ser gravado, em JSON válido, com os avisos do que ficou `null`.
5. **Gravar**, com a ordem dele. `sasi_deploy_ingest` cobre eventos, evolução e pendências; janelas de vitais, ATB,
   culturas e dispositivos vão por SQL pelo MCP. Depois, ler de volta e conferir o número de linhas.

## Regras

1. **Zero alucinação.** Campo ilegível ou ausente = `null` com aviso. Nunca valor "razoável".
2. **Decimal como no documento** ("37,5"), sem conta no meio do caminho. Unidade em campo separado.
3. **Horário = o da COLETA**, em ISO com `-03:00`. Sem horário na fonte: marcar `ts_inferred: true` e avisar; nunca `now()`
   calado.
4. **Conta é do código, não do LLM.** Máx, mín, flags e soma do balanço saem de `src/plantao/clinica/` (pelo
   `uv run plantao gerar`).
5. **Pior valor, não a média:** `pam1` = mínimo; FC, FR e temperatura = máximo; SpO2 = mínimo; creatinina e lactato =
   maior; P/F = o pior.
6. **Pendência tem fonte única**: o array `pendencias[]`. A mesma tarefa não se repete na conduta nem na impressão.
7. **Credencial colada na conversa** é ignorada e nunca volta na resposta.
8. Valor sem tipo no vocabulário do banco: avisar e não gravar. O tipo `custom` acabou em 10/08/2026.

## SOFA: os 6 componentes

Capturar sempre que a fonte permitir; o que faltar, declarar (`SOFA — componentes capturados: X/6 · faltando: [...]`). O
escore é calculado no banco, a jusante.

| Componente | Dado | `tipo` |
|---|---|---|
| Respiratório | PaO2/FiO2 | `pf_ratio` (+ `po2`), com `valor_json: {"suporte_vent": "VMI"\|"VNI"\|"HFNC"\|"none"}` |
| Coagulação | Plaquetas | `plaq` |
| Hepático | Bilirrubina total | `bb` |
| Cardiovascular | PAM + dose do vasopressor | `pam` + `nor_dose` / `adr_dose` / `dopa_dose` / `dobuta_dose` (mcg/kg/min), com `valor_json: {"duracao_min": N}` |
| Neurológico | Glasgow | `gcs`, com `valor_json: {"pre_sedacao": …, "confounded_by_sedation": …}`, e `rass` |
| Renal | Creatinina e diurese | `cr` + `diurese_h` ou `diurese_24h` |

- Sem FiO2: `pf_ratio = null` e `missing: ["fio2"]`. Sem suporte ventilatório na fonte: `suporte_vent: null` e aviso.
- Dose de vasopressor precisa do peso: sem ele, `null` e `missing: ["peso"]`. Nunca assumir 70 kg. Um evento por droga, sem
  somar.
- Sedação profunda (RASS −4/−5): registrar o `gcs` com `confounded_by_sedation: true`.
- Folha só com o total de 24 h: gravar `diurese_24h`, sem dividir por hora.
- Sem basal: `delta_unavailable`; nunca assumir basal 0.

## Texto que vai para o banco (`impressao`, `conduta`, `pendencias`)

- Português com todos os acentos. CAPS só em sigla e em rótulo de sistema (`NEURO:`, `CV:`).
- Sem `↑`, `↓` ou `=`: tendência em palavra (em ascensão, em melhora, estável, em desmame). A única seta é a da série de
  valores da mesma variável.
- Sem explicação didática nem mecanismo de ação: droga, dose, via, meta.
- Conduta só com fonte. Nada de "analgesia otimizada", "conforme protocolo" ou sigla que não está na fonte. Dose sem
  lastro é alucinação, mesmo que plausível. Sem fonte, a linha não existe.
