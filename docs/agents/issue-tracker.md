# Issue tracker: GitHub

As issues e as specs deste repositório ficam nas issues do GitHub. Todas as operações pela CLI `gh`.

## Convenções

- **Criar uma issue**: `gh issue create --title "..." --body "..."`. Corpo de várias linhas vai por heredoc.
- **Ler uma issue**: `gh issue view <número> --comments`, filtrando os comentários com `jq` e trazendo também os
  rótulos.
- **Listar issues**:
  `gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'`,
  com os filtros `--label` e `--state` do caso.
- **Comentar numa issue**: `gh issue comment <número> --body "..."`
- **Pôr / tirar rótulo**: `gh issue edit <número> --add-label "..."` / `--remove-label "..."`
- **Fechar**: `gh issue close <número> --comment "..."`

O repositório sai do `git remote -v`; dentro de um clone o `gh` faz isso sozinho.

## Pull requests como entrada de triagem

**PRs as a request surface: no.** _(Trocar para `yes` se o repositório passar a tratar PR de fora como pedido de
funcionalidade; a `/triage` lê esta marca.)_

Com `yes`, os PRs passam pelos mesmos rótulos e estados das issues, com os equivalentes do `gh pr`:

- **Ler um PR**: `gh pr view <número> --comments` e `gh pr diff <número>` para o diff.
- **Listar PRs de fora para triagem**:
  `gh pr list --state open --json number,title,body,labels,author,authorAssociation,comments` e ficar só com
  `authorAssociation` igual a `CONTRIBUTOR`, `FIRST_TIME_CONTRIBUTOR` ou `NONE` (sai `OWNER`/`MEMBER`/`COLLABORATOR`).
- **Comentar / rotular / fechar**: `gh pr comment`, `gh pr edit --add-label`/`--remove-label`, `gh pr close`.

No GitHub, issue e PR dividem a mesma numeração, então um `#42` solto pode ser qualquer um dos dois: tentar
`gh pr view 42` e, se não for, `gh issue view 42`.

## Quando uma skill diz "publicar no issue tracker" (publish to the issue tracker)

Criar uma issue no GitHub.

## Quando uma skill diz "buscar o ticket" (fetch the relevant ticket)

Rodar `gh issue view <número> --comments`.

## Operações de wayfinding (Wayfinding operations)

Usadas pelo `/wayfinder`. O **mapa** é uma issue só, com os tickets como issues **filhas**.

- **Mapa**: uma única issue com o rótulo `wayfinder:map`, que guarda o corpo Notes / Decisions-so-far / Fog.
  `gh issue create --label wayfinder:map`.
- **Ticket filho**: uma issue ligada ao mapa como sub-issue do GitHub (`gh api` no endpoint de sub-issues). Onde as
  sub-issues não estiverem ligadas, pôr o filho numa lista de tarefas no corpo do mapa e `Part of #<mapa>` no topo do
  corpo do filho. Rótulos: `wayfinder:<tipo>` (`research`/`prototype`/`grilling`/`task`). Ticket assumido fica
  atribuído a quem conduz o mapa.
- **Bloqueio**: as **dependências nativas de issue** do GitHub, a forma canônica e visível na interface. Criar a aresta
  com `gh api --method POST repos/<dono>/<repo>/issues/<filho>/dependencies/blocked_by -F issue_id=<id-do-bloqueador>`,
  em que `<id-do-bloqueador>` é o **id de banco** numérico da issue que bloqueia
  (`gh api repos/<dono>/<repo>/issues/<n> --jq .id`; _não_ é o `#número` nem o `node_id`). O GitHub informa
  `issue_dependencies_summary.blocked_by` (só os bloqueadores abertos, que é o que vale). Onde as dependências não
  existirem, usar uma linha `Blocked by: #<n>, #<n>` no topo do corpo do filho. Um ticket está desbloqueado quando
  todos os que o bloqueiam estão fechados.
- **Consulta da fronteira**: listar os filhos abertos do mapa (`gh issue list --state open`, restrito às sub-issues ou
  à lista de tarefas do mapa), tirar os que têm bloqueador aberto (`issue_dependencies_summary.blocked_by > 0`, ou
  issue aberta na linha `Blocked by`) e os que têm responsável; vale o primeiro na ordem do mapa.
- **Assumir**: `gh issue edit <n> --add-assignee @me`, a primeira escrita da sessão.
- **Resolver**: `gh issue comment <n> --body "<resposta>"`, depois `gh issue close <n>`, depois acrescentar um ponteiro
  de contexto (resumo + link) ao Decisions-so-far do mapa.
