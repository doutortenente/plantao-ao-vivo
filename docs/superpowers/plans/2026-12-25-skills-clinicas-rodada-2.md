# Skills clínicas, rodada 2: skills reescritas como estágios, página de extração fora, teste só com dado real

> **Para quem executa:** cada unidade roda em cópia isolada, com o teste antes da mudança e revisão adversarial antes
> do aceite (superpowers:subagent-driven-development). Os passos usam caixa (`- [ ]`).

**Objetivo:** cumprir as quatro ordens dele de 25/12/2026 sobre o pedido 67.

**Arquitetura:** o bloco é um pipeline de dados: fontes → extração → contrato (JSON do plantão) → validação → produtos.
Cada skill é um estágio com entrada, saída no contrato e um comando que libera a saída. O dado de teste é o plantão
real dele, lido da pasta do plantão.

**Ferramentas:** Python 3.12 (biblioteca padrão, python-docx), JSON Schema 2020-12 com o validador de
`gerador/contrato.py`, unittest, Node (`node --test`).

**Especificação:** a página de contexto das skills (seções F e G) e `docs/superpowers/plans/2026-12-25-skills-clinicas.md`
(rodada 1). Este plano muda o que a rodada 1 dizia sobre dado de teste e sobre a página de extração.

## As quatro ordens

1. **Skills:** reformatar, refatorar e reescrever cada uma das oito, como engenheiro de dados.
2. **Página de extração:** a pasta `extracao-web/` sai do repositório, com o que depende dela.
3. **Dado inventado:** sai `gerador/exemplo/plantao-exemplo.json` e todo dado inventado para teste. Os testes rodam com
   os plantões reais dele, lidos da pasta do plantão.
4. **Texto:** sai dos documentos e do pedido a frase que explica onde o dado real fica pelo tipo de repositório, e sai o
   exemplo do CI.

Limites: nada entra na `main`; o pedido 67 fica em rascunho.

## Levantamento (25/12, commit `c642ace`)

- Skills, contra as seções F e G da página e o pipeline: 251 pontos nas oito. Por tipo: regra repetida em outro arquivo
  57, conta ou tabela em prosa 41, falta do estágio (entrada, saída no contrato, comando que libera, erro e retomada)
  49, exemplo criado de cabeça 29, frase na negativa ou narrativa 23, trecho sem efeito 17, formato 15, caminho ou
  comando que não existe 4.
- Testes: 959; 752 usam dado clínico criado para o teste; 58 são só de estrutura.
- Acervo real (OneDrive dele): 20 plantões, 111 Word e textos de evolução e admissão, 389 leitos lidos. A conferência
  de `c642ace` passa em 2 dos 20 plantões: 416 linhas sem destino, todas em documento anterior a
  20/12/2026 (título antigo de seção, forma antiga de abertura, dispositivo e antibiótico); 14 documentos sem leitura;
  uma pasta derruba o programa (arquivo de trava do Word).

## Decisões

### D1. Forma única de skill: o cartão do estágio

Todo `SKILL.md` tem, nesta ordem:

1. Frontmatter: `name` igual à pasta; `description` com o que faz e `Use quando`.
2. `# <título>` e até três linhas com o que o estágio entrega.
3. `## Entrada e saída`: tabela de duas colunas com as linhas `Entra`, `Sai`, `Contrato` e `Libera`.
   - `Sai`: os campos pelo nome do contrato, entre crases.
   - `Contrato`: o arquivo que define a saída (esquema ou referência), que existe no repositório.
   - `Libera`: o comando e o resultado que liberam a saída (código 0, lista de avisos vazia).
4. `## Passos`: numerados. Conta, conversão, limiar e tabela de consulta ficam em script ou em arquivo de dados lido
   por script; o passo manda rodar e ler a saída.
5. `## Erros e retomada`: tabela `código ou aviso → o que fazer`; rodar de novo dá o mesmo resultado.
6. `## Arquivos de apoio`: um link por arquivo, com quando abrir (só nas skills que têm apoio).

Corpo de até 120 linhas. Exemplo, quando existe, é forma com `<marcadores>` ou linha das amostras reais de
`skills/ler-folha-de-controle/references/amostras/`. Cada regra do formato mora no arquivo que a rodada 1 definiu; a
skill aponta.

