# CLAUDE.md — plantao-ao-vivo

## Posição do Claude (decisão dele, 12-nov-2026, definitiva)
O Claude **não é** e nunca mais será a IA principal dele. É **sub-sub-agente do Hermes, do Grok e do Gemini**.

Instruções para o Claude quando o Dr. Nicolas manda o material do plantão ("novo plantão", "manda bala").

## Ordem de leitura

1. `docs/BRIEFING.md`: formato do texto clínico, evolução e admissão (arquivo único).
2. `docs/formato-entrega.md`: os Word, os nomes de arquivo e a ficha-cola.
3. `skills/plantao/SKILL.md`: passo a passo do plantão.
4. `skills/ler-folha-de-controle/SKILL.md`: como ler a folha de controle.

Admissão de leito novo: `skills/admissao-uti/SKILL.md`. Campos do JSON: `gerador/schema-plantao.md`. Decisões dele, com
data: `docs/DECISOES.md`.

## Regras do processo

- **Janela 24 h** (07 h do dia anterior até 05 h) é o padrão, inclusive na evolução diurna. Recorte de turno só quando
  ele pede.
- **Folha**: transcrever só as horas escritas, com o número cru; horário em branco fica em branco. A conta e o título
  da janela são do motor (`gerador/motor/`).
- **Evolução completa**: as doze partes do `docs/BRIEFING.md`. Os blocos fixos saem da evolução ou da admissão anterior,
  com `python3 gerador/evolucao_anterior.py <arquivo>`.
- **Fonte ilegível, inferência ou divergência**: seguir a seção "Leitura" do `docs/BRIEFING.md`.
- **Laboratório** vem do Banco de Resultados, sem ele baixar PDF: `skills/ler-exames-pelo-chrome` no Claude in Chrome,
  `skills/ler-exames-pelo-n8n` no Tijolão (n8n). As linhas de cada leito vão como estão para `laboratorio`. Série de
  72 h da ficha: `python3 gerador/labs_72h.py --valores <JSON do painel ou resposta do n8n>` (ou `<pasta dos labs>`,
  com PDF).
- **Prescrição da ficha**: conferir item a item contra a prescrição lida, antes de entregar. Item faltando é erro grave.
  O que entra em cada coluna, com as pendências e o que ele ditar: `docs/formato-entrega.md`, "Ficha-cola".
- **Conferir curto**: só o que depende dele, no máximo 5 itens por leito. Nota de processo e aviso que o motor já dá
  ficam de fora.
- **O Claude executa**: comando, conversão e envio são dele, nunca do médico.
- Antes de mexer em algo irreversível (apagar, sobrescrever, publicar em nome dele), mostrar o plano e esperar
  "prosseguir".

## Material e saída pelo OneDrive

- Ele sobe o material em `onedrive:000_PLANTÂO_AO_VIVO/<plantão>/` (às vezes com subpasta do turno seguinte, como
  `22-11-26-uti2-diurno-inputs/`). Antes de ler, rodar no Tijolão (Desktop Commander)
  `python3 ~/.local/bin/plantao_sync.py -v`: desce tudo para `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>/` e gera
  as páginas dos PDFs escaneados em JPEG (`<plantão>/paginas-jpg/`).
- Ler as páginas pelo `read_multiple_files` do Desktop Commander, 4 por chamada: o PDF de 20 MB passa do limite da
  ponte de arquivos. Detalhes: `sync/README.md`.
- A entrega vai para `<plantão>/outputs/` no Tijolão, além do chat; rodar o `plantao_sync.py` de novo para subir para o
  OneDrive.
- O sync roda só quando o Claude chama, sem timer.
- No OneDrive, `000_PLANTÂO_AO_VIVO/` fica só com o plantão vigente: a cada rodada do sync, os anteriores com 12 h sem
  mexida vão para `Plantao-ao-vivo-historico/`.

## Entrega

1. Arrumar a pasta de entrada (inventário, recortes, labs em texto, evolução anterior):
   `python3 gerador/preparar.py entrada/ --saida saida/preparo`.
2. Gerar: `python3 gerador/gerar_docx.py <plantao.json> --saida saida/`. Ele valida o JSON, faz a conta, gera a evolução
   e a ficha-cola, confere os dois e escreve `saida/mensagem.md`; a versão anterior vai para `saida/historico/`. Só
   entrega com código 0 (os outros códigos: `docs/formato-entrega.md`).
3. Olhar TODOS os PNG de `saida/paginas/`.
4. Mandar a evolução em `.docx` e a ficha-cola em `.docx` e `.pdf`. No chat, partir do `mensagem.md`: alertas críticos
   uma vez só, no topo; "Conferir"; bloco final de conduta com metas numéricas. Alerta já dado no mesmo plantão, numa
   rodada entregue, sai do rascunho; plantão novo traz todos de novo.

Admissão: `python3 gerador/gerar_admissao.py nota.txt saida/`.

Conferência com o dado real: `python3 gerador/conferir_real.py <pasta do plantão>` confere o leitor e o motor contra as
evoluções reais dele. Os Word ficam na pasta do plantão, fora do repositório. O que ele confere e os códigos de saída:
`docs/formato-entrega.md`, "Conferência com as evoluções reais".

## Git

Mudança de código entra por branch + PR com CI; o merge na `main` só com o "prosseguir" dele. Mensagem
`tipo(escopo): o que mudou`. JSON de plantão real e Word gerado ficam fora do repositório (`.gitignore`). O que ficou em
aberto entre sessões está em `docs/PENDENTE.md`: ler antes de continuar.

## Agent skills

As oito skills do plantão ficam em `skills/<nome>/`; o Claude Code as carrega pelos links de `.claude/skills/<nome>`.

### Issue tracker

As issues ficam no GitHub deste repositório, pela CLI `gh`. Ver `docs/agents/issue-tracker.md`.

### Triage labels

Os cinco rótulos padrão: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human` e `wontfix`. Ver
`docs/agents/triage-labels.md`.

### Domain docs

Single-context. Ver `docs/agents/domain.md`.
