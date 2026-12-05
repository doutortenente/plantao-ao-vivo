# Project Anatomy: plantao-ao-vivo
Generated: 2026-11-29 | 117 files | ~256.9K tokens if all read

## Structure
| Path | Lines | ~Tokens | Type |
|------|-------|---------|------|
| skills/sasi-ingest-export/scripts/build_passagem.py | 916 | 10.7K | source |
| gerador/ficha_cola.py | 807 | 8.9K | source |
| skills/hemodinamica-calculada/scripts/calc_hemo.py | 588 | 6.0K | source |
| tests/test_esteira.py | 566 | 7.4K | source |
| gerador/validar.py | 481 | 6.1K | source |
| esteira/montar.py | 417 | 5.5K | source |
| skills/sasi-ingest-export/scripts/checagens.py | 368 | 4.5K | source |
| n8n/exames/navegador.js | 347 | 4.7K | source |
| n8n/exames/ler_laudo.js | 343 | 4.0K | source |
| tests/test_peso_integracao.py | 313 | 4.0K | source |
| tests/test_checagens.py | 312 | 4.2K | source |
| esteira/processar.py | 306 | 3.6K | source |
| gerador/labs_72h.py | 257 | 2.9K | source |
| gerador/gerar_docx.py | 249 | 2.9K | source |
| skills/sasi-ingest-export/scripts/bic.py | 249 | 3.3K | source |
| tests/test_ficha_exame.py | 237 | 2.7K | source |
| gerador/preparar.py | 230 | 2.8K | source |
| sync/plantao_sync.py | 213 | 2.3K | source |
| tests/exames_navegador.test.js | 212 | 3.1K | source |
| tests/test_bic.py | 202 | 2.8K | source |
| skills/sasi-ingest-export/scripts/labs.py | 179 | 2.3K | source |
| tests/test_validar.py | 179 | 2.4K | source |
| n8n/exames/montar_resposta.js | 175 | 2.4K | source |
| esteira/leitura.py | 161 | 2.1K | source |
| gerador/conferir.py | 152 | 1.6K | source |
| tests/test_dias.py | 150 | 2.0K | source |
| tests/test_janela.py | 141 | 1.8K | source |
| tests/test_labs_72h.py | 138 | 2.0K | source |
| gerador/gerar_admissao.py | 134 | 1.5K | source |
| tests/test_preparar.py | 132 | 1.8K | source |
| gerador/entrega.py | 122 | 1.3K | source |
| tests/test_conferir.py | 121 | 1.3K | source |
| gerador/evolucao_anterior.py | 119 | 1.2K | source |
| tests/exames_n8n.test.js | 118 | 1.8K | source |
| skills/sasi-ingest-export/scripts/peso.py | 117 | 993 | source |
| tests/test_motor.py | 115 | 1.4K | source |
| tests/test_pagina.py | 96 | 1.1K | source |
| tests/test_evolucao_compacta.py | 88 | 1.1K | source |
| tests/test_labs.py | 87 | 1.1K | source |
| tests/test_doutrina.py | 85 | 1.0K | source |
| tests/test_evolucao_anterior.py | 83 | 880 | source |
| tests/test_ficha_cabecalho.py | 83 | 794 | source |
| tests/test_peso.py | 81 | 926 | source |
| tests/test_entrega.py | 78 | 1.0K | source |
| tests/test_ficha_prescricao.py | 73 | 852 | source |
| tests/test_admissao.py | 67 | 771 | source |
| tests/test_gerador.py | 63 | 686 | source |
| gerador/estilo.py | 57 | 780 | source |
| tests/pagina/teste_pagina.js | 56 | 857 | source |
| tests/test_ficha_agua.py | 52 | 572 | source |
| tests/test_sync.py | 47 | 527 | source |
| gerador/office.py | 28 | 261 | source |
| tests/test_exames_n8n.py | 19 | 168 | source |
| tests/test_exames_navegador.py | 19 | 172 | source |
| n8n/exames/fluxo-exames-banco-de-resultados.json | 784 | 12.1K | config |
| tests/fixtures/leitura-ficticia.json | 512 | 1.9K | config |
| gerador/exemplo/plantao-exemplo.json | 315 | 2.0K | config |
| skills/sasi-ingest-export/assets/payload-example.json | 254 | 1.5K | config |
| .github/workflows/testes.yml | 35 | 257 | config |
| .gitignore | 17 | 65 | config |
| skills/controles-vitais-janela/references/amostras/prescricao-uti2-2026-06-21.md | 1421 | 6.7K | docs |
| skills/controles-vitais-janela/references/amostras/sinais-uti2-2026-06-21.md | 426 | 3.2K | docs |
| skills/controles-vitais-janela/SKILL.md | 339 | 3.9K | docs |
| skills/sasi-ingest-export/SKILL.md | 300 | 4.6K | docs |
| skills/sasi-ingest-export/references/06-api-automation-prompts.md | 273 | 2.3K | docs |
| skills/sasi-ingest-export/references/01-schema-eventos-clinicos.md | 266 | 2.1K | docs |
| skills/sasi-ingest-export/references/02-extraction-dictionary.md | 237 | 2.7K | docs |
| skills/admissao-uti/SKILL.md | 206 | 2.9K | docs |
| skills/hemodinamica-calculada/references/01-formulas-cutoffs.md | 175 | 2.0K | docs |
| gerador/schema-plantao.md | 174 | 3.3K | docs |
| skills/sasi-ingest-export/references/03-clinical-sanity-checks.md | 167 | 2.3K | docs |
| skills/sasi-ingest-export/references/00-estilo-texto-clinico.md | 159 | 2.0K | docs |
| docs/DECISOES.md | 158 | 3.2K | docs |
| skills/analise-ecott/SKILL.md | 158 | 2.5K | docs |
| docs/PENDENTE.md | 147 | 2.7K | docs |
| docs/BRIEFING.md | 143 | 2.0K | docs |
| skills/hemodinamica-calculada/SKILL.md | 141 | 2.0K | docs |
| skills/sasi-ingest-export/references/05-export-passagem-turno.md | 126 | 1.4K | docs |
| docs/superpowers/plans/2026-11-29-exames-navegador.md | 123 | 1.7K | docs |
| extracao-web/README.md | 117 | 1.7K | docs |
| skills/analise-ecott/references/01-modo-A-pocus.md | 116 | 1.0K | docs |
| README.md | 114 | 1.8K | docs |
| skills/analise-ecott/references/02-modo-B-laudo-formal.md | 114 | 1.0K | docs |
| skills/analise-ecott/references/03-red-flags.md | 110 | 1.2K | docs |
| CLAUDE.md | 109 | 2.0K | docs |
| n8n/exames/README.md | 108 | 1.5K | docs |
| skills/analise-ecott/references/05-nota-template.md | 108 | 960 | docs |
| skills/hemodinamica-calculada/references/04-schema-supabase.md | 107 | 1.0K | docs |
| skills/plantao/SKILL.md | 107 | 2.3K | docs |
| skills/hemodinamica-calculada/references/02-estimativa-vsve.md | 100 | 953 | docs |
| docs/formato-entrega.md | 94 | 1.9K | docs |
| skills/sasi-ingest-export/references/04-export-evolucao-template.md | 93 | 1.1K | docs |
| skills/exames-navegador/SKILL.md | 89 | 1.2K | docs |
| esteira/doutrina-leitura.md | 84 | 1.5K | docs |
| skills/sasi-ingest-export/references/07-export-prescricao-ordenada.md | 82 | 961 | docs |
| docs/PLANO-N8N.md | 79 | 1.1K | docs |
| esteira/README.md | 77 | 1.1K | docs |
| skills/plantao/agentes/extracao.md | 77 | 1.2K | docs |
| skills/plantao/agentes/clinico.md | 74 | 1.1K | docs |
| skills/hemodinamica-calculada/references/03-perfis-choque-conduta.md | 72 | 1.0K | docs |
| skills/analise-ecott/references/04-protocolos-focados.md | 69 | 760 | docs |
| skills/controles-vitais-janela/references/mapa-folha.md | 66 | 703 | docs |
| docs/superpowers/specs/2026-11-29-exames-navegador-design.md | 63 | 1.0K | docs |
| skills/sasi-ingest-export/references/08-p0-banco-10ago.md | 63 | 977 | docs |
| skills/controles-vitais-janela/references/exemplo-resolvido.md | 61 | 494 | docs |
| skills/controles-vitais-janela/references/amostras/folha-uti2-2026-05-10.md | 55 | 527 | docs |
| sync/README.md | 50 | 622 | docs |
| docs/instrucoes-projeto.md | 48 | 985 | docs |
| skills/exames-lab/SKILL.md | 32 | 326 | docs |
| .claude/agents/plantao-clinico.md | 10 | 160 | docs |
| .claude/agents/plantao-extracao.md | 9 | 150 | docs |
| gerador/requirements.txt | 6 | 78 | docs |
| esteira/requirements.txt | 3 | 39 | docs |
| extracao-web/extracao-controles-labs-prescricao.html | 1088 | 15.5K | other |
| tests/fixtures/laudo-n8n-ficticio.txt | 147 | 835 | other |
| tests/fixtures/admissao-ficticia.txt | 43 | 287 | other |
| tests/fixtures/laudo-ficticio.txt | 29 | 319 | other |

## Summary
- Source: 54 files, ~133.6K tokens
- Config: 6 files, ~17.9K tokens
- Docs: 53 files, ~88.5K tokens
- Other: 4 files, ~16.9K tokens

## Heaviest files (read these with offset/limit)
1. extracao-web/extracao-controles-labs-prescricao.html — 1088 lines (~15.5K tokens)
2. n8n/exames/fluxo-exames-banco-de-resultados.json — 784 lines (~12.1K tokens)
3. skills/sasi-ingest-export/scripts/build_passagem.py — 916 lines (~10.7K tokens)
4. gerador/ficha_cola.py — 807 lines (~8.9K tokens)
5. tests/test_esteira.py — 566 lines (~7.4K tokens)
6. skills/controles-vitais-janela/references/amostras/prescricao-uti2-2026-06-21.md — 1421 lines (~6.7K tokens)
