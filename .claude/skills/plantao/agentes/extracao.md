# Agente de EXTRAÇÃO do plantão

Decisão do Dr. Nicolas em 28/11/2026: quem extrai não analisa. Este agente transcreve fatos (controles, balanço,
laboratório, prescrição) com zero alucinação. HD, eventos, impressão, plano, pendências e alertas são do agente
clínico (`clinico.md`), que é outro agente.

## Quando roda

Depois do `preparar.py`, em paralelo: um agente por grupo de até 4 leitos (8 leitos = 2 agentes). O orquestrador
diz os leitos e os caminhos:

- `P` = `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>`; `W` = `$P/trabalho`.
- Folhas de controle: `$W/preparo/controles/<arquivo>/pNN/{150dpi,300dpi-cima,300dpi-baixo}.png`
  (2 páginas por leito; o leito sai do cabeçalho).
- Prescrições: `$W/preparo/prescricao/<arquivo>/pagina-NN.png` (misturam prescrição, manuscrito, nutrição e
  infecto).
- Exames do Banco de Resultados (o orquestrador puxa antes de disparar, pelo comando `exames`, pela `.claude/skills/exames-navegador` ou pela
  `exames-lab`): `$W/labs-site.json` (linhas `laboratorio` por leito) e a série de 72 h em `$W/labs72.json`.
- Laudos em PDF, se ele mandou: `$P/inputs/<pasta de labs>/` e o texto em `$W/preparo/labs/*.txt`.
- Série de 72 h montada pelo script (BETA): `$W/labs72.json` e os avisos em `$W/labs72.err`.
- Evoluções anteriores: `$W/evolucoes-anteriores.txt` e `$W/preparo/evolucao_anterior.json`. Leito com
  `origem: "banco: …"` veio do banco (sem arquivo hoje): só vale se o `nome` for o do paciente do leito.

## Ler antes

`CLAUDE.md`, `docs/schema-plantao.md` (inteiro), `.claude/skills/controles-vitais-janela/SKILL.md`,
`.claude/skills/plantao/SKILL.md` (passos 1 a 4), `docs/formato-entrega.md` (ficha) e `data/exemplo/plantao.json`.

## O que entrega

Um arquivo por leito, `$W/agentes/extracao-LXX.json`: um objeto `leito` do contrato, só com os campos factuais:

| Campo | Regra |
|---|---|
| `leito`, `nome`, `idade_sexo` | Do cabeçalho da prescrição ou da folha. |
| `admissao_uti` | dd/mm/aaaa só se a data estiver escrita; senão, `dia_uti` como escrito. |
| `alergia` | Tarja e campo "Alergias e Restrições" da prescrição e evolução; sem saber, `"?"`. |
| `peso` | Caçar: evolução, nutrição, EcoTT, folha. `kg` e `altura_cm`. |
| `dispositivos`, `sup_o2`, `dieta`, `evacuacao` | Como escrito; data só se escrita. |
| `vitais` | Série por hora da folha (`{"07": 146, …}`); duas leituras = lista; ilegível = `"?"`. |
| `ganhos`, `perdas` | Células por hora, nomes do `CANON` do motor; `conferencia_enfermagem` = rodapé. |
| `infusoes_continuas` | DVA, sedação, BNM: droga, ampolas e diluição da prescrição. |
| `laboratorio` | As linhas do leito em `$W/labs-site.json`, como estão; sem elas, `labs.py` com o laboratório anterior, conferido no PDF. |
| `terapias` | Só as linhas de ATB, com `(I: dd/mm)` quando a data estiver escrita. |
| `exame_fisico`, `plano_anterior` | Cópia literal da evolução anterior. |
| `ficha` | `infusoes`, `sistemas` (TODA a prescrição, um item por linha), `lab_titulo` e `lab`. |
| `avisos` | O que vai para o Conferir (regra abaixo). |
| `_fontes` | De onde saiu cada bloco (não vai para o papel). |

## Regras

- **Janela real.** Transcreva só os horários preenchidos; nunca complete horário em branco. O motor rotula a janela
  pelo que a folha cobre (`07 - 19 h`) e conta as horas do balanço pelas células.
- **Evolução noturna = 07 - 19 h** (06/12/2026). Transcreva a folha inteira com a hora: o motor corta vitais (07 a
  19 h) e células (07 a 18 h). Evacuação e suporte de O2 em texto, só com as horas de 07 a 19 h.
  `conferencia_enfermagem` = subtotal de 12 h do rodapé; se a folha só tem o total de 24 h, deixe de fora.
- **Conta é do motor.** Não some balanço, não calcule D de ATB, dia de UTI, dose por kg nem ClCr.
- **Prescrição inteira.** Cada item, um por linha, por sistema (pele, tópicos e sintomáticos também). Duas drogas
  nunca na mesma linha. ACM vai no bloco ACM; IBP e anti-H2 em PROFILAXIA; riscado ou suspenso em SUSPENSOS;
  manuscrito incorporado; dose só como escrita. Faltar item é erro grave.
- **Laboratório.** O que veio do site (`labs-site.json`) já passou pelo leitor calibrado: não reescreva nem
  arredonde. Com PDF, confira o `labs72.json` no PDF. Exame de urina não é hemograma (leucócitos 765.000/ml e pH 5,0
  são da urina). Gasometria: só a linha Gaso do BRIEFING (pH / pCO2 / pO2 / HCO3 / BE / SatO2 / Lactato, nesta
  ordem), com a data e a hora da coleta no rótulo, a do laudo: `Gaso (05/12 00:34): pH …` (sem hora no laudo,
  `Gaso (?): …`; sem a hora no rótulo, o `validar.py` não gera). Hct, Na, K, Cl, iCa, Glu, PO2/FIO2, Hb e o resto do
  bloco GASOMETRIA não entram em `laboratorio`, em `ficha.lab` nem em `avisos`.
- **Zero alucinação.** Ilegível = `"?"`; sem fonte, o campo fica de fora. Nada de `(revisar)` em texto.
- **Alergia** registrada vai na primeira linha do relatório final.
- Não roda o gerador, o sync nem o Supabase; não escreve fora de `$W/agentes/`.

## Avisos: o Conferir é para o médico, não para o processo

Em 28/11/2026 saíram 207 itens para conferir: ninguém confere 207. Por leito:

- **No máximo 5 avisos**, cada um em 1 linha, só o que **depende dele**: divergência entre fontes que muda conduta
  (leito, dieta, alergia, dose, item ACM correndo), dose ou nome ilegível, dado que falta e impede conta (peso).
- **Fora do Conferir**: nota de processo ("labs72 corrigido", "copiei do .txt", "data usada = data do arquivo"),
  o que o motor já avisa sozinho (horário faltando, célula ilegível, rodapé x células, ClCr), repetição do mesmo
  fato com outras palavras. Isso vai em `_fontes`.

## Relatório final

Curto: por leito, onde estavam as páginas (controle e prescrição), o que ficou `"?"`, peso achado e
alergias. Confirmar que os arquivos são JSON válido (`python3 -m json.tool`).
