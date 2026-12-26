# plantao-ao-vivo

Material do plantão de UTI entra; saem a evolução do dia, a ficha-cola e a nota de admissão em Word, prontas para imprimir,
e a planilha de exames da internação.

Quem opera é o Claude, pelas skills de `.claude/skills/`. O médico não roda comando.

## O que entra e o que sai

| Entra | Sai |
|---|---|
| Evoluções anteriores (docx/txt) | `DD-MM-AA-utiN-evolucoes-<turno>.docx`: por leito, só os 6 blocos que mudam |
| Folhas de controle e prescrições (scan) | `DD-MM-AA-utiN-ficha-cola-<turno>.docx` e `.pdf`: 1 folha paisagem por leito |
| Laboratório, direto do Banco de Resultados ou em PDF | `...-exames-internacao.xlsx`: Resumo e uma aba por leito |
| Nota de admissão em texto | `DD-MM-AA-utiN-admissao-leitoLL.docx` |
| | `mensagem.md`: rascunho do chat, com alertas, itens a conferir e metas da conduta |

## Como funciona

1. O Claude baixa o material do OneDrive e o organiza (páginas em imagem, evolução anterior, inventário).
2. Lê as folhas e a prescrição e monta o JSON do plantão com os números crus. Ilegível é `?`.
3. O código faz as contas, cruza a prescrição, gera os Word, ajusta a ficha a 1 folha por leito e confere o resultado.
4. O Claude olha as páginas, responde no chat e sobe a entrega.

```
uv run plantao organizar-material <entrada> --saida <pasta>   # imagens, evolução anterior e inventário
uv run plantao validar <plantao.json>                         # só confere o JSON
uv run plantao gerar <plantao.json> --saida <pasta>           # evolução, ficha-cola e mensagem.md
uv run plantao admissao <nota.txt> <pasta>                    # nota de admissão
uv run plantao serie-72h <painel.json> --json                 # laboratório de 72 h da ficha
uv run plantao planilha-exames <painel.json> --saida <x.xlsx> # planilha da internação
```

O `gerar` sai com 0 (conferida), 2 (JSON recusado), 3 (um leito não coube em 1 folha) ou 4 (reprovada na conferência).
Diferente de 0 = não entregar.

## Onde está cada coisa

```
CLAUDE.md                 instruções para o Claude (ler primeiro)
.claude/skills/           uma skill por tarefa: gerar evolução e ficha, admissão, folha de controle, exames, OneDrive,
                          banco SASI, hemodinâmica e ecocardiograma
docs/                     texto-clinico.md, formato-dos-documentos.md, decisoes.md, instrucoes-projeto.md
src/plantao/              o pacote: contrato do JSON, clinica/ (as contas), evolucao/, ficha_cola/, admissao/,
                          documentos/, material/, exames/, entrega/, modelos/ (os .docx de modelo)
exames-laboratorio/       leitor dos laudos em JavaScript: na aba do site, no n8n e numa pasta de PDFs
```

O que está em aberto: `docs/decisoes.md`, seção "Em aberto".

## O que faz cada parte, e a peça pronta que usa

| O que o repositório faz | Peça pronta | Código próprio |
|---|---|---|
| Contrato do JSON do plantão | pydantic 2.14 | regras clínicas que cruzam campos |
| Número brasileiro (ler e escrever) | Babel 2.19 | o padrão de cada exame; arredondamento da dose |
| Datas e fuso | `datetime` e `zoneinfo` do Python | ano do "dd/mm", D0 do ATB, D1 da UTI |
| Linha de comando | Typer 0.30 | subcomandos e códigos de saída |
| Word da evolução e da admissão | python-docx 1.2 sobre modelo .docx | ordem das seções, rótulos em negrito |
| Word da ficha-cola | docxtpl 0.20 | o que vai em cada coluna; ajuste a 1 folha |
| .docx para PDF | LibreOffice | a chamada |
| Contar página, ler texto e virar imagem de PDF | pypdfium2 5.16 e Pillow 13 | nomes dos arquivos |
| Conferir o Word pronto | python-docx | listas aprovadas, texto proibido |
| Laudo de laboratório | pdf.js (`pdfjs-dist` 6.3.289) | regras do laudo (coleta, gaso, diálise) |
| Planilha de exames | XlsxWriter 3.3 | o que vai no Resumo e a ordem dos exames |
| Série de 72 h | biblioteca padrão do Python | janela e rótulos |
| Diferença entre versões | `difflib` do Python | separar por leito |
| OneDrive | conector Composio `one_drive` | regras: não apagar, não sobrescrever |
| Leitura da folha escaneada | o próprio Claude, pela imagem | regra "ilegível = ?" |
| Drogas de infusão, Cockcroft-Gault, peso predito, KDIGO | nenhuma confiável | tabelas e contas próprias |
| Testes, lint e tipos | pytest 9.2, ruff 0.17, mypy 2.5 (openpyxl 3.1 relê a planilha nos testes) | comparação com o entregue |
| Integração contínua | `astral-sh/setup-uv` no GitHub Actions | |

As versões exatas estão em `uv.lock` e `exames-laboratorio/package-lock.json`.

## Instalar

- [uv](https://docs.astral.sh/uv/): `uv sync` cria o ambiente (Python 3.12 ou mais novo).
- LibreOffice (`soffice`) e as fontes Liberation, que têm a mesma métrica da Times New Roman. Sem LibreOffice não há PDF, e a
  ficha não é medida: o `gerar` recusa.
- Node 22 para `exames-laboratorio/`: `npm ci --prefix exames-laboratorio`.

## Testes

```
uv run pytest                                               # comuns: não precisam de plantão
PLANTOES_REAIS=<pasta dos plantões> uv run pytest -m real   # nos plantões reais, contra o que foi entregue
npm test --prefix exames-laboratorio                        # leitor dos laudos
uv run ruff check src tests
uv run mypy
```

Os testes reais leem a pasta de `PLANTOES_REAIS`, que fica fora do repositório. Sem ela, são pulados. Diferença entre o gerado
e o entregue só passa se a causa estiver registrada no `diferencas-explicadas.json` do turno.

## Dados de paciente

Nada de plantão entra no git: nem JSON, nem material, nem documento gerado, nem exemplo com dado real. O `.gitignore` barra os
nomes mais comuns, mas quem garante é guardar o plantão numa pasta fora do repositório.
