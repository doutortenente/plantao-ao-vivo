---
name: sasi-ingest-export
description: "SASI (Supabase) — ingest e export estruturado, SÓ com pedido explícito: 'ingerir leito X', 'salvar no Supabase', 'deploy', 'exportar evolução/turno para o SASI'. Foto de folha de enfermagem, controles, labs ou prescrição sozinhos NÃO são esse pedido (instruções do projeto, regra 5): plantão vai para skills/plantao, controles para controles-vitais-janela, admissão para admissao-uti. Extrai dados para a tabela eventos_clinicos/evolucoes com ZERO ALUCINAÇÃO (campo sem fonte legível = null + warning). O motor scripts/build_passagem.py desta pasta é usado pelo gerador do plantão e faz toda a conta."
---

Leia agora `skills/sasi-ingest-export/SKILL.md`, a partir da raiz do repositório, inteiro, e siga o que está lá. Os caminhos que ele cita partem da raiz ou da pasta `skills/sasi-ingest-export/`.

Esta entrada existe porque o Claude Code só acha skill em `.claude/skills/`. Se o cabeçalho de lá mudar, copie para cá.
