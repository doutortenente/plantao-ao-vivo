# Exames do Banco de Resultados no navegador — desenho

Pedido do Dr. Nicolas em 29/11/2026, no plantão: "faça uma skill para ler isso" (os exames dos pacientes no
resultados.com.br), dentro do workflow do Plantão ao Vivo, e "corrija os docs errados". Ele não quer passo manual.

## Intenção

No plantão, o Claude lê os exames de cada leito direto do Banco de Resultados, na aba do Chrome em que o Dr. já
está logado. Sem baixar PDF, sem senha na mão do Claude e sem depender do n8n do Tijolão. Sai a seção
"Laboratório:" do `docs/BRIEFING.md` por leito e a série de 72 h da ficha-cola.

## Metas, não-metas, anti-metas

- Meta: o mesmo resultado do fluxo n8n "Exames - Banco de Resultados" (leitor calibrado em 227 laudos reais),
  rodando na página do site.
- Meta: série de 72 h da ficha pelo `gerador/labs_72h.py`, a partir do que o navegador leu.
- Não-meta: mudar o leitor (`ler_laudo.js`) ou a resposta (`montar_resposta.js`). Eles estão publicados no n8n e
  publicar de novo exige o MCP do n8n, fora do ar nesta sessão.
- Anti-meta: dado de paciente saindo da página para terceiros, Claude digitando senha, valor inventado, conta feita
  de cabeça (dia de UTI, série).

## Restrições

- O `javascript_exec` do Claude in Chrome devolve no máximo ~1.000 caracteres. O resultado vai para um painel na
  página (`<article id="plantao-exames">`), lido com `get_page_text` (até 50.000).
- O PDF sai do site por `POST /Lista/GetBase64/` e a busca por `POST /Lista/PesquisarResultados/` (os mesmos do
  fluxo n8n), com a sessão do Dr. na própria página.
- O texto do PDF tem de sair igual ao do nó "Extract from File" do n8n 2.46.6: pdfjs-dist 6.3.289 e a função
  `parseText` de `n8n-nodes-base/dist/utils/binary.js` (mesma linha quando o Y repete; páginas unidas por "\n\n").
- Testes do repositório são fictícios: nenhum valor real vai para o git (o repositório é público).

## Abordagens

1. **Leitor do n8n rodando na página (escolhida).** `n8n/exames/navegador.js` busca, baixa e extrai o texto na
   página e chama o `ler_laudo.js` e o `montar_resposta.js` sem mudança. Mesmo resultado do n8n, sem credencial e
   sem rede além do site e do CDN que serve o código.
2. **Chamar o webhook do n8n.** Já existe (`skills/exames-lab`), mas só do Tijolão: o Claude do Chrome não alcança o
   `127.0.0.1:5678`, e o MCP do n8n caiu nesta sessão.
3. **Ler o PDF por print de tela.** Funciona sem nada novo, mas é lento (4 páginas por laudo) e arrisca erro de
   dígito, contra a doutrina de zero alucinação. Fica como último recurso.

## Desenho

- `navegador.js` (script clássico; `window.PlantaoExames` e `module.exports` para o node):
  - pedido: `{pacientes: [{leito, nome, desde | dia_uti}], ate?, referencia?}`; `dia_uti` vira `desde` pela regra
    da casa (admissão = D1), no código;
  - busca com as mesmas regras dos nós "Pacientes" e "Documentos" (nome exato, coleta ≥ admissão, até 30 páginas,
    limite de 365 dias);
  - um PDF por vez; texto pelo `parseText` do n8n; `paraBanco` e `montarResposta` do repositório;
  - saída: a resposta do n8n mais, por paciente, `valores` (coleta, sigla, valor, grupo) dos últimos 4 dias, para a
    ficha; painel de texto na página; `json()` para o labs_72h.
- `labs_72h.py --valores <json do navegador>`: mesma série de 72 h, sem PDF.
- Skill `skills/exames-navegador/SKILL.md`: quando usar, o pedido, o trecho de código, como ler o painel e como
  levar ao JSON do plantão. O código vem do repositório pelo jsDelivr (`@main`, com o commit desta entrega de
  reserva até o merge).

## Docs errados (auditoria de 29/11/2026)

Corrigir o que contradiz o código ou o estado atual: vitais "numa linha só" (o motor faz um item por linha desde
29/11), README com o `plantao.yml` e a esteira ativa, `PROJECT_ANATOMY.md` de 19/10, `PENDENTE.md` com estados
vencidos, skill `plantao` com o atalho da esteira, `sasi-ingest-export` que manda disparar por foto (o cabeçalho e a
regra 5 do projeto proíbem), caminhos que não existem (`calc_hemo.py`, template LEGADO), `labs.py` dizendo que o
layout do laboratório "não foi visto", e o laboratório do plantão sem a fonte do site.