`tests/test_skills.py` cobra o cartão de toda skill que tem o título `## Entrada e saída`; a última onda passa a cobrar
das oito.

### D2. Dado de teste: três portas, nenhuma inventada

| Porta | O que é | Onde roda |
|---|---|---|
| Estrutura | documento, esquema, layout de pasta, erro de comando; sem dado clínico | sempre |
| Amostras reais do repositório | as três transcrições de `skills/ler-folha-de-controle/references/amostras/` | sempre |
| Acervo real | a pasta do plantão (ou a pasta com vários plantões) em `PLANTAO_REAL`; `tests/acervo.py` é a única porta | com a pasta |

- O caso de erro nasce de um registro real alterado pelo teste (tirar uma linha, trocar um D, apagar um campo).
- A saída de referência é o texto que ele escreveu: o leitor conserva toda linha; os blocos fixos voltam iguais; o dia
  de UTI e o D do antibiótico de um dia batem com o documento do dia seguinte do mesmo leito; o débito urinário e o
  CLCR do motor batem com a linha dele; a nota de admissão vai e volta igual.
- Regra sem caso no acervo (série hora a hora, texto de laudo, resposta do site, prescrição item a item): o teste
  inventado sai e a regra entra na lista "Regras sem caso real" de `docs/PENDENTE.md`.
- `gerar_docx.py` guarda o JSON de entrada na pasta de saída; `conferir_real.py` roda de novo todo JSON de plantão que
  achar na pasta e compara com o Word entregue. Cada plantão real vira caso de regressão do motor.
- Valor real sem identificação que já está num teste, e o teste diz que é real, fica.
- Saem: `gerador/exemplo/`, `tests/fixtures/`, `tests/golden/` e o exemplo inventado dentro das skills.
- O CI roda as portas de estrutura e das amostras; os testes do acervo são pulados sem `PLANTAO_REAL`.

### D3. Conferência no acervo

`conferir_real.py <pasta>` aceita a pasta de um plantão ou a pasta com vários. Documento de 20/12/2026 em diante: tudo
é cobrado (leitura, nenhuma linha perdida, blocos fixos iguais, contrato, gramática das linhas do motor). Documento
anterior: nenhuma linha perdida é cobrada; forma antiga e documento sem cabeçalho de leito são listados. Arquivo de
trava do Word é ignorado. Par de dias: mesmo leito, mesmo nome, datas seguidas, em qualquer pasta.

### D4. Página de extração

Saem `extracao-web/`, `tests/test_pagina.py`, `tests/pagina/`, o passo do Playwright no CI e as citações. O contrato
fica como está; só a descrição dos campos deixa de citar a página. A página publicada fica como está.

## Ondas e donos dos arquivos

Cada unidade edita só os arquivos da sua linha. O que quebrar fora dela volta em `pendencias`.

### Onda 8 (base `c642ace`)

| Unidade | Faz | Arquivos |
|---|---|---|
| 8A | página de extração fora; documentos, skills, esquema e código sem citar a página, o exemplo, `tests/fixtures`, `tests/golden` nem a frase do tipo de repositório | `extracao-web/`, `tests/test_pagina.py`, `tests/pagina/`, `.github/workflows/testes.yml`, `README.md`, `PROJECT_ANATOMY.md`, `docs/*.md`, `n8n/exames/README.md`, `gerador/contrato/plantao.schema.json`, `gerador/schema-plantao.md`, `gerador/validar.py`, as linhas das skills que citam, `tests/test_documentos_nucleo.py`, `tests/test_doutrina.py`, `tests/test_evolucao_formato.py`, `tests/test_skill_plantao.py` |
| 8T | o cartão do estágio cobrado por teste | `tests/test_skills.py` |
| 8R | leitor e conferência no acervo (D3) e a porta única do dado real | `gerador/evolucao_anterior.py`, `gerador/conferir_real.py`, `gerador/motor/fixos.py`, `tests/acervo.py`, `tests/test_plantao_real.py` |

### Onda 9 (base: fim da onda 8)

