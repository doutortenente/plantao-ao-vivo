# Formato do texto clínico: evolução e admissão

Arquivo único do formato: ordem, linhas-padrão, sinais, limiares e o que entra. O texto é o que o Dr. Nicolas cola no
prontuário: só dado clínico, na voz dele, de intensivista para intensivista.

- O motor (`gerador/motor/`) escreve as linhas e faz toda a conta a partir do JSON do plantão. Campos do JSON:
  `gerador/schema-plantao.md`.
- Aparência do Word, nome dos arquivos e ficha-cola: `docs/formato-entrega.md`.
- Evolução inteira, como o motor escreve: `tests/golden/evolucao-exemplo.txt`.

## Sinais

Marcador entre `< >` é o que muda; `<A|B>` é escolha; o resto do padrão é literal. `<série>` é um valor ou a série dele
no tempo, `anterior => atual`. `...` no fim: mais itens iguais, com o mesmo separador.

| Sinal | Uso |
|---|---|
| `=>` | série no tempo, subitem do item de cima, contingência no plano, troca de dispositivo |
| `\|` | itens na mesma linha |
| `-` | máximo - mínimo, com um espaço de cada lado; período em datas |
| `[<N>x <limite>]` | quantas aferições passaram do limiar, no fim da linha do sinal vital |
| `/` | valores do Dx; itens da gasometria e de Outros |
| `+` | drogas no mesmo item do Uso |
| `//` | cursos de antibiótico prévio |
| `--` | cada droga em Infusões |

Subitem: três espaços antes do `=>`. Sigla em maiúsculas e com a grafia conferida (KDIGO). Decimal com vírgula, milhar
com ponto. Português com todos os acentos, também na linha curta. Maiúsculas: sigla, título e rótulo; a ênfase no meio da
frase fica em minúsculas. O `=>` vale só nos usos da tabela; na prosa, as ideias se ligam por vírgula ou ponto e vírgula.

## As doze partes

Todo leito tem as doze, nesta ordem. Linha sem fonte fica de fora; valor ilegível sai `?`. As partes 2 a 6 são os blocos
fixos: vêm da evolução anterior. As linhas-padrão delas são a forma do paciente novo e a de quando o valor muda: linha de
peso, de alergias ou do Uso em outra forma, que o leitor lê inteira numa linha só, sai como na anterior enquanto o valor
for o mesmo. Fonte entre parênteses, IMC e peso predito saem da linha do peso, que vai para a linha-padrão. Linha do Uso
que o leitor não lê vira aviso, e se passa para `uso` na mão.

### 1. Linha do paciente e título

```text
<LL> - <NOME>
EVOLUÇÃO <DIURNA|NOTURNA> UTI <n> <dd/mm/aa>
```

### 2. Abertura e problemas

```text
Paciente de <idade> anos, em <N>º dia de <internação em UTI> por quadro de:
Paciente de <idade> anos, em <N>º dia de <internação UTI devido quadro de>:
<n>. <problema>
   => <subitem>
```

- Dia da admissão = 1º dia. O motor conta.
- Outra internação muda a frase: "re-internação em UTI", "internação em unidade semi-intensiva". Frase e conector da
  evolução anterior ficam (segunda forma); o dia é o de hoje.

### 3. História, antecedentes, peso, medicações e alergias

```text
<rótulo da história>: <texto>
<rótulo dos antecedentes>: <texto>
Peso: <valor> kg | Altura: <valor> cm
Peso: <valor> kg
Altura: <valor> cm
<rótulo das medicações>: <texto>
Alergias: <Nega | agentes>
```

- Texto e rótulo são os da evolução anterior: `HMA:`, `HPMA:`, `HAP:` ou `História da Moléstia Atual (HMA):`; `AP:` ou
  `Antecedentes:`; `MUC:` ou `Medicações de uso domiciliar:`.
- A ordem dos blocos é a da evolução anterior (campo `ordem_antecedentes`, que o leitor devolve). Sem anterior, a de
  cima; bloco que a anterior não tinha entra depois do que vem antes dele na ordem de cima.
- Peso e altura aparecem uma vez na evolução: aqui. Quando só um tem fonte, a linha traz só ele.

### 4. Dispositivos

