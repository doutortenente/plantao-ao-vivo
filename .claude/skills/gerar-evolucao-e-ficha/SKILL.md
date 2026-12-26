---
name: gerar-evolucao-e-ficha
description: >
  Gera os dois Word do plantão de UTI: a evolução do dia (só os blocos que mudam) e a ficha-cola (1 folha paisagem por
  leito). Use sempre que o Dr. Nicolas disser "novo plantão", "manda bala" ou "/plantao", ou mandar o material de um
  plantão (evoluções anteriores, folhas de controle, prescrições, laudos), mesmo sem citar "skill", e quando ele pedir
  correção de uma entrega já feita. Admissão de paciente novo é escrever-admissao-uti; só a transcrição da folha de
  controle é transcrever-folha-de-controle.
---

# Gerar a evolução e a ficha-cola

Zero alucinação: ilegível = `?` e vai para o Conferir; divergência entre fontes é listada, nunca resolvida por palpite.

- Formato do texto: `docs/texto-clinico.md`. Formato dos Word: `docs/formato-dos-documentos.md`.
- Como ler a folha de controle: skill `transcrever-folha-de-controle`.
- JSON do plantão: `references/contrato-do-json.md`. A conta é do código (`src/plantao/clinica/`), nunca do LLM.
- JSON, material e documentos do plantão ficam numa pasta fora do repositório. Nada disso vai para o git.

## Entrada

- O material chega pelo OneDrive: skill `arquivos-do-plantao-onedrive`.
- Evoluções anteriores (docx ou txt, um leito após o outro; ou o PDF escaneado das evoluções dele: ler as páginas).
- Folhas de controle: 2 páginas por leito (sinais vitais + balanço), modelo Beneficência Portuguesa.
- Prescrições do dia (eletrônica impressa + anotação à mão).
- Laboratório: direto do Banco de Resultados (passo 2), sem ele baixar PDF. Laudo em PDF só se ele mandar.

## Passo a passo

Nos comandos, `$P` é a pasta local do turno (material em `$P/entrada`).

0. **Preparar.** `uv run plantao organizar-material $P/entrada --saida $P/saida/preparo`: classifica os arquivos que
   estão direto na pasta (subpasta não entra: rodar uma vez por pasta), gera as imagens das folhas de controle (página
   inteira a 150 dpi e metades a 300 dpi) e da prescrição (200 dpi), o texto dos laudos, `evolucao_anterior.json` e
   `inventario.json`, com os avisos do que falta.
1. **Evolução anterior.** O `evolucao_anterior.json` traz, por leito, `exame_fisico` (cópia literal), `plano_anterior`,
   `laboratorio_anterior`, `peso_kg` e `altura_cm`, e o `nome` de quem é a evolução: só copiar se for o do paciente de
   hoje; nome que coincide só em parte, ou ausente, não se copia até alguém confirmar. Leito não reconhecido = ler na
   mão.
   **Inventário.** Listar os leitos pelas evoluções. Conferir que cada leito tem folha de controle, prescrição e lab.
   Leito sem lab do dia: dizer no chat. Número de leito divergente entre folha e prescrição: dizer no chat.
2. **Laboratório.** Skill `buscar-exames`. `leito.laboratorio` = as linhas do painel, como estão. Ficha:
   `uv run plantao serie-72h $P/trabalho/painel-exames.json --json` monta `ficha.lab_titulo` e `ficha.lab` (série de
   72 h, com eletrólitos).
3. **Folhas de controle.** Transcrever as 12 aferições (07 h a 05 h) **com a hora** (`{"07": 146, "09": 126, …}`).
   **Janela 24 h é o padrão**, e o motor confere pelas horas (faltou o diurno = ALERTA). Balanço: transcrever as
   CÉLULAS, também com a hora. Nunca completar horário em branco.
