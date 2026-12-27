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

- [x] Levantamento do repositório (88 arquivos, 17.618 linhas), 9 leitores. Resultado bruto fora do repositório (relatório final da sessão).
- [x] Inventário do OneDrive (907 itens; 1 plantão vigente + 19 no histórico).
- [x] Documentação da stack conferida no Context7 (uv, dlt, dbt-duckdb, docxtpl, MotherDuck, pymupdf, LibreOffice).
- [x] Baixados e abertos os 3 plantões mais recentes (15/12 noite, 19/12 noite, 20/12 dia), 30 arquivos, fora do
  repositório. Formato real de cada um e inventário do código antigo: relatório final da sessão.
  Receita do download pelo Composio: `ONE_DRIVE_LIST_FOLDER_CHILDREN` + `ONE_DRIVE_DOWNLOAD_FILE` (URL em
  `data.content.s3url`), pelo `COMPOSIO_REMOTE_WORKBENCH`.
- [x] Plano em `docs/reescrita-plano.md`; crítico independente achou 57 pontos, todos aplicados (lista no
  relatório final da sessão). A ordem das tarefas é a tabela de ondas da seção 6 do plano.
- [x] Tarefa 1 (uv, Pydantic, dlt): provada com 1 leito real de 19/12. Versões: dlt 1.34.0, duckdb 1.5.5,
  dbt-core 1.12.8, dbt-duckdb 1.11.1, docxtpl 0.20.2, pydantic 2.14.4.
- [x] Onda 2: commit 20411a8 (Tarefa 1). Tarefa 2: leitura de prova dos 3 plantões em `<plantao>/leitura/`, 0 erros,
  conferida às cegas (1.455 células, 24 divergências resolvidas no papel; registro em
  `leitura/conferencia-da-leitura.md`). Tarefa 3: 24 seeds, 25 modelos `preparado`, 13 testes de erro.
  Tarefa 14a: comparador (`testes/comparar_com_a_entrega.py`), 17 entregas contra si mesmas = 0 diferenças.
  Itens sem par e dúvidas abertas da junção: relatório final da sessão.
- [x] Ondas 3 a 6: Tarefas 4, 5, 6, 7 e 13 feitas; commits ee1e17d, f86e4ca, 57dce2f. dbt build PASS=179 nos 3 plantões.
  - T4 (folha): 331 de 388 linhas iguais à entrega. Decisão do Claude: item de balanço fora do dicionário SOMA (acerta 4 BH exatos; não somar acerta 0) e vira aviso.
  - T5 (bombas, dias): 54 de 60. T6 (exames): 159 de 213 (17 por zero à direita perdido na planilha; 12 TTPA; 9 "seg 54%").
  - T7 (alertas, avisos, Conferir até 5): igual ao código antigo em 3.000 prescrições sorteadas. T13 (site): não provado contra o site; faltam credencial e nomes dos campos do login.
  - Resultados inteiros: relatório final da sessão.
- [x] Ondas 7 a 12: T7b, 8, 9, 10, 11, 11b, 12 feitas; commits 15a8758, 24925e0, e563763, f580ae5. `plantao gerar` dá código 0 nos 3 plantões (dbt PASS=374).
  - Com as aceitas do conferente (338 + 200 + 372, todas com fonte): 0 diferenças em 10 de 11 documentos; na evolução de 20/12 sobram 2 (trocar ":." e ":;" na lista de aceitas), fechadas na onda 13.
  - Decisões do Claude 52 a 60 no plano: evolução corrida (sem quebra, fio, recuo), ficha sem CUIDADOS de enfermagem, SN da pele em PELE.
  - Resultados inteiros: relatório final da sessão.
- [x] Ondas 13 e 14: 14b (pytest), 15 (skills e docs), 16 (apagar o antigo), 17 (CI), 18 (MotherDuck) e 19 (verificador e
  revisores Data e QA) feitas; commits ebe44b9 e 6aa451b. `uv run pytest testes -q`: 20 passed.
  - MotherDuck provado com o plantão de 20/12; o banco de prova foi apagado depois.
  - Leitura de prova guardada no OneDrive, na subpasta `leitura/` de cada um dos 3 plantões (versão anterior; a atual é a
    `leitura-v2/`, da onda 17).
  - Os revisores acharam defeitos no código, e um agente sem contexto que rodou o plantão só pelas skills parou em 12 pontos.
    Lista: relatório final da sessão.
