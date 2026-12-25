---
name: exames-lab
description: >
  Busca os exames de laboratório da internação atual no Banco de Resultados pelo fluxo n8n do Tijolão e devolve, por
  leito, as linhas do Laboratório prontas para a evolução. Use quando o plantão ou o pedido ("puxa os labs", "exames
  do leito 02") precisar do laboratório e o n8n responder em 127.0.0.1:5678.
---

# Exames da internação pelo n8n

## Quando usar

No Tijolão, com o n8n ao alcance. No Claude in Chrome, com a aba do site aberta, o caminho é
`skills/exames-navegador`: mesmo leitor, mesmas linhas.

## Como chamar

Um item por leito, todos na mesma chamada:

```bash
curl -s -X POST http://127.0.0.1:5678/webhook/exames-lab -H 'Content-Type: application/json' \
  -d '{"pacientes":[{"leito":"08","nome":"NOME COMPLETO","desde":"2026-10-24"}]}'
```

- `nome`: completo, como no laudo.
- `desde`: o dia da admissão na internação atual (`admissao_uti` do JSON do plantão). Na re-internação, o dia da volta.

A primeira chamada lê a internação inteira e pode levar uns minutos; as seguintes leem só o laudo novo. `"forcar": true`,
ao lado de `pacientes`, relê todos. Os outros campos do pedido estão em `n8n/exames/README.md`, seção "Pedido".

Sem conexão ou com erro na resposta: seguir por `skills/exames-navegador`. O motivo fica na execução do fluxo, no n8n.

## O que volta

Um JSON com um item por paciente. `laboratorio` traz só os itens das linhas do Laboratório, do período desde a
internação atual: vai como está para `leito.laboratorio`. Ao lado de `pacientes` vem um `avisos` geral, da
busca inteira.

A resposta não traz a série de 72 h da ficha-cola: ela sai pela `skills/exames-navegador` (JSON do painel) ou, com
laudos em PDF no material do plantão, por `gerador/labs_72h.py`.

`n8n/exames/README.md` diz o resto: os itens de cada linha e os outros campos ("O que volta"), o destino de cada um no
JSON do plantão e o comando da série de 72 h ("Do leitor ao plantão") e o que fazer com cada aviso ("Avisos").
