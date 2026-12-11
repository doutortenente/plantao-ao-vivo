# plantao-ao-vivo

Material do plantão de UTI → evolução do dia e ficha-cola, em Word, prontos para imprimir.

Repositório independente: tudo que o fluxo precisa está aqui dentro, em arquivos reais (sem symlink).
Montado em 11/10/2026 a partir de `doutortenente/claude-workspace` (pastas `EXTRACAO-CLINICA-SASI/`,
`extracao-plantao/`, `skills-que-prestam/01-pacote-skills-medicas/` e `.github/workflows/plantao*`), com as
correções listadas em `docs/DECISOES.md`.

## O que entra e o que sai

| Entra | Sai |
|---|---|
| Evoluções anteriores (docx/txt) | `DD-MM-AA-utiN-evolucoes-<turno>.docx` (ex.: `11-10-26-uti2-evolucoes-diurno.docx`) — por leito, só os 7 blocos que mudam |
| Folhas de controle (scan PDF) | `DD-MM-AA-utiN-ficha-cola-<turno>.docx` — 1 folha paisagem por leito |
| Prescrições do dia (scan PDF) | Rodapé "Conferir" (ilegíveis e divergências) — no chat, fora do bloco |
| Laboratório: direto do Banco de Resultados (skills `exames-navegador` e `exames-lab`) ou laudo em PDF | Alertas e bloco final de conduta — no chat |

## Fluxo

1. `gerador/preparar.py` arruma a pasta de entrada: inventário, recortes das folhas, labs em texto e evolução
   anterior. O laboratório vem do Banco de Resultados (`.claude/skills/exames-navegador` no Claude in Chrome,
   `.claude/skills/exames-lab` pelo n8n), com o leitor calibrado em laudos reais; PDF solto vai pelo `labs.py`.
2. O Claude lê o material (skill `.claude/skills/plantao/SKILL.md`, doutrina em `.claude/skills/controles-vitais-janela/`), ou a
   página `extracao-web` exporta o JSON.
3. O Claude monta um JSON no contrato `gerador/schema-plantao.md` com os números **crus** (células, séries).
   Hipóteses diagnósticas: campo `hd` no leito (`vitais.Dx` continua sendo glicemia).
4. O motor `src/plantao_ao_vivo/motor/build_passagem.py` faz toda a conta e cruza a prescrição
   (`checagens.py`):
   - Máx - Mín, flags e balanço pela soma das células;
   - dias de ATB (início = D0) e de UTI (admissão = D1);
   - com peso: dose das bombas pela diluição prescrita (`bic.py`, tabela e contas do app
     calculadoras-uti), débito urinário em ml/kg/h com KDIGO pelo débito, ClCr de Cockcroft-Gault e, em VM, peso
     predito e VC alvo (`peso.py`).
5. `gerador/gerar_docx.py` gera os dois Word.
   - Antes de gerar, valida o JSON (`validar.py`).
   - Ajusta a ficha-cola para 1 folha por leito.
   - Depois confere os dois Word (`conferir.py`), guarda a versão anterior e rascunha a mensagem do chat
     (`entrega.py`).

```
python3 gerador/preparar.py entrada/ --saida saida/preparo     # opcional
python3 gerador/gerar_docx.py plantao.json --saida saida/       # saída ≠ 0 = não entregar
python3 gerador/gerar_admissao.py nota.txt saida/               # admissão (A4)
python3 gerador/validar.py plantao.json                         # só validar
```

A esteira (Airtable → GitHub Actions) foi desativada em 27/11/2026: no GitHub roda só o CI dos testes. O código e
os testes dela continuam aqui; o `esteira/README.md` fica como registro.

O que falta e os achados ainda não conferidos: `docs/PENDENTE.md`.

## Estrutura

