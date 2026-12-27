---
name: rodar-plantao
description: Use quando o Dr. Nicolas mandar material de plantão de UTI (folhas de controle, prescrições, evoluções anteriores, laudos) ou disser "novo plantão", "manda bala", "roda o plantão"; quando ele pedir para corrigir ou refazer uma entrega; ou quando `plantao gerar` sair com código 2, 3 ou 4.
---

# Rodar o plantão

O Claude lê o papel e grava o que está escrito. O banco soma, calcula, aplica as regras e escreve os documentos. Número que o Claude calculou não entra em lugar nenhum: nem na leitura, nem na mensagem.

O médico não roda comando. Ele manda o material e recebe os arquivos.

**Antes:** `CLAUDE.md`, `docs/BRIEFING.md` e `docs/formato-entrega.md`.

## Pastas

| Nome aqui | O que é |
|---|---|
| `P` | Pasta do plantão: `~/plantao-ao-vivo-dados/plantoes/<plantão>/`. Tem `inputs/` (material dele) e `leitura/` (o que o Claude leu). Fica fora do repositório. |
| `S` | Pasta de saída: `~/plantao-ao-vivo-dados/saidas/<AAAA-MM-DD-utiN-turno>/`, a que `gerar` usa quando não se passa `--saida`. |

Os comandos rodam na raiz do repositório, com `uv run plantao …`. O aviso de `UV_NATIVE_TLS` não é erro.

## Passo a passo

Copiar e marcar:

```
- [ ] 1. Material baixado para P/inputs/ e entregas antigas para S/
- [ ] 2. formulario, plantao.json e arquivos_da_entrada.json
- [ ] 3. Leitura, um leitor por leito
- [ ] 4. Segunda leitura às cegas das folhas de controle
- [ ] 5. Laudos buscados e lidos
- [ ] 6. conferir-leitura: 0 erros
- [ ] 7. gerar: código 0
- [ ] 8. Avisos que não dependem do médico resolvidos
- [ ] 9. Todas as páginas olhadas
- [ ] 10. Arquivos e mensagem enviados
- [ ] 11. registrar-entrega
- [ ] 12. Arquivos novos no OneDrive
```

1. **Baixar.** SUB-SKILL OBRIGATÓRIA: `skills/trocar-arquivos-com-onedrive/SKILL.md`. O material vai para `P/inputs/`. O que já existe em `outputs/` do plantão no OneDrive vai para `S`, sem trocar arquivo que já esteja lá: é por essa pasta que `gerar` conta a versão (`-v2`, `-v3`).

2. **Formulário e inventário.** `uv run plantao formulario P` grava em `P/leitura/formularios/` o formato de cada arquivo da leitura, com a instrução de cada campo. Depois, escrever:
   - `P/leitura/plantao.json`, uma linha só. `exames_ate` é a hora real do plantão: exame colhido depois disso só sai na planilha. `consulta_de_exames_em` é a hora, de Brasília, em que os exames foram buscados.
   - `P/leitura/arquivos_da_entrada.json`, uma linha por arquivo de `inputs/`, com o tipo. Arquivo repetido é `copia`. Os de `inputs/laudos/` não precisam de linha.

3. **Ler.** Um leitor (agente) por leito; sem agentes, um leito por vez. Cada leitor grava os arquivos dele com o leito no nome: `sinais_vitais.02.json`, `prescricao.02.json`. Assim ninguém escreve por cima de ninguém, e o comando junta as partes. Cada um recebe o caminho de `P`, o leito, as páginas dele e as skills da tabela abaixo.

   | Material | Skill |
   |---|---|
   | Folha de controle (sinais vitais, balanço, vazões) | `skills/ler-folha-de-controle/SKILL.md` |
   | Prescrição, diluição das bombas, alergia | `skills/ler-prescricao-e-bombas/SKILL.md` |
   | Laudos | `skills/ler-exames-do-laboratorio/SKILL.md` |
   | Evolução anterior, anotações, ditado → textos e quadros da ficha | `skills/escrever-evolucao/SKILL.md` |
   | Paciente recém-chegado | `skills/escrever-admissao-uti/SKILL.md` |

   `pacientes.<leito>.json` tem uma linha só, com o que saiu de todas as fontes: de onde vem cada campo está na seção "O paciente". Alergia contra prescrição ou outro achado de risco imediato vai para o chat na hora, sem esperar os arquivos.

