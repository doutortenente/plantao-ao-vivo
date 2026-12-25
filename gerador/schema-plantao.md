# Contrato do JSON do plantão (versão 2)

Um arquivo por plantão. É o que a leitura das fontes entrega e o que o motor (`gerador/motor/`) e o gerador
(`gerador/gerar_docx.py`) recebem. Exemplo completo: `gerador/exemplo/plantao-exemplo.json`.

- O contrato é o esquema `gerador/contrato/plantao.schema.json`. As tabelas abaixo saem dele: mudou o esquema, rode
  `python3 gerador/contrato.py --doc`.
- `gerador/validar.py` confere o JSON antes de gerar: primeiro a estrutura, depois o conteúdo. Erro para a geração;
  aviso vai para o "Conferir".
- O formato do texto que sai (ordem, formas, sinais) está em `docs/BRIEFING.md`.

## Regras gerais

- O JSON leva números crus (células, séries, datas). O motor soma, conta, numera e formata.
- `meta.contrato` é 2. Chave fora da tabela em `meta`, no leito, em `uso`, em `dispositivos` e em `fontes` é erro.
- Campo obrigatório sem fonte: lista vazia (`[]`) em `historia`, `antecedentes`, `muc` e `exames_complementares`.
  Campo opcional sem fonte: omitido.
- Ilegível: `"?"`, na célula, na data ou no texto. Vira aviso.
- Datas dos blocos fixos: `dd/mm/aa`. Em dispositivo retirado, o `inicio` pode ser `dd/mm`.
- Campo de linhas (`laboratorio`, `exame_fisico`, `evolucao`, `impressao`, `conduta`, `terapias`, `plano_anterior`,
  `outros_balanco`) aceita também um texto só, com quebras de linha.

## Campos

<!-- campos:início -->
### `meta`

| Campo | Forma | Obrigatório | O que é |
|---|---|---|---|
| `contrato` | 2 | sim | Versão deste contrato. |
| `unidade` | texto preenchido | sim | "UTI 2": título da evolução e nome do arquivo (uti2). |
| `data` | dd/mm/aaaa | sim | Data do plantão. Os dias de UTI e de antibiótico saem dela. |
| `turno` | "diurno" ou "noturno" | sim | Título da evolução e nome do arquivo. |
| `data_prescricao` | texto preenchido | sim | "dd/mm", no título PRESCRIÇÃO da ficha-cola. |
| `janela` | texto |  | Janela pedida. Padrão: "24 h". |
| `recorte` | texto |  | Recorte de turno pedido por ele ("noturno"). O título: docs/BRIEFING.md, parte 7. |
| `horas_balanco` | número de 1 a 24 |  | Horas que o balanço cobre. Sem o campo, o motor conta pelas células. |

### Cada leito (`leitos[]`)

