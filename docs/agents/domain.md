# Documentos de domínio (Domain docs)

Como as skills de engenharia devem ler a documentação de domínio deste repositório ao explorar o código.

Layout: **single-context**, com um `CONTEXT.md` e `docs/adr/` na raiz.

## Antes de explorar, ler

- **`CONTEXT.md`** na raiz: o glossário do domínio.
- **`docs/adr/`**: os ADRs que tocam a área em que se vai trabalhar.
- **`docs/decisoes.md`**: as decisões tomadas antes de existir `docs/adr/`, em tabela por data. Valem como ADR.

Se algum destes arquivos não existir, **seguir em silêncio**. Não apontar a falta nem sugerir criar antes da hora: a
skill `/domain-modeling` (chamada pela `/grill-with-docs` e pela `/improve-codebase-architecture`) cria quando um
termo ou uma decisão de fato se resolve.

## Estrutura

```
/
├── CONTEXT.md
└── docs/adr/
    ├── 0001-<assunto>.md
    └── 0002-<assunto>.md
```

## Usar o vocabulário do glossário

Quando a saída nomear um conceito do domínio (título de issue, proposta de refatoração, hipótese, nome de teste), usar
o termo como está no `CONTEXT.md`. Não trocar por sinônimo que o glossário evita.

Se o conceito ainda não está no glossário, isso é sinal: ou é linguagem que o projeto não usa (repensar), ou é uma
lacuna de verdade (anotar para a `/domain-modeling`).

## Apontar conflito com ADR

Se a saída contrariar um ADR existente, dizer com todas as letras em vez de passar por cima:

> _Contraria o ADR-0007 (<assunto>), mas vale reabrir porque…_