4. **Segunda leitura.** Outro agente transcreve de novo as folhas de controle sem ver a primeira leitura. Como comparar e decidir está em `ler-folha-de-controle`.

5. **Laudos.** `uv run plantao buscar-laudos P`, depois ler os que ele listar. Vem depois da leitura da folha porque o comando exige `plantao`, `pacientes` e `sinais_vitais` válidos. Sem credencial, a skill dos exames tem o outro caminho.

6. **Conferir.** `uv run plantao conferir-leitura P` até responder `0 erros`. Cada erro diz o arquivo, a linha e o campo.

7. **Gerar.** `uv run plantao gerar P`. Ele carrega a leitura no banco, calcula, grava os documentos em `S` e os confere.

   | Código | O que houve | O que fazer |
   |---|---|---|
   | 0 | Conferido | Seguir |
   | 2 | Barrado; nada foi gravado | Ler a mensagem e corrigir a leitura no papel, ou o que faltar |
   | 3 | Um leito não coube em 1 folha | Encurtar as pendências e os exames de imagem desse leito e gerar de novo. Item da prescrição nunca sai |
   | 4 | Fonte, tamanho, cor ou fundo fora do aprovado | Defeito em `modelos_word/` ou no código, não na leitura: corrigir lá e gerar de novo |

   Com 3 ou 4 os arquivos são gravados, mas não se entregam. A rodada seguinte sai com `-v2`, e é ela que vai.

8. **Resolver os avisos.** `gerar` imprime no fim os avisos que são do Claude (`L02 leito_diverge: …`). A tabela está mais abaixo. Voltar ao papel, corrigir a leitura, gerar de novo.

9. **Olhar.** Abrir todos os PNG da última rodada em `S/conferencia/`, não uma amostra. Na ficha, uma folha por leito.

10. **Entregar.** Mandar os `.docx`, o `.pdf` da ficha e a planilha da última rodada. O texto do chat parte de `S/conferencia/mensagem.md` (ou `mensagem-vN.md`): alertas, Conferir e conduta já vêm prontos. Não acrescentar nota de processo.

11. **Registrar.** `uv run plantao registrar-entrega P`, só depois de mandar. É o que faz o alerta já dado não se repetir e a próxima rodada dizer o que mudou. Se a leitura foi carregada de novo depois do último `gerar` (inclusive por `buscar-laudos`), ele pede outro `gerar`.

12. **Subir** para `outputs/` do plantão só os arquivos da rodada entregue, e a `leitura/`, pela skill do OneDrive.

## O paciente (`pacientes.<leito>.json`)

| Campo | De onde sai |
|---|---|
| `leito` | O da evolução. É o que sai nos documentos |
| `leito_na_folha`, `leito_na_prescricao`, `leito_na_evolucao_anterior` | Cada um como está na sua fonte, mesmo se divergirem |
| `numero_de_atendimento`, `prontuario`, `nome` | Etiqueta da folha ou da prescrição. É o atendimento que junta os exames do paciente entre plantões |
| `internado_em`, `admitido_na_uti_em` | Etiqueta ("Data Int.") e evolução. O dia de UTI é o banco que conta |
| `peso_kg`, `altura_cm` | Procurar na folha, na prescrição, na evolução, na admissão e no eco. Não pedir ao médico. Não achou: deixar nulo e pôr uma linha em `itens_para_conferir` |
| `suporte_de_o2`, `tipo_de_suporte`, `dieta`, `evacuacao` | Folha de controle e prescrição |
| `justificativa_sem_tev` | Só se o plano ou a prescrição disserem por que não há profilaxia de TEV |
| `documentos` | `["evolucao", "ficha"]` (padrão); recém-chegado só com nota, `["admissao"]` |

