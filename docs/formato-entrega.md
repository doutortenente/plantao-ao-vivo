# Formato de entrega: os Word do plantão

Aparência, nome dos arquivos, o que se entrega e a ficha-cola. O texto da evolução e da admissão está em
`docs/BRIEFING.md`. Fonte, tamanhos, cinzas, fios e margens são constantes de `gerador/estilo.py`.

## O que se entrega

| Documento | Arquivo | Gerador |
|---|---|---|
| Evolução | `DD-MM-AA-utiN-evolucoes-<turno>.docx` | `gerador/gerar_docx.py` |
| Ficha-cola | `DD-MM-AA-utiN-ficha-cola-<turno>.docx` e `.pdf` | `gerador/gerar_docx.py` |
| Admissão | `DD-MM-AA-utiN-admissao-leitoLL.docx` | `gerador/gerar_admissao.py` |

- A evolução vai só em Word. O PDF dela que fica em `saida/paginas/` é de conferência.
- Data, unidade e turno do nome vêm de `meta` no JSON; na admissão, das duas primeiras linhas da nota.
- Arquivo refeito depois de entregue ganha sufixo: `-v2`, `-v3`.

## Comum aos três

- Times New Roman 10, texto preto. Destaque só em negrito: linha do paciente, títulos, rótulos, contagem de limiar e
  alertas.
- A impressora do plantão imprime só a frente: cada página é uma folha.

## Evolução

- A4 retrato, margens de 2,0 cm nas laterais e 1,8 cm em cima e embaixo. Cada paciente começa em página nova.
- Título de seção em negrito com filete fino, 7 pt antes e 2 pt depois; linha com 0,5 pt depois. O espaçamento enxuto
  evita a folha com 2 ou 3 linhas soltas.
- Rótulo em negrito até os dois-pontos, inclusive com hora entre parênteses (`Gaso arterial (01/01 05:40):`).
- Subitem `=>` com recuo de parágrafo.
- Um leito pode passar de uma página.

## Admissão

A4 retrato, margens de 1,25 cm à esquerda, 1,34 cm à direita e 2,5 cm em cima e embaixo, espaçamento simples. O plano
fica inteiro na mesma página.

## Ficha-cola

A4 paisagem, **1 folha por leito**, montada por `gerador/ficha_cola.py` a partir do bloco `ficha` de cada leito
(`gerador/schema-plantao.md`). Margens de 1,0 cm nas laterais, 0,8 cm em cima e 0,7 cm embaixo.

**Tamanhos:** corpo 10, com rótulos e contagem um ponto abaixo; nome 13; número do leito 20; rótulo LEITO 8.
**Cinza, só de fundo:** faixa nos títulos, linha sim, linha não nas grades, coluna de rótulo da prescrição. Alergia,
alertas, contagem e BH em caixa.
**Texto:** só dado do paciente. Fonte e dúvida de leitura vão para o "Conferir", no chat.

### Cabeçalho

- Caixa com o número do leito e, ao lado, o nome.
- Linha seguinte: `D3 UTI`, `Idade:`, `Sexo:`, `Peso:` e `Altura:`. Peso e altura aparecem sempre; ausente = `?`.
- `HD:` as hipóteses diagnósticas; `Disp.:` os dispositivos presentes, com a data.
- À direita, `ALERGIA:` em caixa preta, maiúsculas e negrito (sem alergia: `Alergia: nega`, sem caixa), turno e data.

### Coluna 1: CONTROLES

- Sinais vitais em grade de 2 colunas, Máx - Mín, com a contagem na mesma linha. `Dx` é a glicemia, em linha própria.
- BALANÇO em grade: Diurese, perdas e BH; com peso, o débito em ml/kg/h com o KDIGO pelo débito; Evac.
  - Cada perda sai com o nome inteiro; as formas curtas são `Resíduo` (resíduo gástrico), `SNG` (débito SNG) e `UF`
    (UF (CVVHDF)).
  - As de diurese vão somadas em Diurese; as fecais (evacuação, fezes), em Evac.
- LABORATÓRIO: série de 72 h, `Hb 9,6 => 7,8 => 8,3`, eletrólitos também em série, um grupo por linha, com as datas no
  título (`gerador/labs_72h.py`). Com peso, a linha `ClCr 26 ml/min (Cockcroft-Gault)`, do motor.

### Coluna 2: PRESCRIÇÃO

A prescrição inteira: todo item que o paciente está recebendo, um por linha, inclusive pele, tópicos e sintomáticos. A
mesma droga em duas doses pode dividir a linha. Nome da droga em negrito; droga, dose, via e frequência.

