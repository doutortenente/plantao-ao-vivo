---
name: plantao
description: >
  ATALHO DE PLANTÃO ("/plantao", "novo plantão", "manda bala" com material do plantão).
  Dr. Nicolas envia evoluções anteriores (docx/txt), folhas de controle (scan PDF),
  prescrições (scan PDF) e laudos de laboratório (PDF). A skill transcreve, passa
  as séries cruas ao motor determinístico, e devolve DOIS Word: a evolução do dia
  (só os blocos que mudam) e a ficha-cola (1 folha paisagem por leito). USE SEMPRE
  que ele mandar esse material no início de um plantão, mesmo sem citar "skill".
  ZERO ALUCINAÇÃO: ilegível = `?` e vai para o rodapé; divergência entre fontes é
  listada, nunca resolvida por palpite.
---

# plantao — evolução + ficha-cola a partir do material do plantão

> Reescrita em 11/10/2026 (repositório `plantao-ao-vivo`). A versão de 18/07/2026 entregava `.md` no OneDrive e
> confiava no rodapé da folha de balanço; as duas coisas mudaram (ver `docs/DECISOES.md`).
> Doutrina de transcrição: `.claude/skills/controles-vitais-janela`. Formato do texto: `docs/BRIEFING.md`.
> Formato dos Word: `docs/formato-entrega.md`. Conta: `src/plantao_ao_vivo/motor/build_passagem.py`.

## Entrada

- O material chega pelo OneDrive (`000_PLANTÂO_AO_VIVO/<plantão>/`). Antes de ler, rodar no Tijolão
  `python3 ~/.local/bin/plantao_sync.py -v`: desce para `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>/`, com as
  páginas dos PDFs escaneados em `paginas-jpg/`. Ler as páginas pelo Desktop Commander (`read_multiple_files`, 4 por
  vez); PDF de 20 MB não passa pela ponte de arquivos.
- Evoluções anteriores (docx ou txt, um leito após o outro; ou o PDF escaneado das evoluções dele: ler as páginas).
- Folhas de controle: 2 páginas por leito (sinais vitais + balanço), modelo Beneficência Portuguesa.
- Prescrições do dia (eletrônica impressa + anotação à mão).
- Laboratório: direto do Banco de Resultados (passo 2), sem ele baixar PDF. Laudo em PDF só se ele mandar.

Atalhos (servem de base, não dispensam a leitura nem a conta do motor):
- **JSON da página `extracao-web`:** se ele colar o "JSON do plantão", usar os vitais, as células, o laboratório e as
  pendências (`avisos`). Montar o bloco `ficha` a partir de `prescricao_lida` e completar evolução e plano.

## Passo a passo

0. **Preparar.** `P` = a pasta do plantão que o sync desceu; `W` = `$P/trabalho` (pasta de trabalho). Na raiz do
   repositório, rodar `uv run kedro run --pipelines=preparar --params=pasta=$W,entrada=<pasta do material>` (a raiz
   de `$P`, `$P/inputs` ou a subpasta do turno: lê só os arquivos soltos dela e não copia nada). Grava em
   `$W/preparo/`: classifica os arquivos, conta páginas, gera os PNG das folhas de controle (150 dpi e metades a 300 dpi), o texto
   dos laudos e `manifest.json` com o inventário leito × documentos e os avisos (leito sem lab, nº de folhas).
0.5. **Agentes** (28/11/2026). Depois do preparo, em paralelo: agentes de extração (até 4 leitos cada,
   `agentes/extracao.md`) e a fase 1 do agente clínico (`agentes/clinico.md`). Quando a extração de um grupo
   termina, o clínico faz a fase 2 desses leitos. O orquestrador junta `extracao-LXX.json` + `clinico-LXX.json` no
   JSON do plantão, aplica o que o Dr. ditou no chat (vale por cima), revisa o texto e segue para o passo 6. Os
   passos 1 a 5 abaixo são o que os agentes fazem. O laboratório do site (passo 2) o orquestrador puxa ANTES de
   disparar e grava em `$W/labs-site.json` e `$W/labs72.json`: agente não tem navegador. Com as chaves do site no
   ambiente é um comando só: gravar `$W/labs-pedido.json` e rodar o `exames` (passo 2).