| Campo | Forma | Obrigatório | O que é |
|---|---|---|---|
| `leito` | texto preenchido | sim | Número com dois dígitos: "07". |
| `nome` | texto preenchido | sim | Nome completo, em maiúsculas. |
| `iniciais` | texto |  | Iniciais do nome. |
| `idade_sexo` | texto preenchido | sim | "60M". |
| `admissao_uti` | texto preenchido |  | Dia da admissão na UTI, dd/mm/aaaa. O motor escreve o `dia_uti`. |
| `dia_uti` | texto preenchido |  | "D3 UTI". Obrigatório sem `admissao_uti`; com os dois, vale a conta. |
| `turno` | "diurno" ou "noturno" |  | Turno deste leito, quando é outro que o de `meta`. |
| `hd` | texto |  | Hipóteses diagnósticas na ficha-cola (rótulo HD:). Obrigatório aqui ou em `ficha.hd`. |
| `internacao` | texto preenchido |  | Frase da abertura ("re-internação em UTI"). Padrão: "internação em UTI". Com outro conector que "por quadro de", ele vai junto ("internação UTI devido quadro de"). |
| `problemas` | lista de textos | sim | Problemas da abertura, sem número: o motor numera. O primeiro item é um problema; linha que começa com "=>" é subitem do problema de cima. |
| `historia` | lista de textos | sim | Linhas da história com o rótulo da fonte ("HMA: …"). [] quando a fonte não traz. |
| `antecedentes` | lista de textos | sim | Linhas dos antecedentes com o rótulo da fonte ("AP: …"). [] quando a fonte não traz. |
| `muc` | lista de textos | sim | Linhas das medicações de uso domiciliar com o rótulo da fonte ("MUC: …"). [] quando a fonte não traz. |
| `alergia` | texto preenchido | sim | Só os agentes, sem rótulo. Paciente sem alergia: "Nega"; sem saber: "?". |
| `ordem_antecedentes` | lista de campos |  | Ordem desses blocos na evolução anterior, como o leitor devolve (`peso_kg` leva a altura). Sem o campo, a do docs/BRIEFING.md, parte 3. |
| `linhas_da_fonte` | lista de linhas |  | Linhas de peso, alergias e uso que a evolução anterior escreve em outra forma, como o leitor devolve. A linha sai igual enquanto os campos dela tiverem o mesmo valor. |
| `linhas_da_fonte[].linha` | texto preenchido | sim | A linha, com o rótulo da fonte: "ALERGIAS: Nega.". |
| `linhas_da_fonte[].campos` | objeto {campo: valor} | sim | O que a linha diz, nos campos do leito ou de `uso`: {"alergia": "Nega."}. |
| `peso_kg` | número |  | 30 a 250. Ilegível: "?". |
| `altura_cm` | número |  | 120 a 230. |
| `dispositivos` | lista de dispositivos | sim | Os cinco de base, mesmo ausentes, e os do paciente, na ordem do docs/BRIEFING.md, parte 4. Texto em vez de objeto: linha livre, sai como está. |
| `dispositivos[].nome` | texto preenchido | sim | Sem datas = ausente. |
| `dispositivos[].sitio` | texto preenchido |  | "VJID". |
| `dispositivos[].inicio` | dd/mm/aa, dd/mm ou "?" |  | Com início e sem fim = presente. dd/mm só no retirado. |
| `dispositivos[].fim` | dd/mm/aa ou "?" |  | Com fim = retirado. |
| `dispositivos[].troca` | objeto |  | O dispositivo que entrou no lugar. |
| `dispositivos[].troca.nome` | texto preenchido | sim | Nome do novo. |
| `dispositivos[].troca.data` | dd/mm/aa ou "?" | sim | Dia da troca. |
| `uso` | objeto | sim | Bloco Uso: só nome e datas. |
| `uso.dva` | lista de nomes | sim | Drogas vasoativas em uso. [] quando não há. |
| `uso.sedacao` | lista de nomes | sim | Sedativos em uso. [] quando não há. |
| `uso.antibioticos` | lista de antibióticos | sim | Antibióticos em uso: o motor conta o D. [] quando não há. |
| `uso.antibioticos[].nome` | texto preenchido | sim | Só o nome. |
| `uso.antibioticos[].inicio` | dd/mm/aa ou "?" | sim | Primeiro dia. |
| `uso.antibioticos_previos` | lista de antibióticos |  | Cursos encerrados. |
| `uso.antibioticos_previos[].nome` | texto preenchido | sim | Só o nome. |
| `uso.antibioticos_previos[].inicio` | dd/mm/aa ou "?" | sim | Primeiro dia. |
| `uso.antibioticos_previos[].fim` | dd/mm/aa ou "?" | sim | Último dia. Curso de um dia: igual ao início. |
| `uso.npt` | true ou false | sim | Nutrição parenteral. |
| `uso.tne` | true ou false | sim | Terapia nutricional enteral. |
| `uso.hemocomponentes` | lista de hemocomponentes |  | Transfusões. |
| `uso.hemocomponentes[].item` | texto preenchido | sim | Quantidade e sigla: "02CH". |
| `uso.hemocomponentes[].data` | dd/mm/aa ou "?" | sim | Dia da transfusão. |
| `exames_complementares` | lista de textos | sim | Linhas prontas, na forma do docs/BRIEFING.md, parte 6. [] quando não há. |
| `fontes` | objeto | sim | De que documento, dia e hora veio cada bloco. |
| `fontes.blocos_fixos` | objeto | sim | Problemas, história, antecedentes, dispositivos, uso e exames complementares. |
| `fontes.blocos_fixos.documento` | "evolução" ou "admissão" | sim | Documento anterior de onde os blocos vieram. |
| `fontes.blocos_fixos.data` | dd/mm/aa ou "?" | sim | Data desse documento. |
| `fontes.vitais` | objeto |  | Folha de controle. |
| `fontes.vitais.documento` | texto preenchido | sim | Nome do documento. |
| `fontes.vitais.data` | dd/mm/aa ou "?" | sim | Data do documento. |
| `fontes.vitais.hora` | hh:mm ou "?" |  | Hora da leitura ou da impressão. |
| `fontes.laboratorio` | objeto |  | Laudos ou Banco de Resultados. |
| `fontes.laboratorio.documento` | texto preenchido | sim | Nome do documento. |
| `fontes.laboratorio.data` | dd/mm/aa ou "?" | sim | Data do documento. |
| `fontes.laboratorio.hora` | hh:mm ou "?" |  | Hora da leitura ou da impressão. |
| `fontes.prescricao` | objeto |  | Prescrição lida. |
| `fontes.prescricao.documento` | texto preenchido | sim | Nome do documento. |
| `fontes.prescricao.data` | dd/mm/aa ou "?" | sim | Data do documento. |
| `fontes.prescricao.hora` | hh:mm ou "?" |  | Hora da leitura ou da impressão. |
| `janela` | texto |  | Janela deste leito, quando é outra que a de `meta`. |
| `recorte` | texto |  | Como em `meta`, só para este leito. |
| `horas_balanco` | número de 1 a 24 |  | Como em `meta`, só para este leito. |
| `vitais` | objeto {sinal: série} |  | Só estes oito sinais. Outra medida da folha: `outros_balanco`. |
| `vitais.PAS` | série por hora |  | Pressão sistólica, mmHg. |
| `vitais.PAD` | série por hora |  | Pressão diastólica, mmHg. |
| `vitais.PAM` | série por hora |  | Pressão média, mmHg. |
| `vitais.FC` | série por hora |  | Frequência cardíaca, bpm. |
| `vitais.FR` | série por hora |  | Frequência respiratória, rpm. |
| `vitais.SpO2` | série por hora |  | Saturação, %. |
| `vitais.TAX` | série por hora |  | Temperatura axilar, ºC. |
| `vitais.Dx` | série por hora |  | Glicemia capilar, mg/dl. |
| `sup_o2` | texto |  | Só o suporte atual com os parâmetros, sem história (`docs/BRIEFING.md`, parte 7). |
| `dieta` | texto |  | Tipo, via e vazão. |
| `evacuacao` | texto |  | Texto da folha. |
| `ganhos` | lista de itens do balanço |  | Entradas do balanço. |
| `ganhos[].nome` | texto preenchido | sim | Nome da folha, com uma palavra do dicionário do motor (seção Balanço). |
| `ganhos[].serie` | série por hora |  | Volume por hora. |
| `ganhos[].ml` | número ou texto |  | Volume total, quando a folha não dá por hora. |
| `perdas` | lista de itens do balanço |  | Saídas do balanço, com o nome da folha. |
| `perdas[].nome` | texto preenchido | sim | Nome da folha, com uma palavra do dicionário do motor (seção Balanço). |
| `perdas[].serie` | série por hora |  | Volume por hora. |
| `perdas[].ml` | número ou texto |  | Volume total, quando a folha não dá por hora. |
| `conferencia_enfermagem` | objeto {total: número} |  | Rodapé da folha (`ganhos`, `perdas`, `diurese`, `bh`): só confere. |
| `outros_balanco` | lista de textos |  | Linhas livres entre as perdas e o BH. |
| `infusoes_continuas` | lista de bombas |  | Droga vasoativa, sedação e bloqueador em bomba. |
| `infusoes_continuas[].droga` | texto preenchido | sim | Genérico ou marca, da tabela do motor (seção Bombas). |
| `infusoes_continuas[].ampolas` | número |  | Obrigatório: 0,1 a 50. |
| `infusoes_continuas[].diluente_ml` | número |  | Volume do diluente. Obrigatório este ou o `volume_final_ml`. |
| `infusoes_continuas[].volume_final_ml` | número |  | Volume da bolsa pronta; 0 = puro. |
| `infusoes_continuas[].ml_h` | número ou série por hora |  | Vazão. Sem o campo, vale a série do balanço com o nome da droga. |
| `infusoes_continuas[].mg_por_ampola` | número |  | Apresentação diferente da tabela. |
| `infusoes_continuas[].ml_por_ampola` | número |  | Apresentação diferente da tabela. |
| `laboratorio` | lista de textos |  | Linhas do leitor de exames, como vêm. |
| `exame_fisico` | lista de textos |  | Linhas do exame da evolução anterior, com os rótulos dela. |
| `evolucao` | lista de textos |  | Eventos do período. |
| `impressao` | lista de textos |  | Um item por problema, sem número (o motor numera), na forma do docs/BRIEFING.md, parte 11. "=>" é subitem. |
| `conduta` | lista de textos |  | Plano por sistema, na forma do docs/BRIEFING.md, parte 12. |
| `terapias` | lista de textos |  | Prescrição por sistema, para as checagens de segurança e o D do antibiótico. Fica fora da evolução. |
| `plano_anterior` | lista de textos |  | Plano da evolução anterior: o motor alerta droga suspensa ali e ainda prescrita. |
| `avisos` | lista de textos |  | Dúvidas de leitura: vão para o Conferir. |
| `alertas` | lista de textos |  | Até 3 frases curtas para o chat. |
| `prescricao_lida` | objeto {sistema: linhas} |  | O que a página de extração leu da prescrição, para montar a ficha-cola. |
| `ficha` | objeto | sim | Bloco da ficha-cola (tabela própria em gerador/schema-plantao.md). |

