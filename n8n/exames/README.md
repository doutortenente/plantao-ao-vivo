# Exames do Banco de Resultados

O leitor busca cada paciente pelo nome em resultados.com.br (Instituto de Biomedicina do ABC), lê os laudos em PDF desde
a internação atual e devolve cada valor preso à **data da coleta**. Roda em dois meios, com o mesmo código e as mesmas
linhas:

| Meio | Skill | Código |
|---|---|---|
| Fluxo n8n "Exames - Banco de Resultados", no Tijolão | `skills/ler-exames-pelo-n8n` | `fluxo-exames-banco-de-resultados.json` |
| Aba do Chrome em que o Dr. está logado | `skills/ler-exames-pelo-chrome` | `navegador.js` |

Nos dois, `ler_laudo.js` lê o texto do laudo e `montar_resposta.js` monta a resposta. Este arquivo traz o que é comum;
cada skill diz como chamar o seu.

## Pedido

`{"pacientes": [{…}, …]}`, com os campos opcionais ao lado de `pacientes`.

| Campo | Onde | O que é |
|---|---|---|
| `leito` | paciente | Número do leito. A série de 72 h da ficha precisa dele. |
| `nome` | paciente | Nome completo, como no laudo. Só entra laudo de nome igual; o acento é livre. |
| `desde` | paciente | Dia da admissão na internação atual (`admissao_uti` do JSON do plantão), em AAAA-MM-DD ou DD/MM/AAAA. Na re-internação, o dia da volta. Só entra coleta desse dia em diante; a busca alcança 365 dias. |
| `dia_uti` | paciente, só no navegador | Dia de UTI de hoje, no lugar de `desde` (admissão = D1). |
| `ate` | pedido, opcional | Último dia da busca, em AAAA-MM-DD. Padrão: hoje. |
| `referencia` | pedido, opcional | Data e hora ISO que valem como "agora". Padrão: agora, ou o fim do dia de `ate` quando ele já passou. |
| `forcar` | pedido, opcional, só no n8n | `true` relê todos os laudos. |

## O que volta

Por paciente, `laboratorio` traz só estes itens, um grupo por linha, na forma do `docs/BRIEFING.md`:

| Linha | Itens |
|---|---|
| Hemograma | HB, HT, PLAQ |
| Leucograma | LEUCO, com SEG e BAST da mesma coleta |
| Função renal | UR, CR |
| Eletrólitos | NA, K, MG, CAI, P |
| Gasometria, uma linha por coleta | pH, pCO2, pO2, HCO3, BE, SatO2, Lactato |
| Outros | PCR, Troponina, D-dímero, INR, TTPA, Lactato (o sérico) |

O período vai de `desde` até a referência. O valor atual é o colhido nas 36 h antes da referência, e o anterior da série
é a coleta logo antes dele, desde a internação atual. Item sem coleta nas 36 h fica fora das linhas e continua em
`exames`. O CLCR quem escreve é o motor.

Junto vêm:

| Campo | O que é |
|---|---|
| `coletas` | Data e hora da coleta do valor atual e do anterior de cada item. |
| `culturas` | Culturas e antibiogramas, com a coleta, a liberação e o resultado. |
| `pendentes` | Exames sem resultado, de coletas dos últimos 7 dias. Os mais velhos viram uma contagem em `avisos`. |
| `avisos` | O que conferir naquele paciente (seção "Avisos"). |
| `exames` | Série completa de cada exame da internação, com a data da coleta. No n8n, na resposta, e a série de 72 h sai dela; no navegador, em `PlantaoExames.ultima`. |
| `valores` | Só no navegador: valores crus dos últimos 4 dias, para a série de 72 h. |

A resposta tem também um `avisos` geral, ao lado de `pacientes`: vale para a busca inteira. No painel do navegador, é a
linha "Avisos gerais", no topo.

## Do leitor ao plantão