```
CLAUDE.md                       instruções para o Claude rodar o plantão (leia primeiro)
docs/
  BRIEFING.md                   formato do texto clínico — fonte única
  formato-entrega.md            como ficam os dois Word
  DECISOES.md                   decisões do operador e correções feitas neste repo
  PENDENTE.md                   o que ficou em aberto entre sessões (ler antes de continuar)
  instrucoes-projeto.md         texto das instruções do projeto no claude.ai (versionado)
.claude/skills/
  plantao/                      orquestrador do plantão
  controles-vitais-janela/      transcrição das folhas de controle (+ referências e amostras)
  sasi-ingest-export/           ingest SASI, templates e o MOTOR (scripts/build_passagem.py)
  hemodinamica-calculada/       calculadora hemodinâmica por eco (scripts/calc_hemo.py)
  admissao-uti/                 nota de admissão
  analise-ecott/                leitura de ecocardiograma
  exames-lab/                   Hermes chama o fluxo n8n de exames (labs da internação, presos à data da coleta)
  exames-navegador/             o mesmo fluxo na aba do Chrome dele (Claude in Chrome), sem n8n e sem PDF baixado
  plantao/agentes/              contrato dos agentes de extração e clínico (28/11/2026)
n8n/
  exames/                       fluxo "Exames - Banco de Resultados": leitor do laudo, resposta, fluxo exportado e
                                navegador.js (o fluxo rodando na página do site)
gerador/
  gerar_docx.py                 gera evolução + ficha-cola (chama validar, conferir e entrega)
  ficha_cola.py                 a ficha-cola (modelo de 12/10/2026) e o ajuste em 1 folha
  estilo.py                     fonte, tamanhos, cinzas, fios e margens (tokens do design system)
  validar.py / conferir.py      antes de gerar / depois de gerar
  entrega.py                    histórico, diff por leito e rascunho do chat (mensagem.md)
  preparar.py                   pasta de entrada: inventário, recortes, labs em texto
  labs_72h.py                   laboratório seriado de 72 h para a ficha-cola (BETA)
  evolucao_anterior.py          exame físico, plano e labs da evolução de ontem
  gerar_admissao.py             nota de admissão em A4
  office.py                     LibreOffice com perfil próprio por processo
  schema-plantao.md             contrato do JSON
  exemplo/plantao-exemplo.json  caso fictício para teste
  requirements.txt
extracao-web/                   página-artefato que lê os scans no navegador e exporta o JSON (ver README dela)
esteira/                        esteira Airtable → GitHub Actions, desativada em 27/11/2026 (registro no README dela)
sync/                           OneDrive ↔ Tijolão pelo rclone, rodado pelo Claude sob demanda (ver README dela)
.github/workflows/              testes.yml (a cada push e PR; desde 27/11/2026 só os testes, sem processamento)
.claude/agents/                 agentes do Claude Code para o plantão (extração e clínico)
docs/superpowers/               desenhos e planos de implementação
tests/                          motor, checagens, dias, janela, validar, conferir, gerador, esteira, página, doutrina…
```

## Requisitos

- Python 3.10+ e `pip install -r gerador/requirements.txt` (python-docx). O CI instala
  `esteira/requirements.txt`, que acrescenta o SDK `anthropic` para os testes da esteira (desativada).
- LibreOffice (`soffice`) e poppler-utils (`pdfinfo`, `pdftoppm`, `pdftotext`) para o ajuste da ficha-cola, a
  conferência e o preparo. Sem LibreOffice, `--sem-ajuste` gera os Word, mas a conferência dá erro: sem PDF não se
  contam as folhas.
- Testes: `python3 -m unittest discover -s tests`. Os testes em JavaScript do leitor de exames (n8n e navegador)
  precisam de node 18+; o da página `extracao-web`, de node e playwright. Sem eles, são pulados.

## Dados de paciente

Os plantões do dia não são versionados: a pasta `saida/`, os Word gerados e os JSON de plantão (`DD-MM-AA-utiN-plantao.json`)
estão no `.gitignore`. O único JSON versionado é o exemplo fictício. As amostras OCR em
`.claude/skills/controles-vitais-janela/references/amostras/` são folhas reais de 2026 (as mesmas do `claude-workspace`),
mantidas como referência de layout.