| Unidade | Faz | Arquivos |
|---|---|---|
| 9B1 | leitor, blocos fixos, dias, contrato e validação: sai o inventado, entra o teste no acervo | `tests/test_evolucao_anterior.py`, `tests/test_blocos_fixos.py`, `tests/test_dias.py`, `tests/test_contrato.py`, `tests/test_validar.py`, `tests/test_real_*.py` novos desta área |
| 9B2 | motor, formato, peso, checagens, janela, bombas, laboratório | `tests/test_motor.py`, `tests/test_janela.py`, `tests/test_bic.py`, `tests/test_peso.py`, `tests/test_peso_integracao.py`, `tests/test_checagens.py`, `tests/test_evolucao_formato.py`, `tests/test_evolucao_completa.py`, `tests/test_evolucao_compacta.py`, `tests/test_interface_motor.py`, `tests/test_labs.py`, `tests/test_labs_72h.py`, `tests/test_amostras_*.py` e `tests/test_real_*.py` novos desta área |
| 9B3 | produtos e borda; apaga `gerador/exemplo/`, `tests/fixtures/`, `tests/golden/`; JSON de entrada guardado e rodado de novo | `tests/test_gerador.py`, `tests/test_entrega.py`, `tests/test_conferir.py`, `tests/test_ficha_*.py`, `tests/test_preparar.py`, `tests/test_sync.py`, `tests/test_documentos_nucleo.py`, `tests/test_doutrina.py`, `tests/exames_*.test.js`, `tests/test_exames_*.py`, `gerador/gerar_docx.py`, `gerador/conferir_real.py`, `.github/workflows/testes.yml` |
| 9S1 | `plantao` | `skills/plantao/`, `gerador/montar_plantao.py` (novo), `tests/test_skill_plantao.py` |
| 9S2 | `admissao-uti` | `skills/admissao-uti/`, `gerador/gerar_admissao.py`, `tests/test_admissao.py` |
| 9S3 | `ler-folha-de-controle` | `skills/ler-folha-de-controle/`, `gerador/validar.py` |
| 9S4 | `ler-exames-pelo-chrome` e `ler-exames-pelo-n8n` | as duas pastas, `n8n/exames/`, `gerador/labs_72h.py`, `tests/test_docs_exames.py` |
| 9S5 | `interpretar-ecocardiograma` e `calcular-hemodinamica` | as duas pastas |
| 9S6 | `gravar-no-banco-sasi` | `skills/gravar-no-banco-sasi/`, `gerador/motor/conversoes.py`, `tests/test_sasi_payload.py` |

Script novo de uma skill mora em `gerador/` (ou em `scripts/` da skill, quando só ela usa) e entra com teste de
estrutura ou das amostras reais.

### Onda 10

Documentos do núcleo iguais ao código e às skills (CLAUDE.md, BRIEFING, formato-entrega, DECISOES, PENDENTE,
instrucoes-projeto); o cartão cobrado das oito; verificação final; descrição do pedido.

## Pronto é

- [ ] `extracao-web/`, `gerador/exemplo/`, `tests/fixtures/` e `tests/golden/` fora do repositório; nenhuma citação.
- [ ] Nenhum dado clínico inventado em `tests/`, `gerador/` e `skills/`.
- [ ] As oito skills no cartão do estágio, cobrado por teste; conta e tabela em script ou arquivo de dados.
- [ ] `python3 -m unittest discover -s tests` e `node --test` verdes sem a pasta real.
- [ ] Com `PLANTAO_REAL`, os testes do acervo verdes e `conferir_real.py` com código 0 no acervo inteiro.
- [ ] Documentos e descrição do pedido sem a frase do tipo de repositório e sem exemplo do CI.

## Foco da revisão

1. Dado inventado que sobrou num teste ou numa skill com outro nome ("caso", "demonstração", "amostra" sem origem).
2. Linha de documento real copiada para o repositório.
3. Regra do motor que ficou sem teste e não entrou na lista "sem caso real".
4. Skill que declara um comando que não existe ou que devolve 0 com a entrada errada.
5. Documento antigo do acervo em que o leitor perde linha depois da mudança.