| Do leitor | No JSON do plantão (`gerador/schema-plantao.md`) |
|---|---|
| `laboratorio` | `leito.laboratorio`, como veio |
| `culturas` | `exames_complementares`: uma linha por cultura, com a data da coleta e o resultado |
| `pendentes` | `ficha.vigiar` |
| `avisos` que dependem do Dr. | `leito.avisos` |
| série de 72 h | `ficha.lab_titulo` e `ficha.lab`, pelo comando abaixo |

Série de 72 h, com o JSON do painel do navegador ou a resposta do n8n, gravados como vieram:

```bash
python3 gerador/labs_72h.py --valores <plantão>/trabalho/labs-site.json --json
```

O comando lê `valores` no painel e `exames` na resposta do n8n, e a série sai igual dos dois. A série traz também o
cálcio total e a albumina; HT, diferencial, pO2, BE, SatO2 e D-dímero ficam só nas linhas do Laboratório.

Site fora do alcance e laudos em PDF no material do plantão: pôr os PDFs numa pasta, com o leito no começo do nome
(`08-laudo.pdf`), e rodar:

```bash
python3 gerador/labs_72h.py <pasta dos laudos> --json
```

`--por-coleta` dá um ponto por coleta, para o cálcio de 8/8 h; `--leito 08` limita ao leito.

Ainda com o laudo em PDF, o comando abaixo escreve as linhas do Laboratório. Em `--anterior` vai o Laboratório da evolução
anterior, um argumento entre aspas por linha:

```bash
python3 gerador/motor/labs.py laudo.pdf --anterior "<linha 1>" "<linha 2>" "<linha 3>"
```

Os dois comandos que partem do PDF usam o leitor `gerador/motor/labs.py`: conferir cada valor com o PDF; na divergência,
vale o PDF.

## Avisos

O aviso da leitura de um laudo vem com a data na frente, `laudo colhido em …:`. No n8n ele sai só na chamada que leu o
laudo; `"forcar": true` relê e traz de novo.

| Aviso | O que fazer |
|---|---|
| `nenhum laudo com o nome exato …` | Conferir a grafia na lista do site ou com ele e pedir de novo com o nome certo. |
| `… página(s) da busca não vieram em JSON` (aviso geral) | Busca incompleta, pode faltar laudo: rodar de novo. |
| `nenhum valor de laboratório desde …` | Conferir a data de admissão (`desde`) e pedir de novo se estiver errada. |
| `nome no PDF diferente do pedido: laudo descartado` | Abrir o laudo no site e conferir de quem é. |
| `PDF não lido: …` | Rodar de novo; se repetir, ler o laudo na tela. |
| `trecho sem Data da Coleta ignorado: …` | O valor desse trecho ficou de fora: ler no PDF, com a data da coleta. |
| `bloco sem valor lido: …` | O exame ficou de fora: ler no PDF. |
| `nenhuma coleta nas 36 h …` | `laboratorio` fica vazio. O último valor, com a data, está em `exames`. |
| `gasometria sem a hora da coleta …` | O rótulo sai `(dd/mm ?)`: ler a hora no PDF e completar. |
| `gasometria de … sem pO2 …` ou `… saiu como venosa, conferir` | O laudo veio sem o tipo no título: ler no PDF e acertar o rótulo. |
| `gasometria de … aparece com … e … no laudo, ficou o primeiro` | Ler no PDF qual valor vale e acertar a linha. |
| `… pedido(s) colhido(s) há mais de 7 dias ainda com exame sem resultado no site` | Exame antigo que segue sem resultado: ver no site qual é, se ele importar no caso. |
| `antibiograma em colunas: ler S/I/R no PDF` | Ler no PDF. |

## Leitor (`ler_laudo.js`)

