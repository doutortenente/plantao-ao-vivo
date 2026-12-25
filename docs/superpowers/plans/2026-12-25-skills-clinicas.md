# Bloco de skills clínicas: plano de implementação

> **Para quem executa:** cada unidade abaixo é uma tarefa com teste antes do código
> (superpowers:test-driven-development). As etapas usam `- [ ]`. Cada executor lê este plano inteiro e a página de
> contexto antes de começar.

**Objetivo:** o pipeline gera a evolução completa no formato do Dr. Nicolas, sobre um contrato de dados único e
versionado, com cada regra escrita em um arquivo só e cada skill no formato atual do Claude Code.

**Arquitetura:** o bloco é um pipeline de dados clínicos: fontes (folha de controle, prescrição, laudo, evolução
anterior) → extração → contrato (JSON do plantão, versão 2) → validação na fronteira → produtos (evolução, admissão,
ficha-cola). A conta e o texto saem do motor (`gerador/motor/`); o modelo lê e decide o que entra no JSON.

**Ferramentas:** Python 3.12 (biblioteca padrão + python-docx), JSON Schema 2020-12 (`gerador/contrato/`), `unittest`
(CI: `python -m unittest discover -s tests -v`), node `--test` nos leitores de exame, LibreOffice no CI.

**Especificação:** a página de contexto do dono, "Contexto das skills clínicas" (24/12/2026). Seções: R (resumo do
formato), A (regras por seção), B (correções de 24/12), C (mapa do bloco), D (código que diverge), E (documentação
que diverge), F (regras do texto), G (formato de skill). Depois deste trabalho, o formato mora em `docs/BRIEFING.md`.

## Restrições globais

- Fonte que decide: a evolução mais recente dele (E20 e as marcas de 24/12) vale sobre as anteriores.
- Uma regra, um arquivo. Os outros arquivos apontam para ele pelo caminho.
- Conta e texto calculado: só no motor. Documento e skill não repetem conta nem limiar.
- Texto de skill e de documento na afirmativa, só com o que muda o que o agente faz. Histórico e data de decisão:
  só em `docs/DECISOES.md`.
- Teste de referência com o dado real dele, lido de pasta fora do repositório, que é público (ordem dele de
  25/12/2026). Os exemplos fictícios que já existem (`gerador/exemplo/`, `tests/fixtures/`, `tests/golden/`) ficam só
  para o CI. JSON, Word e PDF de plantão real ficam fora do repositório.
- Sem dependência nova em tempo de execução. `jsonschema` entra só no CI, para conferir o validador.
- A formatação visual do Word (espaçamento, negrito, faixa de título) fica como está: é a rodada seguinte.
- Mensagem de commit: `tipo(escopo): o que mudou`.
- Comando da suíte: `python3 -m unittest discover -s tests` na raiz. `tests/test_pagina.py` roda onde há node e
  playwright (aqui roda; no CI é pulado).

## Foco de revisão

1. Evolução anterior fora da forma (rótulo antigo, linha de Uso com dose, dispositivo em forma antiga): o leitor
   devolve a linha como texto e avisa; nada some. Teste em `tests/test_evolucao_anterior.py`.
2. Leito sem evolução anterior (admitido na véspera): o leitor lê a nota de admissão e o dia passa de 1º para 2º.
   Teste em `tests/test_evolucao_anterior.py`.
3. Gasometria sem pO2 ou sem título: a linha sai sem o tipo e vira aviso; com título do laudo, vale o título.
   Testes em `tests/test_labs.py` e `tests/exames_n8n.test.js`.
