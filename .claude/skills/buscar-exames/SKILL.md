---
name: buscar-exames
description: >
  Busca os exames de laboratório dos pacientes da UTI no Banco de Resultados (resultados.com.br) e leva para o plantão: a
  seção Laboratório da evolução, a série de 72 h da ficha-cola e a planilha de exames da internação. Use quando o
  Dr. Nicolas pedir "puxa os labs", "exames do leito NN", "planilha de exames", no passo de laboratório do plantão, ou
  quando ele mandar laudos de laboratório em PDF.
---

# Buscar exames

Um leitor de laudo só (`exames-laboratorio/ler_laudo.js`, calibrado em 227 laudos reais), em três caminhos:

| Situação | Caminho |
|---|---|
| Claude in Chrome, com a aba do Banco de Resultados aberta e logada | A. Na aba do site |
| No computador dele, com o n8n ao alcance | B. Pelo n8n |
| Laudos em PDF já numa pasta | C. Pasta de PDFs |

Os três devolvem o painel de exames, um JSON com um item por paciente. Gravar o painel numa pasta fora do repositório.

## Pedido (A e B)

Um item por leito: `{leito, nome, desde}` ou, só no caminho A, `{leito, nome, dia_uti}`.

- `nome`: completo, como no laudo. A busca exige o nome exato (acento não importa). A lista leito → nome vem dele ou do
  JSON do plantão; não chutar paciente.
- `desde`: admissão na UTI (`admissao_uti`), AAAA-MM-DD ou DD/MM/AAAA. Exame do PS de antes da UTI fica de fora, a menos
  que o pedido mande um `desde` mais cedo.
- `dia_uti`: o D de UTI de hoje. O código faz a conta (admissão = D1); não contar de cabeça.
- Opcionais: `ate` (último dia da busca, AAAA-MM-DD), `referencia` (data e hora ISO; o padrão é agora) e, só no n8n,
  `forcar: true` (relê todos os laudos).

## A. Na aba do site (Claude in Chrome)

O login é dele: o Claude não digita senha. O aviso "Bem-vindo… Continuar" não atrapalha. Não clicar em Excluir, Enviar,
WhatsApp nem Mover. O PDF é lido na própria página: nada sai para terceiros (o CDN só entrega código) e nada é baixado
para o computador dele. Ele autorizou carregar o código do repositório e o pdf.js na página em 29/11/2026.

Rodar na aba (`javascript_exec`):

```js
// main depois do merge; o commit fica de reserva (o jsDelivr guarda o main por até 12 h)
const versoes = ['main', 'a7a3ff0ee087a942c9d7beb09a392d4c8b29ede0'];
const carregar = (src) => new Promise((ok, erro) => { const s = document.createElement('script'); s.src = src;
  s.onload = ok; s.onerror = () => { s.remove(); erro(new Error(src)); }; document.head.appendChild(s); });
if (!(window.PlantaoExames && PlantaoExames.buscarExamesDosPacientes)) {
  for (const versao of versoes) {
    try { await carregar('https://cdn.jsdelivr.net/gh/doutortenente/plantao-ao-vivo@' + versao + '/exames-laboratorio/buscar_no_site.js'); break; }
    catch (e) { /* tenta a próxima */ }
  }
}
await PlantaoExames.buscarExamesDosPacientes({ pacientes: [
  { leito: 'NN', nome: 'NOME COMPLETO', dia_uti: 6 },
  { leito: 'NN', nome: 'NOME COMPLETO', desde: 'DD/MM/AAAA' },
] });
```

O retorno é uma linha: `ok: N leito(s), M laudo(s) lido(s), K aviso(s)` ou `ERRO: …`. Leva uns 2 s por laudo; laudo já
lido na mesma aba não é baixado de novo.

O resultado fica num painel na página. Ler com `get_page_text` (o `javascript_exec` devolve só uns 1.000 caracteres):
por leito, as linhas do Laboratório, "Coletas" (data e hora de cada valor), Culturas, Pendentes e Avisos; no fim, o JSON
da série de 72 h. Para o JSON inteiro, que a planilha pede, rodar
`PlantaoExames.mostrarPainel(PlantaoExames.jsonDaPlanilha())` e ler o painel de novo; ele serve também para a série de
72 h. Se recarregar a página, buscar de novo.