```text
Dispositivos:
<dispositivo> - Não.
<dispositivo> - Sim (<sítio> - <dd/mm/aa>)
<dispositivo> - Sim (<dd/mm/aa>)
<dispositivo> - Não (<sítio> - <dd/mm> a <dd/mm/aa>)
<dispositivo> - Não (<dd/mm> a <dd/mm/aa>)
<dispositivo> - Sim (<dd/mm/aa>) => <novo dispositivo> (<dd/mm/aa>)
<dispositivo> - Não (<dd/mm> a <dd/mm/aa>) => <novo dispositivo> (<dd/mm/aa>)
Outros - <dispositivo> em <sítio> (<calibre>)
```

- Um por linha. Os cinco de base vão sempre, nesta ordem: IOT, CVC, Cateter arterial, SVD e a sonda (SNE, SNG ou
  SNE/SNG). Depois, os do paciente: PowerPICC, TQT, marca-passo, drenos, acesso periférico.
- As formas, na ordem do bloco: ausente, presente com e sem sítio, retirado com e sem sítio, troca sem e com o
  período do que saiu, linha livre.
- O retirado continua na lista, com o período; fim desconhecido, `?`. Período com hífen e troca por dispositivo que
  também já saiu ficam como na evolução anterior.

### 5. Uso

```text
Uso:
Drogas Vasoativas: Não.
Drogas Vasoativas: <droga>
Sedação: Não.
Sedação: <droga> + <droga>
Antibióticos: Não.
Antibióticos: Sim - <antibiótico> + <antibiótico> (D<n>, I: <dd/mm/aa> - Atual)
Antibióticos: Sim - <antibiótico> (D<n>, I: <dd/mm/aa> - Atual) + <antibiótico> (D<n>, I: <dd/mm/aa> - Atual)
   => Prévios: <antibiótico> (<dd/mm/aa> a <dd/mm/aa>) // <antibiótico> (<dd/mm/aa> Apenas)
NPT: <Não|Sim>.
TNE: <Não|Sim>.
Hemocomponentes: <nn>CH (<dd/mm/aa>) + ...
```

- Só nome e datas. Dose, via e intervalo do antibiótico: no Plano. Dose da droga em bomba: em Infusões.
- Item sem uso: `Não.`, e a linha acaba.
- Início do antibiótico = D0. O motor conta: a linha do antibiótico em uso sai sempre na forma acima, com o D do dia.
  Antibióticos do mesmo dia dividem o parêntese.
- Prévios e Hemocomponentes: quando houve. `Apenas` é o curso de um dia. Só cursos encerrados: `Antibióticos: Não.` e,
  embaixo, os Prévios.

### 6. Exames complementares

```text
Exames Complementares:
<grupo>:
- <exame> (<dd/mm/aa>): <laudo>
   => <achado secundário>
```

- Um exame por linha, com a data. Cultura entra aqui, com o resultado.
- Título de grupo quando a evolução anterior traz: `Exames Externos:`.

### 7. Sinais vitais e balanço

```text
Sinais vitais + balanço <janela>:
Sinais vitais <janela> + balanço <janela>:
Balanço <janela>:
PAS: <máx> - <mín> mmHg [<N>x <limite>]
PAD: <máx> - <mín> mmHg [<N>x <limite>]
PAM: <máx> - <mín> mmHg [<N>x <limite>]
FC: <máx> - <mín> bpm [<N>x <limite>]
FR: <máx> - <mín> rpm [<N>x <limite>]
SpO2: <máx> - <mín> % (<AA | cateter | máscara>) [<N>x <limite>]
SpO2: <máx> - <mín> % [<N>x <limite>]
TAX: <máx> - <mín> ºC [<N>x <limite>]
Dx: <valores separados por " / "> mg/dl [<N>x <limite>]
Sup O2: <suporte atual e parâmetros>
Dieta: <tipo e via>
Dieta: <TNE|NPT> <via> <valor> ml/h (<produto>)
Evacuação: <texto>
Diurese: <valor> ml | Débito urinário: <valor> ml/kg/h em <N> h
Diurese: <valor> ml | Débito urinário: <valor> ml/kg/h em <N> h [KDIGO <n> pelo débito]
Diurese: <valor> ml
<perda, com o nome da folha>: <valor> ml
<outra medida da folha>: <valor> <unidade>
BH: <-|+> <valor> ml
Infusões:
-- <droga>: <série> <unidade>
-- <droga>: <série> ml/h
-- <droga>: sem vazão na folha
```

