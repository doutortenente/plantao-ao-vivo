---
name: ler-prescricao-e-bombas
description: Use quando houver prescrição médica de UTI para transcrever (eletrônica impressa, com ou sem anotação à mão, em PDF ou foto), diluição de droga em bomba de infusão, item ACM, SN ou suspenso, alergia escrita na prescrição, ou quando `plantao gerar` acusar item da prescrição, bomba, antibiótico ou fármaco.
---

# Ler a prescrição e as bombas

A ficha leva a prescrição **inteira**. Cada item que está no papel vira uma linha da leitura, inclusive pele, tópicos, sintomáticos e cuidados. Faltar item é erro grave. Dose por kg, dia de antibiótico e cruzamento com a alergia são do banco.

## Passo a passo

1. Imagens: `uv run plantao paginas <prescricao.pdf> <destino> --pagina N` (150 dpi). Dúvida: `--dpi 300 --recorte x0 y0 x1 y1`, em pontos (pixel da imagem de 150 dpi × 0,48).
2. Confirmar o paciente pelo nome e pelo atendimento da etiqueta. O leito da prescrição vai em `leito_na_prescricao`, mesmo se divergir.
3. Contar os itens do papel antes de transcrever. Conta cada item numerado e cada ordem dos quadros de procedimentos, com número ou sem (decúbito, dextro, insulina conforme dextro, cateter: ali cada bloco entre os traços é um item). Não contam a linha do diluente ("|---SORO…") nem a "Observação", que são do item de cima.
4. Gravar os itens em `prescricao.<leito>.json` e as bombas em `bombas_de_infusao.<leito>.json`.
5. Contar de novo: itens do papel = linhas de `prescricao` + linhas de `bombas_de_infusao`, só as de `fonte` `prescricao`. Dieta e água da sonda no mesmo item do papel viram duas linhas; itens de dieta escritos juntos numa linha contam cada um. Não fechou, falta item. O que ele ditou ou escreveu fora do papel tem outra `fonte` e fica fora da conta.
6. Alergia escrita na prescrição: `situacoes_da_alergia` (fonte `prescricao`) e, se houver, `alergias`. **Alergia a algo prescrito vai para o chat na hora.**

**O manuscrito na prescrição vale.** Riscado, "suspenso", "modificado", dose trocada à mão na folha da prescrição: transcrever como ficou. Risco na ficha-cola impressa é outra coisa: "Ficha anotada à mão", em `escrever-evolucao`. Dose ilegível é `?`, e a dúvida vai em `itens_para_conferir`. Dose, via e frequência só como escritas, nunca de memória.

## Um item (`prescricao`)

| Campo | O que pôr |
|---|---|
| `ordem` | A ordem do papel, de 1 em diante, sem repetir no leito |
| `nome` | O nome como está escrito, marca ou genérico. Sai em negrito |
| `complemento` | "(genérico) dose diluição via frequência". Sem os horários de administração ("10-16-22-04") |
| `farmacos` | O genérico, em minúsculas e pela grafia de `regras_em_sql/seeds/farmacos.csv` quando ele está lá. Associação: todos. É por aqui que o banco cruza alergia, duplicidade e TEV. Fármaco fora da tabela também se escreve |
| `rotulo` | Um dos códigos da tabela abaixo |
| `situacao` | `em_uso`, `se_necessario`, `acm` ou `suspenso` |
| `tipo` | Ver a tabela "Casos" |

Uma droga por linha. A mesma droga em duas doses pode ficar numa linha só.

**Rótulos** (`regras_em_sql/seeds/rotulos_da_prescricao.csv`)

| Código | O que entra |
|---|---|
| `atb`, `vm`, `o2`, `dieta`, `npt`, `trs` | Antibiótico, ventilação, oxigênio e VNI, dieta e água da sonda, parenteral, diálise |
| `neuro`, `cv`, `resp`, `tgi`, `renal`, `endocrino`, `hemato`, `analgesia` | Por sistema. Soro e reposição vão em `renal` |
| `profilaxia` | Só TEV e LAMG |
| `pele` | Pele e tópicos, inclusive os "se necessário" |
| `outros` | O que não cabe nos outros |
| `sn`, `acm`, `suspenso` | Pela situação |
| `dva`, `sedacao`, `bnm` | Só droga fora da tabela de bombas ou que não está em uso. Bomba em uso não entra aqui |

