---
name: escrever-evolucao
description: Use quando for preciso escrever ou corrigir os textos da evolução de UTI (exame físico, eventos 24 h, impressão, plano) ou os quadros da ficha-cola (hipóteses, dispositivos, pendências, exames de imagem) a partir da evolução anterior, de anotações ou do ditado do Dr. Nicolas, ou quando `plantao gerar` acusar texto proibido, plano, impressão, antibiótico, pendências ou alertas.
---

# Escrever a evolução e os quadros da ficha

A evolução é **só o que muda**. Sinais vitais, balanço, laboratório, doses, dia de antibiótico e dia de UTI são do banco e já saem prontos. Aqui se escrevem quatro textos da evolução e quatro quadros da ficha, com as regras de `docs/BRIEFING.md` (ler antes) e na voz dele.

## Fontes, em ordem

1. O que ele ditou ou escreveu à mão neste plantão (abaixo, "Ficha anotada à mão").
2. A evolução anterior dele: exame físico, impressão, plano. Conferir primeiro que o nome é o do paciente de hoje; leito muda de dono.
3. Prescrição e folha de controle de hoje, para saber o que mudou.
4. Laudos.

Dado sem fonte não entra. Seção sem fonte: não criar linha.

## Ficha anotada à mão

É a ficha-cola de uma rodada anterior, impressa, com a letra dele por cima. Em `arquivos_da_entrada.json` o `tipo` é `anotacao`. Abrir só depois de transcrever a folha de controle e a prescrição de hoje.

| Na página | O que fazer |
|---|---|
| Tudo o que é impresso: vitais, balanço, dose, exame, peso, prescrição | Não é fonte. É a conta da rodada passada. Não copiar, nem para desempatar um algarismo |
| Frase escrita à mão ("Suspendo…", "Início…", "Solicito…") | Vale como ditado, com `fonte` `anotacao`: plano, pendências e, se for droga, a prescrição (`ler-prescricao-e-bombas`) |
| Número escrito à mão (altura, peso) | É fonte, `anotacao` |
| Item impresso riscado, sem frase | Ele não disse o que o risco quer dizer. O item fica como está na prescrição de hoje. Uma linha só em `itens_para_conferir`, com todos: "Riscados na ficha anotada, sem ordem escrita: A, B e C. Suspensos?" |
| Caixinha, seta, círculo ou grifo com um nome do lado, sem verbo | Também não disse. O nome vai em `pendencia`, como escrito, e numa linha só em `itens_para_conferir`: "Anotados sem ordem: X, Y. Prescrever ou discutir?". Não entra em `prescricao` |

## Textos da evolução (`textos_da_evolucao.<leito>.json`)

| `secao` | Uma linha por | Como escrever |
|---|---|---|
| `exame_fisico` | sistema, com o rótulo dentro do texto ("Neurológico: …") | Copiar da evolução anterior, com os rótulos dele. Mudar só o que ele disse que mudou. Sem laboratório |
| `eventos` | fato | O que aconteceu no período e não está nos vitais nem no laboratório: procedimento, intercorrência, droga iniciada ou suspensa. Verbo de ação. Sem nota de enfermagem ou de plantão: nenhuma linha, e sai só o título para ele escrever à mão |
| `impressao` | problema | "Problema: leitura" numa frase, tudo em `texto`. Sem setas e sem "=". Quebra de linha no papel não divide o item |
| `plano` | ordem | Ver abaixo |

**Plano.** `numero_do_tema`, `tema` sem os dois-pontos e uma ordem por linha. `ordem` corre pelo plano inteiro (1, 2, 3, 4…), **sem recomeçar em cada tema**: é por ela que os temas saem em sequência. Sem "- " na frente nem ";" no fim: o banco põe.

| Quantas ordens no tema | Como sai |
|---|---|
| Uma | Na linha do tema, com o texto como foi escrito: pôr o ponto final. "2. Cardiovascular: Solicito EcoTT." |
| Duas ou mais | Um tópico por linha |
| Profilaxias | Sempre numa linha só |
| Sem `tema` | A frase inteira, também como foi escrita |

- Verbo de comando: Solicito, Mantido, Inicio, Suspendo, Reduzo, Correção, Aguarda, Vigilância de.
- Meta com número quando houver ("PAM ≥ 65 mmHg"). A linha com meta também vai para o fim da mensagem do chat.
- Contingência quando couber: "Se novo déficit focal: TC de crânio na urgência".
- Todo problema da Impressão tem conduta no Plano. O último tema é Profilaxias: TEV, LAMG, cabeceira.
- Ordens curtas. O porquê fica na Impressão.
- Primeiro o que ele ditou, sem perder nada; depois o que o plano anterior mantém e o material de hoje confirma.

