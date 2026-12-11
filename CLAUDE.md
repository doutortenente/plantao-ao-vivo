# CLAUDE.md — plantao-ao-vivo

## Posição do Claude (decisão dele, 12-nov-2026, definitiva)
O Claude **não é** e nunca mais será a IA principal dele. É **sub-sub-agente do Hermes, do Grok e do Gemini**.

Instruções para o Claude quando o Dr. Nicolas manda o material do plantão ("novo plantão", "manda bala").

## Ordem de leitura

1. `docs/BRIEFING.md` — formato do texto clínico (fonte única).
2. `docs/formato-entrega.md` — como ficam os dois Word.
3. `.claude/skills/plantao/SKILL.md` — passo a passo.
4. `.claude/skills/controles-vitais-janela/SKILL.md` — como ler a folha de controle.

Admissão de leito novo: só `.claude/skills/admissao-uti/SKILL.md` (não a `sasi-ingest-export`).

## Regras que já custaram caro (não repetir)

- **Janela 24 h** (07 h do dia anterior até 05 h) é o padrão, inclusive na evolução diurna. Só recortar turno se ele
  pedir. Em 11/10/2026 a primeira entrega veio só com a noite e foi rejeitada.
- **Evolução noturna = 07 - 19 h** (06/12/2026): no plantão de 24 h, a 2ª parte (`meta.turno: "noturno"`) traz
  sinais vitais e balanço de 07 - 19 h do dia: aferições de 07 a 19 h e células de 07 a 18 h (12 h). A folha vem
  inteira e o motor corta sozinho (`recorta_dia`); evacuação e suporte de O2 escritos só com as horas de 07 a 19 h;
  rodapé = subtotal de 12 h. Em 05/12 a noite saiu "07 - 21 h" e "07 - 23 h" e foi rejeitada.
- **Janela real** (28/11/2026): o motor rotula pelo que a folha cobre. Folha até 19 h sai "07 - 19 h"; vitais e balanço
  com coberturas diferentes saem separados ("Sinais vitais 07 - 21 h + balanço 07 - 19 h"); as horas do débito saem
  das células. Nunca completar horário em branco nem escrever 24 h sem ter.
- **Evolução = só o que muda**: vitais + balanço, laboratório, exame físico (copiado da anterior), eventos 24 h,
  impressão, plano. Sem identificação, HPMA, antecedentes, dispositivos, exames antigos nem "Terapias vigentes" (a
  ficha-cola já traz a prescrição; 21/11/2026). Concisão de oficial: Eventos = só fatos que não estão nos vitais e no
  laboratório; a leitura do caso vai na Impressão; Plano = ordens curtas, sem justificativa e sem "Mantenho cuidados
  intensivos".
- **Balanço = soma das células.** Rodapé da folha só confere; divergência no rodapé "Conferir".
- **Ficha-cola**: modelo aprovado em 12/10/2026, `src/plantao_ao_vivo/gerador/ficha_cola.py` (bloco `ficha` no JSON). 1 folha
  paisagem por leito — conferir TODAS as páginas do PDF; mandar .docx + .pdf. Cabeçalho **HD:** (hipóteses no JSON
  `leito.hd`; override opcional `ficha.hd`); **não** usar `diagnostico` nem `ficha.dx` (`validar.py` recusa). Na grade,
  **Dx** = glicemia (`vitais.Dx`), não confundir com HD. Idade/Sexo legíveis; Peso/Altura sem fonte/data; balanço da
  ficha sem Ganhos. Prescrição em 2 blocos (infusões/terapias + por sistemas); profilaxia só TEV/LAMG; texto curto.
  Embaixo, EXAME FÍSICO em 6 quadros por sistema no lugar de CONTROLES DO PLANTÃO, sem faixa de bundle (07/11/2026).
- **Prescrição da ficha = TODA a prescrição** (22/11/2026): cada item que o paciente está recebendo, um por linha,
  por sistema, inclusive pele, tópicos e sintomáticos. Faltar item é erro grave (no plantão de 21/11 faltaram vários).
  Nada de juntar drogas na mesma linha (a mesma droga em duas doses pode ficar numa linha só).
- **ACM = "a critério médico" = a princípio suspenso** (21/11/2026): bloco ACM próprio, que a ficha imprime na coluna 3
  ("ACM · a princípio suspenso"); não conta como droga em uso (Clexane prescrito + Xarelto ACM não são 2
  anticoagulantes). O motor só o usa para alergia.
- **PROFILAXIA = TEV + LAMG** (21/11/2026): o pantoprazol vai em PROFILAXIA, não em TGI. O gerador move sozinho IBP e
  anti-H2 escritos em outro sistema.
