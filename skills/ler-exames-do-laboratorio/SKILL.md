---
name: ler-exames-do-laboratorio
description: Use quando faltarem os exames de laboratório de pacientes da UTI ("puxa os labs", "exames do leito 02"), quando houver laudo em PDF ou na tela para transcrever (hemograma, bioquímica, gasometria, cultura, antibiograma, urina), quando o Banco de Resultados pedir credencial ou recusar o login, ou quando `plantao gerar` acusar exame, gasometria ou laudo.
---

# Ler os exames do laboratório

O laudo vem do Banco de Resultados, e o médico não baixa PDF. O Claude transcreve cada exame com a **data e a hora da coleta**. Série, exame atual, clearance, unidade impressa e casa decimal são do banco.

## Buscar os laudos

`uv run plantao buscar-laudos P`, com `P` a pasta do plantão. Precisa de `plantao`, `pacientes` (nome completo e `internado_em`) e `sinais_vitais` já lidos.

Ele grava os PDF em `P/inputs/laudos/<id>.pdf` e o índice em `P/inputs/laudos/laudos.json`, e termina com "N laudos para ler". O `laudos.json` traz o leito, o id, a coleta, a inclusão e a pendência de cada laudo que falta ler, e cada busca troca a lista inteira: o que já foi lido sai dela. Ler **só os ids que estão ali** e ainda não têm linha em `laudos_lidos`. Arquivo `<id>-anterior-N.pdf` é a versão antiga de um laudo reemitido: ignorar. Laudo reemitido se lê de novo.

O comando carrega a leitura de novo no banco. Depois dele, sempre `gerar` antes de `registrar-entrega`. Ele não aceita `--saida`: em teste, `--alvo local` com `ARQUIVO_DO_BANCO` próprio basta.

**Credencial.** O comando lê, da seção `[sources.banco_de_resultados]` de `.dlt/secrets.toml` ou do ambiente (`SOURCES__BANCO_DE_RESULTADOS__USUARIO` e assim por diante):

| Campo | O que é |
|---|---|
| `usuario`, `senha` | O login dele no site |
| `campo_do_usuario`, `campo_da_senha` | O nome dos dois campos no formulário de login, como na credencial "Banco de Resultados" do n8n |

Quem coloca é o dono. Não pedir a senha no chat, não digitá-la, não gravá-la. Login recusado: não repetir (o site pode bloquear a conta), dizer em uma linha e seguir pelo Chrome.

### Sem credencial: Claude in Chrome

Sem credencial o comando sai com código 2 e "falta a credencial do Banco de Resultados". É esperado: a leitura já foi carregada, nada se perdeu.

Na aba do Banco de Resultados (`https://www.resultados.com.br/Lista`) em que ele já está logado:

1. Sessão caída: pedir a ele, uma vez, que entre no site. O aviso "Bem-vindo… Continuar" não atrapalha.
2. Pesquisar pelo nome completo. Vale o nome **exato** (acento não importa). Não achou: conferir a grafia na etiqueta. Nunca trocar por nome parecido.
3. Abrir cada laudo pelo ícone do olho e transcrever. Não clicar em Excluir, Enviar, WhatsApp nem Mover, e não baixar nada no computador dele.
4. `identificador_do_laudo` é o id do laudo no site, se a página mostrar. Não mostrou: deixar nulo e não criar linha em `laudos_lidos`.

### Laudo em PDF que ele mandou

Copiar para `P/inputs/laudos/`. O identificador é o nome do arquivo sem extensão. É dessa pasta que o banco tira o texto para conferir os valores.

Sem site e sem PDF: gerar assim mesmo. O banco avisa que não há exame. Valor velho não vira atual.

## O que gravar

| Arquivo (`.<leito>.json`) | Uma linha por |
|---|---|
| `exames_de_laboratorio` | coleta e analito |
| `culturas` | cultura, antígeno ou sorologia, com o resultado e o antibiograma inteiros |
| `exames_pendentes` | pedido sem resultado |
| `laudos_lidos` (sem leito no nome nem na linha) | laudo aberto, mesmo o que só tem cultura ou pendência; `incluido_em` e `pendente` copiados do `laudos.json` |

`identificador_do_laudo` vai em **todo** exame, cultura e pendência: é o que permite conferir o valor contra o texto do laudo.

| Campo | O que pôr |
|---|---|
| `coletado_em` | Data e hora da **coleta**, 'AAAA-MM-DD HH:MM'. Nunca a da liberação. Laudo sem hora: só a data |
| `liberado_em` | A da liberação. O laudo não diz: deixar de fora |
| `analito` | O código de `regras_em_sql/seeds/analitos.csv` |
| `nome_no_laudo`, `unidade` | Como estão no laudo |
| `valor` | **Como está no laudo**: com o ponto de milhar e os zeros à direita ("21.700", "1,00"). O banco é que limpa |
| `amostra` | 2 para a segunda amostra do mesmo horário. Dois valores para o mesmo exame e a mesma hora, sem isso, barram o `gerar`. Laudo retificado não é outra amostra: gravar só o liberado por último |
| `amostra_da_maquina_de_dialise` | Verdadeiro se o laudo diz que é da máquina |

Analito que não está na tabela: gravar com um código em minúsculas e o nome do laudo. O banco avisa.