- Título: a janela que a folha cobre, `24 h` ou `07 - 19 h`. Sinais vitais e balanço com janelas diferentes: a segunda
  forma. Sem folha de sinais vitais: a terceira. O motor escolhe pelas horas das células.
- Recorte de turno que ele pediu: a janela sai como está escrita no JSON, `12 h noturno (19 - 05 h)`.
- Um item por linha.
- Dx: todos os valores, do maior para o menor.
- Oxigênio: ar ambiente, cateter e máscara entre parênteses no SpO2. VM, VNI, BiPAP, CPAP e alto fluxo na linha
  `Sup O2:`, depois do Dx, só com o suporte atual e os parâmetros.
- Débito urinário: na linha da Diurese, quando há peso. Com diurese 0 ou célula ilegível, a linha traz só a diurese, e o
  motor avisa.
- Colchete do KDIGO: aparece quando o débito cruza o limiar. Em terapia renal substitutiva (UF, CVVHDF, diálise), o
  débito sai sem ele.
- Outras perdas (resíduo gástrico, dreno, UF): entre a Diurese e o BH.
- Outra medida da folha (PVC): linha livre de `outros_balanco`, depois das perdas e antes do BH. Sai como está no JSON e
  fica fora da soma.
- Infusões: depois do BH, só a série de doses. Droga por kg sem peso sai com a vazão em ml/h. Diluição: na ficha-cola.

### 8. Laboratório

```text
Laboratório:
HB: <série> g/dl | HT: <série> % | PLAQ: <série> /mm3
LEUCO: <série> /mm3 (seg <valor>% / bast <valor>%)
UR: <série> mg/dl | CR: <série> mg/dl
NA: <valor> | K: <valor> | MG: <valor> | CAI: <valor> | P: <valor>
Gaso <arterial|venosa> (<dd/mm hh:mm>): pH <valor> / pCO2 <valor> / pO2 <valor> / HCO3 <valor> / BE <valor> / SatO2 <valor> / Lactato <valor>
Gaso (<dd/mm hh:mm>): pH <valor> / pCO2 <valor> / HCO3 <valor> / BE <valor> / SatO2 <valor> / Lactato <valor>
Outros: <exame> <série> <unidade> / ...
CLCR (Cockcroft-Gault): <valor> ml/min
```

- As linhas vêm prontas do leitor de exames (`skills/ler-exames-pelo-chrome`, `skills/ler-exames-pelo-n8n`) e entram
  como estão.
- Item sem valor sai da linha; os outros mantêm a ordem.
- Eletrólitos: só o valor atual, na linha de baixo de UR e CR.
- Zero à direita: cortado em HB, HT, PLAQ, LEUCO, UR, CR e eletrólitos (42,0 => 42); CR, K e MG guardam uma casa (1,0).
  Gaso e Outros saem como no laudo (pH 7,310), menos o TTPA, que o leitor entrega sem o zero.
- Gasometria: só os sete itens, nesta ordem, com o tipo, a data e a hora da coleta no rótulo. O resto que o gasômetro
  imprime (Na, K, Hb, Hct, glicose) fica fora da evolução e da ficha-cola, sem comparação com o sérico e sem aviso. Hora
  que o laudo não traz: `(<dd/mm> ?)`.
- Tipo da gasometria: o do título do laudo. Sem título, pO2 > 60 mmHg = arterial; até 60, venosa, com aviso. Sem pO2, a
  linha sai sem o tipo, com aviso.
- Outros: unidade só no exame que a traz (`TTPA <série> s`). O lactato sérico avulso vai aqui.
- Exame de urina vai em Exames Complementares: o pH e os leucócitos da urina ficam fora da Gaso e do hemograma.
- CLCR: conta do motor, com peso, idade, sexo e a CR. Em diálise, fica de fora.

### 9. Exame físico

```text
Exame físico:
- Pele e mucosas: <achados>.
- Sistema Nervoso Central: <achados>.
- Sistema CardioVascular: <achados>.
- Sistema Respiratório: <achados>.
- Sistema Digestório: <achados>.
- MMSS | MMII: <achados>.
```

- Cópia do exame da evolução anterior, com os rótulos dela. Ele atualiza à mão; antes disso só sai o que ficou falso
  (droga suspensa, dispositivo retirado).
- Valor de laboratório fica no Laboratório.

### 10. Evolução e eventos

```text
Evolução / Eventos 24 h:
<o que aconteceu no período e o que foi feito>
```