1. **Evolução anterior.** `uv run python -m plantao_ao_vivo.preparo.evolucao_anterior anterior.docx` devolve, por leito, `exame_fisico`
   (cópia literal), `plano_anterior`, `laboratorio_anterior` e o `peso` para o JSON. Leito não reconhecido = ler na mão.
   Leito que veio sem arquivo de evolução: o `preparar` traz a do último plantão guardado no banco, marcada com
   `origem: "banco: …"` e `nome` no `preparo/evolucao_anterior.json` (texto inteiro em `preparo/evolucao-do-banco.txt`).
   Conferir o `nome` contra o paciente de hoje antes de usar: leito trocado de paciente não herda nada.
   **Inventário.** Listar leitos pelas evoluções. Conferir que cada leito tem folha de controle, prescrição e lab.
   Leito sem lab do dia → dizer no chat. Número de leito divergente entre folha e prescrição → dizer no chat.
2. **Laboratório** (29/11/2026: do Banco de Resultados). Com `RESULTADOS_USUARIO` e `RESULTADOS_SENHA` no ambiente
   (sessão na nuvem; só ele põe, o Claude não digita nem lê a senha): gravar `$W/labs-pedido.json`,
   `{"pacientes": [{"leito": "08", "nome": "NOME COMPLETO", "desde": "AAAA-MM-DD"}]}` (ou `"dia_uti": "D6"`; a
   lista leito → nome vem dele), e rodar `uv run kedro run --pipelines=exames --params=pasta=$W`. Sai
   `$W/labs-site.json`, `$W/labs-site.txt` (para ler) e `$W/labs72.json`, já prontos. Código 2 = falta o pedido ou
   a chave; 5 = o site recusou a entrada ou não respondeu. Sem as chaves: no Claude in Chrome,
   `.claude/skills/exames-navegador`; no Tijolão, `.claude/skills/exames-lab` (n8n). Os três usam o leitor calibrado em
   laudos reais e devolvem, por leito, as linhas do
   Laboratório do BRIEFING presas à data da coleta (série `anterior => atual`; UR e CR na linha dos eletrólitos, que
   vão sem série; amostra da máquina de diálise fora). `leito.laboratorio` = essas linhas, como estão. Ficha-cola:
   o comando `exames` já grava o `$W/labs72.json`; pelos outros dois caminhos, gravar o JSON do painel em
   `$W/labs-site.json` e rodar `uv run python -m plantao_ao_vivo.exames.labs_72h --valores $W/labs-site.json
   --json` (`ficha.lab_titulo` e `ficha.lab`, série de 72 h com eletrólitos). Sem o site, laudo em PDF:
   `uv run python -m plantao_ao_vivo.exames.labs laudo.pdf --anterior "<linhas de Laboratório da evolução
   anterior>"` (BETA: conferir contra o PDF; divergência vale o PDF e vai para o Conferir) e
   `uv run python -m plantao_ao_vivo.exames.labs_72h <pasta dos labs> --json` (`--por-coleta` para cálcio 8/8 h e afins).
3. **Folhas de controle.** Ler os PNG que o `preparar.py` gerou (150 dpi visão geral, metades a 300 dpi).
   Transcrever as 12 aferições (07 h a 05 h) **com a hora** (`{"07": 146, "09": 126, …}`) — **janela 24 h é o padrão**,
   e o motor confere pelas horas (faltou o diurno = ALERTA). Balanço: transcrever as CÉLULAS, também com a hora.
   **Evolução noturna** (2ª parte do plantão de 24 h, `meta.turno: "noturno"`): vitais e balanço de **07 - 19 h**;
   transcrever a folha inteira, o motor corta (06/12/2026).
4. **Prescrição.** Ler cada página; incorporar o manuscrito (riscado, "suspenso", "modificado"). Doses só como
   escritas. A ficha leva TODOS os itens, um por linha, por sistema (pele, tópicos e sintomáticos também); o que é
   ACM ("a critério médico", a princípio suspenso) vai no bloco ACM; IBP vai em PROFILAXIA (TEV + LAMG). Cada bomba da tabela das calculadoras (DVA, sedação, BNM) vai para `infusoes_continuas` com a diluição
   da prescrição (droga, ampolas, diluente): a dose por kg é do motor. Peso: o Claude CAÇA no material, como os
   outros dados-chave (folha de controle, prescrição, evolução anterior, admissão, laudo de EcoTT): nunca pede ao
   Dr. Não achou
   em lugar nenhum: o leito sai sem conta por kg e isso vai uma vez para o Conferir. Pôr o plano da evolução anterior em `plano_anterior`: o motor alerta sozinho o que ele mandou suspender
   e continua prescrito, além de alergia × prescrição, TEV e duplicidade (`ALERTA:` no topo do Conferir). Alerta de
   alergia vai para o chat na hora, antes de terminar os arquivos.
