# Avisos do `gerar`

`gerar` imprime no fim os avisos que não foram para a mensagem, um por linha: `L02 leito_diverge: …`. Aviso da entrada não tem leito. "Passo 4" e "O paciente" são partes do [SKILL.md](../SKILL.md).

## Avisos que o Claude resolve

| Aviso | O que fazer |
|---|---|
| `folha_sem_segunda_leitura` | Fazer a segunda leitura desse leito. Sem ferramenta de agente, a linha do chat (passo 4) |
| `laudo_sem_segunda_leitura` | Fazer a segunda leitura desse laudo, por `ler-exames-do-laboratorio`. "Sem nenhuma linha na leitura": falta ler, ou falta o `identificador_do_laudo` nas linhas dele. Sem ferramenta de agente, a linha do chat (passo 4) |
| `laudo_fora_da_pasta` | Copiar o PDF para `inputs/laudos/` e gerar de novo: só ali o banco compara os valores com o texto do laudo |
| `impressao_diverge_do_balanco` | A Impressão cita diurese, débito ou BH (em ml ou em litros) diferente do calculado: reescrever a frase com o número do banco, ou sem número |
| `dose_citada_diverge` | A Impressão, o Plano ou a pendência cita, com a unidade da ficha, dose de bomba diferente da última da folha: reler a vazão, a diluição e o peso, e corrigir quem errou, o texto ou a leitura. Se a frase é um limite ou uma meta ("nora > 0,83 mcg/kg/min"), está certa assim |
| `dose_citada_sem_comparacao` | A frase cita uma droga em bomba e tem número que o banco não comparou: falta a unidade, a unidade é outra ou é ml/h, ou o número é de outra coisa. Ler a frase e comparar com a dose da folha que o aviso traz. Se é a dose e está certa, escrever com a unidade da ficha ("Noradrenalina 0,83 mcg/kg/min"), e o aviso some; se o número é de outra coisa (PAM, diurese), nada a fazer |
| `bomba_em_duas_colunas` | Ver na folha se são duas bombas correndo juntas ou troca de bolsa. Na troca, a hora escrita nas duas sai em dobro: levar ao Conferir dele, em `itens_para_conferir` |
| `historico_de_outro_atendimento` | Exames de outro atendimento ficaram fora da série. Faltam as datas: preencher `internado_em` e `admitido_na_uti_em`. São de antes da entrada: conferir a data; se está certa, nada a fazer |
| `glicemia_ilegivel_com_alerta` | Nada a fazer: um alerta do leito já cita a glicemia dessa hora |
| `glicemia_ilegivel_sem_alerta` | Reler em recorte de 300 dpi. Continua `?` e pode ser grave: escrever em `alertas_do_plantao`, com a hora ("glicemia das 21 h ilegível" ou "Dx ilegível às 21 h", com a crase), e avisar no chat na hora. Sem a hora, ou só com intervalo ou duração ("Dx a cada 2 h", "durante as 2 h"), ela continua no Conferir |
| `folha_sem_hora_do_escaneamento` | Preencher `folha_escaneada_em` do leito, como em `ler-folha-de-controle` |
| `vazao_depois_do_escaneamento` | Conferir a hora do escaneamento. Está certa: nada a fazer, a vazão adiantada fica fora |
| `prescricao_fora_da_ficha` | Conferir se cada item contado é mesmo cuidado, aferição ou correção de glicemia. Remédio com `tipo` errado some da ficha: corrigir o `tipo` |
| `leito_diverge` | Conferir nome e atendimento nas três fontes. Mesmo paciente: está certo assim |
| `paciente_sem_atendimento` | Procurar o número na etiqueta da folha, da prescrição ou da admissão. Se não existe, está certo assim |
| `paciente_com_outro_numero` | Conferir os números nos dois plantões. Mesma pessoa: corrigir a leitura que está errada e gerar de novo |
| `paciente_com_outro_nome` | Conferir o número e a grafia do nome nos dois plantões. Pessoas diferentes: corrigir o número antes de entregar |
| `entrada_sem_tipo` | Classificar o arquivo em `arquivos_da_entrada.json` |
| `entrada_faltando` | Conferir no OneDrive se o arquivo ficou para trás. Laudo lido direto do site é normal |
| `entrada_paginas_impares`, `entrada_pares_diferentes` | Achar o leito sem a frente ou o verso, ou a página repetida. Rodada de parte dos leitos: os `entrada_*` olham o material inteiro, então conferir só as páginas dos leitos lidos |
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

### Avisos do médico que o papel pode resolver

Vão ao Conferir da mensagem, no máximo 5 por leito, somados os itens que o leitor escreveu; `rodape_diverge` e `balanco_depois_do_escaneamento` têm lugar garantido. O que passou de 5 sai na lista do `gerar`. Antes de deixar qualquer um para ele:

| Aviso | O que olhar primeiro |
|---|---|
| `bomba_sem_diluicao`, `janela_sem_comeco` | Saem em Alertas. Procurar a diluição nas outras páginas da prescrição e pela marca; conferir se a folha do dia anterior ficou sem transcrever |
| `rodape_diverge` | Reler a coluna que não fecha. As células estão certas: fica assim, com a soma das células no documento |
| `vital_ilegivel`, `balanco_ilegivel`, `balanco_lado_ilegivel`, `diurese_ilegivel`, `bomba_vazao_ilegivel` | Recorte de 300 dpi, uma vez. O traço não decide: fica `?` |
| `vital_fora_da_faixa`, `balanco_fora_da_faixa`, `dose_em_bomba_alta` | O algarismo e a vírgula; na dose, também ampolas, volume, vazão e peso |
| `balanco_com_buraco`, `balanco_lado_vazio`, `diurese_zero` | Se ficou coluna, bloco de horas ou página sem transcrever |
| `balanco_depois_do_escaneamento` | Se `folha_escaneada_em` está em hora de Brasília |
| `bomba_sem_vazao`, `bomba_sem_peso`, `bomba_com_duas_diluicoes`, `vm_sem_altura` | A coluna da droga na folha; peso e altura nas fontes da tabela "O paciente"; se a segunda diluição está riscada |
| `alergia_diverge`, `alergia_sem_registro` | O campo de alergia de cada fonte. A divergência verdadeira fica para ele |
| `antibiotico_inicio_diverge`, `antibiotico_inicio_depois`, `antibiotico_ha_muito_tempo`, `uti_implausivel` | A data em cada fonte, dia e mês trocados, ano |
| `exame_nenhum`, `exame_sem_coleta_recente`, `site_sem_laudo`, `site_sem_pdf` | Buscar de novo; grafia do nome na etiqueta |
| `exame_fora_do_texto_do_laudo`, `exame_em_outra_escala`, `gaso_sem_hora` | O valor, a unidade e a hora no laudo |
| `duvida_no_texto` | O `?` que sobrou no texto: resolver no papel ou tirar a frase |
| `duvida_do_leitor` | Item do leitor que não coube nos 5: juntar os parecidos numa linha, ou resolver no papel |