- Prosa curta, só com fato novo em relação aos sinais vitais e ao laboratório: intercorrência, procedimento, droga
  iniciada ou suspensa, suporte mudado. A leitura do caso vai na Impressão.
- Com fonte e sem evento: uma frase curta. Sem fonte (nenhuma nota do período): só o título, e ele escreve.

### 11. Impressão

```text
Impressão / Problemas ativos:
<n>. <problema>: <leitura com os números do dia>.
   => <subitem>
```

- Uma linha por problema, com os números que sustentam a leitura (faixa da PAM, dose da droga vasoativa, série do exame,
  diurese e BH). Tendência em palavra: "em melhora", "estável", "em piora".

### 12. Plano

```text
Plano terapêutico e Condutas:
<n>. <sistema>: <ação única>.
<n>. <sistema>:
- <ação>;
- <última ação>.
   => Se <condição>: <ação>.
<n>. Profilaxias: TEV: <droga ou motivo>; LAMG: <droga ou motivo>; cabeceira <N>º.
```

- Uma ordem fica na linha do sistema; duas ou mais, uma por linha.
- Ordem curta, com verbo de comando (Solicito, Mantida, Correção, Aguarda) e meta numérica quando cabe. O porquê está na
  Impressão. Cada problema da Impressão tem a sua conduta. "Mantenho cuidados intensivos" fica de fora.
