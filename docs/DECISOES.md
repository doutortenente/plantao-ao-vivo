# Decisões e correções

## Decisões do operador (o que vale)

| Data | Decisão |
|---|---|
| 27/09/2026 | Doc do plantão só com sinais vitais, laboratório e prescrição; alertas no chat, uma vez só. |
| 10/10/2026 | Ficha-cola tem de trazer TODOS os sinais vitais e o balanço, não versão resumida. |
| 10/10/2026 | Ficha-cola = 1 folha por leito (paisagem); evolução pode ter mais de uma página. |
| 11/10/2026 | Sinais vitais em 24 h, não só o turno noturno. |
| 06/12/2026 | Evolução noturna (2ª parte do plantão de 24 h): sinais vitais e balanço de 07 - 19 h; o motor corta. |
| 11/10/2026 | Evolução só com o que importa (7 blocos); sem repetir identificação, história, dispositivos, exames antigos. |
| 11/10/2026 | Times New Roman 10, negrito mantido, visual limpo. |
| 11/10/2026 | Repositório próprio `plantao-ao-vivo`, independente, sem symlinks. |
| 11/10/2026 | Admissão com skill própria (`admissao-uti`), no padrão das evoluções reais dele: sem escore, sem rodapé, sem "Exame físico por sistemas"; entrega em Word Times New Roman 10. |
| 12/10/2026 | O projeto do claude.ai sincroniza o `plantao-ao-vivo`; as instruções do projeto ficam versionadas em `docs/instrucoes-projeto.md` (v1.0; v1.4 em 27/11/2026; hoje v1.5, de 11/12/2026, que só troca o caminho do contrato para `docs/schema-plantao.md`). |
| 19/10/2026 | Admissão em A4 (não Carta), margens 1,25 / 1,34 / 2,5 cm. Gerador em `src/plantao_ao_vivo/gerador/gerar_admissao.py`. |
| 19/10/2026 | ATB: dia de início = D0 (iniciou ontem: ontem D0, hoje D1). UTI: dia da admissão = D1. O motor calcula os dois (`preparar` em `build_passagem.py`). |
| 19/10/2026 | Plantão roda no projeto do claude.ai (hooks do Claude Code não valem lá): as regras viram script, teste e CI. |
| 19/10/2026 | Exceções aprovadas ao "TNR 10 em tudo", só na ficha-cola: 8 (rótulo LEITO), 9 (rótulos e flags), 13 (nome), 20 (nº do leito) e o "– " de EXAMES. |
| 19/10/2026 | Mudanças entram por branch + PR com CI; o merge na `main` é de uma vez, com o "prosseguir" dele. |
| 11/11/2026 | Ficha-cola, cabeçalho: `HD:` no lugar de Dx para hipóteses (JSON `hd` no leito e opcional `ficha.hd`; `diagnostico` e `ficha.dx` aposentados). Idade/Sexo legíveis; `Peso`/`Altura` no cabeçalho. Balanço da ficha sem Ganhos. `vitais.Dx` = glicemia. |
| 07/11/2026 | Ficha-cola, opção A ("faixas cinza"), escolhida entre 3 no canvas: título em faixa cinza, linha sim/linha não em cinza, alergia e alertas em caixa; o cinza é só de fundo e o texto continua preto. Embaixo, EXAME FÍSICO em 6 quadros por sistema no lugar da grade CONTROLES DO PLANTÃO, sem a faixa de bundle (FAST HUGS BID): ele mandou tirar. Folha cheia: o exame fica compacto antes de a fonte descer. |
| 01/11/2026 | Peso no plantão (item 2 das melhorias): o motor calcula a dose das bombas pela diluição da prescrição (tabela e contas do app calculadoras-uti), o débito em ml/kg/h com KDIGO pelo débito, o ClCr (Cockcroft-Gault) e, em VM, o peso predito com o VC de 6 a 8 ml/kg. Nada por kg de cabeça. |
| 21/11/2026 | ACM = "a critério médico" = a princípio suspenso: bloco próprio; não conta como droga em uso (Clexane + Xarelto ACM não são 2 anticoagulantes). |
| 21/11/2026 | PROFILAXIA = TEV + LAMG: o pantoprazol vai em PROFILAXIA, não em TGI. |
| 21/11/2026 | Evolução sem "Terapias vigentes" (a ficha-cola traz a prescrição); texto conciso e assertivo: eventos só com fatos, leitura na Impressão, plano com ordens curtas. |
| 21/11/2026 | Outputs do plantão no OneDrive, em `000_PLANTÂO_AO_VIVO/<plantão>/outputs` (uma pasta de outputs só); arquivo refeito com sufixo `-v2`, `-v3`. |
| 22/11/2026 | Ficha-cola com TODOS os itens da prescrição, um por linha (pele, tópicos, sintomáticos também): acabou a regra de 11/10/2026 que os tirava. ACM na coluna 3. |
| 22/11/2026 | Laboratório da ficha-cola em série de 72 h (`src/plantao_ao_vivo/exames/labs_72h.py`). |
| 22/11/2026 | Pendências da ficha tiradas das evoluções anteriores dele (o plano), mais as condutas que ele ditar no plantão. |
| 22/11/2026 | Sincronização com o OneDrive pelo rclone (`src/plantao_ao_vivo/entrega/plantao_sync.py`), rodada pelo Claude no começo do plantão e depois da entrega. Sem timer: o de 2 min saiu no mesmo dia, a pedido dele. `000_PLANTÂO_AO_VIVO/` só com o plantão vigente, os anteriores em `Plantao-ao-vivo-historico/` (ideia dele). |
| 12/10/2026 | Ficha-cola: modelo novo aprovado (`src/plantao_ao_vivo/gerador/ficha_cola.py`) — hipóteses no cabeçalho (hoje rótulo **HD:** e JSON `hd`; na época imprimia como Dx), prescrição em 2 blocos (infusões/terapias + por sistemas), controles em grade, PDF junto. Profilaxia só TEV/LAMG. Folha que estoura no Word = erro grave. |
| 27/11/2026 | No GitHub não roda processamento: sai a esteira (`plantao.yml`); o CI (`testes.yml`) roda só os testes do repositório (com LibreOffice, para os testes de PDF), sem gerar o exemplo de ponta a ponta. |
| 29/11/2026 | Evolução: sinais vitais + balanço com um item por linha (ele desfez à mão a linha única nos leitos 02 e 03 de 28/11); o débito urinário fica na linha da diurese. |
| 29/11/2026 | Laboratório do plantão direto do Banco de Resultados, sem ele baixar PDF: skill `exames-navegador` (Claude in Chrome, na sessão dele, com o leitor do fluxo n8n) ou `exames-lab` (n8n). Série de 72 h da ficha pelo `labs_72h.py --valores`. |
| 11/12/2026 | Repositório refeito com frameworks de Python, por ordem dele ("manda bala"): o código num pacote só (`src/plantao_ao_vivo`), Kedro para os comandos (preparar, validar, calcular, gerar), uv para as bibliotecas e Pydantic para a forma do JSON. Os documentos saem iguais aos de antes. Entra na `main` só com o "prosseguir" dele (PR #27). |

## Correções feitas ao montar este repositório (11/10/2026)

Origem: `doutortenente/claude-workspace`. O que estava desatualizado ou errado e como ficou aqui:

1. **Symlinks.** `EXTRACAO-CLINICA-SASI/` era feita de 7 symlinks para `skills-que-prestam/`. Aqui tudo é arquivo real.
2. **Balanço pelo rodapé × pelas células.** A skill `controles-vitais-janela` dizia "rodapés = verdade"; o BRIEFING
   dizia "some as células, nunca o total escrito". Vale o BRIEFING. Corrigidos a skill, o `exemplo-resolvido.md`, a
   skill `plantao` e a página `extracao-web` (diurese). Caso real que mostrou o erro: L10 de 11/10/2026, UF diurno
   920 ml pelas células, 960 ml no rodapé.
3. **Separador do Máx - Mín.** Skill e motor usavam "–"; BRIEFING e exemplo usam " - ". Padronizado " - ".
4. **Sup O2.** Skill: "na linha do SpO2 com ` | `". BRIEFING: AA/cateter entre parênteses; VM em linha própria.
   Vale o BRIEFING (skill, exemplo, motor e página corrigidos).
5. **`(revisar)` dentro do bloco.** Skill e templates mandavam marcar no valor; o BRIEFING proíbe explicação no bloco.
   Agora vai para o rodapé "Conferir".
6. **Janela.** BRIEFING dizia `[12 h / 6 h]`; vale 24 h.
7. **Módulo C da skill de controles** (sequência de 21/06/26) não tinha Laboratório e usava títulos diferentes do
   BRIEFING. Substituído pela sequência do BRIEFING.
8. **Motor `build_passagem.py`:**
   - classificava "evacuação" como GANHO (o radical "ev" casava por substring) — corrigido (radical curto só casa
     palavra inteira; vence o radical mais longo);
   - não conhecia UF/ultrafiltração nem diálise — acrescentado como perda;
   - punha divergência com a enfermagem DENTRO do bloco — agora vai para os avisos;
   - não tinha seção Laboratório e usava títulos fora do BRIEFING — alinhado;
   - Dx agora em ordem decrescente separado por " / ", aceita "< 20".
   - Flags acrescentadas: Dx < 70 e TAX > 37,8 (ver BRIEFING §2).
9. **Workflow `plantao.yml`** passava TODOS os segredos do repositório ao job (`toJSON(secrets)`). Agora passa só
   `AIRTABLE_TOKEN`. Caminhos dos workflows ajustados para este repo.
10. **Skill `plantao`** entregava `.md` no OneDrive via rclone; a entrega hoje é Word. Reescrita.
11. **Skill `admissao-uti`** apontava para caminhos do PC (`~/src/...`) que não existem neste repo — apontada para
    o template daqui.
12. **`doc-plantao-formato.md`** (Google Doc, Arial, caixa cinza) substituído por `docs/formato-entrega.md`.
13. **Skill `admissao-uti`** trazia o TEMPLATE-BASE v2 do SASI ("Exame físico por sistemas", escores, rodapé),
    espelhado no template de exportação do SASI. Reescrita em 11/10/2026 a partir das evoluções reais do Dr.
    (admissão do leito 02 de 10/10/26) e do rascunho v3 dele; o espelhamento com `04-export-evolucao-template.md` acabou.

## Automações de 19/10/2026 (PR da branch `claude/wonderful-einstein-0bp9p1`)

1. A ficha-cola antiga saiu do código; leito sem bloco `ficha` é erro.
2. `src/plantao_ao_vivo/gerador/estilo.py` concentra fonte, tamanhos, cinzas, fios e margens. Os nomes são os do design system.
3. `src/plantao_ao_vivo/contrato/validar.py` roda antes de gerar. Erros:
   - campo que falta;
   - tipo errado;
   - `meta.data` sem ano;
   - alergia divergente;
   - item de balanço fora do CANON;
   - "(revisar)" no bloco.

   O resto vira aviso.
4. `src/plantao_ao_vivo/gerador/conferir.py` roda depois de gerar: fonte, tamanho, cor, texto proibido, 1 folha por leito (medida com a
   folga de 1,5 cm) e PNG de cada página.
5. `checagens.py` (no motor) cruza a prescrição com a alergia (pela classe), a profilaxia de TEV (o plano só
   dispensa o alerta com justificativa), as duplicidades e o que o plano anterior mandou suspender (lido por oração).
6. Motor:
   - dias de ATB (D0) e de UTI (D1) em todos os textos do leito;
   - janela conferida pelas horas (só noite = ALERTA, como no erro de 11/10);
   - diurese do rodapé também conferida.
7. Leitura de laboratório (`labs.py`, beta), da evolução anterior (`src/plantao_ao_vivo/preparo/evolucao_anterior.py`) e da pasta de
   entrada (`src/plantao_ao_vivo/preparo/preparar.py`).
8. `src/plantao_ao_vivo/entrega/entrega.py`: versão anterior em `historico/`, diff por leito e rascunho do chat em `mensagem.md`.
9. Admissão em arquivo testado (`src/plantao_ao_vivo/gerador/gerar_admissao.py`, A4).
10. CI (`.github/workflows/testes.yml`): testes e o exemplo gerado e conferido a cada push e PR.
11. Esteira etapa 3 (`esteira/`): lê os scans com a API do Claude, monta o JSON do leito e devolve no Airtable a
    ficha-cola, o rascunho e o "Conferir". Fica dormente sem o segredo `ANTHROPIC_API_KEY` (passo a passo em
    `esteira/README.md`). Desativada em 27/11/2026; a pasta saiu do repositório em 11/12/2026 e fica no histórico
    do git.
    - As PENDÊNCIAS que a esteira imprime são só as ordens escritas na prescrição: texto que o modelo escrevesse não
      vai para o papel sem revisão.
    - O balanço sai pela coluna impressa da folha.
    - O log do Actions (repositório público) só tem contagens.
12. Página `extracao-web`, republicada no mesmo link:
    - conta pelas células;
    - usa os limiares do motor;
    - tira as marcas de dúvida do bloco;
    - exporta o JSON do plantão;
    - tem teste que compara a página com o motor.
13. `tests/test_doutrina.py`: docs, skills e a página não podem contradizer o BRIEFING nem o motor.

Revisão adversarial das etapas 1 a 8, com cada achado reproduzido antes de corrigir: commit
`fix(motor): corrige os achados da revisão adversarial`.

## Revisão adversarial final (21/10/2026)

Cada achado foi reproduzido antes de corrigir e ganhou teste (commit `fix(revisao): …`). O que muda no uso:

- `mensagem.md`: alerta já dado só deixa de se repetir no mesmo plantão e numa rodada entregue. Antes, o alerta
  de TEV ou de alergia sumia do rascunho do dia seguinte.
- Segurança: "suspensão oral" é forma farmacêutica, não ordem de suspender. "Não tolera X" conta como alergia.
  "Suspendo X e Y" suspende os dois. Heparina de selo de cateter não é profilaxia de TEV. Novas abreviações: PNC,
  AINH, Pip/Tazo, SMX-TMP, Enoxa, HBPM, Flagyl, Dalacin, Fentanest, Ceftriaxone.
- Motor: "1.450" no rodapé = 1450 ml; janela "24h" e "24 horas" é conferida; vital só com máx/mín é conferido
  contra o limiar.
- Esteira: foto no lugar do PDF, página de outro paciente e folha ou prescrição faltando = erro (status
  "falhou"). Ficha reprovada na conferência não volta para o Airtable. O disparo precisa da opção "enviado" no
  Status, que ainda não existe na tabela.

## Formato de entrega da evolução (02/11/2026)

Pedido do Dr. Nicolas no plantão de 01/11:

1. Sinais vitais + balanço numa linha só, itens separados por " | " (revertido em 29/11/2026: um item por linha) (`motor.compactar`, usado pelo Word e pelo
   texto). O motor continua guardando as linhas separadas em `secoes`, porque a ficha-cola lê item a item.
2. Sem "Ingesta hídrica" no bloco. Até 10/11/2026 os Ganhos da ficha vinham do motor; desde 11/11/2026 a grade de
   balanço da ficha não traz Ganhos.
3. UR e CR seriais na mesma linha dos eletrólitos; eletrólitos (NA, K, MG, CAI, P) sem série, só o valor atual
   (`labs.py`).
4. Valores seriais com " => " no lugar de " -> " (labs e vazão/dose das bombas). Leitura da CR (`peso.py`) e do
   peso da véspera (`evolucao_anterior.py`) aceitam o formato novo e o antigo.
5. Ficha-cola sem aferição de glicemia e sem escala de correção (`ficha_cola.sem_glicemia`; insulina em horário
   fixo ou em BIC fica).

A página `extracao-web` acompanhou 1 a 4. O modelo próprio da skill `controles-vitais-janela` (pedido
"sinais-labs-prescrição") não mudou.

## Água pela sonda na ficha-cola (02/11/2026)

Em TNE, a linha DIETA da ficha-cola leva a água pela sonda, com volume e frequência. E toda a prescrição da ficha-cola sai sem os horários de
administração ("=> 10-16-22-04"), que são ruído; o JSON pode trazê-los, quem tira é a ficha. O validar deixava a
água fora da ficha ("água NNN ml" estava na lista do que não vai); saiu da lista, e TNE sem água na DIETA agora vira
aviso.

## Repositório refeito (11/12/2026, PR #27, branch `claude/refazer-com-kedro`)

Pedido dele em 11/12/2026: refazer o repositório, que estava "burro e bagunçado", com frameworks de Python, e
configurar o ambiente na nuvem. O que mudou, na ordem em que foi feito:

1. **Esqueleto.** O código foi para um pacote só, `src/plantao_ao_vivo/` (`motor`, `contrato`, `preparo`, `exames`,
   `gerador`, `entrega`), com os mesmos nomes de arquivo e de função. O motor saiu de dentro da skill
   `sasi-ingest-export`. Acabou o remendo de caminho (`sys.path`) em 37 arquivos. Bibliotecas no `pyproject.toml`,
   travadas no `uv.lock`. Testes pelo `uv run pytest`. Saíram a pasta `esteira/` (desativada desde 27/11/2026), o
   `PROJECT_ANATOMY.md` (vencido) e o código de recorte que ninguém chamava.
2. **Nuvem.** As skills foram para `.claude/skills/` (é onde o Claude Code as carrega). `scripts/preparar_nuvem.sh`
   instala LibreOffice, poppler, a fonte e as bibliotecas; roda sozinho quando a sessão na nuvem começa (gancho em
   `.claude/settings.json`) e é o mesmo que o CI usa.
3. **Formato dos dados.** A forma do JSON do plantão virou código (`contrato/modelos.py`, Pydantic), com o
   `docs/schema-plantao.json` gerado dele. Os erros de antes continuam os mesmos; chave fora do contrato vira aviso.
   Arquivo que falta, JSON quebrado ou com a estrutura errada vira erro em uma frase, sem pilha de erro.
4. **Comandos.** Um comando do Kedro por etapa: `preparar`, `validar`, `calcular` (prévia) e `gerar` (valida, gera,
   confere e entrega; é o padrão). As etapas são funções em `etapas.py`; o comando de antes (`gerar_docx`) chama as
   mesmas funções, na mesma ordem. Código de saída: 2 = arquivo ou validação, 3 = leito não coube, 4 = conferência
   (e, no `exames` do item 8, 5 = o site recusou a entrada ou não respondeu).
5. **Instruções.** `CLAUDE.md`, `README.md`, skills e docs com os caminhos e os comandos novos
   (`docs/instrucoes-projeto.md` v1.5).
6. **Banco.** Cada plantão entregue é guardado num arquivo DuckDB (`banco/plantao.duckdb`, ao lado das pastas dos
   plantões, com cópia no OneDrive pelo sync): comando `guardar`, três tabelas (`plantoes`, `leitos`, `exames`),
   consulta em SQL só de leitura. O `preparar` passou a buscar ali a evolução anterior do leito que veio sem
   arquivo (o arquivo que ele manda continua valendo mais). Guardar de novo troca o plantão inteiro numa transação
   só; exame só entra com o nome do paciente batendo com o do leito.
   **Sem o dlt**, que estava na proposta: testado à mão, para um JSON local indo para um arquivo local ele trazia
   38 bibliotecas, 1,7 s a mais para abrir e envio de telemetria ligado por padrão, e não trocava o plantão inteiro
   de uma vez (carrega tabela por tabela e não esvazia o que deixou de existir). O DuckDB direto faz isso em uma
   transação. Se um dia o destino for um banco remoto ou a origem for uma API, o dlt volta a fazer sentido.
7. **SASI.** Comando `sasi` (`entrega/sasi.py`): escreve em `<pasta>/sasi/leito-NN.json` os números que o motor
   contou, com os nomes de campo do SASI (linhas da `janelas_24h` e os campos `hemo` e `renal` da evolução). A
   contagem vem de `motor.contagem_vital`, que lê a mesma série do `resumo_vital` (um teste prende os dois); as
   horas da diurese vêm de `motor.horas_do_balanco`, a mesma regra do débito urinário. O formato foi conferido no
   banco do SASI em 11/12/2026, só com leitura: colunas e regras da `janelas_24h`, os oito tipos, o rótulo do
   leito (`UTI2-L02`) e a janela (07 às 07 h de Brasília, sempre 24 h nas 88 linhas que havia).
   **O comando não grava no Supabase**, e a proposta falava em "mandar a entrega para o SASI". Três motivos: a
   regra dele é gravar só com "deploy"; a chave do Supabase é dele e não fica no repositório; e um gravador não
   teria como ser testado sem escrever no banco de verdade. A gravação segue pela skill `sasi-ingest-export`,
   agora copiando os números do arquivo. Fora do arquivo, de propósito: tudo o que é texto ou julgamento (sistemas,
   impressão, conduta, pendências, gravidade, tipo de nota) e o `confidence`.
8. **Exames.** Comando `exames` (`exames/site.py` + `n8n/exames/terminal.js`): entra no Banco de Resultados, busca
   os pacientes do `labs-pedido.json` (ou os leitos do `plantao.json`) e grava na pasta do plantão o
   `labs-site.json`, o `labs-site.txt` e a série de 72 h (`labs72.json`). O leitor é um só: o `terminal.js` chama o
   `ler()` do `navegador.js`, com o `ler_laudo.js` e o `montar_resposta.js` sem mudança e a mesma versão do pdf.js.
   O usuário e a senha ficam nas variáveis do ambiente (`RESULTADOS_USUARIO`, `RESULTADOS_SENHA`), postas por ele.
   **Sem o Playwright**, que estava na proposta: o fluxo do n8n já entrava no site com um pedido HTTP simples, então
   um navegador controlado por código só traria um programa de uns 300 MB para instalar e manter, mais lento e
   mais frágil, para chegar aos mesmos dois endereços. Se um dia o site passar a exigir navegador (entrada montada
   por script, por exemplo), o Playwright volta a fazer sentido e só o `terminal.js` muda.
   Não testado contra o site de verdade: a sessão que escreveu o comando não alcança o site e não tem a senha. Os
   testes rodam contra um site de mentira que imita a entrada, a busca e o PDF (`tests/fixtures/site_ficticio.js`).
   Os nomes dos campos do formulário de entrada não estão no repositório (ficam na credencial do n8n), por isso o
   comando lê o formulário da própria página.
9. **Word.** A evolução continua saindo do `gerar_docx.py`, e as medidas que ainda estavam soltas dentro dele
   (espaço em volta dos títulos, recuo dos itens, altura da linha de seção vazia) foram para o `estilo.py`, com as
   outras: a aparência da evolução fica toda num arquivo só, e o documento sai idêntico ao de antes.
   **Sem o docxtpl**, que estava na proposta (a evolução como modelo de Word com marcas). Testado à mão na versão
   0.20.2: funciona, inclusive com marca partida em dois pedaços de texto. Não entrou por três motivos. Em 27 das
   49 linhas da evolução de exemplo o negrito é decidido por regra dentro da linha (rótulo, flag), e isso
   continuaria no código, como texto rico; o modelo só guardaria página, fonte e espaços, que já estão no
   `estilo.py`. O modelo seria um segundo lugar para a aparência, num arquivo binário que o Git não mostra o que
   mudou, ao lado do `estilo.py` que a ficha-cola e a admissão seguem usando. E quem muda a aparência aqui é o
   Claude, a pedido dele, com a conferência cobrando fonte, tamanho e cor: para esse jeito de trabalhar, medida
   com nome num arquivo de texto é mais segura do que modelo. Se ele quiser mexer na aparência ele mesmo, no Word,
   o modelo volta a fazer sentido.

Como foi conferido: com o exemplo, a saída de antes da reforma foi guardada e comparada com a nova, tanto pelo
comando de antes quanto pelo do Kedro. Os Word têm o mesmo XML por dentro, os PDF têm o mesmo texto e o mesmo
número de páginas, e o `evolucoes.txt` e o `mensagem.md` são idênticos.

## Pendente (não resolvido aqui)

Lista viva em `docs/PENDENTE.md`.
