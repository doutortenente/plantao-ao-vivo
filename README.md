# plantao-ao-vivo

Material do plantão de UTI → evolução do dia, ficha-cola, admissão e planilha de exames, prontos para imprimir.

É um pipeline de dados: o Claude lê o papel e grava o que está escrito; o banco calcula, aplica as regras e escreve
os documentos. O médico não roda comando.

## O que entra e o que sai

| Entra | Sai |
|---|---|
| Evoluções anteriores (docx/txt) | `DD-MM-AA-utiN-evolucoes-<turno>.docx` (ex.: `11-10-26-uti2-evolucoes-diurno.docx`), só com o que muda |
| Folhas de controle (scan PDF) | `DD-MM-AA-utiN-ficha-cola-<turno>.docx` e `.pdf`, 1 folha paisagem por leito |
| Prescrições do dia (scan PDF) | `DD-MM-AA-utiN-exames-internacao.xlsx`, todos os exames da internação |
| Material de paciente recém-chegado | `DD-MM-AA-utiN-admissao-leitoLL.docx` |
| Laboratório: Banco de Resultados ou laudo em PDF | `mensagem.md`, o rascunho do chat: alertas, "Conferir" e conduta |

## O caminho do dado

```
papel, laudo, ditado
  → leitura/*.json          o Claude transcreve; o Pydantic confere campo por campo
  → bruto                   dlt carrega no banco (MotherDuck, ou um arquivo DuckDB)
  → preparado               dbt: texto lido vira número, data e hora
  → contas                  dbt: máximos e mínimos, balanço, doses, clearance, dias, séries de exame
  → regras                  dbt: alertas, avisos, o que impede gerar
  → documentos              dbt: cada linha pronta para imprimir
  → Word, PDF, Excel, chat  docxtpl, LibreOffice, XlsxWriter e Jinja2, que só leem o esquema documentos
```

O banco fica no meio do caminho: sem ele não sai documento, e é dele que vêm os exames dos plantões anteriores.
Não há conta clínica em Python.

## Comandos

`<pasta>` é a pasta do plantão, com `inputs/` e `leitura/`. O passo a passo está em `skills/rodar-plantao/SKILL.md`.

```
uv sync                                     instala tudo
uv run plantao formulario <pasta>           grava o formato de cada arquivo da leitura
uv run plantao paginas <pdf> <destino> --pagina 1    página ou recorte do PDF em PNG
uv run plantao conferir-leitura <pasta>     "0 erros" ou a lista, com arquivo, linha e campo
uv run plantao buscar-laudos <pasta>        baixa do Banco de Resultados os laudos que falta ler
uv run plantao gerar <pasta>                calcula, grava os documentos e os confere; saída ≠ 0 = não entregar
uv run plantao registrar-entrega <pasta>    anota que a última rodada foi entregue
```

`criar-tabelas` e `carregar-leitura` servem para montar ou carregar o banco sem gerar documento.

O banco padrão é a nuvem (MotherDuck), com `MOTHERDUCK_TOKEN` no ambiente. `--alvo local` usa um arquivo DuckDB
nesta máquina.

O que ficou em aberto: `docs/PENDENTE.md`.

## Estrutura

```
CLAUDE.md                       instruções para o Claude rodar o plantão (leia primeiro)
docs/
  BRIEFING.md                   formato do texto clínico — fonte única
  formato-entrega.md            como ficam os dois Word
  DECISOES.md                   decisões do operador e, à parte, as do Claude
  PENDENTE.md                   o que ficou em aberto entre sessões (ler antes de continuar)
  instrucoes-projeto.md         texto das instruções do projeto no claude.ai (versionado)
  reescrita-plano.md            plano da reescrita como pipeline, com o motivo de cada escolha
  reescrita-andamento.md        em que ponto a reescrita está
skills/
  rodar-plantao/                o plantão do começo ao fim: começar por aqui
  ler-folha-de-controle/        sinais vitais, balanço e vazões da folha de enfermagem
  ler-prescricao-e-bombas/      prescrição inteira, diluição das bombas, alergia
  ler-exames-do-laboratorio/    buscar e transcrever os laudos
  escrever-evolucao/            exame físico, eventos, impressão, plano e quadros da ficha
  escrever-admissao-uti/        nota do primeiro dia de UTI
  trocar-arquivos-com-onedrive/ baixar o material, subir a entrega
pipeline_do_plantao/            Python que liga as peças: carga, busca de laudos, dbt, Word, Excel, conferência
  comandos.py                   os comandos acima
  modelos_da_leitura.py         o contrato da leitura, um modelo por arquivo
regras_em_sql/                  projeto dbt
  seeds/                        dicionários e limiares: analitos, fármacos, drogas em bomba, faixas
  models/                       preparado, contas, regras, documentos
  tests/                        o que impede gerar
modelos_word/                   modelos do Word: evolução, ficha-cola e admissão, sem dado de paciente
modelos_texto/                  modelo da mensagem do chat e as mensagens de erro da leitura em português
testes/                         refazem três plantões reais e comparam com o que foi entregue
.dlt/config.toml                destinos do banco e endereço do site de exames, sem senha
.github/workflows/testes.yml    CI, sem dado real
```

## Requisitos

- [uv](https://docs.astral.sh/uv/), que instala o Python 3.13 e as dependências de `pyproject.toml`.
- LibreOffice (`soffice`), para o PDF e para medir a ficha-cola. Sem ele, `gerar` para com código 2 e diz o que falta.
- Testes: `uv run pytest testes`, com `PASTA_DOS_PLANTOES` apontando para os três plantões de prova
  (`skills/trocar-arquivos-com-onedrive/SKILL.md`).

## Senhas

Nenhuma fica no repositório. A do Banco de Resultados vai em `.dlt/secrets.toml` (fora do git) ou no ambiente, e quem
coloca é o dono (`skills/ler-exames-do-laboratorio/SKILL.md`). O token do MotherDuck vai só no ambiente.

## Dados de paciente

Plantão nenhum é versionado: `leitura/`, Word, PDF e banco estão no `.gitignore`, menos os modelos de
`modelos_word/`. O material e as entregas ficam no OneDrive e, durante o trabalho, em `~/plantao-ao-vivo-dados/`.