- Conduta concreta: droga com dose e via, meta, exame, procedimento ou equipe, com fonte. Frase genérica ("analgesia
  otimizada", "conforme protocolo", "se disponível") e mecanismo de ação ficam de fora.
- Antibiótico com dose, via e intervalo: `ATB: <antibiótico> <dose> <via> <intervalo> (D<n>, I: <dd/mm>)`.
- Profilaxias é o último item, numa linha só.

### Fora da evolução

| Fora | Onde fica |
|---|---|
| "Terapias vigentes", diluição, vazão e horários | ficha-cola |
| "Ingesta hídrica" | só na conta do BH |
| Peso predito e VC alvo | ficha-cola |
| Setas ↑ ↓, escores, assinatura e CRM | ficam fora da entrega |
| Dúvida de leitura, divergência entre fontes, explicação de conta | "Conferir", no chat |

## Limiares

O motor conta as aferições além do limite (o próprio limite fica fora da conta) e põe o colchete quando há uma ou mais.
Os números são os de `LIMIARES`, em `gerador/motor/evolucao.py`.

| Sinal | Limite |
|---|---|
| PAS | < 90 |
| PAD | < 50 |
| PAM | < 65 |
| FC | > 100 |
| FR | > 20 |
| SpO2 | < 92 |
| TAX | < 35,5 e > 37,8 |
| Dx | > 180 e < 70 |

## O que muda a cada plantão

Texto e rótulo dos blocos fixos passam iguais de um dia para o outro. Muda isto:

| Parte | O que muda |
|---|---|
| 1 | turno e data |
| 2 | o dia de internação (motor); problema novo ou resolvido |
| 3 | sigla com grafia errada, corrigida na passagem |
| 4 | dispositivo posto, retirado ou trocado |
| 5 | o D do antibiótico (motor); droga iniciada ou suspensa; antibiótico encerrado, que passa para Prévios; hemocomponente novo |
| 6 | exame novo, com a data |
| 7 e 8 | tudo: folha e exames do dia |
| 9 | o que ele altera |
| 10 | tudo |
| 11 | os números do dia em cada problema |
| 12 | contingência que aconteceu vira ação feita; item que sai renumera os outros; profilaxia acompanha a prescrição |

## Admissão

Nota do 1º dia de UTI. Chega preenchida: cada campo sai do material (nota do PS, relatório de origem, folha, prescrição,
exames) ou do que ele ditou. Linha sem fonte em nenhum documento fica de fora da nota e vai para o "Conferir". A linha
das alergias, os cinco dispositivos de base e os cinco itens do Uso vão sempre: o que falta neles se pergunta a ele.

```text
<LL> - <NOME>
ADMISSÃO UTI <n> - <dd/mm/aa> <DIURNO|NOTURNO>

Paciente de <idade> anos, em 1º dia de internação em UTI por quadro de:
<n>. <problema, com o dado que justifica a UTI>
   => <subitem>

Admissão (<dd/mm/aa>): <retrato da chegada>

HPMA: <história até a chegada>

Antecedentes: <doenças e cirurgias, em ordem de relevância para o quadro>
Peso: <valor> kg | Altura: <valor> cm

Medicamentos de uso domiciliar: <droga, dose e posologia, separadas por ";">

ALERGIAS: <Nega | agentes>

Dispositivos:
<dispositivo> - <Não. | Sim (<sítio> - <dd/mm/aa>)>

Uso:
Drogas Vasoativas: <Não. | droga>
Sedação: <Não. | drogas>
Antibióticos: <Não. | Sim - <antibiótico> (D<n>, I: <dd/mm/aa> - Atual)>
NPT: <Não|Sim>.
TNE: <Não|Sim>.

Sinais Vitais admissão:
PA: <PAS> x <PAD> (<PAM>) mmHg
FC: <valor> bpm
SpO2: <valor>%, <suporte>
FR: <valor> ipm
DX: <valor> mg/dl
Temp: <valor> °C

Exame físico:
- <os seis rótulos da parte 9>: <achados>.

Exames Complementares:
- <exame> (<dd/mm/aa>): <laudo>

Plano terapêutico e Condutas:
<n>. <sistema>: <ação>
```

- Dispositivos, Uso, Exame físico, Exames e Plano: nas formas das partes 4, 5, 9, 6 e 12.
- Retrato da chegada: 2 a 4 linhas com o estado na entrada da UTI, o achado principal e a conduta inicial.
- HPMA: um parágrafo em ordem de tempo, do início dos sintomas à indicação da UTI.
- Medicamentos de uso domiciliar: anticoagulante e antiagregante primeiro.
- Plano: começa pela conduta que ele ditou, inteira. Somam-se, com lastro no material: investigação pedida no relatório
  de origem ou no laudo; consequência de dado documentado (alergia que interfere no tratamento, duplicidade ou
  interação com a medicação de casa, dispositivo); contingência para problema documentado. Meta numérica: só a da fonte
  ou a que ele ditou.
- Reinternação na UTI: a abertura leva a frase da parte 2; o motivo entra no problema 1, e a internação anterior, com as
  datas, nos antecedentes.
- Vindo de outra UTI: conta 1º dia nesta UTI; hospital, datas e motivo da internação de lá entram nos antecedentes.
- Pós-operatório imediato: o problema 1 é o procedimento com a intercorrência; a cirurgia e a data entram na HPMA.
- Sinais vitais: a primeira aferição na UTI, como está na folha.
- A nota vai sem `?`: a linha ou o valor ilegível fica de fora e vai para o "Conferir". O gerador acusa erro na nota com
  `?` e com nota de leitura (ilegível, rasurado, não registrado).
- O D do antibiótico vai escrito na nota (início = D0) e sai do motor: `skills/admissao-uti/SKILL.md`, passo 3.

**A admissão vira evolução no plantão seguinte:**

- o título passa para o da parte 1, e o dia, de 1º para 2º;
- saem o retrato da chegada (`Admissão (<dd/mm/aa>):`) e o bloco `Sinais Vitais admissão:`;
- ficam problemas, HPMA, antecedentes, peso e altura, medicações, alergias, dispositivos e uso;
- os exames complementares sobem para antes dos sinais vitais;
- entram as partes 7, 8, 10 e 11.

`gerador/evolucao_anterior.py` lê a nota de admissão e devolve esses blocos.

## Leitura

- **Só o que está na fonte**: dose, valor, data, diagnóstico, sigla e nome saem de documento legível ou do que ele
  ditou.
- **Ilegível vira `?`**, no lugar do valor; na nota de admissão, fica de fora. A célula com `?` fica fora do máximo, do
  mínimo e da soma, e o motor avisa. Nota de leitura ("ilegível", "rasurado") vai para o "Conferir", no chat.
- **Medido separado de inferido**: o que a fonte traz, e a conta do motor sobre ela, vai nas partes 7 e 8; a leitura
  clínica vai na Impressão. Hipótese sem dado que a sustente vai para o chat, com o nome de inferência.
- **Balanço = soma das células** da folha, com resíduo gástrico, sonda, dreno e UF nas perdas. O total escrito no rodapé
  só confere, e a diferença vai para o "Conferir".
- **Divergência entre fontes** (folha, prescrição, evolução anterior): as duas versões vão para o "Conferir".
- **Conta é do motor**: máximo e mínimo, contagem, balanço, débito, dose da bomba, CLCR, dia de UTI e D do antibiótico.
  Na nota de admissão, o D vai escrito, como o motor contou.