## Casos

| No papel | Como gravar |
|---|---|
| ACM, "a critério médico" | `situacao` `acm`, `rotulo` `acm`. É a princípio suspenso. Bomba ACM que corre na folha de controle está em uso: ver "Bombas" |
| SN, "se necessário", "se dor", "se febre" | `situacao` `se_necessario`, `rotulo` `sn`; na pele, `rotulo` `pele` |
| Suspenso, riscado | `situacao` `suspenso`, `rotulo` `suspenso` |
| Pantoprazol e outros protetores | `rotulo` `profilaxia` |
| Heparina para selo de cateter | `tipo` `heparina_de_selo`. Não é profilaxia de TEV |
| Meia, compressor pneumático | `tipo` `profilaxia_mecanica`, `rotulo` `profilaxia` |
| Glicemia capilar, dextro 6/6 h | `tipo` `afericao_de_glicemia` |
| Insulina "conforme dextro", glicose 50% se Dx < 70 | `tipo` `correcao_de_glicemia` |
| Insulina em horário fixo ou em bomba | `tipo` `medicamento`, `rotulo` `endocrino` |
| VM, VNI, cateter, macronebulização | `tipo` `suporte_ventilatorio`, `rotulo` `vm` ou `o2` |
| Diálise, SLED, CVVHDF | `tipo` `dialise`, `rotulo` `trs` |
| Decúbito, monitor, fisioterapia, colchão, acesso salinizado | `tipo` `cuidado` |
| Dieta por sonda | `tipo` `dieta`, `dieta_por_sonda` verdadeiro |
| Água pela sonda | Linha própria, `tipo` `agua_pela_sonda`, `rotulo` `dieta`, `dieta_por_sonda` verdadeiro, com volume e frequência |

Glicemia, escala de correção e cuidado não saem na ficha, mas entram na leitura: é o banco que decide o que imprimir.

**Droga que ele ditou ou escreveu hoje e que não está no papel.** Entra na ficha, com `fonte` `ditado` ou `anotacao` e `ordem` depois da última do papel.

| A droga | Como gravar |
|---|---|
| Fora de bomba | Linha em `prescricao`: `situacao` `em_uso`, `rotulo` do sistema, `complemento` só com o que ele disse |
| Em bomba, com a diluição dita | Linha em `bombas_de_infusao`. Sem vazão na folha, a ficha diz "sem vazão na folha" |
| Em bomba, sem a diluição | Linha em `prescricao`: `situacao` `em_uso`, `rotulo` `dva`, `sedacao` ou `bnm`, `complemento` "a iniciar", para a ficha não a mostrar como se já corresse |
| Suspensa por ele hoje | O item do papel passa a `suspenso`. Bomba que ainda tem vazão na folha continua em `bombas_de_infusao`, e a ordem vai no plano e nas pendências |

Dose, via, diluição ou vazão que ele não disse não se completam: uma linha em `itens_para_conferir` ("Vasopressina iniciada hoje: qual diluição e vazão?").

**Antibiótico.** No `complemento`, o início com o ano, "(I: dd/mm/aaaa)", e a mesma data em `inicio_do_antibiotico`. O D é do banco. Suspenso: "(D7 final, I: dd/mm/aaaa)", com o D que a fonte traz, também em `dia_final_do_antibiotico`. Início que nenhuma fonte diz: escrever sem a data e pôr em `itens_para_conferir`.

## Bombas (`bombas_de_infusao`)