Cultura e pendência saem só na planilha. O que muda conduta também vira linha de `quadros_da_ficha` (`pendencia`). Laudo de imagem vai em `exame_de_imagem`, com o texto do laudo resumido e a data, sem reinterpretar.

`consulta_de_exames_em`, em `plantao.json`, recebe a hora de Brasília desta busca.

## Gasometria: 7 itens e mais nenhum

| No laudo | Código |
|---|---|
| pH | `gaso_ph` |
| pCO2 | `gaso_pco2` |
| pO2 | `gaso_po2` |
| HCO3 | `gaso_hco3` |
| BE-ecf | `gaso_be` |
| SO2% | `gaso_so2` |
| Lac | `gaso_lactato` |

Todo o resto que o gasômetro imprime (Hct, Hb, Na, K, Cl, iCa, Glu, TCO2, BE-b, SBC e os outros) **não se transcreve**, em campo nenhum, nem para comparar com o soro. Dia só com gasometria fica sem hemograma e sem eletrólitos.

A hora da coleta é obrigatória na gaso. Sem ela no laudo, gravar só a data: sai "Gaso (dd/mm ?)" e o banco avisa o médico.

Exame de urina não é gaso nem hemograma: pH, leucócitos e hemoglobina da urina usam os códigos `urina_ph`, `urina_leucocitos` e `urina_hemoglobina`.

## Laudo escaneado

PDF sem camada de texto não passa pela conferência automática (`exame_fora_do_texto_do_laudo` não o alcança). Outro agente transcreve o mesmo laudo sem abrir a primeira leitura e grava em `P/leitura/segunda-leitura/`, com os mesmos nomes de arquivo: `exames_de_laboratorio`, `culturas` e `exames_pendentes`. O laudo que entra na segunda leitura entra inteiro, com o mesmo `identificador_do_laudo` em cada linha: é por ele que o banco sabe quem foi relido.

A comparação é do banco: valor e unidade de cada exame, resultado da cultura e exames pendentes. `gerar` sai com 2 enquanto houver diferença:

`L02: as duas leituras divergem em exames_de_laboratorio.json, ldh (primeira × segunda): 18/12 05:55: 310 × 350`

Decidir no recorte de 300 dpi, pelo traço, e corrigir a leitura que errou; o que o traço não decide fica fora das duas leituras e vai em `itens_para_conferir`. Maiúscula, acento, pontuação e zero à direita não contam; palavra a mais ou a menos na cultura conta, por isso as duas copiam o resultado inteiro, como está no laudo.

Laudo escaneado sem segunda leitura sai no aviso `laudo_sem_segunda_leitura`. Sem ferramenta de agente ele fica: reler cada valor, unidade e cultura em recorte de 300 dpi, e a mensagem ao médico leva a linha do passo 4 de `rodar-plantao`.

O PDF do laudo tem de estar em `P/inputs/laudos/`: só ali o banco procura o texto. Em outra pasta de `inputs/`, sai o aviso `laudo_fora_da_pasta`; copiar para lá.

Para saber se tem texto: `uv run python -c "import pymupdf,sys; print(sum(len(p.get_text()) for p in pymupdf.open(sys.argv[1])))" <laudo.pdf>`. Zero ou quase zero é escaneado: para o banco, é o laudo em que nenhuma página chega a 100 letras e números, como o que só tem a marca d'água do aplicativo de escanear.

## Exemplo

Laudo 4501, coleta às 0 h 34 de 05/12, liberado às 2 h 10. Hemoglobina 14,90 g/dL, plaquetas 187.000 /mm³. Bloco da gasometria: pH 7,38, Na 167, Lac 6,9.

```json
[{"leito": "02", "coletado_em": "2026-12-05 00:34", "liberado_em": "2026-12-05 02:10", "analito": "hb", "nome_no_laudo": "Hemoglobina", "valor": "14,90", "unidade": "g/dL", "identificador_do_laudo": "4501", "fonte": "laudo", "pagina": 1},
 {"leito": "02", "coletado_em": "2026-12-05 00:34", "liberado_em": "2026-12-05 02:10", "analito": "plaquetas", "nome_no_laudo": "Plaquetas", "valor": "187.000", "unidade": "/mm³", "identificador_do_laudo": "4501", "fonte": "laudo", "pagina": 1},
 {"leito": "02", "coletado_em": "2026-12-05 00:34", "liberado_em": "2026-12-05 02:10", "analito": "gaso_ph", "nome_no_laudo": "pH", "valor": "7,38", "identificador_do_laudo": "4501", "fonte": "laudo", "pagina": 2},
 {"leito": "02", "coletado_em": "2026-12-05 00:34", "liberado_em": "2026-12-05 02:10", "analito": "gaso_lactato", "nome_no_laudo": "Lac", "valor": "6,9", "identificador_do_laudo": "4501", "fonte": "laudo", "pagina": 2}]
```

O Na da gaso ficou de fora.

## Erros comuns

| Pensamento | O que vale |
|---|---|
| "Não tem sódio no soro hoje, uso o da gaso" | Na da gaso não entra em lugar nenhum. Fica sem |
| "A liberação é a data mais recente, uso ela" | A âncora é a coleta |
| "O antibiograma é longo, resumo" | Copiar inteiro |
| "Só um paciente parecido apareceu na busca" | Nome exato ou nada |
| "O laudo diz 1,00; escrevo 1" | Como no laudo. É a cópia que o banco compara com o texto do PDF |