- **Bloco:** as linhas até "Data da Coleta: … Resultado liberado em: …". Cada valor herda a coleta do bloco onde está.
- **Formatos:** valor na linha do nome (bioquímica); "rótulo : valor" em linhas soltas (gasometria, coagulação, painel
  cardíaco, culturas); hemograma em tabela, com o diferencial em % e em valor absoluto; antibiograma com droga e
  "CIM S/I/R".
- **Siglas:** dependem do título do bloco. "Leucócitos" e "pH" do exame de urina entram com o nome do laudo; o BE da
  gasometria é o BE-ecf. Exame sem sigla entra com o nome do laudo. O TTPA vem com dois nomes, e `SIGLA_NOME`, em
  `montar_resposta.js`, junta os dois num exame só.
- **Números:** "10.300" vira 10300; "9,30" vira 9,3; "1.03" e "13.7" (INR, TP) são decimais com ponto.
- **Tipo da gasometria:** pela regra de `docs/BRIEFING.md`, parte 8.
- **Coleta sem hora no laudo:** vale a hora do pedido do mesmo dia; sem ela, a hora sai `?`.
- **Amostra "MAQUINA" (circuito de diálise):** fica em `exames`, marcada `[máquina]`, fora das linhas.

## No n8n

| Etapa | Nó | O que faz |
|---|---|---|
| Pedido | `Pedido`, `Pacientes` | Webhook `POST /webhook/exames-lab`; exige nome completo e data de admissão. |
| Login | `Entrar no site`, `Sessao` | Credencial "Banco de Resultados" do n8n. |
| Busca | `Buscar por nome`, `Documentos` | Percorre as páginas e fica com o laudo de nome igual e coleta desde a admissão. O site filtra pela data de inclusão; a da coleta é conferida depois. |
| Só o novo | `Laudos já lidos`, `A baixar` | Baixa o laudo que falta no banco, o reincluído e o que mudou de pendente. |
| Leitura | `Laudo PDF` … `Ler laudo` | Baixa o PDF, extrai o texto e roda o `ler_laudo.js`. |
| Banco | `Gravar valores`, `Gravar laudos` | Tabelas internas do n8n: `exames_valores` (um valor por linha) e `exames_laudos` (um laudo por linha). |
| Resposta | `Valores da internação`, `Montar resposta` | Roda o `montar_resposta.js`. |

## No navegador (`navegador.js`)

- Busca e PDF pelos endereços do site (`/Lista/PesquisarResultados/` e `/Lista/GetBase64/`), com a sessão da aba.
- `pedidoPacientes` e `documentos` seguem os nós `Pacientes` e `Documentos`; o teste compara com o fluxo exportado.
- O texto do PDF sai igual ao do n8n 2.46.6: pdfjs-dist 6.3.289 e o mesmo `parseText`. Os dois mudam juntos.
- `ler_laudo.js` e `montar_resposta.js` vêm do jsDelivr, na mesma versão do `navegador.js`.

## Testes

```bash
node --test tests/exames_n8n.test.js tests/exames_navegador.test.js
```

O CI roda os dois por `tests/test_exames_n8n.py` e `tests/test_exames_navegador.py`, com laudos fictícios.

## Publicar uma mudança no leitor

Os nós `Ler laudo` e `Montar resposta` guardam o conteúdo dos arquivos `.js`, mais as linhas finais que os ligam ao n8n.
Um teste compara o fluxo exportado com os arquivos; a única diferença aceita é o intervalo de acentos `̀-ͯ`, que o n8n
guarda como caractere.

1. Editar o arquivo e rodar os testes.
2. Atualizar o nó pelo MCP do n8n (`update_workflow`) e publicar.
3. Chamar uma vez com `"forcar": true`, para reler os laudos.
4. Exportar o fluxo para `fluxo-exames-banco-de-resultados.json`.
5. No navegador, a mudança vale quando entra na `main` (o jsDelivr guarda o `@main` por até 12 h). Trocar o commit de
   reserva em `skills/ler-exames-pelo-chrome/SKILL.md` por um que já tenha a mudança.
