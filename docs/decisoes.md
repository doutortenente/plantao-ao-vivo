# Decisões

O que vale hoje e por quê. O detalhe de cada mudança está no histórico do git.

## Decisões dele (o que vale)

| Data | Decisão |
|---|---|
| 27/09/2026 | Doc do plantão só com sinais vitais, laboratório e prescrição; alertas no chat, uma vez só. |
| 10/10/2026 | Ficha-cola tem de trazer TODOS os sinais vitais e o balanço, não versão resumida. |
| 10/10/2026 | Ficha-cola = 1 folha por leito (paisagem); evolução pode ter mais de uma página. |
| 11/10/2026 | Sinais vitais em 24 h, não só o turno noturno. |
| 11/10/2026 | Evolução só com o que importa (6 blocos desde 21/11/2026); sem repetir identificação, história, dispositivos, exames antigos. |
| 11/10/2026 | Times New Roman 10, negrito mantido, visual limpo. |
| 11/10/2026 | Repositório próprio `plantao-ao-vivo`, independente, sem symlinks. |
| 11/10/2026 | Admissão com skill própria (hoje `escrever-admissao-uti`), no padrão das evoluções reais dele: sem escore, sem rodapé, sem "Exame físico por sistemas"; entrega em Word Times New Roman 10. |
| 12/10/2026 | O projeto do claude.ai sincroniza o `plantao-ao-vivo`; as instruções do projeto ficam versionadas em `docs/instrucoes-projeto.md` (hoje v1.5, de 26/12/2026). |
| 19/10/2026 | Admissão em A4 (não Carta), margens 1,25 / 1,34 / 2,5 cm. |
| 19/10/2026 | ATB: dia de início = D0 (iniciou ontem: ontem D0, hoje D1). UTI: dia da admissão = D1. O motor calcula os dois. |
| 19/10/2026 | Plantão roda no projeto do claude.ai (hooks do Claude Code não valem lá): as regras viram script, teste e CI. |
| 19/10/2026 | Exceções aprovadas ao "TNR 10 em tudo", só na ficha-cola: 8 (rótulo LEITO), 9 (rótulos e flags), 13 (nome), 20 (nº do leito) e o "– " de EXAMES. |
| 19/10/2026 | Mudanças entram por branch + PR com CI; o merge na `main` é de uma vez, com o "prosseguir" dele. |
| 11/11/2026 | Ficha-cola, cabeçalho: `HD:` no lugar de Dx para hipóteses (JSON `hd` no leito e opcional `ficha.hd`; `diagnostico` e `ficha.dx` aposentados). Idade/Sexo legíveis; `Peso`/`Altura` no cabeçalho. Balanço da ficha sem Ganhos. `vitais.Dx` = glicemia. |
| 07/11/2026 | Ficha-cola, opção A ("faixas cinza"), escolhida entre 3 no canvas: título em faixa cinza, linha sim/linha não em cinza, alergia e alertas em caixa; o cinza é só de fundo e o texto continua preto. Embaixo, EXAME FÍSICO em 6 quadros por sistema no lugar da grade CONTROLES DO PLANTÃO, sem a faixa de bundle (FAST HUGS BID): ele mandou tirar. Folha cheia: o exame fica compacto antes de a fonte descer. |
| 01/11/2026 | Peso no plantão (item 2 das melhorias): o motor calcula a dose das bombas pela diluição da prescrição (tabela e contas do app calculadoras-uti), o débito em ml/kg/h com KDIGO pelo débito, o ClCr (Cockcroft-Gault) e, em VM, o peso predito com o VC de 6 a 8 ml/kg. Nada por kg de cabeça. |
| 21/11/2026 | ACM = "a critério médico" = a princípio suspenso: bloco próprio; não conta como droga em uso (Clexane + Xarelto ACM não são 2 anticoagulantes). |
| 21/11/2026 | PROFILAXIA = TEV + LAMG: o pantoprazol vai em PROFILAXIA, não em TGI. |
| 21/11/2026 | Evolução sem "Terapias vigentes" (a ficha-cola traz a prescrição); texto conciso e assertivo: eventos só com fatos, leitura na Impressão, plano com ordens curtas. |
| 21/11/2026 | Outputs do plantão no OneDrive, em `000_PLANTÂO_AO_VIVO/<plantão>/outputs` (uma pasta de outputs só); arquivo refeito com sufixo `-v2`, `-v3`. |
| 22/11/2026 | Ficha-cola com TODOS os itens da prescrição, um por linha (pele, tópicos, sintomáticos também): acabou a regra de 11/10/2026 que os tirava. ACM na coluna 3. |
| 22/11/2026 | Laboratório da ficha-cola em série de 72 h. |
| 22/11/2026 | Pendências da ficha tiradas das evoluções anteriores dele (o plano), mais as condutas que ele ditar no plantão. |
| 22/11/2026 | OneDrive: o Claude baixa o material no começo do plantão e sobe a entrega no fim. Sem timer: nada roda sozinho (o de 2 min saiu no mesmo dia, a pedido dele). Era rclone; desde 26/12/2026 é o conector Composio. `000_PLANTÂO_AO_VIVO/` só com o plantão vigente: a cada rodada da skill do OneDrive, os anteriores com 12 h sem mexida vão para `Plantao-ao-vivo-historico/` (ideia dele). |
| 12/10/2026 | Ficha-cola: modelo novo aprovado — hipóteses no cabeçalho (hoje rótulo **HD:** e JSON `hd`; na época imprimia como Dx), prescrição em 2 blocos (infusões/terapias + por sistemas), controles em grade, PDF junto. Profilaxia só TEV/LAMG. Folha que estoura no Word = erro grave. |
| 29/11/2026 | Evolução: sinais vitais + balanço com um item por linha (ele desfez à mão a linha única nos leitos 02 e 03 de 28/11); o débito urinário fica na linha da diurese. |
| 29/11/2026 | Laboratório do plantão direto do Banco de Resultados, sem ele baixar PDF: na aba do Chrome, na sessão dele, ou pelo n8n (hoje, as duas na skill `buscar-exames`). |
| 23/12/2026 | Peso e altura são dois números do leito (`peso_kg` e `altura_cm`), sem fonte e sem data, como na evolução real dele. Sai o bloco `peso` com fonte e data (01/11/2026) e o aviso de peso antigo; o validador recusa o bloco antigo. |
| 23/12/2026 | A esteira automática (desativada desde 27/11/2026) sai do repositório. |
| 02/11/2026 | Evolução sem "Ingesta hídrica"; UR e CR seriais na linha dos eletrólitos, que vão sem série; série com " => ". Ficha sem aferição de glicemia, sem escala de correção e sem os horários de administração; em TNE, a DIETA leva a água pela sonda. |
| 28/11/2026 | Janela real: o rótulo é o que a folha cobre; vitais e balanço com coberturas diferentes saem separados. Conferir curto: no máximo 5 itens por leito. |
| 05/12/2026 | Da gasometria, só 7 itens, com a data e a hora da coleta no rótulo; nada do gasômetro entra em outro lugar. |
| 26/12/2026 | Repositório refeito com peças prontas; nomes que dizem o que a coisa faz; testes nos plantões reais; fora do repositório: plantão, documento gerado, a página de extração e exemplo inventado; banco SASI só leitura sem ordem dele. |

