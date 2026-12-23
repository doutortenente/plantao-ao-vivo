# Plantão ao vivo

Do material de um plantão de UTI saem a evolução e a ficha-cola de cada leito, conferidas e prontas para imprimir. Este glossário fixa a palavra de cada conceito usado no caminho entre o papel lido e o papel entregue.

## Language

### Plantão e documentos

**Plantão**:
Um turno de trabalho do médico numa UTI, com a data, a unidade e os leitos sob cuidado dele. É também o conjunto de dados desses leitos, do qual saem os documentos.
_Avoid_: Passagem, caso, lote

**Leito**:
O lugar numerado de um paciente na UTI durante o plantão. O número não identifica o paciente: o leito troca de dono.
_Avoid_: Cama, box, paciente (quando se fala do lugar)

**Evolução**:
O texto do dia de cada paciente, só com o que muda: vitais e balanço, laboratório, exame físico, eventos, impressão e plano.
_Avoid_: Passagem, relatório, prontuário

**Evolução anterior**:
A evolução do plantão de antes no mesmo leito, de onde sai a herança.
_Avoid_: Véspera, histórico, evolução velha

**Ficha-cola**:
A folha única, paisagem, de um leito, que o médico leva no bolso: controles, prescrição inteira, pendências e espaço para anotar.
_Avoid_: Resumo, cola, folha de rosto

**Admissão**:
A nota do primeiro dia do paciente na UTI. É um documento próprio, não uma evolução.
_Avoid_: Evolução de entrada, ficha de entrada

**Conferir**:
A lista curta do que depende do médico para se decidir ou reler, entregue no chat, fora dos documentos.
_Avoid_: Observações, pendências, notas de processo

**ALERTA**:
Risco de segurança achado pelas checagens, como alergia com a droga prescrita. Sai no topo do Conferir.
_Avoid_: Aviso, erro

**Aviso**:
Ponto que alguém precisa olhar e que não impede a entrega. Quando depende do médico, vai para o Conferir; quando é do orquestrador, fica na tela.
_Avoid_: ALERTA (é risco de segurança), erro, recado (é só da montagem)

**Pendência**:
O que o médico precisa fazer ou cobrar naquele leito durante o plantão, em uma linha com ação concreta.
_Avoid_: Tarefa, item para conferir

### Folha de controle, janela e balanço

**Célula da folha**:
O valor de uma hora na folha de controle, como está escrito no papel.
_Avoid_: Campo, dado

**Célula da grade**:
Um sinal vital ou item do balanço com seu nome e valor, como aparece na grade da ficha-cola. Não é a célula da folha.
_Avoid_: Linha do bloco, célula (sozinha, quando puder confundir)

**Janela**:
O intervalo de horas a que os vitais e o balanço se referem. O padrão é de 24 h, das 07 h às 05 h do dia seguinte.
_Avoid_: Período, turno

**Janela real**:
As horas que a folha de fato cobre, e por elas o título é escrito. Vitais e balanço podem ter janelas reais diferentes.
_Avoid_: Janela padrão, janela completa

**Recorte**:
A janela reduzida a um turno porque o médico pediu. Nunca é escolha do agente.
_Avoid_: Janela real, filtro

**Balanço**:
A soma das células de ganhos e perdas da janela, com o saldo (BH). O rodapé da folha só serve para conferir.
_Avoid_: Total da enfermagem, saldo do rodapé

**Motor**:
Quem faz toda a conta do plantão: máximos e mínimos, flags, balanço, dias, doses e janela. Nenhum agente faz conta.
_Avoid_: Calculadora, engine

**Plantão cru**:
O plantão com os números como foram lidos, antes de os dias de antibiótico e de UTI serem contados.
_Avoid_: Plantão original, JSON de entrada

**Plantão preparado**:
O plantão com os dias já contados e escritos nos textos. Preparar de novo não muda nada.
_Avoid_: Plantão processado, plantão final

### Prescrição

**Item da prescrição**:
O que está prescrito numa linha: droga ou cuidado, com dose, via e frequência como escritos. Bomba também é item.
_Avoid_: Medicação, terapia

**Item impresso**:
Um item da prescrição como está no papel, com o número. Todo item impresso está na ficha-cola ou tem motivo escrito para ficar de fora.
_Avoid_: Prescrição lida, linha da ficha