### Bloco da ficha-cola (`leitos[].ficha`)

| Campo | Forma | Obrigatório | O que é |
|---|---|---|---|
| `infusoes` | lista de ["RÓTULO", ["item", …]] | sim | INFUSÕES E TERAPIAS: ATB, VM ou O2, DIETA ou NPT, TRS. As linhas DVA, SEDAÇÃO e BNM saem de `infusoes_continuas`. |
| `sistemas` | lista de ["RÓTULO", ["item", …]] | sim | POR SISTEMAS: a prescrição inteira, um item por linha. ACM e SUSPENSOS têm bloco próprio. |
| `vigiar` | lista de textos | sim | PENDÊNCIAS, uma linha cada (docs/formato-entrega.md, Coluna 3). |
| `lab` | lista de textos | sim | Série de 72 h (`gerador/labs_72h.py`). |
| `lab_titulo` | texto |  | Título do laboratório, com as datas da série. |
| `exames` | lista de textos |  | Exame relevante em uma linha. |
| `hd` | texto |  | Texto mais curto que o `hd` do leito. |
| `disp` | texto |  | Texto mais curto que os dispositivos presentes do leito. |
| `alergia` | texto |  | Igual à `alergia` do leito. |
| `janela_controles` | texto |  | Título de CONTROLES. Padrão: a data e a janela do leito. |
| `janela_balanco` | texto |  | Título de BALANÇO. Padrão: a janela do balanço. |
| `lado_direito` | lista de textos |  | Blocos que vão para a coluna 3. Padrão: ACM e SUSPENSOS. |
| `denso` | true ou false |  | Menos espaço entre as linhas. Padrão: o ajuste decide. |
<!-- campos:fim -->