**Em uso** é a bomba com vazão escrita na folha de controle, mesmo que a prescrição diga ACM, ou a prescrita sem ACM e sem suspensão. Entra aqui a bomba em uso cuja droga está em `regras_em_sql/seeds/drogas_em_bomba.csv`: noradrenalina, vasopressina, adrenalina, dobutamina, milrinone, nitroprussiato, nitroglicerina, dopamina, fentanil, midazolam, propofol, cetamina, dexmedetomidina, morfina, rocurônio. Ela **sai** de `prescricao`: nos dois lugares, `gerar` barra. Ficam em `prescricao` a outra droga em bomba e a bomba ACM ou suspensa sem vazão na folha.

| Campo | O que pôr |
|---|---|
| `droga` | O código da tabela |
| `nome_na_prescricao` | O texto do papel, com a marca e o "ACM", se houver |
| `ampolas` | Quantas foram prescritas |
| `diluente_ml` **ou** `volume_final_ml` | Um só. "+ 234 ml de SF" é diluente; "completar para 250 ml" é volume final; droga pura é `diluente_ml` "0" |
| `miligramas_por_ampola`, `mililitros_por_ampola` | Só se a apresentação for diferente da tabela. Nulo usa a tabela |

**Noradrenalina:** a conta é em base. "8 mg/4 ml (4 mg de base)" é ampola de 4 mg, a da tabela: deixar nulo. Gravar 8 dobra a dose.

- Ampola ou volume ilegível: `?`. O comando barra até resolver no recorte, porque dose com ampola suposta é dose inventada.
- Duas diluições da mesma droga: uma linha para cada. O banco avisa e não calcula a dose se a concentração mudar.
- Diluição só como a prescrição diz. A padrão do serviço não é fonte.
- A vazão que corre vem da folha de controle, em `vazoes_das_bombas`. A vazão escrita na prescrição não entra lá.

## Exemplo

Papel: item 1, dieta enteral 60 ml/h por SNE, com água 200 ml 6/6 h; item 2, noradrenalina 4 ampolas + SF 234 ml; item 3, pantoprazol 40 mg EV 1x/dia; item 4, creme de barreira se necessário.

```json
[{"leito": "02", "ordem": 1, "rotulo": "dieta", "nome": "Dieta enteral", "complemento": "60 ml/h SNE", "situacao": "em_uso", "tipo": "dieta", "dieta_por_sonda": true, "fonte": "prescricao", "pagina": 1},
 {"leito": "02", "ordem": 2, "rotulo": "dieta", "nome": "Água", "complemento": "200 ml 6/6 h", "situacao": "em_uso", "tipo": "agua_pela_sonda", "dieta_por_sonda": true, "fonte": "prescricao", "pagina": 1},
 {"leito": "02", "ordem": 3, "rotulo": "profilaxia", "nome": "Pantoprazol", "complemento": "40 mg EV 1x/dia", "farmacos": ["pantoprazol"], "situacao": "em_uso", "tipo": "medicamento", "fonte": "prescricao", "pagina": 1},
 {"leito": "02", "ordem": 4, "rotulo": "pele", "nome": "Creme de barreira", "situacao": "se_necessario", "tipo": "medicamento", "fonte": "prescricao", "pagina": 1}]
```
```json
[{"leito": "02", "droga": "noradrenalina", "nome_na_prescricao": "Noradrenalina 4 ampolas + SF 0,9% 234 ml", "ampolas": "4", "diluente_ml": "234", "fonte": "prescricao", "pagina": 1}]
```

Conferência: 4 itens no papel, 1 deles com dieta e água = 4 linhas de `prescricao` + 1 bomba.

## Erros comuns

| Pensamento | O que vale |
|---|---|
| "Creme e colírio não interessam na ficha" | Entram. Foi item desses que faltou no plantão de 21/11 |
| "Junto os três analgésicos numa linha" | Uma droga por linha |
| "Clexane em uso e Xarelto ACM: dois anticoagulantes" | ACM não está em uso. A `situacao` resolve |
| "Alergia: refere dipirona" vira "dipirona" | `como_escrita` guarda o "(refere)" |
| "Não sei a classe deste remédio" | Escrever o genérico em `farmacos` e seguir. O banco avisa |