## B. Pelo n8n

Fluxo "Exames - Banco de Resultados", no computador dele:

```bash
curl -s -X POST http://127.0.0.1:5678/webhook/exames-lab -H 'Content-Type: application/json' \
  -d '{"pacientes":[{"leito":"NN","nome":"NOME COMPLETO","desde":"AAAA-MM-DD"}]}' > painel-exames.json
```

Guarda os valores nas tabelas do n8n e lê só laudo novo. A resposta serve para as linhas do Laboratório e para a planilha;
não traz os valores da série de 72 h (o `serie-72h` recusa): para ela, usar A ou C.

O fluxo que se importa é `exames-laboratorio/fluxo-exames-banco-de-resultados.json`, gerado por
`node exames-laboratorio/montar_fluxo_n8n.js`. Mudou o leitor: rodar os testes, gerar o fluxo, importar e publicar no
n8n, e chamar uma vez com `"forcar": true`. A credencial do site fica no n8n, nunca no repositório.

## C. Pasta de PDFs

```bash
npm ci --prefix exames-laboratorio      # só na primeira vez
node exames-laboratorio/ler_pasta_de_laudos.js <pasta com os PDFs> > painel-exames.json
```

O paciente vem do cabeçalho do laudo; o leito, do começo do nome do arquivo (`NN-...pdf`). `--referencia <data ISO>` para
um plantão passado. Laudo de outro laboratório pode não ser reconhecido: conferir contra o PDF; na divergência, vale o PDF
e o caso vai para o Conferir.

## Levar ao plantão

- **Evolução:** `leito.laboratorio` recebe as linhas do leito, como estão. O CLCR é o motor que põe.
- **Ficha-cola:** `uv run plantao serie-72h painel-exames.json --json` devolve `ficha.lab_titulo` e `ficha.lab` por leito.
- **Planilha da internação:** `uv run plantao planilha-exames painel-exames.json --saida <DD-MM-AA-utiN>-exames-internacao.xlsx`
  (aba Resumo e uma aba por leito).
- **Avisos:** para o Conferir vai só o que depende dele, no máximo 5 por leito: nome não achado, laudo descartado,
  antibiograma "ler no PDF".
- **Culturas e pendentes** vão para os exames e as pendências da ficha.

## Se der errado

| Painel ou retorno | O que fazer |
|---|---|
| `ERRO: abra o Banco de Resultados` | Navegar a aba para `https://www.resultados.com.br/Lista` e rodar de novo. |
| `ERRO: … entre no Banco de Resultados` | A sessão caiu. Pedir a ele, uma vez, que entre no site; depois rodar de novo. |
| `buscar_no_site.js` ou pdf.js não carregou, ou a trava de segurança recusou | Dizer em uma linha e pedir o OK dele uma vez. Sem OK, usar o n8n ou ler o laudo na tela (ícone do olho), um por um. |
| "nenhum laudo com o nome exato…" | Conferir a grafia com ele ou na lista do site. Não trocar por nome parecido. |
| "PDF não lido" | Rodar de novo. Se continuar, abrir o laudo e ler na tela. |
| Leito sem linha no Laboratório | Não houve coleta nas 36 h. Não puxar valor velho para "atual". |
| O comando recusa com "painel sem `valores`" ou "painel sem `exames`" | O JSON é de outro caminho: ver acima qual serve para cada comando. |

## Regras do laudo

- Zero alucinação: só entra o que veio do laudo. A âncora é a data da **coleta**, nunca a da liberação.
- Série "anterior => atual" em HB, HT, PLAQ, LEUCO, UR, CR e TTPA; eletrólitos só com o atual (`docs/texto-clinico.md`).
  "Atual" = colhido nas 36 h antes do pedido.
- Da gasometria, só pH, pCO2, pO2, HCO3, BE, SatO2 e lactato, com a data e a hora da coleta no rótulo. O pH e os
  leucócitos do exame de urina não são gaso nem hemograma.
- Amostra da máquina de diálise não vira valor do paciente. Laudo com outro nome no cabeçalho é descartado.
- Antibiograma por disco-difusão sai "ler no PDF": a tabela perde a coluna no texto. Não adivinhar.
- Pedido pendente há mais de 7 dias vira só contagem nos avisos.
