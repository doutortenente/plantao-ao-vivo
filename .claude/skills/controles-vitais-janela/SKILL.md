---
name: controles-vitais-janela
description: >
  Transcreve scans/fotos/PDFs de FOLHAS DE CONTROLE DE ENFERMAGEM da UTI (modelo
  Beneficência Portuguesa "PLANEJAMENTO ASSISTENCIAL TERAPIA INTENSIVA ADULTO" +
  "Controle de dor / Ganhos-Perdas") e os reformata no MODELO COPIAR-E-COLAR por
  JANELA (24 h = folha inteira, 12 h = um turno), com flags de instabilidade
  [Nx > limiar]. USE SEMPRE que Dr. Nicolas enviar foto/scan/PDF de folha de
  controles, sinais vitais manuscritos, balanço hídrico de enfermagem, ou pedir
  "transcreve os parâmetros", "controles", "folha de sinais vitais", "resume o
  plantão", "sumário por janela", "formata por janela", "extrai os parâmetros",
  "passa o mapa de sinais vitais", "24h", "12h", "turno noturno/diurno" — mesmo
  sem citar a palavra "skill". Opera em ZERO ALUCINAÇÃO: campo sem fonte legível
  vira `?`, nunca é inventado. NÃO gera a evolução do dia (isso é skills/plantao)
  nem JSON Supabase (sasi-ingest-export, só com pedido explícito). Esta skill produz APENAS o
  sumário tático por janela em texto copiável + flags + conduta isolada.
---

Leia agora `skills/controles-vitais-janela/SKILL.md`, a partir da raiz do repositório, inteiro, e siga o que está lá. Os caminhos que ele cita partem da raiz ou da pasta `skills/controles-vitais-janela/`.

Esta entrada existe porque o Claude Code só acha skill em `.claude/skills/`. Se o cabeçalho de lá mudar, copie para cá.