## Banco: nuvem ou arquivo local

O padrão é a nuvem (MotherDuck), que guarda os exames dos plantões anteriores. Ela pede `MOTHERDUCK_TOKEN` no ambiente. Sem ele, o comando para com código 2 e diz isso.

- Com o conector MotherDuck ligado: pegar o token curto (`get_short_lived_token`) e passá-lo só na variável de ambiente do comando. Nunca em arquivo, registro ou mensagem.
- Sem conector, ou se a rede recusar: `--alvo local` em **todos** os comandos do plantão (`buscar-laudos`, `gerar`, `registrar-entrega`). O arquivo local só conhece os plantões carregados nele, então a série de exames pode sair mais curta: dizer isso em uma linha no chat.
- Prova e teste: sempre `--alvo local`, com `ARQUIVO_DO_BANCO` e `--saida` próprios.

## Avisos que o Claude resolve

| Aviso | O que fazer |
|---|---|
| `leito_diverge` | Conferir nome e atendimento nas três fontes. Mesmo paciente: está certo assim |
| `entrada_sem_tipo` | Classificar o arquivo em `arquivos_da_entrada.json` |
| `entrada_faltando` | Conferir no OneDrive se o arquivo ficou para trás. Laudo lido direto do site é normal |
| `entrada_paginas_impares`, `entrada_pares_diferentes` | Achar o leito sem a frente ou o verso, ou a página repetida |
| `janela_com_falha` | Reler as horas citadas |
| `janela_sem_fim` | Folha escaneada antes do fim do turno: o título já sai com a janela real |
| `farmaco_fora_da_tabela` | Conferir a grafia do genérico. Se está certa, comparar à mão com a alergia do leito |
| `balanco_reclassificado`, `balanco_fora_do_dicionario` | Conferir no papel se a coluna é de ganho ou de perda |
| `balanco_sem_volume`, `rodape_ilegivel` | Reler em recorte de 300 dpi |
| `exame_com_unidade_diferente`, `exame_fora_da_tabela` | Conferir o código do exame e a unidade no laudo |
| `profilaxia_sem_tev_lamg` | Trocar o rótulo do item: profilaxia é só TEV e LAMG |
| `sonda_sem_agua` | Acrescentar o item `agua_pela_sonda`; se não há água prescrita, o `nome` dele é "sem água prescrita" |
| `impressao_com_seta`, `plano_sem_profilaxias`, `plano_com_menos_temas` | Reescrever, por `escrever-evolucao` |
| `pendencias_fora_de_3_a_7`, `alertas_demais` | Ajustar para 3 a 7 pendências e até 3 alertas |
| `clearance_dialise`, `clearance_cr_subindo`, `clearance_imc`, `pendencia_antiga` | Só informam. Vão ao chat se mudarem a conduta |

Aviso que depende do médico já está no Conferir da mensagem, no máximo 5 por leito. O que passou de 5 sai nessa mesma lista do `gerar`: resolver no papel o que der.

## Correção de uma entrega

Mexer só no que ele apontou, no JSON da leitura, e gerar de novo. O arquivo sai com versão nova, e a mensagem diz o que mudou.

## Erros comuns

| Tentação | O que vale |
|---|---|
| "O código 4 é detalhe de formato, mando assim" | Saída diferente de 0 não se entrega |
| "Conserto direto no Word" | O próximo `gerar` perde o conserto. Corrigir a leitura |
| "Tiro o item da pele para caber em 1 folha" | A prescrição sai inteira. Encurtar pendências e exames |
| "Escrevo em `P/outputs/`" | É a entrega dele, só leitura. `gerar` recusa |
| "Apago o `-v1` errado para reaproveitar o nome" | Arquivo refeito tem nome novo |
| "Somei de cabeça só para a mensagem" | Número da mensagem sai do banco |