4. **Prescrição.** Ler cada página; incorporar o manuscrito (riscado, "suspenso", "modificado"). Doses só como escritas.
   - A ficha leva TODOS os itens, um por linha, por sistema (pele, tópicos e sintomáticos também). Faltar item é erro
     grave.
   - O que é ACM ("a critério médico", a princípio suspenso) vai no bloco ACM; IBP vai em PROFILAXIA (TEV + LAMG).
   - Cada bomba da tabela das calculadoras (DVA, sedação, BNM) vai para `infusoes_continuas` com a diluição da
     prescrição (droga, ampolas, diluente): a dose por kg é do motor.
   - Peso: o Claude CAÇA no material, como os outros dados-chave (folha de controle, prescrição, evolução anterior,
     admissão, laudo de eco); nunca pede ao Dr. Não achou em lugar nenhum: o leito sai sem conta por kg e isso vai uma
     vez para o Conferir.
   - Pôr o plano da evolução anterior em `plano_anterior`: o motor alerta o que ele mandou suspender e continua
     prescrito, além de alergia × prescrição, TEV e duplicidade. Alerta de alergia vai para o chat na hora, antes de
     terminar os arquivos.
5. **JSON do plantão.** Montar `plantao.json` no contrato, com vitais (séries), células do balanço, laboratório,
   terapias, exame físico (copiado da evolução anterior), eventos 24 h, impressão, plano, até 3 alertas para o chat e o
   bloco `ficha` de cada leito (obrigatório): hipóteses em `hd` (na ficha imprime **HD:**), dispositivos, alergia,
   prescrição em infusões/terapias + por sistemas, 3 a 7 pendências (do plano das evoluções anteriores dele e das
   condutas que ele ditar), exames e laboratório de 72 h.
   - Em TNE, a linha DIETA leva a água pela sonda (volume e frequência, sem os horários).
   - ATB com `(I: dd/mm)`: o motor escreve o D (início = D0). Dia de UTI pela `admissao_uti` (admissão = D1).
   - Peso, débito em ml/kg/h, KDIGO pelo débito, ClCr, dose das bombas e VC alvo: o motor escreve.
   - Conferir antes de gerar: `uv run plantao validar $P/plantao.json`.
6. **Gerar.** `uv run plantao gerar $P/plantao.json --saida $P/saida`. Saem os dois Word com os PDF, `evolucoes.txt`,
   `mensagem.md` e as páginas em `$P/saida/paginas/`.

   | Código | O que houve | O que fazer |
   |---|---|---|
   | 0 | Conferida | Olhar TODAS as páginas de `paginas/` antes de mandar. |
   | 2 | Recusada: o JSON não passou, ou a ficha não pôde ser medida | Corrigir o que a mensagem diz e gerar de novo. Erro de digitação no comando também sai com 2. |
   | 3 | Um leito não coube em 1 folha | Encurtar pendências e exames desse leito; nunca tirar item da prescrição. |
   | 4 | Reprovada na conferência | Corrigir e gerar de novo. |

   Saída diferente de 0 = não entregar.
7. **Planilha dos exames.** `uv run plantao planilha-exames <painel> --saida <arquivo>.xlsx` (ver `buscar-exames`): vai
   junto com a entrega.
8. **Responder no chat.** Partir do `mensagem.md` (o que saiu, alertas, Conferir por leito, conduta com metas
   numéricas). Mandar os `.docx` e o `.pdf` da ficha. Conferir curto: só o que depende dele, no máximo 5 itens por
   leito; o código não corta a lista, quem corta é o Claude.
9. **Subir a entrega** para o OneDrive: skill `arquivos-do-plantao-onedrive`.

Correção de entrega: a versão anterior vai para `$P/saida/historico/` e o comando mostra o que mudou por leito. Mudar só
o que ele apontou. Na entrega, o arquivo refeito ganha o sufixo `-v2`, `-v3`.

## Regras

- O médico não roda comando: o Claude executa tudo.
- Nada de `(revisar)` dentro do bloco colável. Dúvida vai para o Conferir.
- Exame físico: copiar o da evolução anterior; só tirar o que ficou falso (ex.: droga suspensa).
- Plano: verbo de comando, contingência ("se X, Y"), meta numérica, profilaxias. Raso = refazer.
- Banco SASI: fora do fluxo padrão, só se ele pedir (skill `gravar-no-sasi`).
