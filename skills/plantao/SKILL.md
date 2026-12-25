---
name: plantao
description: >
  Monta a entrega do plantão da UTI a partir do material do dia: a evolução completa de cada paciente, em Word, e a
  ficha-cola de 1 folha por leito, em Word e PDF. Lê a evolução anterior, as folhas de controle, a prescrição e os
  exames, monta o JSON do plantão, gera, confere e escreve o rascunho do chat. Use quando o Dr. Nicolas mandar o
  material do plantão (evoluções anteriores, folhas de controle, prescrições, laudos ou o JSON da página de extração),
  com ou sem texto junto, ou disser "novo plantão", "manda bala", "/plantao", "faz as evoluções" ou "ficha-cola", e
  também quando ele pedir correção de uma entrega já feita. Nota de admissão de leito novo é da skill admissao-uti.
---

# plantao: do material do dia à evolução e à ficha-cola

O agente lê as fontes e preenche um JSON; o motor (`gerador/motor/`) faz a conta e escreve o texto. Os comandos rodam na
raiz do repositório.

| Para saber | Abrir |
|---|---|
| Formato do texto da evolução: ordem, formas, sinais, o que entra | `docs/BRIEFING.md` |
| Os dois Word, a ficha-cola e os nomes de arquivo | `docs/formato-entrega.md` |
| Cada campo do JSON, com exemplo | `gerador/schema-plantao.md` e `gerador/exemplo/plantao-exemplo.json` |
| Leitura da folha de controle | `skills/controles-vitais-janela/SKILL.md` |

## 1. Trazer e arrumar o material

1. O material chega em `000_PLANTÂO_AO_VIVO/<plantão>/`, no OneDrive. No Tijolão (Desktop Commander), rodar
   `python3 ~/.local/bin/plantao_sync.py -v`: desce tudo para `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>/`, com
   as páginas dos PDFs escaneados em `<plantão>/paginas-jpg/`. A última linha diz se a rodada ficou completa; ler também
   as linhas `AVISO`. O que fazer com cada `FALHA` e `AVISO` está em `sync/README.md`, "Como ler o resultado".
2. Páginas grandes: ler as de `paginas-jpg/` com `read_multiple_files`, 4 por chamada.
3. `python3 gerador/preparar.py <pasta do material> --saida saida/preparo`. Ele lê os arquivos soltos da pasta; material
   em subpasta: rodar na subpasta, com outra `--saida`. Sai:
   - `manifest.json`: o inventário leito × documentos e os avisos;
   - `evolucao_anterior.json`: os blocos do passo 2, por leito;
   - `controles/`: cada página inteira (150 dpi) e em duas metades (300 dpi); `prescricao/`: as páginas (200 dpi);
     `labs/`: o texto dos laudos.
4. Fechar o inventário: cada leito com evolução ou admissão anterior, folha de controle, prescrição e exames. O que
   falta, e número de leito que difere entre dois documentos, vai para o chat.

## 2. Blocos fixos, da evolução anterior

Fonte: o `evolucao_anterior.json` do passo 1 ou, para um arquivo só,
`python3 gerador/evolucao_anterior.py <anterior.docx ou .txt>`. O leitor lê evolução e nota de admissão. Evolução em PDF
escaneado: ler as páginas e preencher os mesmos campos.

| Do leitor | No JSON |
|---|---|
| `nome` | a mesma chave, depois de conferir que é o paciente de hoje no leito; nome ausente ou que bate só em parte: confirmar com ele antes de copiar |
| `problemas`, `historia`, `antecedentes`, `muc`, `alergia`, `peso_kg`, `altura_cm` | a mesma chave |
| `dispositivos`, `uso`, `exames_complementares`, `internacao`, `admissao_uti` | a mesma chave |
| `exame_fisico`, `plano_anterior` | a mesma chave |
| `documento`, `data` | `fontes.blocos_fixos` |
| `uso_nao_lido` | cada linha passa para o item dela em `uso`, na mão |
| `laboratorio_anterior` | fora do JSON: é o `--anterior` do passo 3 |
| `impressao_anterior` | fora do JSON: é a base da `impressao` de hoje |

- **Lidos do documento, na mão**: `idade_sexo` e, quando ele é uma evolução, `admissao_uti`. "Em 2º dia" na evolução de
  31/12/25 = admissão em 30/12/2025.
- **O texto dos blocos segue igual.** O motor conta o dia de UTI por `admissao_uti` e o D do antibiótico pelo `inicio`.
- **Atualizar com as fontes de hoje**: dispositivo posto, retirado (`fim`) ou trocado (`troca`); droga iniciada ou
  suspensa; antibiótico encerrado, que passa para `antibioticos_previos` com o `fim`; hemocomponente; laudo novo;
  problema novo ou resolvido; no exame físico, o achado que deixou de valer.
- **Avisos do leitor** (no `manifest.json` ou na saída do comando): cada um cita a linha que ficou fora da forma. Abrir
  o documento e pôr a linha no campo dela.

## 3. Laboratório

1. Buscar no Banco de Resultados, com o nome completo e a admissão de cada paciente: no Claude in Chrome,
   `skills/exames-navegador/SKILL.md`; no Tijolão, `skills/exames-lab/SKILL.md`.