## Escolhas da reescrita (26/12/2026)

- Gabarito dos testes reais = plantão de 19/12 (noturno) e 20/12 (diurno), fora do git. O JSON de cada turno foi lido dos
  escaneados, como no plantão de verdade.
- Os nomes dos campos do JSON do plantão não mudaram; mudou quem confere (pydantic).
- As contas saíram da skill do SASI e viraram o pacote `plantao` (`src/plantao/clinica/`).
- Leitor de laudo: um só, em JavaScript, calibrado em 227 laudos, na aba do site, no n8n e na pasta de PDFs. Sem segundo
  leitor em Python.
- Descartados: PyMuPDF (licença AGPL), unoserver (exige servidor), pandas (um dict resolve), rclone (o conector cobre), OCR
  (não lê manuscrito; serviço de fora receberia dado de paciente). Pacotes de cálculo clínico: nenhum confiável, por isso
  drogas de infusão, Cockcroft-Gault, peso predito e KDIGO são tabela própria.

## Mudanças de comportamento aceitas (26/12/2026)

- Campo desconhecido no JSON é recusado, com a mensagem dizendo qual.
- Número negativo mantém o sinal ("-0,5"). Volume negativo e item repetido no balanço viram aviso.
- Série de balanço em máximo/mínimo é recusada: o balanço leva as células.
- O título `#Evolução:` é reconhecido na evolução anterior; cabeçalho e rodapé do Word também são conferidos.
- Da skill do SASI ficou só o que fala do banco. Os modelos de texto dela (evolução longa, passagem de 1 página e
  prescrição em 7 blocos) saíram: a evolução segue `docs/texto-clinico.md` e a prescrição vai na ficha-cola.