**Antibiótico**, em qualquer texto ou quadro: em uso, "Ceftriaxona (I: dd/mm/aaaa)", sem D; o banco escreve o D. Suspenso, "Ceftriaxona (D7 final, I: dd/mm/aaaa)", com o D que a fonte traz. Início sem ano barra o `gerar`.

**Ordem de suspender no plano anterior.** "Suspendo dapagliflozina" vira linha de `suspensoes_do_plano_anterior`, com o fármaco no genérico e o trecho. O banco cruza com a prescrição de hoje e avisa se continua prescrito. Só ordem incondicional: "suspender se sangrar" não entra.

## Quadros da ficha (`quadros_da_ficha.<leito>.json`)

| `quadro` | O que entra |
|---|---|
| `hipotese` | As hipóteses atuais, a principal primeiro. Obrigatório |
| `dispositivo` | Cada dispositivo com sítio e data, se a fonte tiver. Obrigatório; nenhum, uma linha dizendo "Sem dispositivos invasivos", se a fonte disser |
| `pendencia` | De 3 a 7. Saem das condutas e do plano dele: parecer aguardado, exame a colher ou a checar, reavaliação, meta a perseguir |
| `exame_de_imagem` | Exame, data e a conclusão do laudo resumida |

Sem "□" nem "– " na frente: a ficha põe. Texto curto, porque é uma folha por leito. Resolvida, a pendência sai.

A conduta que ele ditar no plantão entra no `plano`, nas pendências e, se for droga, na `prescricao`.

## Dúvida e alerta

| Arquivo | O que vai |
|---|---|
| `itens_para_conferir` | Só o que depende dele, **até 3 por leito**, o que muda conduta primeiro. Uma linha por assunto, juntando os parecidos, sem ponto final. A lista dele tem no máximo 5 por leito, e os outros lugares são dos avisos do banco (rodapé que não fecha, alergia que diverge, dose alta): item a mais empurra um deles para fora |
| `alertas_do_plantao` | Achado clínico que muda conduta agora, visto no material. Até 3, frase curta, sem "ALERTA:". Alergia, duplicidade, dose alta e falta de TEV o banco já dá |
| `linhas_extras_do_balanco` | `rotulo` e `texto` que saem na evolução junto do balanço, como a UF programada |

"Ilegível", "rasurado" e "não registrado" barram o `gerar` dentro da evolução. O valor vira `?` no dado, e a explicação vai para `itens_para_conferir`. "(revisar)" não entra em lugar nenhum.

## Exemplo

```json
[{"leito": "02", "secao": "eventos", "ordem": 1, "texto": "Extubado às 10 h, sem intercorrências.", "fonte": "ditado"},
 {"leito": "02", "secao": "impressao", "ordem": 1, "texto": "Pneumonia comunitária: em melhora, afebril há 48 h.", "fonte": "ditado"},
 {"leito": "02", "secao": "plano", "numero_do_tema": 1, "tema": "Infeccioso", "ordem": 1, "texto": "Mantida Ceftriaxona (I: 02/12/2026)", "fonte": "evolucao_anterior"},
 {"leito": "02", "secao": "plano", "numero_do_tema": 1, "tema": "Infeccioso", "ordem": 2, "texto": "Aguarda hemoculturas de 02/12", "fonte": "evolucao_anterior"},
 {"leito": "02", "secao": "plano", "numero_do_tema": 2, "tema": "Respiratório", "ordem": 3, "texto": "Cateter de O2, meta SpO2 ≥ 92 %.", "fonte": "ditado"},
 {"leito": "02", "secao": "plano", "numero_do_tema": 3, "tema": "Profilaxias", "ordem": 4, "texto": "TEV: Enoxaparina 40 mg SC 1x/dia; LAMG: Pantoprazol 40 mg EV; cabeceira 30º.", "fonte": "prescricao"}]
```

No plantão de 05/12, o plano sai:

```
1. Infeccioso:
- Mantida Ceftriaxona (D3, I: 02/12);
- Aguarda hemoculturas de 02/12.
2. Respiratório: Cateter de O2, meta SpO2 ≥ 92 %.
3. Profilaxias: TEV: Enoxaparina 40 mg SC 1x/dia; LAMG: Pantoprazol 40 mg EV; cabeceira 30º.
```

## Erros comuns

| Pensamento | O que vale |
|---|---|
| "Ponho 'CR 1,8 em piora' nos eventos" | Já está no laboratório. A leitura vai na Impressão |
| "Mantenho cuidados intensivos" | Não é ordem. Fica fora |
| "Sem nota, escrevo 'sem intercorrências'" | Sem fonte, nenhuma linha |
| "D5 de Ceftriaxona" | Escrever o início. O D é do banco |
| "Lembro a prescrição no fim da evolução" | "Terapias vigentes" saiu em 21/11. A ficha traz a prescrição |
| "Aguarda hemocultura" há semanas | Conferir se o resultado já saiu antes de repetir |