**Prescrição inteira**:
Tudo o que o paciente está recebendo, de infusões a cuidados de pele e sintomáticos, cada um na sua linha.
_Avoid_: Principais medicações, terapias vigentes

**ACM**:
A critério médico: item a princípio suspenso. Não conta como droga em uso, mas conta para alergia.
_Avoid_: Se necessário, SN, SOS

**Se necessário (SN)**:
Item em uso que só é dado quando a condição aparece. SOS quer dizer o mesmo.
_Avoid_: ACM, a critério

**Droga em uso**:
Droga de item prescrito que não está suspenso nem é ACM. É a que conta para profilaxia de TEV e duplicidade.
_Avoid_: Droga ativa, droga vigente

**Droga citada**:
Droga que aparece no texto do item sem ser a que ele prescreve, como em "se dor refratária à dipirona".
_Avoid_: Droga secundária

**Profilaxia**:
As medidas contra TEV e contra lesão aguda de mucosa gástrica (LAMG), e só elas.
_Avoid_: Prevenção, analgesia preventiva

**Lista de drogas**:
A relação única das drogas que as checagens reconhecem, com os outros nomes, o grupo de alergia e a fonte de cada equivalência.
_Avoid_: Dicionário, base de medicamentos

**Equivalência**:
A afirmação de que dois nomes são a mesma droga, como a marca e o genérico. Só vale com fonte.
_Avoid_: Apelido, tradução

**Fora da lista**:
Droga ou alérgeno escrito no material que a lista de drogas não traz. Não quer dizer errado.
_Avoid_: Droga inválida, droga desconhecida

**Alérgeno**:
Cada coisa a que o paciente é alérgico, separada da reação e das negações escritas no campo de alergia.
_Avoid_: Alergia (é o campo inteiro)

**Grupo de alergia**:
As drogas que uma mesma alergia cobre juntas, como as penicilinas.
_Avoid_: Classe terapêutica, família

### Exames

**Coleta**:
O momento em que o material foi colhido do paciente. É a data que vale para todo exame.
_Avoid_: Liberação, data do laudo, data do pedido

**Série de 72 h**:
Os valores de cada exame nos três dias até a última coleta, em ordem, como a ficha-cola imprime.
_Avoid_: Histórico de labs, tendência

**Painel de exames**:
O resultado da leitura do Banco de Resultados feita na aba do navegador do médico.
_Avoid_: Tela, página do lab

**Resposta de exames**:
O resultado da mesma leitura feita sem o navegador, com todos os exames da internação por paciente.
_Avoid_: Retorno, payload

**Amostra da máquina**:
Sangue colhido do circuito de diálise. Não é do paciente e não entra em nenhuma linha dele.
_Avoid_: Amostra do circuito, cálcio pós-filtro

### Contrato do plantão

**Contrato do plantão**:
A definição única do que é um plantão válido: que campos existem, de que tipo são e quais são obrigatórios.
_Avoid_: Schema, layout, modelo de dados

**Forma**:
O nome, a presença e o tipo dos campos de um plantão. Não diz se o valor está clinicamente certo.
_Avoid_: Estrutura, sintaxe

**Coerência**:
Os valores plausíveis e as cópias do mesmo dado batendo entre o leito e a ficha-cola.
_Avoid_: Consistência, validação de conteúdo

**Campo desconhecido**:
Campo cujo nome não está no contrato do plantão. O dado nele não chegaria a documento nenhum.
_Avoid_: Campo extra, chave inválida

**Campo guardado**:
Campo que o contrato do plantão aceita e nenhum documento usa.
_Avoid_: Campo ignorado, campo opcional

**Anotação**:
Registro que o agente faz para si dentro do plantão, como a origem de um dado. Nunca vai para o papel nem para o Conferir.
_Avoid_: Comentário, metadado

### Agentes e montagem

**Orquestrador**:
O agente que conduz o plantão: reúne o material, chama os outros agentes, monta, gera, olha as páginas e entrega.
_Avoid_: Agente principal, coordenador

**Agente de extração**:
O agente que transcreve o material de até 4 leitos, sem analisar.
_Avoid_: Leitor, transcritor

**Agente clínico**:
O agente que faz a leitura do caso a partir do que foi extraído, sem reler o material como fonte de número.
_Avoid_: Analista, revisor