2. `laboratorio` do leito = as linhas que o leitor devolve, como vêm.
3. Ficha-cola, pelo `exames-navegador`: gravar o JSON do painel em `<plantão>/trabalho/labs-site.json` e rodar
   `python3 gerador/labs_72h.py --valores <labs-site.json> --json`: saem `ficha.lab_titulo` e `ficha.lab` de cada leito.
4. Ficha-cola, pelo `exames-lab`: montar o `labs-site.json` com o campo `exames` da resposta e rodar o mesmo comando com
   `--valores`. Cada ponto de `serie`, `valor (dd/mm hh:mm)`, de exame com `sigla` vira um item de `valores`:
   `{"pacientes": [{"leito": "08", "valores": [["2026-12-25T05:40-03:00", "CR", "1,7", "CREATININA"]]}]}`
   (coleta com o ano e `-03:00`, sigla, valor, grupo do laudo). O grupo é o que vem entre parênteses no fim do `nome`
   (`pH (GASOMETRIA ARTERIAL)`); sem parênteses, o próprio `nome`.
5. Só com o laudo em PDF: `python3 gerador/motor/labs.py <laudo.pdf> --anterior "<linha 1>" "<linha 2>"` dá as linhas de
   `laboratorio`, e `python3 gerador/labs_72h.py <pasta dos laudos> --json` dá a série da ficha (nome de cada laudo
   começando por `LL-`; `--por-coleta` separa as coletas do mesmo dia). Conferir contra o PDF; na divergência, vale o PDF.

## 4. Folha de controle

Ler as imagens pela skill `skills/controles-vitais-janela/SKILL.md` e transcrever cada célula com a hora dela: `vitais`,
`ganhos`, `perdas`, `sup_o2`, `dieta` e `evacuacao`. O rodapé da folha vai em `conferencia_enfermagem`. A janela é a de
24 h; recorte de turno, só quando ele pede, em `meta.recorte` e `meta.janela`.

## 5. Prescrição

1. Ler todas as páginas com o que está à mão: riscado, "suspenso", "modificado". Dose como está escrita.
2. `ficha.infusoes` e `ficha.sistemas` levam a prescrição inteira, um item por linha (blocos em
   `docs/formato-entrega.md`). As checagens de segurança do motor leem dali.
3. Droga em bomba da tabela do motor (`gerador/schema-plantao.md`, "Bombas"): só em `infusoes_continuas`, com a diluição
   da prescrição; a vazão vem da folha e o motor escreve a linha da ficha. Droga em bomba fora da tabela: na linha manual
   da ficha, em `ficha.infusoes`, com a diluição e a vazão.
4. Pôr `uso` de acordo com a prescrição de hoje: nomes e datas.
5. Peso e altura vêm só das fontes, sem perguntar a ele: folha, prescrição, evolução anterior, admissão e laudo de eco.
   Sem fonte, o leito sai sem as contas por peso, com um item no Conferir.
6. Alergia que cruza com droga prescrita: avisar no chat na hora, antes de gerar.

## 6. JSON do plantão

Montar `<plantão>/trabalho/plantao.json` no contrato, com `meta.contrato: 2`. Além dos passos 2 a 5:

- `evolucao`, `impressao` e `conduta` na forma do `docs/BRIEFING.md`: os eventos do período, a leitura com os números de
  hoje e o plano, que parte do `plano_anterior` e das condutas que ele ditar;
- `hd` e `ficha.vigiar`: hipóteses e pendências, tiradas do plano anterior e do que ele ditar;
- `alertas`: frases curtas para o chat; `avisos`: dúvida de leitura. Ilegível é `"?"` no campo;
- `fontes`: documento, data e hora de cada bloco.

JSON colado da página de extração (descrita em `extracao-web/README.md`): aproveitar vitais, células, laboratório e
`avisos`; montar a `ficha` a partir de `prescricao_lida`; os blocos fixos vêm do passo 2.

## 7. Gerar e conferir

`python3 gerador/gerar_docx.py <plantao.json> --saida saida/` valida, gera, ajusta a ficha e confere.

| Código | O que houve | O que fazer |
|---|---|---|
| 0 | conferida | seguir |
| 2 | JSON recusado, ou falta o LibreOffice: nada foi gerado | acertar cada campo que o erro cita e gerar de novo |
| 3 | um leito passou de 1 folha na ficha | encurtar pendências e exames dele; a prescrição fica inteira |
| 4 | a conferência achou erro | acertar o que o relatório cita e gerar de novo |

Com 0, abrir todos os PNG de `saida/paginas/` e comparar com as fontes: nome, números, prescrição inteira.

## 8. Entregar

1. Mandar a evolução em `.docx` e a ficha-cola em `.docx` e `.pdf`.
2. O texto do chat parte do `saida/mensagem.md`: alertas, Conferir por leito e condutas com meta. No Conferir fica só o
   que depende dele (limite por leito no `CLAUDE.md`).
3. No Tijolão, copiar a entrega para `<plantão>/outputs/` e rodar o `plantao_sync.py -v` de novo: `sync: rodada completa`
   sem `AVISO subir` = chegou ao OneDrive.

**Correção de uma entrega**: mudar no JSON só o que ele apontou e gerar na mesma `saida/`. A versão anterior vai para
`saida/historico/` e o gerador mostra o que mudou em cada leito. O arquivo refeito segue com sufixo `-v2`, `-v3`.