## Proveniência

Cada dado leva de onde e de quando veio:

| Dado | Onde fica a origem |
|---|---|
| Sinais vitais, balanço e bombas | a hora da folha, na chave da série |
| Gasometria | o tipo, a data e a hora da coleta, no rótulo da linha (`docs/BRIEFING.md`, parte 8) |
| Laboratório | a série por coleta (`docs/BRIEFING.md`, parte 8) |
| Dispositivo, antibiótico, hemocomponente | as datas do objeto |
| Exame complementar | a data entre parênteses, na linha |
| Cada bloco | `fontes`: documento, data e hora |

`fontes.blocos_fixos` diz de que documento vieram problemas, história, antecedentes, dispositivos, uso e exames
complementares: a evolução anterior ou a nota de admissão. `gerador/evolucao_anterior.py` lê os dois.

## Blocos fixos

Vêm da evolução anterior e passam para o dia só com o que mudou.

```jsonc
"problemas": ["Choque séptico de foco pulmonar", "=> Pneumonia comunitária grave", "LRA KDIGO I", "HAS"],
"historia": ["HMA: …"], "antecedentes": ["AP: HAS."], "muc": ["MUC: Losartana 50 mg 12/12 h."],
"alergia": "Dipirona", "peso_kg": 70, "altura_cm": 172,
"dispositivos": [
  {"nome": "IOT"},                                                      // sem datas = ausente
  {"nome": "CVC", "sitio": "VJID", "inicio": "01/01/26"},               // início sem fim = presente
  {"nome": "Cateter arterial", "sitio": "radial E", "inicio": "01/01/26"},
  {"nome": "SVD", "inicio": "28/12", "fim": "30/12/25"},                // fim = retirado
  {"nome": "SNE", "inicio": "30/12/25", "troca": {"nome": "SNG", "data": "01/01/26"}},
  "Outros - AVP em MSE (20G)"                                           // linha livre, sai como está
],
"uso": {
  "dva": ["Noradrenalina"], "sedacao": [],
  "antibioticos": [{"nome": "Tazocin", "inicio": "30/12/25"}],
  "antibioticos_previos": [{"nome": "Ceftriaxona", "inicio": "28/12/25", "fim": "30/12/25"}],
  "npt": false, "tne": true,
  "hemocomponentes": [{"item": "02CH", "data": "31/12/25"}]
},
"exames_complementares": ["- RX de tórax (30/12/25): consolidação em base direita.", "=> Demais achados: …"],
"fontes": {"blocos_fixos": {"documento": "evolução", "data": "31/12/25"}}
```

