---
name: ler-exames-pelo-n8n
description: >
  Busca os exames de laboratório da internação atual no Banco de Resultados pelo fluxo n8n do Tijolão e devolve, por
  leito, as linhas do Laboratório prontas para a evolução. Use quando o plantão ou o pedido ("puxa os labs", "exames
  do leito 02") precisar do laboratório e o n8n responder em 127.0.0.1:5678.
---

# Exames da internação pelo n8n

## Quando usar

No Tijolão, com o n8n ao alcance. No Claude in Chrome, com a aba do site aberta, o caminho é
`skills/ler-exames-pelo-chrome`: mesmo leitor, mesmas linhas.

## Como chamar

Um item por leito, todos na mesma chamada:

```bash
curl -sS -X POST http://127.0.0.1:5678/webhook/exames-lab -H 'Content-Type: application/json' \
  --create-dirs -o '<plantão>/trabalho/labs-site.json' \
  -d '{"pacientes":[{"leito":"08","nome":"NOME COMPLETO","desde":"2026-10-24"}]}'
```

Cada campo do pedido está em `n8n/exames/README.md`, seção "Pedido".

A primeira chamada lê a internação inteira e pode levar uns minutos; as seguintes leem só o laudo novo. `"forcar": true`,
ao lado de `pacientes`, relê todos.

Sem conexão ou com erro na resposta: seguir por `skills/ler-exames-pelo-chrome`. O motivo fica na execução do fluxo, no
n8n.

## O que volta

Um JSON com um item por paciente, gravado em `<plantão>/trabalho/labs-site.json`. `laboratorio` traz só os itens das
linhas do Laboratório, do período desde a internação atual.

A série de 72 h da ficha-cola sai desse mesmo arquivo. O comando dela e o destino de cada campo no JSON do plantão estão
em `n8n/exames/README.md`, seção "Do leitor ao plantão"; os avisos, na seção "Avisos".
