---
name: escrever-admissao-uti
description: Use quando o Dr. Nicolas pedir nota de admissão, "admitir o leito" ou primeiro dia de UTI, ou mandar material de paciente recém-chegado (relatório do PS, ficha de transferência, histórico admissional de enfermagem, prescrição de entrada), mesmo sem dizer "admissão".
---

# Escrever a admissão da UTI

Nota do primeiro dia de UTI, pronta para colar no prontuário. Tem de parecer escrita por ele: de intensivista para intensivista, densa e sem floreio.

O Claude preenche os campos. O Word (rótulos, unidades, marcas "- " e "=>", pontuação, negrito, cabeçalho) sai do banco e do modelo aprovado.

## Regras

1. **Zero alucinação.** Só entra dado com fonte legível ou ditado dele. Campo sem dado fica nulo: sai só o rótulo, e ele completa ao canetar. "[ ]", "não informado", "?" e reticências barram o `gerar`.
2. **Dose, via e posologia só com fonte.** O item pode entrar sem dose se o nome tiver fonte.
3. **Contradição se resolve com critério.** Perguntar só quando a resposta muda a nota e não há como decidir, como leito não identificado.
4. **Nada de explicação dentro da nota:** sem mecanismo, sem justificativa, sem comentário sobre a fonte.
5. **Estilo:** acentuação completa, CAPS só em sigla, vírgula decimal, sem setas.
6. **Ilegível fica nulo**, e a dúvida vai em `itens_para_conferir`.

## O que gravar

| Arquivo (`.<leito>.json`) | O que tem |
|---|---|
| `pacientes` | A linha do paciente, com `documentos: ["admissao"]` e `admitido_na_uti_em`. Só a nota: a ficha exigiria a prescrição lida |
| `admissoes` | Uma linha com os campos abaixo |
| `textos_da_admissao` | Problemas, exames e plano |
| `situacoes_da_alergia`, `alergias` | Como em qualquer leito |

Folha de controle, prescrição e laudos do leito também se leem, pelas skills deles. Se ele quiser a ficha junto: `documentos: ["admissao", "ficha"]`.

### Campos de `admissoes`

| Campo | Como preencher |
|---|---|
| `descritor` | Curto, só se relevante ("em pós-operatório imediato de …"). Sai depois da idade |
| `reinternacao` | Verdadeiro sai "1º dia de reinternação em UTI" |
| `chegada` | Retrato da chegada em 2 a 4 linhas, na voz dele: "Admito paciente em leito de UTI devido a …", "Chega do PS em ar ambiente, orientado, PA 126/87 mmHg …". Achado-chave, exame-âncora e conduta inicial. Não é a história |
| `historia` | HPMA: um parágrafo cronológico, de 6 a 10 linhas no máximo. Início, evolução, atendimento de origem com os sinais vitais e os exames de lá, indicação de UTI, chegada. Lacuna não se preenche |
| `antecedentes` | Linha única, em ordem de relevância. Tabagismo e etilismo só se forem fator de risco do quadro |
| `medicamentos_de_uso_domiciliar` | "Genérico (Marca) dose posologia", separados por ";". Anticoagulante e antiagregante primeiro |
| `alergias` | "Nega", ou os agentes separados por " \| ", com a reação |
| `iot`, `cvc`, `cateter_arterial`, `svd`, `sne_sng` | "Não." ou "Sim, detalhe (data).", só com fonte. Sem fonte, nulo |
| `powerpicc`, `outros_dispositivos` | Só saem quando preenchidos |
| `drogas_vasoativas`, `sedacao`, `npt`, `tne` | A mesma regra. Sem a prescrição, nulo: pode haver droga na bomba |
| `antibioticos` | "Sim, Ceftriaxona 2 g EV 1x/dia (I: dd/mm/aaaa)." Sem D: o banco escreve |
| `pas`, `pad`, `pam`, `fc`, `spo2`, `fr`, `dx`, `temperatura` | A **primeira** aferição na UTI, só o número. A PAM é a do monitor, mesmo que não bata com a fórmula. Aceita "≥ 38" |
| `suporte_de_o2` | "aa", "cateter 2 l/min", "VM FiO2 40% PEEP 8". Sai ao lado da SpO2 |
| `exame_geral` até `exame_das_extremidades` | O que ele ditou; sem ditado, o histórico admissional da enfermagem. Sem repetir os vitais |

**Vocabulário do exame dele:** "descorado 2+/4+, desidratado +/4, anictérico, acianótico, afebril"; "ECG 15, pupilas isocóricas, RFM+, sem déficits focais"; "RCR em 2T, BCNF, perfusão periférica preservada"; "MV+ bilateralmente, sem ruídos adventícios"; "abdome flácido, indolor à palpação, RHA+, DB negativo"; "panturrilhas livres, sem sinais de TVP". Normal só se a fonte disser normal. Glasgow só se anotado. Sedado: RASS e pupilas. Em VM: modo e parâmetros no respiratório.