- `uso` leva só o nome. A dose do antibiótico vai em `conduta`; a da droga em bomba sai de `infusoes_continuas`.
- Peso, altura e alergia moram só nos campos deles: dentro de `historia`, `antecedentes` ou `muc` é erro.
- `uso.dva`, `uso.sedacao` e `infusoes_continuas` andam juntas; `uso.antibioticos` e a linha ATB da ficha também.
- Sigla a uma letra da grafia certa (KDIGO, APACHE, NIHSS, RIFLE) é erro.
- O texto que sai desses blocos: `docs/BRIEFING.md`, partes 2 a 6.

## Séries por hora e janela

`{"07": 146, "09": [120, 118], "11": "?"}`: a chave é a hora da folha (07, 09 … 23, 01, 03, 05); duas leituras na
mesma hora viram lista. Com a hora, o motor confere a janela, conta as horas do débito urinário e escreve o título do
bloco (`docs/BRIEFING.md`, parte 7).

- Lista sem hora (`[146, 126]`): vale para as contas; a janela fica sem conferir, com aviso.
- Só o resumo: `{"max": 94, "min": 71, "flag": 2}`, ou `"flag": {"> 100": 2}` quando o sinal tem dois limiares.
- Recorte de turno (`meta.recorte`, ou `janela` do leito): só quando ele pede.

## Balanço

`ganhos` e `perdas`: o nome da folha e a série (ou `ml`). O motor soma as células; `conferencia_enfermagem` leva o
rodapé da folha e só confere.

- O nome precisa de uma palavra do dicionário `CANON` do motor (dieta, soro, EV, diluição, NPT, CH, hemácias, plaquetas,
  ingesta, reposição, sedação, bicarbonato, glicose, ATB… / diurese, SVD, SNG, SOG, resíduo, dreno, hemovac, colostomia,
  ileostomia, evacuação, UF, CVVHDF, diálise…). Nome fora dele é erro: ficaria fora da conta.
- A perda na evolução: `docs/BRIEFING.md`, parte 7. Na grade da ficha-cola: `docs/formato-entrega.md`, Coluna 1.
- `dieta`, `sup_o2` e `outros_balanco` são texto livre e saem inteiros na evolução, fora da grade.

## Peso

`peso_kg` e `altura_cm` são dois números do leito, os dois opcionais. Com eles, o motor calcula
(`gerador/motor/peso.py`) o débito urinário e o KDIGO pelo débito, a dose por kg das bombas, o ClCr (com a linha `CR:` de
`laboratorio`) e, em VM, o peso predito e o VC alvo da ficha-cola. Onde cada um sai na evolução: `docs/BRIEFING.md`,
partes 3, 7 e 8.

Sem o peso, ou com `"?"`, essas contas ficam de fora. Quando o débito e o KDIGO ficam sem conta mesmo com o peso:
`docs/BRIEFING.md`, parte 7.

## Bombas (`infusoes_continuas`)

Uma entrada por droga em bomba da tabela do motor (`gerador/motor/bic.py`): noradrenalina, vasopressina, adrenalina,
dobutamina, milrinone, nitroprussiato, nitroglicerina, dopamina, fentanil, midazolam, propofol, cetamina,
dexmedetomidina, morfina e rocurônio, pelo genérico ou pela marca. Outra droga vai à mão em
`ficha.infusoes`, no rótulo dela (DVA, SEDAÇÃO ou BNM).

