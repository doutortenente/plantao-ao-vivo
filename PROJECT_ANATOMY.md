# Project Anatomy: plantao-ao-vivo
Generated: 2026-12-31 | 93 files | ~216.3K tokens if all read (size in bytes / 4)

## Structure
| Path | Lines | ~Tokens | Type |
|------|-------|---------|------|
| skills/sasi-ingest-export/scripts/build_passagem.py | 1092 | 13.1K | source |
| gerador/ficha_cola.py | 771 | 8.8K | source |
| tests/test_sync.py | 578 | 8.2K | source |
| gerador/validar.py | 483 | 6.3K | source |
| sync/plantao_sync.py | 428 | 5.2K | source |
| skills/sasi-ingest-export/scripts/checagens.py | 368 | 4.6K | source |
| n8n/exames/navegador.js | 353 | 4.8K | source |
| n8n/exames/ler_laudo.js | 343 | 4.0K | source |
| tests/test_peso_integracao.py | 324 | 4.2K | source |
| tests/test_checagens.py | 312 | 4.2K | source |
| gerador/labs_72h.py | 260 | 3.0K | source |
| skills/sasi-ingest-export/scripts/labs.py | 251 | 3.7K | source |
| skills/sasi-ingest-export/scripts/bic.py | 249 | 3.3K | source |
| tests/test_ficha_exame.py | 237 | 2.7K | source |
| tests/test_dias.py | 231 | 2.8K | source |
| gerador/entrega.py | 219 | 2.8K | source |
| tests/test_validar.py | 214 | 2.9K | source |
| tests/exames_navegador.test.js | 212 | 3.1K | source |
| tests/test_labs.py | 203 | 3.0K | source |
| tests/test_bic.py | 202 | 2.8K | source |
| tests/test_entrega.py | 194 | 2.8K | source |
| n8n/exames/montar_resposta.js | 188 | 2.6K | source |
| gerador/gerar_docx.py | 185 | 2.2K | source |
| gerador/preparar.py | 179 | 2.2K | source |
| tests/test_motor.py | 169 | 2.3K | source |
| tests/test_janela.py | 166 | 2.2K | source |
| gerador/conferir.py | 157 | 1.7K | source |
| tests/exames_n8n.test.js | 156 | 2.5K | source |
| tests/test_interface_motor.py | 150 | 1.9K | source |
| tests/test_evolucao_anterior.py | 145 | 1.9K | source |
| tests/test_labs_72h.py | 143 | 2.1K | source |
| tests/test_preparar.py | 138 | 1.9K | source |
| gerador/evolucao_anterior.py | 134 | 1.4K | source |
| gerador/gerar_admissao.py | 134 | 1.5K | source |
| tests/test_conferir.py | 128 | 1.4K | source |
| tests/test_evolucao_formato.py | 117 | 1.6K | source |
| tests/test_ficha_cabecalho.py | 111 | 1.2K | source |
| tests/test_pagina.py | 96 | 1.1K | source |
| skills/sasi-ingest-export/scripts/peso.py | 89 | 810 | source |
| tests/test_evolucao_compacta.py | 88 | 1.1K | source |
| tests/test_doutrina.py | 85 | 1.1K | source |
| tests/rclone_local.py | 84 | 747 | source |
| tests/test_ficha_prescricao.py | 73 | 856 | source |
| tests/test_peso.py | 70 | 824 | source |
| tests/test_admissao.py | 67 | 772 | source |
| tests/test_gerador.py | 63 | 687 | source |
| gerador/estilo.py | 57 | 939 | source |
| tests/pagina/teste_pagina.js | 56 | 861 | source |
| tests/test_ficha_agua.py | 52 | 576 | source |
| gerador/office.py | 28 | 262 | source |
| gerador/motor.py | 27 | 423 | source |
| tests/test_exames_n8n.py | 19 | 167 | source |
| tests/test_exames_navegador.py | 19 | 172 | source |
| n8n/exames/fluxo-exames-banco-de-resultados.json | 784 | 12.4K | config |
| gerador/exemplo/plantao-exemplo.json | 311 | 2.0K | config |
| skills/sasi-ingest-export/assets/payload-example.json | 254 | 1.6K | config |
| .github/workflows/testes.yml | 34 | 235 | config |
| .gitignore | 17 | 65 | config |
| skills/controles-vitais-janela/references/amostras/prescricao-uti2-2026-06-21.md | 1421 | 7.0K | docs |
| skills/controles-vitais-janela/references/amostras/sinais-uti2-2026-06-21.md | 426 | 3.4K | docs |
| skills/controles-vitais-janela/SKILL.md | 340 | 4.1K | docs |
| skills/sasi-ingest-export/SKILL.md | 300 | 4.8K | docs |
| skills/sasi-ingest-export/references/02-extraction-dictionary.md | 237 | 2.8K | docs |
| skills/admissao-uti/SKILL.md | 206 | 2.9K | docs |
| gerador/schema-plantao.md | 179 | 3.5K | docs |
| docs/BRIEFING.md | 169 | 2.8K | docs |
| skills/sasi-ingest-export/references/03-clinical-sanity-checks.md | 167 | 2.3K | docs |
| skills/sasi-ingest-export/references/00-estilo-texto-clinico.md | 159 | 2.2K | docs |
| docs/DECISOES.md | 149 | 3.2K | docs |
| docs/PENDENTE.md | 143 | 2.6K | docs |
| sync/README.md | 124 | 2.2K | docs |
| skills/plantao/SKILL.md | 112 | 2.4K | docs |
| n8n/exames/README.md | 110 | 1.6K | docs |
| README.md | 105 | 1.6K | docs |
| docs/formato-entrega.md | 99 | 2.1K | docs |
| CLAUDE.md | 90 | 2.0K | docs |
| skills/exames-navegador/SKILL.md | 89 | 1.3K | docs |
| skills/sasi-ingest-export/references/07-export-prescricao-ordenada.md | 82 | 1.0K | docs |
| skills/controles-vitais-janela/references/mapa-folha.md | 66 | 740 | docs |
| skills/controles-vitais-janela/references/exemplo-resolvido.md | 61 | 516 | docs |
| skills/controles-vitais-janela/references/amostras/folha-uti2-2026-05-10.md | 55 | 538 | docs |
| docs/instrucoes-projeto.md | 48 | 1.0K | docs |
| skills/exames-lab/SKILL.md | 32 | 387 | docs |
| .claude/skills/controles-vitais-janela/SKILL.md | 21 | 363 | docs |
| .claude/skills/plantao/SKILL.md | 16 | 245 | docs |
| .claude/skills/admissao-uti/SKILL.md | 8 | 189 | docs |
| .claude/skills/exames-lab/SKILL.md | 8 | 156 | docs |
| .claude/skills/exames-navegador/SKILL.md | 8 | 163 | docs |
| .claude/skills/sasi-ingest-export/SKILL.md | 8 | 248 | docs |
| gerador/requirements.txt | 6 | 79 | docs |
| tests/fixtures/laudo-n8n-ficticio.txt | 147 | 847 | other |
| tests/fixtures/admissao-ficticia.txt | 43 | 291 | other |
| tests/fixtures/laudo-ficticio.txt | 30 | 332 | other |

## Summary
- Source: 53 files, ~138.2K tokens
- Config: 5 files, ~16.2K tokens
- Docs: 32 files, ~60.4K tokens
- Other: 3 files, ~1.5K tokens

## Heaviest files (read these with offset/limit)
1. skills/sasi-ingest-export/scripts/build_passagem.py — 1092 lines (~13.1K tokens)
2. n8n/exames/fluxo-exames-banco-de-resultados.json — 784 lines (~12.4K tokens)
3. gerador/ficha_cola.py — 771 lines (~8.8K tokens)
4. tests/test_sync.py — 578 lines (~8.2K tokens)
5. skills/controles-vitais-janela/references/amostras/prescricao-uti2-2026-06-21.md — 1421 lines (~7.0K tokens)