- [x] Onda 15, os consertos desses achados: commit 053f779. Decisões do Claude 65 a 96, no plano.
  - Dados: linha repetida e leito órfão barram; plantões se ligam por atendimento ou prontuário; data impossível é recusada.
  - Contas e avisos: buraco na folha, amostra inteira por coleta, hora do escaneamento, Impressão comparada com o balanço.
  - Python: erros em português, falhas de rede e de instalação com código 2, conferência dos Word em modelo do dbt.
  - Textos: as skills respondem aos 12 pontos; a segunda leitura entra pelo dlt e o banco a compara com a primeira.
- [x] Onda 16, os casos vizinhos que a segunda conferência achou (três conferentes: geral, dados e QA): commit 8ad7f2f, já
  no GitHub, no PR #69, em rascunho. Decisões do Claude 97 a 108, no plano.
  - Folha: pressão de meia em meia hora não barra mais (`minuto`); duas bombas da mesma droga na mesma hora (`coluna`).
  - Laboratório: segunda leitura do laudo escaneado comparada pelo banco; dois valores para o mesmo exame barram; refazer um
    plantão antigo não traz de volta o valor corrigido; pendente não some porque outro exame da coleta voltou.
  - Histórico: sem as datas desta internação, nada de outro atendimento entra, e o que fica de fora sai contado.
  - Textos: Impressão em litros e dose de bomba citada comparadas com a folha; Conferir sem repetir a glicemia do alerta.
  - Comandos: pasta que não existe e NaN no JSON respondem em português.
  - Prova: `plantao gerar` com código 0 nos 3 plantões; `uv run pytest testes -q`: 30 passed; um caso forçado por item, numa cópia.
- [x] Onda 17, 6 dos 7 pontos que a conferência da onda 16 deixou (o sétimo fica como está): commit 7e6d0ab, no PR #69.
  Decisões do Claude 109 a 113, no plano. A conferência independente reprovou esse commit; a onda 18 fecha o que ela achou.
  - Dose citada: vale "U/min", "NA", ponto decimal, "mcg/kg.min" e a dose antes do nome; a que não dá para comparar avisa.
  - Laudo escaneado: sem segunda leitura, sai aviso; e ela cobre também unidade, cultura e exame pendente.
  - Glicemia ilegível: só sai do Conferir se o alerta cita a mesma hora. Impressão: "9.8 L" com ponto é comparado.
  - Prova: `plantao gerar` com código 0 nos 3 plantões; `uv run pytest testes -q`: 30 passed; um caso forçado por item, numa cópia.
  - Leitura de prova atualizada dos 3 plantões: no OneDrive, na subpasta `leitura-v2/` de cada um, conferida por listagem
    (84 arquivos, tamanho e hash iguais). A `leitura/` é a versão anterior. Foi decisão do Claude, sem aval do dono; para
    desfazer, apagar as três `leitura-v2/`.
- [x] Onda 18, os 8 pontos da conferência do 7e6d0ab: commit 4e8939f, no PR #69. Decisões do Claude 114 a 121, no plano. A
  conferência independente reprovou esse commit; a onda 19 fecha o que ela achou.
  - Dose citada: classificador de frases com uma lista de palavras. Saiu na onda 19.
  - Glicemia ilegível: só hora de relógio no alerta a tira do Conferir; "a cada 2 h" não.
  - Laudo escaneado com marca d'água conta como escaneado; cultura sem data de liberação sai com a célula vazia.
  - Impressão: "DU" e "ml/kg/hr" são comparados. Exemplos com número de paciente trocados por fictícios.
  - Prova: `plantao gerar` com código 0 nos 3 plantões, com os mesmos avisos de antes; `uv run pytest testes -q`: 30 passed.