```jsonc
"infusoes_continuas": [
  {"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234},                                 // vazão: série do balanço
  {"droga": "Dormonid", "ampolas": 3, "diluente_ml": 120, "ml_h": {"07": 4, "19": 6}}]    // vazão: `ml_h`
```

- A diluição é a da prescrição: `diluente_ml` (o motor soma o volume das ampolas) ou `volume_final_ml` (0 = puro), um dos
  dois. Apresentação diferente da tabela: `mg_por_ampola`, `ml_por_ampola`.
- A vazão é `ml_h` (número ou série por hora) ou, sem ele, a série do balanço com o nome da droga (célula = ml/h).
- A linha que sai na evolução: `docs/BRIEFING.md`, parte 7.
- Na ficha-cola, as linhas DVA, SEDAÇÃO e BNM saem do motor (`docs/formato-entrega.md`, Coluna 2).
- A bomba repetida à mão é erro: a droga nas linhas DVA, SEDAÇÃO e BNM de `ficha.infusoes` ou em `outros_balanco`, e o
  item dela com vazão, dose por tempo ou "BIC" em `ficha.sistemas`. Item ACM, SOS ou "sem uso" pode; em `ficha.sistemas`,
  a dose avulsa da mesma droga e o item que só a cita ("Hidrocortisona … se noradrenalina >= 0,25 mcg/kg/min") também.
- Droga da tabela em `ganhos` sem a entrada aqui vira aviso.

## Dias de UTI e de antibiótico

O motor conta os dois pela data do plantão, de `admissao_uti` e do `inicio` (`docs/BRIEFING.md`, partes 2 e 5).

- Em `uso`, basta o `inicio`. Nos textos (`terapias`, `conduta`, `evolucao`, `impressao`, ficha), escreva
  `(I: 30/12)` ou `(D?, I: 30/12)`: o motor põe o D. D escrito que diverge da conta é corrigido, com aviso.
- Trecho que diz "suspenso" fica com o D que tem.
- Data que não dá conta (início depois do plantão, mais de 60 dias sem o ano) fica como está, com aviso.

## Checagens de segurança

Rodam no motor (`gerador/motor/checagens.py`) e saem como `ALERTA:` no topo do "Conferir": alergia × prescrição pela
classe da droga, falta de profilaxia de TEV sem motivo no plano, duplicidade (IBP, anticoagulante, a mesma droga em
dois itens) e droga suspensa em `plano_anterior` que continua prescrita. Droga nova entra no dicionário `DROGAS`.

## Bloco `ficha` (ficha-cola)

Um por leito. O que vai em cada bloco e como a ficha imprime: `docs/formato-entrega.md`. O cabeçalho sai do leito (dia
de UTI, idade, sexo, peso, altura, `hd`, alergia) e a linha `Disp.` sai dos dispositivos presentes; `ficha.hd` e
`ficha.disp` servem para um texto mais curto.

```jsonc
"ficha": {
  "infusoes": [["ATB", ["Meronem (meropenem) 1 g EV 8/8 h (D3, I: 09/10)"]],
               ["VM", ["PCV  ·  PEEP 8  ·  FiO2 40%"]],
               ["DIETA", ["Fresubin HP Energy 60 ml/h SNE  ·  Água 200 ml 6/6 h"]]],
  "sistemas": [["NEURO", ["…"]], ["CV", ["…"]], ["RESP", ["…"]], ["TGI", ["…"]], ["RENAL", ["…"]],
               ["ENDÓCRINO", ["…"]], ["ANALGESIA", ["…"]], ["PROFILAXIA", ["…"]], ["SN", ["…"]],
               ["ACM", ["…"]], ["SUSPENSOS", ["…"]]],
  "vigiar": ["ação concreta, uma linha"],
  "exames": ["exame relevante, uma linha"],
  "lab_titulo": "LABORATÓRIO 09/10 => 10/10 => 11/10",
  "lab": ["Hb 7,8 => 7,3 | Plaq 98 => 110 mil", "Ur 140 => 129 => 100 | Cr 1,6 => 1,4", "**K 3,9 => 3,3**"]
}
```

- Item da prescrição: `Nome (genérico) dose via frequência`. `**…**` marca alerta (dose divergente, valor crítico).
- `lab` e `lab_titulo` saem de `gerador/labs_72h.py --json`. O valor atual de cada série tem de estar em `laboratorio`.