**Parcial**:
O que um agente entrega sobre um leito. São dois por leito: o da extração e o do clínico.
_Avoid_: Rascunho, fragmento

**Montagem**:
A junção dos parciais, da herança e do ditado num único plantão. Não faz conta nem redige texto clínico.
_Avoid_: Merge, consolidação, junção à mão

**Ditado**:
O que o médico ordena ou informa durante o plantão. Vale por cima de qualquer fonte.
_Avoid_: Override, ajuste

**Herança**:
O que passa de um plantão ao seguinte para o mesmo paciente: exame físico, plano, laboratório e peso da evolução anterior.
_Avoid_: Estado do leito, cópia da véspera

**Mesmo paciente**:
A conclusão, tirada do nome e nunca do leito, de que dois registros são da mesma pessoa.
_Avoid_: Mesmo leito, match

**Nome em dúvida**:
Nome de hoje e da evolução anterior que coincidem só em parte. Nada é herdado até alguém confirmar.
_Avoid_: Nome parecido

**Recado**:
Nota da montagem para o orquestrador. Não vai para o Conferir nem para documento.
_Avoid_: Aviso, alerta

**Esteira**:
O caminho automático antigo, da tabela de leitos à ficha-cola sem orquestrador, desativado em 27/11/2026 e
retirado do repositório em 23/12/2026.
_Avoid_: Montagem, pipeline

### Entrega

**Entrega**:
O conjunto de documentos que sai de uma vez para o médico: a evolução com a ficha-cola, uma ficha-cola sozinha ou uma admissão. Passa ou não passa inteira.
_Avoid_: Lote, pacote, exportação

**Rodada**:
Uma tentativa de produzir uma entrega. Termina conferida, recusada ou reprovada.
_Avoid_: Execução, build

**Validação**:
O exame do plantão antes de existir documento: forma e coerência.
_Avoid_: Conferência, checagem

**Conferência**:
O exame automático dos documentos já gerados: fonte, tamanho, texto proibido e 1 folha por leito.
_Avoid_: Validação, Conferir (é a lista do médico), olhar as páginas

**Recusada**:
Rodada que não chegou a gerar documento, porque o plantão não pôde ser lido ou não passou na validação.
_Avoid_: Reprovada, falhou

**Reprovada**:
Rodada que gerou documento, mas ele não passou na conferência ou não coube em 1 folha por leito.
_Avoid_: Recusada, rejeitada

**Conferida**:
Entrega que passou na validação e na conferência automática. Ainda falta alguém olhar todas as páginas, e não prova que foi mandada ao médico.
_Avoid_: Aprovada (é o modelo que o médico aceitou), pronta, liberada

**Retido**:
Documento gerado que não passou. Fica à parte só para se entender o erro e nunca é mandado.
_Avoid_: Rascunho, quarentena

**Recibo**:
A prova de que aqueles documentos, com aquele conteúdo exato, foram conferidos.
_Avoid_: Manifesto (é o inventário do material), log, assinatura

**Liberar**:
Pôr uma entrega conferida na pasta de outputs do plantão, depois de olhar todas as páginas.
_Avoid_: Publicar, subir, copiar para outputs

**Histórico da saída**:
As versões anteriores de uma entrega, guardadas quando sai outra.
_Avoid_: Histórico (sozinho), retido, backup

### OneDrive

**Subir**:
Levar ao OneDrive o que está na pasta de outputs do plantão. Não diz nada sobre ter sido conferido.
_Avoid_: Liberar, entregar, publicar

**Rodada do sync**:
Uma passagem por arquivar, descer, gerar páginas e subir, chamada pelo orquestrador. Fica incompleta quando alguma etapa falha.
_Avoid_: Rodada (sozinha), sincronização automática, timer

**Vigente**:
O lugar do OneDrive reservado ao plantão em curso, o de data mais recente no nome.
_Avoid_: Pasta ativa, atual

**Histórico do OneDrive**:
O lugar do OneDrive para onde vão os plantões anteriores depois de 12 h sem mexida.
_Avoid_: Histórico (sozinho), backup, lixeira

### Regras

**Regra do dono**:
Regra de trabalho que o médico fixou depois de um erro real. Só ele muda.
_Avoid_: Diretriz, boa prática

**Casa da regra**:
O documento em que o enunciado completo de uma regra está escrito e para onde os outros apontam.
_Avoid_: Fonte da verdade, documento mestre