5. **JSON do plantão.** Montar um arquivo no contrato `docs/schema-plantao.md`, com:
   vitais (séries), células de balanço, laboratório, terapias, exame físico (copiado da evolução anterior), eventos
   24 h, impressão, plano, até 3 alertas para o chat e o bloco `ficha` de cada leito (obrigatório: hipóteses
   diagnósticas (campo JSON `hd` no leito — na ficha imprime **HD:**), dispositivos, alergia, prescrição em
   infusões/terapias + por sistemas, 3 a 7 pendências tiradas do plano das evoluções anteriores dele e das condutas
   que ele ditar, exames e lab de 72 h).
   Cabeçalho da ficha-cola (gerador): `Idade`/`Sexo` legíveis a partir de `idade_sexo`; `Peso`/`Altura` sempre
   (bloco `peso`, sem fonte/data no cabeçalho; ver `docs/formato-entrega.md`). Balanço da ficha sem Ganhos.
   Em TNE, a linha DIETA leva a água pela sonda (volume e frequência, sem os horários).
   ATB com `(I: dd/mm)`: o motor escreve o D (início = D0). Dia de UTI pela `admissao_uti` (admissão = D1).
   Peso, débito em ml/kg/h, KDIGO pelo débito, ClCr, dose das bombas e VC alvo: o motor escreve (contrato, seções
   "Peso" e "Bombas"). Janela recortada: `horas_balanco` com as horas que o balanço cobre.
6. **Gerar.** Gravar o JSON em `$W/plantao.json` e rodar `uv run kedro run --params=pasta=$W` → evolução +
   ficha-cola (+ PDFs) em `$W/saida/`. Para conferir antes, sem gerar: `uv run kedro run --pipelines=validar
   --params=pasta=$W` (contrato) e `--pipelines=calcular` (só a conta; o texto sai em `$W/previa/`).
   Antes de gerar ele roda `src/plantao_ao_vivo/contrato/validar.py`: campo obrigatório faltando, item de balanço fora do dicionário do
   motor ou `(revisar)` no texto = não gera (código 2); corrigir o JSON e gerar de novo. Os avisos vão para o Conferir.
   O gerador roda `src/plantao_ao_vivo/gerador/conferir.py` no fim: 1 folha por leito, Times New Roman, tamanhos aprovados, sem cor,
   sem `(revisar)`, sem travessão entre números. Saída ≠ 0 = não entregar (2 = arquivo ou validação, 3 = leito não
   coube em 1 folha, 4 = conferência). Olhar TODOS os PNG de `$W/saida/paginas/`.
7. **Responder no chat.** O gerador escreve o rascunho em `$W/saida/mensagem.md` (1ª linha com o que saiu e quantos
   itens conferir, alertas sem repetir os já dados no mesmo plantão, Conferir por leito, conduta com metas
   numéricas): partir dele.
   Mandar os arquivos (.docx + .pdf da ficha). Correção de entrega: a versão anterior fica em `$W/saida/historico/` e o
   gerador mostra o diff por leito — mudar só o que ele apontou.
8. **Guardar.** Entrega aprovada por ele: `uv run kedro run --pipelines=guardar --params=pasta=$W` põe o plantão no
   banco (leitos, texto do motor e exames), de onde o próximo plantão tira a evolução anterior do leito que vier sem
   arquivo. Corrigiu a entrega depois? Rodar de novo: troca o plantão inteiro. Depois, o sync (sobe os outputs e a
   cópia do banco).
9. **SASI, só se ele pedir** ("deploy", "salvar no Supabase"): `uv run kedro run --pipelines=sasi --params=pasta=$W`
   escreve `$W/sasi/leito-NN.json` com os números do motor nos nomes de campo do SASI. Não grava nada lá: a
   gravação é a da skill `sasi-ingest-export`, que parte desses arquivos.

## Regras

- Agentes (28/11/2026): extração e análise clínica em agentes separados (`agentes/extracao.md`,
  `agentes/clinico.md`). O orquestrador (esta sessão) prepara, dispara, junta, revisa, gera e entrega.
- O médico não roda comando: o Claude executa tudo.
- Nada de `(revisar)` dentro do bloco colável. Dúvida → rodapé.
- Exame físico: copiar o da evolução anterior (o `evolucao_anterior.py` copia literal); só tirar o que ficou falso
  (ex.: droga suspensa).
- Plano: verbo de comando, contingência ("se X → Y"), meta numérica, profilaxias. Raso = refaz.
- Supabase: fora do fluxo padrão. Só se o operador pedir.
- OneDrive: entrada e saída pelo `plantao_sync.py`, que o Claude roda no começo e de novo depois da entrega (sem
  timer; `docs/sync-onedrive.md`). A entrega vai também para `<plantão>/outputs/` no Tijolão; arquivo refeito com sufixo
  `-v2`, `-v3`.