## Regras dele que o código passou a cumprir (26/12/2026)

Vinham do gerador antigo, que não as cumpria por inteiro:

- **Item da prescrição não some da ficha** (22/11/2026): rótulo de `lado_direito` que não é SN, ACM nem SUSPENSOS (ex.: NEURO)
  sai na coluna 3 com o próprio título, e o aviso continua. ACM e SUSPENSOS vão sempre para a coluna 3, mesmo que
  `lado_direito` não os cite.
- **Gasometria só com os 7 itens, com data e hora** (05/12/2026): a limpeza extrai só os 7 pares nome-valor, com qualquer
  separador; Na, K, Hb, Hct e glicose saem. Se algum sobra, ou se a linha não tem nenhum dos 7, é erro da validação. Rótulo
  sem a data ou sem a hora também é erro; o ilegível vai com "?".
- **Protetor gástrico em PROFILAXIA** (21/11/2026): uma lista só de IBP e anti-H2 (`clinica/protetores_gastricos.py`) serve à
  ficha e ao alerta de droga repetida.
- Arquivo que não é o painel de exames, ou painel sem paciente, é recusado com o motivo em português (saída 2).

## Em aberto

Para ele decidir:

- Os documentos entregues saíram sem os 6 quadros, os fios, os recuos e 1 leito por página, que o gerador põe: manter?
- Conferir com no máximo 5 itens por leito: o código não corta a lista (esconderia item); quem corta é o Claude. Fica assim?
- Sufixo `-v2` é só instrução da skill: o código guarda a versão anterior em `historico/`. Fica assim?
- A evolução diurna de 20/12 não foi comparada com a entregue, que foi editada no Word: aceitar sem essa comparação?
- Exame pedido há semanas e ainda "pendente" no site: o site marca assim o que foi cancelado?
- n8n como central do plantão (disparar, gerar e entregar sozinho): só a parte dos exames foi feita. Segue ou fica de lado?

Para fazer:

- Importar e publicar no n8n o fluxo novo (`exames-laboratorio/fluxo-exames-banco-de-resultados.json`): o publicado
  em 12/11/2026 é o anterior.
- Com o OK dele, apagar as execuções de teste do fluxo no n8n e os arquivos de teste.
- Atualizar ou apagar as skills da conta claude.ai com os nomes antigos (`sasi-ingest-export`, `admissao-uti`), colar lá as
  instruções v1.5 e salvar `buscar-exames` na conta, para o Claude in Chrome achar fora do projeto.
- O clone do computador dele estava atrasado e com mudanças locais em 22/11/2026: perguntar o que fica antes de atualizar.
- No papel: imprimir 1 folha na impressora do plantão e olhar os cinzas e a ficha com menos ar entre as linhas. No Word:
  conferir a ficha em 1 folha (a medida é do LibreOffice, com 1,5 cm de folga).
- Design system "Plantão ao Vivo" (artefato do claude.ai): acrescentar os cinzas da ficha e trocar a grade de controles pelo
  exame físico.

Limites conhecidos (não são erro):

- Antibiograma por disco-difusão sai "ler no PDF": o texto do PDF perde a coluna.
- A nota de admissão não escreve a linha "Peso:"; o peso entra à mão no JSON do plantão.
- Erro de digitação no comando sai com código 2, o mesmo de "recusado".