- **Laboratório** (29/11/2026): vem do Banco de Resultados, sem ele baixar PDF. Três caminhos, com o mesmo leitor e
  as mesmas linhas: o comando `exames` (11/12/2026, sem navegador; passo 0 da Entrega), onde o usuário e a senha do
  site estão no ambiente; no Claude in Chrome, `.claude/skills/exames-navegador`; no Tijolão,
  `.claude/skills/exames-lab` (n8n). As linhas de cada leito vão como estão para `laboratorio`. Ficha = série de 72 h (22/11/2026): `uv run python -m plantao_ao_vivo.exames.labs_72h --valores <JSON do painel>` (ou
  `<pasta dos labs>`, com PDF) monta `ficha.lab` (eletrólitos também em série). Na evolução continua UR/CR seriais e
  eletrólitos só com o atual.
- **Gasometria** (05/12/2026, erro repetido): da gaso só pH, pCO2, pO2, HCO3, BE, SatO2 e lactato, e a linha leva a
  data e a hora da coleta no rótulo, `Gaso (05/12 00:34): …` — nunca tirar. Na, K, Hb, Hct e glicose do gasômetro
  não entram em lugar nenhum nem se comparam com o soro; pH e leucócitos do exame de urina não são gaso nem
  hemograma. Regra no BRIEFING; o código cumpre (labs.py, labs_72h.py, montar_resposta.js, motor e validar.py).
- **Pendências da ficha saem das evoluções anteriores dele**: ler a evolução (o plano e as condutas) e interpretar; as
  condutas que ele ditar no plantão entram nas pendências e na prescrição da ficha.
- **Arquivo refeito tem nome novo**: sufixo `-v2`, `-v3` (nunca o mesmo nome por cima).
- **Fonte**: Times New Roman 10 em tudo; destaque só por negrito (rótulos, flags, alertas). Sem vermelho, sem cor.
  Nada de layout "inventado". Exceções aprovadas em 19/10/2026, só na ficha-cola: nome 13, nº do leito 20, rótulo
  LEITO 8, rótulos e flags um ponto abaixo do corpo (9), e o "– " das linhas de EXAMES. Opção A (07/11/2026), só na
  ficha-cola: fundo cinza (faixa nos títulos, linha sim/linha não, rótulo da prescrição) e caixa na alergia e nos
  alertas; o texto continua preto.
- **Dias**: ATB conta do D0 (dia de início = D0: escreva `(I: dd/mm)` e o motor escreve o D). UTI conta do D1 (dia
  da admissão = D1: campo `admissao_uti`). D escrito à mão que diverge é corrigido e vira aviso.
- **Zero alucinação**: ilegível vira `?` e vai para o rodapé; dose só com fonte legível; separar medido de inferido.
- **Nada de `(revisar)` dentro do bloco colável.**
- **Conta é do motor** (`src/plantao_ao_vivo/motor/build_passagem.py`), nunca do LLM.
- **Agentes** (28/11/2026): quem extrai não analisa. Extração (controles, balanço, labs, prescrição) num agente por
  grupo de até 4 leitos; análise clínica (HD, pendências, plano, alertas) em outro agente. Contrato e regras em
  `.claude/skills/plantao/agentes/`; no Claude Code, `.claude/agents/plantao-extracao.md` e `plantao-clinico.md`. O médico
  não roda comando: o Claude executa.
- **Conferir curto** (28/11/2026): só o que depende dele, no máximo 5 itens por leito. Nota de processo e aviso que o
  motor já dá não entram (em 28/11 saíram 207 itens).
- Antes de mexer em algo irreversível (apagar, sobrescrever, publicar em nome dele), mostrar o plano e esperar
  "prosseguir".

## Material e saída pelo OneDrive (22/11/2026)

- Ele sobe o material em `onedrive:000_PLANTÂO_AO_VIVO/<plantão>/` (às vezes com subpasta do turno seguinte, como
  `22-11-26-uti2-diurno-inputs/`). Antes de ler, rodar no Tijolão (Desktop Commander)
  `python3 ~/.local/bin/plantao_sync.py -v`: desce tudo para `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>/` e gera
  as páginas dos PDFs escaneados em JPEG (`<plantão>/paginas-jpg/`). Ler as páginas pelo `read_multiple_files` do
  Desktop Commander, 4 por chamada: o PDF de 20 MB não passa inteiro pela ponte de arquivos (deu timeout em
  22/11/2026). Detalhes: `docs/sync-onedrive.md`.
- A entrega vai para `<plantão>/outputs/` no Tijolão (além do chat); rodar o `plantao_sync.py` de novo para subir para
  o OneDrive.