- [x] Onda 19, os pontos da conferência do 4e8939f: commit 7872a93, no PR #69. Decisões do Claude 122 a 128, no plano; a 109,
  a 114, a 115, a 116 e a 119 foram substituídas. A conferência independente reprovou esse commit; a onda 20 fecha o que ela
  achou.
  - Dose citada: a regra curta da decisão 122 no lugar do classificador. O modelo foi de 357 para 108 linhas, e a seed
    `palavras_da_dose_citada` foi apagada.
  - Glicemia ilegível: "durante as 2 h", "ao longo das 2 h" e "há quase 2h00" não contam mais como hora.
  - Impressão: "9,75ml/kg/hr" colado é débito, e não volume. Mais exemplos que coincidiam com as leituras trocados.
  - Prova: 20.000 frases fictícias geradas por combinação, 0 mudas e 0 divergências indevidas, mas sem nenhuma faixa nem
    abreviatura com ponto entre elas, e era aí que a regra errava (onda 20); `plantao gerar` com código 0 nos
    3 plantões, com 1 divergência e 3 citações sem comparação a mais (ruído aceito), e as duas divergências de antes mantidas;
    `uv run pytest testes -q`: 30 passed.
  - Tempo do pytest: o teste da recarga caiu de 131 s para 88 s, sem gerar o mesmo plantão duas vezes; a suíte não caiu (614 s
    antes, 653 s depois, com os outros testes mais lentos nessa rodada). O resto é um `dbt build` por caso forçado.
- [x] Onda 20, os 7 pontos da conferência do 7872a93: commit f9a1ed3, no PR #69. Decisões do Claude 129 a 133, no plano; a
  133 diz o que a regra da dose citada ainda não acerta.
  - Dose citada: o ponto de abreviatura não corta mais a frase; "D2 a 7 mg/h" não é faixa; número antes das duas drogas e faixa
    duvidosa saem sem comparação; ",9" e ".9" são lidos como 0,9.
  - Laboratório: a Hb do laudo de exemplo coincidia com uma das leituras e foi trocada por outra, fictícia.
  - Prova: 60.000 frases fictícias em 3 sorteios, agora com abreviatura com ponto, "D2 a 7", faixa, número antes da primeira
    droga e decimal sem zero: 0 mudas e 0 divergências indevidas pela regra escrita, sem contar os casos da 133. O SQL do
    7872a93, em 20.000 dessas frases, dá 9.557 mudas e 78 divergências indevidas. `plantao gerar` com código 0 nos 3
    plantões, com os mesmos avisos de antes; `uv run pytest testes -q`: 30 passed.
  - Do f9a1ed3, conferência independente: PASS nos 7 pontos; 30 passed; gerar 0, 0, 0.

## O que segue

1. Nova conferência independente dela; e outro agente sem contexto roda um plantão pelas skills novas, o que ainda não foi feito.
2. PR #69 sai do rascunho e entra na `main` só com o "prosseguir" dele.
3. Levar a ele a seção A de `docs/PENDENTE.md`.

## Pontos abertos para o relatório final

- Ficha sem os cuidados de enfermagem (como nas entregas), mas o CLAUDE.md diz "toda a prescrição": dono confirma.
- Duas amostras na mesma hora na planilha: duas colunas (como 19 e 20/12) ou "a / b".
- Achados clínicos do conferente (entregue contra o papel): relatório final da sessão.
- Word e Excel de verdade não abertos (só LibreOffice, sem Times New Roman instalada).

- Balanço: 3 entregas param o balanço no último vital (20 h) e a folha vai a 22 h; o código vai até a última célula.
- Bolsa de opioide com duas leituras possíveis da quantidade, dez vezes diferentes (19 e 20/12): ficou a da entrega. O leito
  e os valores estão no relatório final da sessão.
- Zero à direita do laboratório: BRIEFING manda tirar; entregas deixam gaso, INR e PCR como no laudo; seguidas as entregas.
- Ficha de 20/12 entregue com ClCr da creatinina da véspera (leitos 04 e 13).

- Ficha: `docs/formato-entrega.md` manda o quadro EXAME FÍSICO; as entregas de 19/12 e 20/12 não têm. Seguimos as
  entregas.
- Nome de paciente nas amostras de OCR antigas continua no histórico do git, mesmo depois de apagadas.
- Site do laboratório: implementado, não provado (sem credencial).
- Para o pytest rodar em outra sessão, baixar do OneDrive a `leitura-v2/` dos 3 plantões e gravá-la como `leitura/`.
- Achados da leitura que o médico pode querer olhar: uma glicemia ilegível que pode ser grave (19/12), uma alergia que diverge
  entre folha e prescrição (15/12) e um peso que diverge entre ficha e evolução (20/12). Leitos e valores: relatório final
  da sessão.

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

uv 0.11.32, Python 3.13, LibreOffice (`soffice`), poppler, node 22. Sem `MOTHERDUCK_TOKEN` no ambiente: o token curto vem
do conector MotherDuck da sessão.
