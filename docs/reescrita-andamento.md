# Reescrita como pipeline de dados: andamento

Arquivo de retomada da sessão de 26/12/2026 (ramo `claude/beautiful-hawking-nnw0ep`). Quem continuar lê isto primeiro.
O plano detalhado fica em `docs/reescrita-plano.md` (escrito depois do levantamento).

## Pedido (resumo fiel)

Reescrever o repositório inteiro como pipeline de engenharia de dados, com peças prontas:
uv + pytest; leitura validada por Pydantic e carregada pelo dlt; DuckDB local nos testes e MotherDuck na nuvem
(muda só destino e perfil); dbt (dbt-duckdb), cada conta e cada regra um modelo SQL; docxtpl preenche os modelos de
Word a partir das tabelas finais. Código à mão só liga uma peça na outra. O banco fica no caminho do dado.
Teste só com plantão real, lido na hora do OneDrive pelo Composio; o repositório guarda só código.
Entrega: ramo + PR em rascunho. Nada da tentativa anterior é reaproveitado.

## Feito

- [x] Levantamento do repositório (88 arquivos, 17.618 linhas), 9 leitores. Resultado bruto fora do repositório, em
  `/tmp/claude-0/-home-user-plantao-ao-vivo/24b71e15-fb2e-53fc-89a7-82539c0247e6/tasks/wvwbhqy7h.output`.
- [x] Inventário do OneDrive (907 itens; 1 plantão vigente + 19 no histórico): `scratchpad/onedrive-arvore.md`.
- [x] Documentação da stack conferida no Context7 (uv, dlt, dbt-duckdb, docxtpl, MotherDuck, pymupdf, LibreOffice).
- [x] Baixados e abertos os 3 plantões mais recentes (15/12 noite, 19/12 noite, 20/12 dia), 30 arquivos, em
  `/tmp/claude-0/s/944017952390/scratchpad/plantoes/`. Relatórios do formato real em
  `scratchpad/levantamento/abrir-*.md`; inventário do código antigo em `scratchpad/levantamento/*.md`.
  Receita do download pelo Composio: `ONE_DRIVE_LIST_FOLDER_CHILDREN` + `ONE_DRIVE_DOWNLOAD_FILE` (URL em
  `data.content.s3url`), pelo `COMPOSIO_REMOTE_WORKBENCH`.
- [x] Plano em `docs/reescrita-plano.md`; crítico independente achou 57 pontos, todos aplicados (lista em
  `scratchpad/levantamento/critica-do-plano.md`). A ordem das tarefas é a tabela de ondas da seção 6 do plano.
- [x] Tarefa 1 (uv, Pydantic, dlt): provada com 1 leito real de 19/12. Versões: dlt 1.34.0, duckdb 1.5.5,
  dbt-core 1.12.8, dbt-duckdb 1.11.1, docxtpl 0.20.2, pydantic 2.14.4.
- [x] Onda 2: commit 20411a8 (Tarefa 1). Tarefa 2: leitura de prova dos 3 plantões em `<plantao>/leitura/`, 0 erros,
  conferida às cegas (1.455 células, 24 divergências resolvidas no papel; registro em
  `leitura/conferencia-da-leitura.md`). Tarefa 3: 24 seeds, 25 modelos `preparado`, 13 testes de erro.
  Tarefa 14a: comparador (`testes/comparar_com_a_entrega.py`), 17 entregas contra si mesmas = 0 diferenças.
  Relato da junção (itens sem par, dúvidas abertas): `scratchpad/levantamento/onda2-juncao.md`.
- [ ] Ondas 3 a 6 (workflow `wf_a48c8984-91b`): Tarefas 4, 5, 6 em sequência, depois 7 com a 13 em paralelo; commits.
  Decisão do Claude: item de balanço fora do dicionário vira aviso; soma ou não conforme reproduzir o BH entregue.
- [ ] Depois: 8, 9, 10, 11 (documentos); 11b (conferente das diferenças); 12; 14b; 15 a 19.

## Pontos abertos para o relatório final

- Ficha: `docs/formato-entrega.md` manda o quadro EXAME FÍSICO; as entregas de 19/12 e 20/12 não têm. Seguimos as
  entregas.
- Nome de paciente nas amostras de OCR antigas continua no histórico do git, mesmo depois de apagadas.
- Site do laboratório: implementado, não provado (sem credencial). MotherDuck: a provar na Tarefa 18.
- Leitura de prova só existe no scratchpad desta sessão; para o pytest rodar em outra sessão precisa ir ao OneDrive.
- Achados da leitura que o médico pode querer olhar: 19/12 leito 13, glicemia das 15 h ilegível ("40" ou "LO");
  15/12 leito 03, alergia "nega" na folha e camarão na prescrição; 20/12 leito 13, peso 35 kg na ficha e 55 na
  evolução.

## Achados dos plantões reais que mudam o desenho

- As evoluções entregues foram editadas à mão depois de geradas; a v3 de 15/12 é a última saída sem edição.
  A evolução de 20/12 entregue está no formato completo do médico, não no curto.
- As fichas de 19/12 e 20/12 não têm o quadro de exame físico (a de 15/12 tinha).
- O leito do mesmo paciente diverge entre folha, prescrição e evolução: a chave é o atendimento/prontuário.
- O laboratório lido do site só ficou preservado na planilha `exames-internacao.xlsx` de cada plantão.
- Todos os PDFs de entrada são escaneados sem camada de texto; a letra de mão fica legível a 150 dpi.

## Decisões do Claude (não são do Dr. Nicolas)

- Plantões de prova: os mais recentes (15/12, 19/12, 20/12), porque o formato mudou ao longo do tempo e só eles
  seguem as regras atuais.
- dbt fixado na linha 1.x (dbt-core + dbt-duckdb): o runner de dbt do dlt exige dbt-core < 2.0 (Context7, 26/12/2026).
- Regras e contas viram modelos SQL do dbt; dicionários e limiares (flags, itens de balanço, tabela de bombas,
  classes de alergia, siglas de exame) viram seeds CSV do dbt.
- A leitura dos escaneados (letra de mão) continua sendo do Claude, pela skill; o que muda é que ela grava registros
  no formato dos modelos Pydantic, e o dlt carrega esses registros no banco.

## Ambiente desta sessão

uv 0.11.32, Python 3.13, LibreOffice (`soffice`), poppler, node 22. Sem `MOTHERDUCK_TOKEN` no ambiente
(o conector MotherDuck da sessão existe; token curto pelo conector, a conferir).