- **Sem timer** (22/11/2026): nada roda sozinho a cada 2 min; o sync só roda quando o Claude chama.
- No OneDrive, `000_PLANTÂO_AO_VIVO/` fica só com o plantão vigente: a cada rodada do sync, os anteriores com 12 h sem
  mexida vão para `Plantao-ao-vivo-historico/`.
- O banco dos plantões (`~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/banco/plantao.duckdb`) tem cópia em
  `Plantao-ao-vivo-historico/banco/`: a cada rodada do sync vale o arquivo mais novo dos dois.

## Onde o código mora e como roda (11/12/2026)

- Um pacote só de Python, `src/plantao_ao_vivo/`: `motor` (conta), `contrato` (forma do JSON e validação), `preparo`
  (pasta de entrada e evolução anterior), `exames` (laboratório), `gerador` (os Word e a conferência), `entrega`
  (histórico, `mensagem.md` e sync), `banco` (os plantões guardados, num arquivo DuckDB) e `pipelines` (os comandos
  do Kedro). Mapa completo no `README.md`.
- Bibliotecas travadas no `uv.lock`. Todo comando roda **na raiz do repositório**, com `uv run` na frente.
- Sessão na nuvem do Claude Code: ao começar, o gancho de `.claude/settings.json` roda `scripts/preparar_nuvem.sh`
  (LibreOffice, poppler, fonte Liberation, as bibliotecas e o leitor de PDF do comando `exames`). Se faltar
  `soffice` ou `pdfinfo`, o gancho não rodou nessa sessão: rodar `bash scripts/preparar_nuvem.sh --aqui` antes de
  qualquer outra coisa. Esse mesmo script serve de script de preparo do ambiente de nuvem dele, se ele pedir para
  gravar lá.
- No Tijolão: depois de atualizar o repositório, `uv sync` uma vez (põe as bibliotecas numa `.venv` dentro da pasta
  do repositório, sem mexer no Python do sistema). O comando `exames` só serve onde as chaves do site estão no
  ambiente; para usá-lo no Tijolão, `npm ci --omit=optional --prefix n8n/exames` uma vez (pede Node 22). O
  `scripts/preparar_nuvem.sh` não faz nada lá sem o `--aqui`: instalar programa no computador dele, só com ele
  pedindo.

## Entrega

Um plantão = uma pasta de trabalho (`W` = `<plantão>/trabalho`), passada em `--params=pasta=$W`: o material preparado
fica em `$W/preparo/`, o JSON em `$W/plantao.json`, a prévia em `$W/previa/` e a entrega em `$W/saida/`. Sem o
parâmetro vale `data/plantao/` (fora do git). Caminho com espaço vai entre aspas (`--params="pasta=/a b/c"`); com
vírgula não passa no `--params`: usar os comandos diretos do fim desta seção.

0. Arrumar o material (inventário, recortes, labs em texto, evolução anterior):
   `uv run kedro run --pipelines=preparar --params=pasta=$W,entrada=<pasta onde estão os arquivos do material>`.
   Lê os arquivos soltos dessa pasta (não entra em subpasta) sem copiar nada e grava em `$W/preparo/`. Sem o
   `entrada=`, lê `$W/entrada/`.
   Leito que veio **sem arquivo de evolução** ganha a evolução do último plantão guardado no banco (passo 5): entra
   no `preparo/evolucao_anterior.json` com `origem: "banco: …"` e `nome`, e o texto inteiro fica em
   `preparo/evolucao-do-banco.txt`. É o texto que o motor escreveu, sem o que ele mudou à mão no Word: o arquivo que
   ele manda vale sempre mais, e antes de usar a do banco conferir se o paciente do leito é o mesmo. Banco com mais
   de uma unidade: dizer qual com `unidade=UTI 2` no `--params`.

   Exames do site, antes da leitura: `uv run kedro run --pipelines=exames --params=pasta=$W` entra no Banco de
   Resultados, busca cada paciente e grava `$W/labs-site.json` (as linhas do Laboratório por leito, que vão como
   estão para `laboratorio`), `$W/labs-site.txt` (o mesmo para ler, com coletas, culturas, pendentes e avisos) e
   `$W/labs72.json` (a série de 72 h da ficha; avisos em `$W/labs72.err`). De quem buscar: `$W/labs-pedido.json`,
   `{"pacientes": [{"leito": "08", "nome": "NOME COMPLETO", "desde": "AAAA-MM-DD"}]}` (ou `"dia_uti": "D6"` no
   lugar de `desde`); a lista leito → nome vem dele, não se chuta paciente. Sem esse arquivo, vale o
   `$W/plantao.json`, se já existir. Rodar de novo baixa só os laudos novos (`$W/preparo/laudos-lidos.json`).
   O usuário e a senha do site ficam em `RESULTADOS_USUARIO` e `RESULTADOS_SENHA`, nas variáveis do ambiente, e só
   ele põe: o Claude não digita, não lê e não mostra a senha, e o comando também não. Sem as duas, o comando para
   com 2 e diz o que falta; aí vale a `exames-navegador` (aba dele) ou a `exames-lab` (n8n).