### Linhas de `textos_da_admissao`

| `parte` | Como preencher |
|---|---|
| `problema` | `numero_do_tema`, `ordem` e `texto`. Específico, com o número que justifica UTI: "Urgência hipertensiva (PA 220/110 mmHg na origem)". Nunca diagnóstico nu |
| `subproblema` | O mesmo `numero_do_tema` do problema. Sai com "=>" |
| `exame` | `tema` é "Exame (dd/mm/aa hh:mm)"; `texto`, o resultado resumido. Só o que muda conduta. Um exame por `ordem`. ECG com os valores do aparelho; traçado por foto não se interpreta |
| `subexame` | A `ordem` do exame de cima em `numero_do_tema`, `tema` "Demais achados" |
| `plano` | `numero_do_tema`, `tema` sem dois-pontos, uma ação por `ordem`, sem "- " nem ";" |

No plano, `na_linha_do_tema` verdadeiro põe a ação na linha do tema ("5. Nutrição: Dieta geral."); falso, em tópico. Tema que é a frase inteira ("Fisioterapia respiratória e motora") vai em `tema`, com `texto` nulo.

**O plano é a parte que mais pesa.** Um tema por sistema, com os verbos dele: Solicito, Mantido, Inicio, Suspendo, Reduzo, Aguarda, Realizo, Vigilância de, Seguimento com, Pendente discutir com diarista.

1. Primeiro, a conduta que ele ditou, sem perder nada.
2. Depois, o que tem lastro no material: investigação pedida na origem ou no laudo; consequência direta de dado documentado (alergia, interação no uso domiciliar, dispositivo); contingência "se X, Y" para problema documentado.
3. Meta com número quando a fonte der ou for a usual do problema (PAM ≥ 65 mmHg no choque, SpO2 ≥ 92%). Sem meta defensável, nenhuma.
4. Último tema: "Profilaxias", na linha do tema: "TEV: …; LAMG: …; cabeceira 30º". Sem prescrição, "TEV: ; LAMG: ; cabeceira 30º".

## Casos especiais

| Caso | O que muda |
|---|---|
| Reinternação na UTI | `reinternacao` verdadeiro; o motivo e a internação anterior entram no problema 1 e nos antecedentes |
| Transferência de outra UTI | É o 1º dia nesta UTI; hospital, datas e motivo nos antecedentes |
| Pós-operatório imediato | Problema 1 é o procedimento com a intercorrência; cirurgia e data na história |
| Duas fontes em conflito | Vale a mais próxima da chegada à UTI. Se muda a conduta, vira alerta |

## Exemplo

```json
[{"leito": "02", "parte": "problema", "numero_do_tema": 1, "ordem": 1, "texto": "Abdome agudo obstrutivo", "fonte": "admissao"},
 {"leito": "02", "parte": "subproblema", "numero_do_tema": 1, "ordem": 1, "texto": "Suboclusão intestinal em paciente com cirurgia colorretal prévia", "fonte": "admissao"},
 {"leito": "02", "parte": "exame", "ordem": 1, "tema": "TC de abdome sem contraste (10/10/26)", "texto": "sugestiva de quadro suboclusivo, sem líquido livre.", "fonte": "laudo"},
 {"leito": "02", "parte": "subexame", "numero_do_tema": 1, "ordem": 1, "tema": "Demais achados", "texto": "cistos renais corticais bilaterais.", "fonte": "laudo"},
 {"leito": "02", "parte": "plano", "numero_do_tema": 1, "tema": "TGI", "ordem": 1, "texto": "Dieta zero e SNG aberta, com quantificação do débito", "fonte": "ditado"},
 {"leito": "02", "parte": "plano", "numero_do_tema": 1, "tema": "TGI", "ordem": 2, "texto": "Solicito parecer da Cirurgia Geral", "fonte": "ditado"},
 {"leito": "02", "parte": "plano", "numero_do_tema": 2, "tema": "Fisioterapia respiratória e motora", "ordem": 1, "fonte": "ditado"},
 {"leito": "02", "parte": "plano", "numero_do_tema": 3, "tema": "Profilaxias", "ordem": 1, "texto": "TEV: Enoxaparina 40 mg SC 1x/dia; LAMG: Pantoprazol 40 mg EV; cabeceira 45º", "na_linha_do_tema": true, "fonte": "prescricao"}]
```

## Entrega

Gerar e conferir por `skills/rodar-plantao/SKILL.md`. Sai `DD-MM-AA-utiN-admissao-leitoLL.docx`. Se passar de uma folha, tudo bem.

No chat, duas coisas: até 3 linhas de alerta, só o que muda conduta ou impediu preencher; e a **conduta destilada**, com ações, doses e metas que tenham fonte. A nota inteira só se ele pedir.