4. Droga por kg em bomba sem peso, ou sem vazão: a linha de Infusões sai com o que existe (vazão, ou "sem vazão na
   folha") e o aviso segue. Teste em `tests/test_bic.py`.
5. JSON no contrato antigo (sem `meta.contrato`, `dispositivos` em texto): o validador recusa com a mensagem que diz
   o que mudar. Teste em `tests/test_contrato.py`.

---

## 1. Arquitetura-alvo

### 1.1 Pastas

| Pasta | Papel no pipeline | Muda |
|---|---|---|
| `gerador/contrato/plantao.schema.json` | contrato: esquema único, versão 2 | novo |
| `gerador/contrato.py` | carrega o esquema, valida a estrutura, gera a tabela de campos do guia | novo |
| `gerador/validar.py` | fronteira: estrutura (contrato) + regras de conteúdo | reescrito em parte |
| `gerador/motor/` | transformação: conta e texto (`evolucao.py`, `fixos.py`, `bic.py`, `labs.py`, `peso.py`, `checagens.py`, `__init__.py` = interface) | veio de `skills/gravar-no-banco-sasi/scripts/`; `build_passagem.py` vira `evolucao.py`; `gerador/motor.py` vira `gerador/motor/__init__.py` |
| `gerador/evolucao_anterior.py` | extração: blocos fixos da evolução ou da admissão anterior | ampliado |
| `gerador/gerar_docx.py`, `ficha_cola.py`, `gerar_admissao.py`, `entrega.py`, `conferir.py` | produtos | ajustados |
| `n8n/exames/`, `extracao-web/` | extração: laboratório e folha | linhas do laboratório e bloco alinhados ao motor |
| `skills/<nome>/` | skills, uma pasta por skill; fonte para qualquer agente | reescritas |
| `.claude/skills/<nome>` | link simbólico para `../../skills/<nome>`: o Claude Code carrega as skills de projeto daqui | novo |
| `docs/` | formato do texto (BRIEFING), Word (formato-entrega), decisões, pendências | reescritos |

Skills que ficam: oito, com o nome que diz o que cada uma faz (decisão dele de 25/12/2026). Este plano cita todas pelo
nome novo, inclusive nos caminhos de antes da troca. Os arquivos de apoio também mudaram de nome: tabela em
`docs/DECISOES.md`, "Nomes das skills e dos arquivos de apoio".

| Nome antigo | Nome novo |
|---|---|
| `plantao` | `plantao`: fica, é a palavra do comando dele (`/plantao`, "novo plantão") |
| `admissao-uti` | `admissao-uti`: fica, nome simples, diz o que faz |
| `controles-vitais-janela` | `ler-folha-de-controle` |
| `exames-navegador` | `ler-exames-pelo-chrome` |
| `exames-lab` | `ler-exames-pelo-n8n` |
| `analise-ecott` | `interpretar-ecocardiograma` |
| `hemodinamica-calculada` | `calcular-hemodinamica` |
| `sasi-ingest-export` | `gravar-no-banco-sasi` |

O que se divide: `ler-folha-de-controle` perde os modelos de saída (Módulos A, B e C) e fica com a leitura da folha;
`gravar-no-banco-sasi` perde o motor (vai para `gerador/motor/`), o estilo de texto (`00`), o modelo de evolução (`04`)
e o legado (`06`). Nenhuma se junta: `ler-exames-pelo-chrome` e `ler-exames-pelo-n8n` são o mesmo leitor em dois meios,
cada uma chamada por um agente; o que têm em comum mora em `n8n/exames/README.md`.

### 1.2 Onde mora cada regra (depois)

| Assunto | Arquivo único | Quem aponta |
|---|---|---|
| Formato do texto clínico (evolução e admissão: ordem, formas, sinais, o que entra) | `docs/BRIEFING.md` | CLAUDE.md, skills, formato-entrega |
| Limiares dos sinais vitais | código: `motor.LIMIARES`; texto: `docs/BRIEFING.md` | teste confere os dois |
| Campos do JSON | `gerador/contrato/plantao.schema.json`; guia: `gerador/schema-plantao.md` (tabela gerada do esquema) | skills plantao e ler-folha-de-controle |
| Aparência do Word, nomes de arquivo, o que se entrega | `docs/formato-entrega.md` | CLAUDE.md, skill plantao |
| Passo a passo do plantão | `skills/plantao/SKILL.md` | CLAUDE.md |
| Leitura da folha de controle | `skills/ler-folha-de-controle/SKILL.md` e `references/mapa-folha.md` | skill plantao |
| Leitura dos exames | `n8n/exames/README.md`; uso em `skills/ler-exames-pelo-chrome`, `skills/ler-exames-pelo-n8n` | skill plantao |
| Decisões e datas | `docs/DECISOES.md` | ninguém repete |
| Regras de processo do agente (janela, sync, entrega, git) | `CLAUDE.md` | - |

### 1.3 Matriz regra → arquivo, antes e depois

Antes: caminho:linha na versão `f1994f8` (BR = docs/BRIEFING.md, FE = docs/formato-entrega.md, CL = CLAUDE.md, CTL =
skills/ler-folha-de-controle/SKILL.md, ADM = skills/admissao-uti/SKILL.md, R00/R04 = referências do sasi, M =
build_passagem.py, GD = gerar_docx.py, EA = evolucao_anterior.py, LABS = labs.py, N8N = montar_resposta.js, WEB =
página extracao-web). Depois: documento = `docs/BRIEFING.md` em todas as linhas; a coluna diz o código e o teste.

| Regra | Antes (documentos) | Antes (código) | Depois (código) | Teste |
|---|---|---|---|---|
| R1 `<LL> - <NOME>` e `EVOLUÇÃO <TURNO> UTI <n> <dd/mm/aa>` | BR:21, FE:20, CTL:150 e :317, R00:142, R04:24 (três cabeçalhos) | GD:119-124, M:591-596 escrevem `LEITO nn` | `motor.fixos.cabecalho`; GD | test_blocos_fixos |
| R2 abertura e problemas com `=>` | só ADM:27-30, R04:25-28 | não existe | `motor.fixos.abertura` | test_blocos_fixos |
| R3 história, AP, MUC, alergias | ADM:32-40, R00:144-147; BR:91 e CL:25 mandam tirar | não existe | `motor.fixos.antecedentes`; EA lê | test_blocos_fixos, test_evolucao_anterior |
| R3 peso e altura uma vez, nos antecedentes | BR:37 (no bloco de vitais) | M:633-636 no bloco de vitais | `motor.fixos.antecedentes` | test_blocos_fixos, test_peso_integracao |
| R4 dispositivos (4 formas) | ADM:42-48, R04:41; BR:91 manda tirar | campo de texto da ficha | `motor.fixos.dispositivos`, `disp_da_ficha` | test_blocos_fixos |
| R5 Uso (5 itens, prévios, hemocomponentes; nome e datas) | ADM:51-55 e :97, R04:45-48 (com dose) | não existe; `ATB_DIA` não lê `- Atual)` | `motor.fixos.uso`; D contado pelo motor | test_blocos_fixos, test_dias |
| R6 exames complementares | ADM:73, R04:60; BR:91 manda tirar | não existe | `motor.fixos.exames_complementares` | test_blocos_fixos |
| R7 sinais vitais, um item por linha, flags | BR:23-37, CTL:170-182, R04:52 | M:613-684 | `motor/evolucao.py` (sem mudança de conta) | test_motor |
| R7 Sup O2: alto fluxo em linha própria | BR:98, CTL:162 | M:331-335 põe no SpO2 | `_sup_linha_propria` | test_evolucao_formato |
| R7 outras perdas com o nome da folha | BR:37, CTL:192 | M:663-674 troca a inicial | nome como veio do JSON | test_motor |
| R7 Infusões depois do BH, só doses | BR:37 e :109 (antes do BH, com diluição) | bic.py:197-249, M:675-683 | `bic.linha`, `evolucao.compute_leito` | test_bic, test_peso_integracao |
| R8 UR e CR numa linha, eletrólitos na de baixo | BR:42, FE:26, PL:55, DEC:130, CTL:187 (juntos) | LABS:217, N8N:82, WEB:720 | `labs.montar`, `montar_resposta.js`, `evolucao.lab_limpo`, página | test_labs, exames_n8n.test.js |
| R8 `Gaso <arterial\|venosa> (dd/mm hh:mm)`, 7 itens | BR:43, CL:49 (sem tipo) | LABS:221, N8N:84 | idem + `validar` | test_labs, test_validar |
| R8 LEUCO `(seg n% / bast n%)`, Outros com série | BR:41 e :44 | LABS:214 e :224 | `labs.montar`, `montar_resposta.js` | test_labs |
| R9 exame físico, seis rótulos | BR:67-72 (cinco, outros), ADM:65-71 | copia da anterior | sem mudança de código | golden |
| R10 a R12 eventos, impressão, plano | BR:75-86, CTL:308-310, R00:156-159, R04 | M:699-719 (numera `=>` na Impressão) | `=>` sem número | test_evolucao_formato |
| Fora: Terapias vigentes, Ingesta, setas, escores, assinatura, nota de leitura | BR:89-93; CTL:238-290, R00:153, R04:63 e :76 contradizem | código já deixa fora | - | test_fonte_unica |
| Siglas com a grafia conferida (KDIGO) | nenhum | nenhum | `validar` | test_validar |
| Blocos fixos iguais aos da anterior | PL:48 (só exame) | EA lê 3 seções | EA lê todos | test_evolucao_anterior |
| A17 admissão que vira evolução | nenhum | nenhum | EA lê a nota de admissão | test_evolucao_anterior |
| A19 evolução só em Word | nenhum diz | conferir.py deixa o PDF na pasta | PDF de conferência em `paginas/` | test_entrega |
| Modelo de evolução | cinco: BR:18-93, FE:18-34, CTL:294-323, R04:21-79, R00:136-159 | - | um: `docs/BRIEFING.md` | test_fonte_unica |
| Limiares | BR, CTL, extracao-web/README (teste exige nos três) | `LIMIARES` | BRIEFING + `LIMIARES` | test_doutrina |

## 2. Contrato do JSON do plantão, versão 2

`meta.contrato: 2` é obrigatório. O esquema recusa chave desconhecida em `meta`, no leito, em `uso`, em item de
`dispositivos` e em `fontes`. Campos novos do leito (os de hoje continuam, salvo `dispositivos`, que muda de tipo):

```jsonc
"internacao": "internação em UTI",   // opcional; frase da abertura (ex.: "re-internação em UTI",
                                     // "internação em unidade semi-intensiva"). Padrão: "internação em UTI"
"problemas": ["Choque séptico de foco pulmonar", "=> Pneumonia comunitária grave", "LRA KDIGO I", "HAS"],
                                     // obrigatório, 1 ou mais. Linha que começa com "=>" é subitem do problema acima.
                                     // O motor numera.
"historia": ["HMA: ..."],            // obrigatório ([] quando a fonte não traz). Linhas com o rótulo da fonte.
"antecedentes": ["AP: HAS."],        // idem
"muc": ["MUC: Losartana 50 mg 12/12 h."],   // idem
"alergia": "Dipirona",               // já existia: fonte única; a evolução escreve "Alergias: <valor>" (paciente novo)
"dispositivos": [                    // obrigatório. Os cinco de base, nesta ordem, e depois os do paciente
  {"nome": "IOT"},                                                   // sem datas = ausente
  {"nome": "CVC", "sitio": "VJID", "inicio": "01/01/26"},            // inicio sem fim = presente
  {"nome": "Cateter arterial", "sitio": "radial E", "inicio": "01/01/26"},
  {"nome": "SVD", "inicio": "28/12", "fim": "30/12/25"},             // fim = retirado
  {"nome": "SNE", "inicio": "30/12/25", "troca": {"nome": "SNG", "data": "01/01/26"}},   // troca
  "Outros - AVP em MSE (20G)"                                        // linha livre, sai como está
],
"uso": {                             // obrigatório
  "dva": ["Noradrenalina"],          // nomes; [] = "Não."
  "sedacao": [],
  "antibioticos": [{"nome": "Tazocin", "inicio": "30/12/25"}, {"nome": "Azitromicina", "inicio": "30/12/25"}],
  "antibioticos_previos": [{"nome": "Ceftriaxona", "inicio": "28/12/25", "fim": "30/12/25"}],   // opcional
  "npt": false,
  "tne": true,
  "hemocomponentes": [{"item": "02CH", "data": "31/12/25"}]          // opcional
},
"exames_complementares": ["- RX de tórax (30/12/25): consolidação em base direita.", "=> Demais achados: ..."],
                                     // obrigatório ([] quando não há). Uma linha por exame; "=>" é subitem;
                                     // linha terminada em ":" é título de grupo ("Exames Externos:")
"fontes": {"blocos_fixos": {"documento": "evolução", "data": "31/12/25"}}
                                     // obrigatório: de que documento vieram os blocos fixos ("evolução" ou
                                     // "admissão") e a data dele. Opcionais, mesma forma (+ "hora"): "vitais",
                                     // "laboratorio", "prescricao"
```

Datas: `dd/mm/aa`; `dd/mm` vale no `inicio` de dispositivo retirado; `"?"` vale onde a fonte é ilegível (vira aviso).
Os cinco dispositivos de base: `IOT`, `CVC`, `Cateter arterial`, `SVD` e a sonda (`SNE`, `SNG` ou `SNE/SNG`).

Proveniência no contrato: série por hora da folha (hora), gasometria com data e hora da coleta no rótulo, série de
laboratório por coleta, datas em dispositivo, antibiótico, hemocomponente e exame, e `fontes` por bloco.

Regras de conteúdo novas no `validar.py` (erro = não gera; aviso = "Conferir"):

- erro: `meta.contrato` ausente ou diferente de 2 (a mensagem diz que o contrato mudou e aponta o guia);
- erro: falta um dos cinco dispositivos de base;
- erro: nome em `uso` com dose, via ou intervalo (número com unidade, `EV`, `VO`, `SC`, `8/8 h`): a dose do
  antibiótico vai no Plano e a da droga vasoativa sai em Infusões;
- erro: linha de peso ou de alergia dentro de `historia`, `antecedentes` ou `muc` (moram em `peso_kg`, `altura_cm`
  e `alergia`);
- erro: sigla com grafia errada: palavra a uma letra de distância de uma sigla da lista `SIGLAS` (KDIGO, APACHE,
  NIHSS, RIFLE, e as que o executor achar no exemplo), em qualquer texto do leito;
- erro: linha de gasometria fora da forma `Gaso <arterial|venosa> (<dd/mm hh:mm>):`; sem o tipo é aviso;
- aviso: droga vasoativa em `infusoes_continuas` e `uso.dva` vazio, ou o contrário;
- aviso: antibiótico de `uso.antibioticos` que não está na linha ATB da ficha (substitui o cruzamento com
  `terapias`);
- aviso: o último item numerado do plano não é Profilaxias;
- aviso: linha de `exames_complementares` que começa com "- " e não tem data entre parênteses.

`gerador/contrato.py`: `carregar() -> dict` (o esquema), `validar_estrutura(plantao) -> list[str]` (erros com o
caminho do campo, em português), `tabela_de_campos() -> str` (markdown), e o comando
`python3 gerador/contrato.py --doc`, que reescreve a tabela entre as marcas `<!-- campos:início -->` e
`<!-- campos:fim -->` de `gerador/schema-plantao.md`. O validador de estrutura cobre o subconjunto do JSON Schema
que o esquema usa (`type`, `properties`, `required`, `additionalProperties`, `items`, `enum`, `const`, `pattern`,
`minItems`, `minimum`, `maximum`, `oneOf`, `anyOf`, `$ref` local em `$defs`).

## 3. Texto de referência

Evolução do exemplo (`gerador/exemplo/plantao-exemplo.json` na versão 2), como `motor.build` devolve. Vira
`tests/golden/evolucao-exemplo.txt` na unidade 2A; os números dos sinais vitais e do balanço são os de hoje.

O leito do exemplo: `idade_sexo` "60M", `admissao_uti` "30/12/2025", `meta.data` "01/01/2026", `problemas` com os
três problemas e o subitem, `historia`, `antecedentes` e `muc` com uma linha cada, `alergia` "Dipirona", cinco
dispositivos (`IOT` ausente; `CVC` em VJID e `Cateter arterial` em radial E desde 01/01/26; `SVD` e `SNE` desde
30/12/25, sem sítio), `uso` com `dva` ["Noradrenalina"], `sedacao` [], os dois antibióticos desde 30/12/25, `npt`
false, `tne` true, sem prévios e sem hemocomponentes, um exame complementar e `fontes.blocos_fixos` = evolução de
31/12/25. O bloco da seção 2 mostra todas as formas; os testes de forma usam leitos montados no próprio teste.

```text
99 - PACIENTE FICTÍCIO DE EXEMPLO
EVOLUÇÃO DIURNA UTI 2 01/01/26

Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:
1. Choque séptico de foco pulmonar
   => Pneumonia comunitária grave
2. LRA KDIGO I
3. HAS

HMA: Tosse produtiva e febre há 5 dias; admitido em 30/12/25 com hipotensão e hipoxemia.
AP: HAS.
Peso: 70 kg | Altura: 172 cm
MUC: Losartana 50 mg 12/12 h.
Alergias: Dipirona

Dispositivos:
IOT - Não.
CVC - Sim (VJID - 01/01/26)
Cateter arterial - Sim (radial E - 01/01/26)
SVD - Sim (30/12/25)
SNE - Sim (30/12/25)

Uso:
Drogas Vasoativas: Noradrenalina
Sedação: Não.
Antibióticos: Sim - Tazocin + Azitromicina (D2, I: 30/12/25 - Atual)
NPT: Não.
TNE: Sim.

Exames Complementares:
- RX de tórax (30/12/25): consolidação em base direita.

Sinais vitais + balanço 24 h:
PAS: 132 - 88 mmHg [1x < 90]
PAD: 70 - 47 mmHg [2x < 50]
PAM: 90 - 60 mmHg [2x < 65]
FC: 112 - 88 bpm [5x > 100]
FR: 24 - 18 rpm [4x > 20]
SpO2: 96 - 91 % (cateter O2 3 L/min) [1x < 92]
TAX: 38,2 - 36,4 ºC [2x > 37,8]
Dx: 212 / 168 / 154 / 140 mg/dl [1x > 180]
Dieta: enteral 50 ml/h
Evacuação: ausente (última 30/12)
Diurese: 1.450 ml | Débito urinário: 0,86 ml/kg/h em 24 h
resíduo gástrico: 50 ml
BH: + 400 ml
Infusões:
-- Noradrenalina: 0 => 0,08 => 0,05 mcg/kg/min

Laboratório:
HB: 11,2 => 10,8 g/dl | HT: 33 => 32 % | PLAQ: 210.000 => 180.000 /mm3
LEUCO: 16.200 => 18.400 /mm3 (seg 82% / bast 6%)
UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl
NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12
Gaso arterial (01/01 05:40): pH 7,31 / pCO2 34 / pO2 78 / HCO3 17 / BE -8 / SatO2 94 / Lactato 3,1
CLCR (Cockcroft-Gault): 46 ml/min

Exame físico:
- Pele e mucosas: corado, hidratado, anictérico, acianótico.
- Sistema Nervoso Central: ECG 15, sem déficits focais.
- Sistema CardioVascular: RCR 2T, BNF, TEC 3 s.
- Sistema Respiratório: MV diminuído em base direita, crepitações em base direita.
- Sistema Digestório: abdome flácido, indolor, RHA +.
- MMSS | MMII: sem edema, panturrilhas livres.

Evolução / Eventos 24 h:
Febre de 38,2 ºC às 09 h; hipotensão às 15-17 h com início de noradrenalina às 13 h.
Oligúria transitória à tarde; diurese recuperada à noite.

Impressão / Problemas ativos:
1. Choque séptico de foco pulmonar: em piora, PAM 90 - 60 mmHg, noradrenalina 0,05 mcg/kg/min, lactato 3,1.
2. LRA KDIGO I: em piora, CR 1,3 => 1,7, diurese 1.450 ml, BH + 400 ml.

Plano terapêutico e Condutas:
1. Infeccioso:
- ATB: Tazocin 4,5 g EV 6/6 h + Azitromicina 500 mg EV 1x/dia (D2, I: 30/12);
- Colher hemoculturas 2 amostras;
   => Se nova febre ou piora clínica: escalonar conforme culturas.
2. Hemodinâmico:
- Noradrenalina para meta PAM >= 65 mmHg;
- Lactato de controle em 6 h.
3. Renal:
- Meta diurese >= 0,5 ml/kg/h;
- UR e CR amanhã.
4. Profilaxias: TEV: Enoxaparina 40 mg/dia; LAMG: Pantoprazol 40 mg; cabeceira 30º.
```

Decisões de forma que a página deixa em aberto e este plano fecha:

- Itens do Uso, no paciente novo: um por linha; mais de uma droga no item: ` + `. Antibióticos com o mesmo início
  dividem o parêntese; com inícios diferentes, cada um leva o seu, unidos por ` + `. Prévios: `   => Prévios: <antibiótico>
  (<dd/mm/aa> a <dd/mm/aa>)`, cursos unidos por ` // `; início igual ao fim: `(<dd/mm/aa> Apenas)`.
  Hemocomponentes: última linha, itens unidos por ` + `.
- Dispositivo presente sem sítio: `<nome> - Sim (<dd/mm/aa>)`. Retirado com sítio:
  `<nome> - Não (<sítio> - <dd/mm> a <dd/mm/aa>)`. Troca: a linha ganha ` => <novo> (<dd/mm/aa>)` no fim.
- Subitem `=>`: três espaços antes, no texto; no Word, recuo de parágrafo.
- Peso: `Peso: <v> kg | Altura: <v> cm`, depois dos antecedentes e antes da MUC. Peso predito e VC ficam só na
  ficha-cola.
- Sup O2: linha própria para VM, VNI, BiPAP, CPAP e alto fluxo; ar ambiente, cateter e máscara entre parênteses no
  SpO2 (cateter e máscara: ponto em aberto).
- Débito urinário: o colchete `[KDIGO <n> pelo débito]` continua quando o débito cruza o limiar (ponto em aberto).
- Gasometria: o tipo vem do título do laudo; sem título, pO2 > 60 mmHg = arterial, senão venosa com aviso; sem pO2,
  a linha sai sem o tipo, com aviso.
- Infusões sem dose calculável: droga por kg sem peso sai com a série da vazão em ml/h; sem vazão, `-- <droga>: sem
  vazão na folha`. Os avisos de hoje continuam.
- Eventos sem fonte: só o título, como hoje. Com fonte e sem evento: uma frase curta, escrita por quem monta o JSON.
- As formas de peso, `Alergias:` e Uso acima são a do paciente novo e a de quando o valor muda. Linha em outra forma, que
  o leitor lê inteira numa linha só, sai como na anterior enquanto o valor for o mesmo (evolução real de 20/12/2026). O
  que fica fora disso: `docs/BRIEFING.md`, "As doze partes".
- Plano: item com uma ordem fica na linha do sistema; com duas ou mais, uma por linha, `- <ação>;` (A16).
  Profilaxias ficam numa linha só.

## 4. Unidades

Cada unidade: (1) teste que falha; (2) ver falhar; (3) código; (4) ver passar; (5) suíte inteira; (6) commit na
cópia isolada. O revisor confere contra este plano e a página antes do aceite. Arquivos de uma unidade só mudam nela.

### Onda 0: base

#### 0A. Motor em `gerador/motor/`

**Arquivos:**
`git mv skills/gravar-no-banco-sasi/scripts/{build_passagem.py→evolucao.py,bic.py,labs.py,peso.py,checagens.py}` para
`gerador/motor/`; `gerador/motor.py` → `gerador/motor/__init__.py`; `tests/*.py` (caminho do `sys.path` e nome do
módulo); `tests/test_interface_motor.py` (pasta do motor); `tests/test_doutrina.py` (permitir `gerador/contrato/`);
`.gitignore` (`.claude/worktrees/`); caminhos citados em `.md` e nos comentários.

**Interface:** `import motor` continua valendo com `gerador/` no caminho. `gerador/motor/__init__.py` põe a própria
pasta no `sys.path` e reexporta os nomes de hoje (`bic`, `labs`, `peso`, `AGREGADO`, `ORDEM_VITAIS`, `build`,
`chaves_fora_de_hora`, `classify`, `compactar`, `compute_leito`, `ler_data`, `por_hora`, `preparar`). Os arquivos do
motor continuam se importando pelo nome (`import bic`). Comando: `python3 gerador/motor/evolucao.py --demo`.

- [ ] Rodar a suíte antes (418 passam, 1 pulado).
- [ ] Mover, ajustar caminhos, rodar a suíte: mesmo resultado. Nenhuma mudança de comportamento.

### Onda 1: transformação e extração (três unidades em paralelo)

#### 1A. Evolução completa no motor e no Word

**Arquivos:** `gerador/motor/{evolucao.py,fixos.py (novo),bic.py,__init__.py}`, `gerador/gerar_docx.py`,
`gerador/entrega.py`, `gerador/conferir.py`, `gerador/ficha_cola.py` (só a linha `Disp.`); testes:
`tests/test_blocos_fixos.py` (novo), `test_motor.py`, `test_evolucao_formato.py`, `test_evolucao_compacta.py`,
`test_bic.py`, `test_peso_integracao.py`, `test_dias.py`, `test_janela.py`, `test_entrega.py`, `test_conferir.py`,
`test_gerador.py`, `test_ficha_cabecalho.py`, `test_interface_motor.py`.

**Interface que produz:**
- `motor.fixos` (módulo público): `cabecalho(leito, meta) -> tuple[str, str]`; `abertura(leito) -> list[str]`;
  `antecedentes(leito) -> list[str]`; `dispositivos(leito) -> list[str]`; `uso(leito, data) -> list[str]` (`data` =
  `meta.data`; conta o D com `ler_data`); `exames_complementares(leito) -> list[str]`;
  `disp_da_ficha(leito) -> str` (presentes: `<nome> <sítio> <dd/mm>` unidos por `  ·  `; texto antigo passa como está).
- `compute_leito(leito, meta)["secoes"]`: lista de `(id, titulo, linhas)`, nesta ordem: `abertura`, `antecedentes`,
  `dispositivos`, `uso`, `exames_complementares`, `vitais`, `laboratorio`, `exame_fisico`, `evolucao`, `impressao`,
  `conduta`. `titulo` é `None` em `abertura` e `antecedentes`. Seção sem linha fica de fora, menos `evolucao`.
  Campo ausente no leito = bloco ausente (quem exige é o validador).
- `compute_leito(...)["cabecalho"]`: `[linha do paciente, título]`. `render_leito` e `build` escrevem o texto da
  seção 3.
- `entrega._por_leito` separa os leitos pela dupla de linhas `<LL> - <NOME>` + `EVOLUÇÃO ...`.

**Comportamento (testes com estes valores):**
- [ ] Blocos fixos: cada função de `fixos` devolve as linhas da seção 3 para o leito da seção 2; as formas de
  dispositivo (ausente, presente com e sem sítio, retirado, troca, linha livre); Uso com `[]` → `Não.`; antibióticos
  com inícios diferentes; prévios; hemocomponentes; abertura com `internacao` diferente; idade ilegível → `?` e aviso.
- [ ] Sinais vitais: sem a linha de peso; `Sup O2:` com alto fluxo (`CNAF 50 L/min FiO2 40%` → linha própria);
  perda com o nome do JSON (`resíduo gástrico: 50 ml`); `BH` e depois `Infusões:` com `-- Noradrenalina: 0 => 0,08
  => 0,05 mcg/kg/min`; `outros_balanco` continua antes do BH.
- [ ] `bic.linha(...)["evolucao"]` = `-- <Nome>: <série de doses> <unidade>`; sem peso (droga por kg) =
  `-- <Nome>: <série> ml/h`; sem vazão = `-- <Nome>: sem vazão na folha`. `["ficha"]` fica como está.
- [ ] Laboratório: linha com UR, CR e eletrólitos juntos sai em duas; `(seg 82 % / bast 6 %)` → `(seg 82% / bast
  6%)`; `Gaso A (...)` → `Gaso arterial (...)`, `Gaso V` → `Gaso venosa`; rótulo sem tipo: pO2 > 60 → arterial,
  pO2 ≤ 60 → venosa com aviso, sem pO2 → sem tipo com aviso. Aplicar duas vezes dá o mesmo texto.
- [ ] `ATB_DIA` conta o D em `(D?, I: 30/12/25 - Atual)` e em `(D?, I: 30/12)`.
- [ ] Impressão e Plano: linha `=>` fica sem número e com os três espaços.
- [ ] Word: primeira linha `99 - NOME`, segunda `EVOLUÇÃO DIURNA UTI 2 01/01/26`, depois a abertura; seções pelo
  `id` (o tratamento de sinais vitais deixa de depender da posição); subitem `=>` com recuo.
- [ ] Entrega: o PDF de conferência da evolução fica em `saida/paginas/`; `mensagem.md` lista o `.docx` da
  evolução e o `.docx` + `.pdf` da ficha.
- [ ] Ficha: `Disp.` = `ficha.disp` ou `motor.fixos.disp_da_ficha(leito)`.
- [ ] `tests/test_pagina.py` fica vermelho até a unidade 3A (a página repete o bloco do motor): relatar, sem mexer.

#### 1B. Linhas do laboratório nos leitores

**Arquivos:** `gerador/motor/labs.py`, `gerador/labs_72h.py`, `n8n/exames/{montar_resposta.js,ler_laudo.js,navegador.js,fluxo-exames-banco-de-resultados.json}`,
`tests/test_labs.py`, `tests/test_labs_72h.py`, `tests/exames_n8n.test.js`, `tests/exames_navegador.test.js`,
`tests/fixtures/laudo*.txt`.

- [ ] `UR: a => b mg/dl | CR: a => b mg/dl` e, na linha de baixo, `NA: v | K: v | MG: v | CAI: v | P: v`.
- [ ] `Gaso arterial (dd/mm hh:mm): ...` ou `Gaso venosa (...)`: o título do laudo decide; sem título, pO2 > 60 =
  arterial, senão venosa; sem pO2, `Gaso (dd/mm hh:mm)` e aviso. A linha sai de uma coleta de gasometria (lactato
  sérico avulso não abre linha de gasometria). Duas gasometrias na janela: uma linha cada.
- [ ] `LEUCO: a => b /mm3 (seg n% / bast n%)`.
- [ ] `Outros: <exame> <a> => <b>` com série quando há valor anterior, nos dois leitores.
- [ ] O nó "Montar resposta" (e "Ler laudo", se mudar) do fluxo exportado fica igual ao `.js`; um teste novo
  compara os dois.
- [ ] `labs_72h.py`: a série da ficha continua igual (rodar os testes dela).

#### 1C. Leitor da evolução anterior e admissão

**Arquivos:** `gerador/evolucao_anterior.py`, `gerador/preparar.py`, `gerador/gerar_admissao.py`,
`tests/test_evolucao_anterior.py`, `tests/test_preparar.py`, `tests/test_admissao.py`,
`tests/fixtures/admissao-ficticia.txt`, `tests/fixtures/evolucao-anterior-ficticia.txt` (novo).

**Interface que produz:** `ler(linhas) -> (leitos, avisos)`; cada leito:
`{nome, documento ("evolução"|"admissão"), data ("dd/mm/aa"), admissao_uti? (só de admissão, "dd/mm/aaaa"),
internacao?, problemas, historia, antecedentes, muc, alergia?, peso_kg?, altura_cm?, dispositivos, uso,
uso_nao_lido, exames_complementares, exame_fisico, plano_anterior, laboratorio_anterior, impressao_anterior}`,
nas formas do contrato (seção 2). `main()` continua imprimindo `{"leitos", "avisos"}`.

- [ ] Lê o texto da seção 3 (fixture) e devolve os blocos da seção 2: ida e volta sem perda.
- [ ] Rótulos da história (`História da Moléstia Atual (HMA):`, `HMA:`, `HPMA:`, `HAP:`, `Admissão`,
  `Readmissão:`), dos antecedentes (`AP:`, `Antecedentes`), da medicação (`MUC:`, `Medicações de uso domiciliar:`,
  `Medicamentos de uso domiciliar:`) e `Alergias:`/`ALERGIAS:`; a linha segue com o rótulo que tem.
- [ ] Peso: `Peso: 66 kg | Altura: 1,53 m.`, `Peso aprox.: 70kg.`, `Composição corporal: Altura 170 cm | Peso 80
  kg`, `Peso aprox.: 70kg // Altura: 170cm` → `peso_kg` e `altura_cm` (m vira cm); a linha sai do bloco.
- [ ] Dispositivos nas quatro formas viram objeto; outra forma (`Sim. (01/01/26 - Atual)`, `Outros - AVP...`) fica
  texto. Uso nas formas da seção 3 vira `uso`; linha fora da forma vai para `uso_nao_lido` e gera aviso.
- [ ] Admissão (`ADMISSÃO UTI 2 - 31/12/25 NOTURNO`): `documento = "admissão"`, `admissao_uti` pela data do
  título; saem a linha `Admissão (<data>): ...` e o bloco `Sinais Vitais admissão:`; `Exame Físico Geral:` vira
  `exame_fisico`; os demais blocos ficam.
- [ ] Leito de um dígito (`7 - FULANO`) é lido como leito 07.
- [ ] `preparar.py`: o `evolucao_anterior.json` traz os campos novos.
- [ ] `gerar_admissao.py` e a fixture: Uso sem dose, exame com os seis rótulos, título `Exame físico:` aceito.

### Onda 2: contrato e especificação dos documentos (duas unidades em paralelo)

#### 2A. Contrato versão 2 e validação na fronteira

**Arquivos:** `gerador/contrato/plantao.schema.json` (novo), `gerador/contrato.py` (novo), `gerador/validar.py`,
`gerador/schema-plantao.md`, `gerador/exemplo/plantao-exemplo.json`, `tests/test_contrato.py` (novo),
`tests/test_validar.py`, `tests/test_evolucao_completa.py` (novo), `tests/golden/evolucao-exemplo.txt` (novo),
`.github/workflows/testes.yml` (instalar `jsonschema`), e os testes que param de passar com o exemplo novo.

- [ ] Esquema: todos os campos de hoje (ler `gerador/schema-plantao.md`, `validar.py` e os campos que o motor e a
  ficha leem) mais os da seção 2. `Draft202012Validator.check_schema` aceita o esquema.
- [ ] `validar_estrutura`: mesmo veredito do `jsonschema` no exemplo e em 12 casos errados (tipo trocado, campo
  faltando, chave desconhecida, enum, item de lista); o teste é pulado onde não há `jsonschema`.
- [ ] `validar.py` chama `validar_estrutura` primeiro e traz as regras novas da seção 2, cada uma com teste.
- [ ] Exemplo na versão 2, com o texto da seção 3.
- [ ] `tests/test_evolucao_completa.py`: `motor.build(exemplo)` = golden (com `ATUALIZAR_GOLDEN=1` regrava); e
  cada linha do golden casa com a gramática da seção dela (uma expressão por linha-padrão de R1 a R12), na ordem.
- [ ] `gerador/schema-plantao.md`: guia do contrato versão 2, com a tabela gerada por `contrato.py --doc` (teste:
  rodar de novo não muda o arquivo), a proveniência e as seções Peso, Bombas e ficha atualizadas (bomba depois do
  BH, só doses; peso nos antecedentes).
- [ ] Suíte inteira verde, menos `tests/test_pagina.py` (unidade 3A).

#### 2B. Testes dos documentos e links das skills

**Arquivos:** `tests/test_skills.py` (novo), `tests/test_fonte_unica.py` (novo), `tests/test_doutrina.py`,
`.claude/skills/<nome>` (oito links para `../../skills/<nome>`).

- [ ] `test_skills.py`, um teste por skill (subTest com o nome): frontmatter só com chaves aceitas no envio ao
  claude.ai (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`); `name` = pasta,
  minúsculas, dígitos e hífen, até 64; `description` de até 1.024 caracteres, com o que faz e quando usar ("Use
  quando" ou "Usar quando"); corpo do `SKILL.md` com até 150 linhas; todo link relativo e todo caminho de arquivo
  citado em crase existem; cada arquivo de `references/` é citado no `SKILL.md`; nenhum arquivo da skill cita
  caminho que não existe; o link `.claude/skills/<nome>` existe e resolve.
- [ ] `test_fonte_unica.py`: os títulos de seção da evolução (`Sinais vitais + balanço`, `Evolução / Eventos`,
  `Impressão / Problemas ativos`, `Plano terapêutico e Condutas`, `Exames Complementares:`, `Dispositivos:`) e os
  limiares do motor aparecem em um único `.md` de regra: `docs/BRIEFING.md` (ficam de fora da conta: `docs/DECISOES.md`,
  `docs/PENDENTE.md`, `docs/superpowers/`, `references/amostras/`, e o guia `gerador/schema-plantao.md` para nomes
  de campo); nenhum `.md` traz "Terapias vigentes" como seção a escrever, série com `->`, "7 blocos", "6 seções",
  `LEITO XX —`; os títulos do `motor.TITULOS` e os limiares de `motor.LIMIARES` estão no BRIEFING; o BRIEFING traz
  as doze partes na ordem.
- [ ] `test_doutrina.py`: limiares cobrados só no BRIEFING; o resto fica.
- [ ] Estes testes nascem vermelhos e fecham na onda 3. Relatar quais falham e por quê.

### Onda 3: documentos, skills e página (em paralelo)

Regras de todas (seção F da página): afirmativa; só o que muda o que o agente faz; sem histórico, sem data de
decisão, sem regra repetida de outro arquivo. Cada `SKILL.md`: frontmatter com `name` e `description` (o que faz e
quando usar, em terceira pessoa, caso principal primeiro); corpo curto que roteia (entradas, passos com o comando de
cada um, onde está o detalhe); detalhe em `references/`, cada arquivo com link no corpo dizendo o que traz e quando
abrir; conta em script. Feito quando: os testes de `tests/test_skills.py` e `tests/test_fonte_unica.py` do seu
arquivo passam, e um agente novo, só com a skill, responde certo a três perguntas de uso (o revisor faz).

#### 3A. Página de extração (`extracao-web/`)
**Arquivos:** `extracao-web/extracao-controles-labs-prescricao.html`, `extracao-web/README.md`,
`tests/test_pagina.py`, `tests/pagina/teste_pagina.js`.
- [ ] O bloco da página volta a ser igual ao do motor (sem peso, Infusões depois do BH, Sup O2, nome da perda,
  UR e CR separados dos eletrólitos, `Gaso <tipo> (...)`, `(seg n% / bast n%)`); o JSON sai com `meta.contrato: 2`;
  o README descreve a página e aponta o BRIEFING e o guia do contrato.

#### 3B. Documentos do núcleo
**Arquivos:** `docs/BRIEFING.md`, `docs/formato-entrega.md`, `docs/DECISOES.md`, `docs/PENDENTE.md`,
`docs/instrucoes-projeto.md`, `CLAUDE.md`, `README.md`, `PROJECT_ANATOMY.md`,
`docs/superpowers/plans/2026-11-29-exames-navegador.md` (só a linha 111).
- [ ] `docs/BRIEFING.md`: o modelo único. Sinais; as doze partes na ordem, cada uma com o padrão, as variações que
  ele usa e o que fica de fora (seções R e A da página, com as decisões da seção 3 deste plano); limiares; o que
  muda a cada plantão; admissão (modelo e a passagem para evolução, A17); leitura (ilegível vira `?`, medido
  separado de inferido).
- [ ] `docs/formato-entrega.md`: só o Word (página, fonte, nomes de arquivo, o que se entrega: evolução em `.docx`;
  ficha em `.docx` e `.pdf`) e a ficha-cola; conteúdo da evolução por link para o BRIEFING.
- [ ] `docs/DECISOES.md`: entram 13/12 e 20/12 (admissão chega preenchida), 15/12 (gasometria arterial ou venosa,
  7 itens), 24/12 (evolução completa, correções dos prints, evolução só em Word, grafia de siglas) e as decisões
  deste plano (contrato 2, motor em `gerador/motor/`, links em `.claude/skills/`); as de 11/10 ("7 blocos") e
  02/11 (UR e CR na linha dos eletrólitos) ganham a nota de que foram trocadas.
- [ ] `docs/instrucoes-projeto.md` sobe para v1.5 (citada no DECISOES).
- [ ] `CLAUDE.md`: fica a seção "Posição do Claude" como está; ordem de leitura; regras de processo (janela, sync,
  entrega, conferir, git); o formato sai daqui e fica o caminho do BRIEFING. As regras de aprovação dele (merge com
  "prosseguir", plano antes do irreversível) ficam.
- [ ] `README.md` e `PROJECT_ANATOMY.md`: pastas e comandos atuais.

#### 3C a 3I. Skills
| Unidade | Arquivos | Fica na skill | Sai |
|---|---|---|---|
| 3C `plantao` | `skills/plantao/**` | roteiro do plantão: sync, preparar, evolução anterior (blocos fixos), exames, folha, prescrição, JSON, gerar, conferir, mensagem | regras de formato repetidas |
| 3D `admissao-uti` | `skills/admissao-uti/**` | entradas, como montar a nota (formato no BRIEFING), comando, nome do arquivo; a nota chega preenchida | modelo próprio, exemplo real, rótulo vazio |
| 3E `ler-folha-de-controle` | `skills/ler-folha-de-controle/**` (menos `references/amostras/`) | reconhecer a folha, janela, mapa de extração para os campos do contrato (`vitais`, `ganhos`, `perdas` com o nome da folha, `sup_o2`, `dieta`, `evacuacao`, `infusoes_continuas`) | modelos de saída (A, B, C), limiares, exemplo do modelo antigo |
| 3F `gravar-no-banco-sasi` | `skills/gravar-no-banco-sasi/**` | ingestão no banco SASI, SÓ com pedido explícito; referências do banco (contrato, o que extrair, auditoria, tabelas e códigos), passagem de turno e prescrição ordenada, com os sinais do BRIEFING | `00`, `04`, `06`, a saída "exportar evolução" (é a skill plantao), a linha de SOFA na evolução, o caminho de outro repositório |
| 3G exames | `skills/ler-exames-pelo-chrome/**`, `skills/ler-exames-pelo-n8n/**`, `n8n/exames/README.md` | cada uma: quando usar, como chamar, o que volta (só os itens das linhas do Laboratório, com o período desde a internação atual) | o que as duas repetem vai para `n8n/exames/README.md` |
| 3H `interpretar-ecocardiograma` | `skills/interpretar-ecocardiograma/**` | o mesmo conteúdo clínico, no formato | texto fora da seção F |
| 3I `calcular-hemodinamica` | `skills/calcular-hemodinamica/**` (o script fica como está) | idem | idem |

Arquivos de referência com nome pelo conteúdo (sem número na frente) quando a unidade renomear; o `SKILL.md` aponta
cada um. O frontmatter da skill do sasi mantém o texto "SÓ com pedido explícito" (teste).

## 5. Verificação (fase 4)

- `python3 -m unittest discover -s tests` e os dois `node --test`: verdes.
- `tests/test_fonte_unica.py`: cada regra do formato em um arquivo.
- `tests/test_evolucao_completa.py`: a evolução do exemplo, linha a linha, contra a gramática do formato; leitura
  humana do golden contra as seções R e A da página.
- Documentos × código: títulos, limiares, campos do contrato e comandos citados existem e batem.
- Revisão adversarial por dimensão (dados e contrato, formato do texto, skills, documentos); corrigir e repetir.

## 6. Pontos em aberto (vão para a descrição do pedido)

1. Cateter e máscara de O2 continuam entre parênteses no SpO2; a página só tira dali o alto fluxo.
2. O colchete `[KDIGO n pelo débito]` continua na linha do débito urinário.
3. Droga por kg em bomba sem peso sai com a vazão em ml/h.
4. Fechado em 25/12/2026 pela evolução real de 20/12/2026, editada por ele: linha de peso, de alergias ou do Uso em
   outra forma, que o leitor lê inteira numa linha só, sai como na anterior enquanto o valor for o mesmo; a forma da
   seção 3 é a do paciente novo e a de quando o valor muda.
5. Fechado por ele em 25/12/2026: teste de referência com o dado real dele, lido de pasta fora do repositório, que é
   público; os exemplos fictícios ficam só para o CI.
6. Página `extracao-web`: alinhada ao bloco do motor; não lê os blocos fixos (quem preenche é o leitor da evolução
   anterior).
7. Formatação visual do Word: rodada seguinte.