- **INFUSÕES E TERAPIAS**: DVA, sedação, ATB com o D e o início, VM/O2, dieta/NPT, TRS.
  - Bombas: do motor (`infusoes_continuas`), uma linha por bomba com o que corre agora:
    `Hyponor 16 mg/250 ml · 2 ml/h · 0,03 mcg/kg/min`. Droga fora da tabela do motor, escrita à mão no mesmo rótulo,
    fica depois das do motor.
  - DIETA em TNE leva a água pela sonda: `Fresubin HP Energy 60 ml/h SNE · Água 200 ml 6/6 h`.
  - VM com altura leva o volume alvo pelo peso predito: `VC 6 - 8 ml/kg (PP 46 kg): 276 - 368 ml`.
- **POR SISTEMAS**: Neuro, CV, Resp, TGI, Renal, Endócrino, Analgesia, Profilaxia e SN.
  - PROFILAXIA = TEV + LAMG. IBP e anti-H2 escritos em outro sistema vão para lá pelo gerador.
- O gerador tira os horários de administração, a aferição de glicemia e a escala de correção. Insulina em horário fixo
  ou em bomba fica.

### Coluna 3

- PENDÊNCIAS com □: de 3 a 7, uma linha cada, tiradas do plano e das condutas das evoluções anteriores dele e do que ele
  ditar no plantão. O que ele ditar entra também na PRESCRIÇÃO (coluna 2).
- ACM, com o título "ACM · a princípio suspenso": "a critério médico" é item suspenso até ele decidir, e fica fora da
  conta de drogas em uso. SUSPENSOS logo abaixo.
- SE NECESSÁRIO, quando a coluna 2 enche.
- EXAMES, e ANOTAÇÕES / NOVOS EXAMES com as linhas que couberem.

### Faixa de baixo

- EXAME FÍSICO sob as colunas 1 e 2, em 6 quadros: NEURO, RESPIRATÓRIO, HEMODINÂMICA, RENAL · METABÓLICO,
  TGI · NUTRIÇÃO, INFECTO · PELE. □ para marcar, ____ para escrever e a hora na faixa.
- INTERCORRÊNCIAS, CONDUTAS E PASSAGEM sob a coluna 3, em 6 linhas.

### Ajuste em 1 folha

O gerador mede no LibreOffice com 1,5 cm de folga no pé, porque o Word renderiza mais alto. Quando a folha passa:

1. corta linhas de anotação (de 14 até 0);
2. deixa o exame físico compacto, com 4 linhas de intercorrências;
3. desce o corpo: 10, 9,5, 9;
4. repete com menos ar entre as linhas, depois com o SN na coluna 3, depois com os dois.

A prescrição fica inteira em todos os passos. Se nada couber, o gerador sai com código 3: encurtar o texto das
pendências e dos exames.

## Conferência

`gerador/gerar_docx.py` roda `gerador/conferir.py` no fim. Ele confere:

- 1 folha por leito na ficha-cola;
- fonte, tamanhos aprovados, texto preto, fundo e fio em preto, branco ou cinza;
- texto limpo: sem "(revisar)" e sem travessão entre números; na evolução, também sem seta ↑ ↓ e sem nota de leitura.

| Código | Significa |
|---|---|
| 0 | pronto para olhar as páginas e entregar |
| 2 | recusado antes de gerar: JSON com erro no `validar.py`, leito sem o bloco `ficha`, ou máquina sem LibreOffice ou `pdfinfo` |
| 3 | a ficha-cola passou de 1 folha |
| 4 | a conferência achou erro; com `--sem-ajuste`, também quando falta o LibreOffice para contar as folhas |

Entrega = código 0 e todas as páginas de `saida/paginas/` olhadas.

## Conferência com as evoluções reais

`python3 gerador/conferir_real.py <pasta do plantão>` lê cada evolução e admissão da pasta (`.docx` ou `.txt`, também nas
subpastas), leito a leito, e confere:

- blocos fixos: o que o leitor lê cabe no contrato, e o motor escreve de volta as mesmas linhas;
- conservação: toda linha com texto tem destino num campo lido, num aviso ou numa seção que se refaz a cada plantão;
- sinais vitais + balanço e laboratório: cada linha na forma que o motor escreve.

Ele também lista, sem reprovar, a linha de exame físico, eventos, impressão e plano escrita em outra forma e o que mudou
nos blocos fixos entre duas evoluções do mesmo leito. A tela traz arquivo, leito, bloco e número da linha; `--texto`
mostra as linhas.

- `0`: nenhuma linha se perde e, nos documentos de 20/12/2026 em diante, os blocos fixos voltam iguais, dentro do
  contrato, e as linhas do motor estão na forma. Documento de antes dessa data tem a diferença só listada.
- `1`: o contrário, documento dessa data em diante sem bloco fixo, evolução ou admissão que o leitor não lê, ou nada para
  conferir na pasta.

Sem data no título, vale a do começo do nome (`dd-mm-aa`) do arquivo ou da pasta; sem nenhuma, o documento é cobrado
como novo.

O mesmo pelos testes: `PLANTAO_REAL=<pasta do plantão> python3 -m unittest tests.test_plantao_real`.
