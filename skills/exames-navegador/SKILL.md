---
name: exames-navegador
description: >
  Lê os exames de laboratório da internação atual no Banco de Resultados (resultados.com.br), na aba do Chrome em que o
  Dr. Nicolas está logado, e devolve, por leito, as linhas do Laboratório da evolução e o JSON da série de 72 h da
  ficha-cola. Use quando ele pedir os exames ("puxa os labs", "exames do leito 02") ou no passo de laboratório do
  plantão, com o Claude in Chrome disponível ou com o n8n do Tijolão fora do alcance.
---

# Exames do Banco de Resultados no navegador

## Quando usar

No Claude in Chrome, com a aba do Banco de Resultados aberta e logada por ele. No Tijolão, com o n8n ao alcance, o
caminho é `skills/exames-lab`: mesmo leitor, mesmas linhas.

## Como chamar

1. Montar o pedido, um item por leito, com os nomes que ele mandou ou os do JSON do plantão:
   - `nome`: completo, como no laudo (o acento é livre);
   - `desde`: o dia da admissão na internação atual (`admissao_uti` do JSON do plantão). Na re-internação, o dia da
     volta;
   - `dia_uti`, no lugar de `desde`: o dia de UTI de hoje (`6` ou `"D6"`); o código calcula a admissão.

   Os outros campos estão em `n8n/exames/README.md`, seção "Pedido".
2. Rodar na aba do site, com `javascript_exec`:

```js
// main é a versão atual; o commit é a reserva para quando ela não carregar
const refs = ['main', 'b21effd121f70f072978d4cd5567ec8c64809849'];
const carregar = (src) => new Promise((ok, erro) => { const s = document.createElement('script'); s.src = src;
  s.onload = ok; s.onerror = () => { s.remove(); erro(new Error(src)); }; document.head.appendChild(s); });
if (!(window.PlantaoExames && PlantaoExames.rodar)) {
  for (const ref of refs) {
    try { await carregar('https://cdn.jsdelivr.net/gh/doutortenente/plantao-ao-vivo@' + ref + '/n8n/exames/navegador.js'); break; }
    catch (e) { /* tenta o próximo */ }
  }
}
await PlantaoExames.rodar({ pacientes: [
  { leito: '02', nome: 'NOME COMPLETO', dia_uti: 6 },
  { leito: '03', nome: 'NOME COMPLETO', desde: '2026-11-24' },
] });
```

   Volta uma linha: `ok: N leito(s), M laudo(s) lido(s), K aviso(s)` ou `ERRO: …`. São uns 2 s por laudo; o já lido na
   mesma aba sai da memória.
3. Ler o painel na mesma aba, com `get_page_text`: é o `<article>` da página. Com a página recarregada, rodar o passo 2
   de novo.

Na aba, o trabalho é rodar esse trecho e ler o painel ou um laudo.

## O que volta

Por leito, o painel traz só os itens das linhas do Laboratório, do período desde a internação atual, prontos para
`leito.laboratorio`. Embaixo de cada leito vêm Coletas, Culturas, Pendentes e Avisos; no topo,
"Avisos gerais" quando a busca veio incompleta. A última linha do painel é o JSON da série de 72 h: gravar em
`<plantão>/trabalho/labs-site.json`.

`n8n/exames/README.md` diz o resto: os itens de cada linha ("O que volta"), o destino de cada parte no JSON do plantão e
o comando da série de 72 h ("Do leitor ao plantão") e o que fazer com cada aviso ("Avisos").

## Quando a leitura para

| Retorno | O que fazer |
|---|---|
| `ERRO: abra o Banco de Resultados …` | Levar a aba para `https://www.resultados.com.br/Lista` e rodar de novo. |
| `ERRO: … entre no Banco de Resultados …` | A sessão caiu: pedir a ele, uma vez, que entre no site; depois rodar de novo. |
| `PlantaoExames is not defined`, `ERRO: não carregou …` ou trecho recusado | Dizer em uma linha o que parou e seguir por `skills/exames-lab`; sem o n8n, ler cada laudo na tela (ícone do olho). |