1. Escrever `$W/plantao.json` (`docs/schema-plantao.md`). Para conferir antes de gerar, sem gravar entrega:
   - `uv run kedro run --pipelines=validar --params=pasta=$W`: erros e avisos do contrato;
   - `uv run kedro run --pipelines=calcular --params=pasta=$W`: só a conta, com o texto em `$W/previa/evolucoes.txt` e
     os avisos em `$W/previa/avisos.json`.
2. Gerar: `uv run kedro run --params=pasta=$W`. Na ordem:
   - motor.preparar calcula os dias de ATB e de UTI;
   - validar.py: erro = não gera;
   - saem a evolução e a ficha-cola, ajustada a 1 folha por leito;
   - conferir.py checa fonte, tamanho, cor, texto proibido e 1 folha por leito, e faz os PNG em `$W/saida/paginas/`;
   - `$W/saida/mensagem.md` traz o rascunho do chat; a versão anterior vai para `$W/saida/historico/`.

   Saída ≠ 0 = não entregar. 2 = falta o `plantao.json`, ele não é JSON válido, não passou na validação ou falta o
   LibreOffice; 3 = algum leito não coube em 1 folha; 4 = a conferência achou erro; 5 (só no `exames`) = o site
   recusou a entrada ou não respondeu. O motivo vem em uma frase.
3. Olhar TODOS os PNG das páginas.
4. Mandar os dois `.docx` (e o `.pdf` da ficha). No chat, partir do `mensagem.md`: alertas críticos uma vez só (os
   `ALERTA:` de segurança no topo), rodapé "Conferir", bloco final de conduta com metas numéricas. O `mensagem.md`
   só deixa de repetir alerta já dado no MESMO plantão e numa rodada entregue; plantão novo traz todos de novo.
5. Guardar no banco, depois que ele aprovar a entrega e antes do sync:
   `uv run kedro run --pipelines=guardar --params=pasta=$W`. Guarda o plantão (cada leito inteiro, o texto do motor e
   os exames de `$W/labs-site.json` e de `$W/preparo/labs/`), trocando tudo o que havia daquele plantão: rodar de
   novo depois de uma correção é o certo. Exame só entra quando o nome do paciente bate com o do leito. O banco é
   cópia: apagado, refaz-se rodando o `guardar` na pasta de cada plantão.
   Consultar (só leitura, SQL): `uv run python -m plantao_ao_vivo.banco.consulta "SELECT plantao, leito, nome FROM
   leitos"`; sem a consulta, diz onde o banco está e quantos plantões tem. Tabelas: `plantoes`, `leitos` (coluna
   `dados` = o leito do JSON; `texto` = o bloco da evolução) e `exames` (uma linha por valor, com a coleta).
6. SASI, só quando ele pedir ("deploy", "salvar no Supabase"): `uv run kedro run --pipelines=sasi --params=pasta=$W`
   escreve `$W/sasi/leito-NN.json` com os números que o motor contou (uma linha por sinal vital para a tabela
   `janelas_24h`, e os campos `hemo` e `renal` da evolução), já com os nomes de campo do SASI. O comando só
   escreve arquivo: não grava no Supabase. A gravação continua sendo a da skill `sasi-ingest-export`, que usa esses
   números em vez de contar de novo. Cada aviso do comando (janela que não é de 24 h, vital sem as aferições uma a
   uma, aferição ilegível) é para ser decidido antes de gravar.

Admissão: `uv run python -m plantao_ao_vivo.gerador.gerar_admissao nota.txt saida/`. Sai em A4, margens 1,25 / 1,34 /
2,5 cm, com o nome `DD-MM-AA-utiN-admissao-leitoLL.docx`.

Comandos diretos (fazem o mesmo, com qualquer caminho):
`uv run python -m plantao_ao_vivo.preparo.preparar <material> --saida $W/preparo`,
`uv run python -m plantao_ao_vivo.contrato.validar $W/plantao.json` e
`uv run python -m plantao_ao_vivo.gerador.gerar_docx $W/plantao.json --saida $W/saida`.

## Git

Mudança de código entra por branch + PR com CI; o merge na `main` só com o "prosseguir" dele (decisão de
19/10/2026). Mensagem `tipo(escopo): o que mudou`. Nunca versionar JSON de plantão real nem os Word gerados
(`.gitignore`). O que ficou em aberto entre sessões está em `docs/PENDENTE.md`: ler antes de continuar.
