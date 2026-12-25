# Mapa do repositório

O que cada arquivo faz, para ir direto ao que interessa. Visão geral e comandos: `README.md`.

## Código

| Arquivo | Papel |
|---|---|
| `gerador/preparar.py` | extração: classifica a pasta de entrada, recorta as folhas, põe os laudos em texto |
| `gerador/evolucao_anterior.py` | extração: blocos fixos da evolução ou da admissão anterior |
| `gerador/labs_72h.py` | extração: série de 72 h do laboratório para a ficha-cola |
| `gerador/contrato/plantao.schema.json` | contrato: esquema do JSON do plantão, versão 2 |
| `gerador/gramatica.py` | conferência: a forma de cada linha da evolução, em expressões |
| `gerador/conferir_real.py` | conferência: leitor, blocos fixos e gramática contra as evoluções reais, fora do repositório |
| `gerador/contrato.py` | contrato: valida a estrutura e escreve a tabela de campos do guia |
| `gerador/schema-plantao.md` | contrato: guia dos campos |
| `gerador/validar.py` | fronteira: estrutura e regras de conteúdo, antes de gerar |
| `gerador/motor/__init__.py` | motor: a interface (`import motor`) |
| `gerador/motor/evolucao.py` | motor: sinais vitais, limiares, balanço, dias, janela e o texto das doze partes |
| `gerador/motor/fixos.py` | motor: cabeçalho, abertura, antecedentes, dispositivos, uso e exames complementares |
| `gerador/motor/bic.py` | motor: dose das bombas pela diluição |
| `gerador/motor/peso.py` | motor: peso predito, volume corrente, CLCR, débito urinário e KDIGO pelo débito |
| `gerador/motor/checagens.py` | motor: alertas de alergia, TEV, duplicidade e item suspenso |
| `gerador/motor/suporte.py` | motor: suporte de O2 em uso (VM, linha própria, AA) |
| `gerador/motor/conversoes.py` | motor: unidades da fonte para as do banco SASI, P/F e conferência da PAM |
| `gerador/motor/labs.py` | leitura de laudo em PDF solto (beta) |
| `gerador/gerar_docx.py` | produto: comando que gera evolução e ficha-cola |
| `gerador/ficha_cola.py` | produto: a ficha-cola e o ajuste em 1 folha |
| `gerador/gerar_admissao.py` | produto: nota de admissão |
| `gerador/entrega.py` | produto: a rodada inteira, histórico, diferença por leito e `mensagem.md` |
| `gerador/conferir.py` | produto: confere os Word e gera as páginas em PNG |
| `gerador/estilo.py` | fonte, tamanhos, cinzas, fios e margens |
| `gerador/office.py` | conversão para PDF no LibreOffice |
| `gerador/requirements.txt` | dependências do Python e do sistema |
| `gerador/exemplo/plantao-exemplo.json` | plantão fictício para teste e demonstração |

## Exames, página e sincronização

| Arquivo | Papel |
|---|---|
| `n8n/exames/README.md` | o leitor do Banco de Resultados: como funciona e o que devolve |
| `n8n/exames/ler_laudo.js` | lê o texto do laudo, preso à data da coleta |
| `n8n/exames/montar_resposta.js` | monta as linhas do laboratório por paciente |
| `n8n/exames/navegador.js` | o mesmo fluxo na aba do Chrome |
| `n8n/exames/fluxo-exames-banco-de-resultados.json` | o fluxo do n8n, exportado (784 linhas) |
| `extracao-web/README.md` | a página que lê as folhas no navegador |
| `extracao-web/extracao-controles-labs-prescricao.html` | a página (mais de mil linhas: ler por trechos) |
| `sync/README.md` | OneDrive e Tijolão: quando roda e como ler o resultado |
| `sync/plantao_sync.py` | o sync, pelo rclone |

## Skills

| Pasta | Para quê |
|---|---|
| `skills/plantao/` | o plantão, do material à entrega |
| `skills/admissao-uti/` | nota de admissão do leito novo |
| `skills/ler-folha-de-controle/` | leitura da folha de controle |
| `skills/ler-exames-pelo-chrome/` | laboratório pelo Claude in Chrome |
| `skills/ler-exames-pelo-n8n/` | laboratório pelo n8n, no Tijolão |
| `skills/interpretar-ecocardiograma/` | leitura de ecocardiograma |
| `skills/calcular-hemodinamica/` | hemodinâmica por eco, com a calculadora |
| `skills/gravar-no-banco-sasi/` | banco SASI, só com pedido explícito |

## Documentos

| Arquivo | Assunto |
|---|---|
| `CLAUDE.md` | processo do plantão para o Claude |
| `docs/BRIEFING.md` | texto da evolução e da admissão |
| `docs/formato-entrega.md` | Word, nomes de arquivo e ficha-cola |
| `docs/DECISOES.md` | decisões com data e pontos em aberto da forma |
| `docs/PENDENTE.md` | o que ficou em aberto entre sessões |
| `docs/instrucoes-projeto.md` | instruções do projeto no claude.ai |
| `docs/PLANO-N8N.md` | plano do que ainda pode ir para o n8n |
| `docs/agents/` | issues, rótulos e documentos de domínio para as skills de engenharia |
| `docs/superpowers/` | desenhos e planos de implementação |

## Testes

`tests/`, um arquivo por assunto, rodados pelo `.github/workflows/testes.yml` a cada push e PR. Os que guardam o formato:

| Arquivo | Guarda |
|---|---|
| `tests/golden/evolucao-exemplo.txt` | a evolução do exemplo, como o motor escreve |
| `tests/test_plantao_real.py` | conferência com as evoluções reais dele (`PLANTAO_REAL=<pasta>`) e o conferir_real no exemplo |
| `tests/test_evolucao_completa.py` | cada linha da evolução na forma e na ordem |
| `tests/test_documentos_nucleo.py` | BRIEFING igual ao motor, caminhos citados e este mapa |
| `tests/test_fonte_unica.py` | cada regra do formato em um arquivo só |
| `tests/test_skills.py` | frontmatter, tamanho, caminhos e links das skills |
| `tests/test_doutrina.py` | documentos de acordo com o motor |
