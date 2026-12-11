---
name: exames-navegador
description: Use quando o Dr. Nicolas pedir os exames de laboratório dos pacientes da UTI ("puxa os labs", "exames do leito 02", o passo de laboratório do plantão) e houver Claude in Chrome com uma aba do Banco de Resultados (resultados.com.br), ou quando o n8n do Tijolão não estiver ao alcance.
---

# Exames do Banco de Resultados no navegador

É o fluxo n8n "Exames - Banco de Resultados" rodando na aba do Chrome em que o Dr. já está logado. Usa a mesma
busca, o mesmo leitor (`n8n/exames/ler_laudo.js`, calibrado em 227 laudos reais) e a mesma resposta. Sai por leito
a seção "Laboratório:" do `docs/BRIEFING.md` e o JSON da série de 72 h da ficha-cola.

O PDF é lido ali mesmo, na página. Nada sai para terceiros: os CDNs só entregam código. Carregar o código do
repositório e o pdf.js na página foi autorizado por ele em 29/11/2026.

**Não usar** onde o usuário e a senha do site estão no ambiente (`RESULTADOS_USUARIO` e `RESULTADOS_SENHA`, como na
sessão da nuvem): lá vale o comando `exames` (`uv run kedro run --pipelines=exames --params=pasta=$W`, no
`CLAUDE.md`), que roda este mesmo código sem aba e sem navegador e já grava os arquivos na pasta do plantão.
**Não usar** no Tijolão com o n8n ao alcance (lá vale `.claude/skills/exames-lab`, que dá o mesmo resultado e guarda no banco
do n8n). Laudo em PDF já na pasta do plantão e sem acesso ao site: `labs.py` e `labs_72h.py` (BETA).

## 1. Pedido

Um item por leito, no formato `{leito, nome, desde}` ou `{leito, nome, dia_uti}`:

- `nome`: completo, como no laudo. A busca exige o nome exato (acento não importa).
- `desde`: admissão na UTI (`admissao_uti` do JSON do plantão), em AAAA-MM-DD ou DD/MM/AAAA.
- `dia_uti`: o D de UTI de hoje (`"D6"`). O código faz a conta (admissão = D1); não contar de cabeça.
- Opcionais, no pedido: `ate` (último dia da busca, AAAA-MM-DD) e `referencia` (ISO; o padrão é agora).

A lista leito → nome vem dele ou do JSON do plantão. Não chutar paciente.

## 2. Aba

A aba do Banco de Resultados tem de estar aberta e logada. O login é dele: o Claude não digita senha. O aviso
"Bem-vindo… Continuar" não atrapalha. Não clicar em Excluir, Enviar, WhatsApp nem Mover.

## 3. Rodar (`javascript_exec` na aba do site)

```js
// @main depois do merge; o commit fica de reserva (o jsDelivr guarda o @main por até 12 h)
const refs = ['main', '3583a44f3a468202b930ce4e93632b9abe5d0957'];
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
  { leito: '03', nome: 'NOME COMPLETO', desde: '24/11/2026' },
] });
```

O retorno é uma linha: `ok: N leito(s), M laudo(s) lido(s), K aviso(s)` ou `ERRO: …`. Leva uns 2 s por laudo, e
laudo já lido na mesma aba não é baixado de novo.

## 4. Ler o painel

Usar `get_page_text` na mesma aba: o painel é o `<article>` da página (o `javascript_exec` devolve só ~1.000
caracteres). Por leito vêm as linhas do Laboratório, "Coletas" (data e hora de cada valor), Culturas, Pendentes e
Avisos. No fim vem a linha de JSON da ficha. Se recarregar a página, rodar de novo.

## 5. Levar ao plantão

- `leito.laboratorio` recebe as linhas do leito, como estão. O CLCR é o motor que põe.
- Ficha: gravar a linha de JSON em `$W/labs-site.json` e rodar
  `uv run python -m plantao_ao_vivo.exames.labs_72h --valores $W/labs-site.json --json`. Saem `ficha.lab_titulo` e `ficha.lab` por leito.
- Avisos: para o Conferir vai só o que depende dele (até 5 por leito), como nome não achado, laudo descartado ou
  antibiograma "ler no PDF".
- Culturas e pendentes vão para o agente clínico (exames e pendências da ficha).

## Se der errado

| Painel ou retorno | O que fazer |
|---|---|
| `ERRO: abra o Banco de Resultados` | Navegar a aba para `https://www.resultados.com.br/Lista` e rodar de novo. |
| `ERRO: … entre no Banco de Resultados` | A sessão caiu. Pedir a ele, uma vez, que entre no site; depois rodar de novo. |
| `navegador.js` ou pdf.js não carregou, ou a trava de segurança recusou | Dizer em uma linha e pedir o OK dele uma vez. Sem OK, usar `exames-lab` (n8n) ou ler o laudo na tela (ícone do olho), um por um. |
| "nenhum laudo com o nome exato…" | Conferir a grafia com ele ou na lista do site. Não trocar por nome parecido. |
| "PDF não lido" | Rodar de novo. Se continuar, abrir o laudo e ler na tela. |
| Leito sem linha no Laboratório | Não houve coleta nas 36 h. Não puxar valor velho para "atual". |

## Regras

- Zero alucinação: só entra o que veio do laudo; o que não veio fica de fora. A âncora é a data da coleta, nunca a
  da liberação.
- Série "anterior => atual" só em HB, HT, PLAQ, LEUCO, UR e CR; eletrólitos só com o atual (BRIEFING).
- Nada é baixado para o computador dele.
- O código fica em `n8n/exames/navegador.js`, testado em `tests/exames_navegador.test.js`. O pdf.js é o 6.3.289, a
  mesma versão do n8n 2.46.6, para o texto do PDF sair igual.
