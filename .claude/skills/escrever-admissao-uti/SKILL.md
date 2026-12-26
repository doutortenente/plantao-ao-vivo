---
name: escrever-admissao-uti
description: >
  Escreve a nota de admissão em UTI (1º dia de UTI) do Dr. Nicolas, na voz e no formato das evoluções reais dele, em
  Word Times New Roman 10. Use sempre que ele pedir admissão, admitir leito, nota de admissão ou primeiro dia de UTI, ou
  mandar material de paciente recém-chegado, mesmo sem dizer "skill". Para admissão use esta, e não gravar-no-sasi; a
  evolução diária fica em gerar-evolucao-e-ficha.
---

# Admissão UTI

Nota de admissão do Dr. Nicolas, pronta para colar no prontuário e imprimir. O padrão vem das evoluções reais dele. A nota tem de parecer escrita por ele: de intensivista para intensivista, densa e sem floreio.

## Regras

1. **Zero alucinação.** Só entra dado com fonte legível: documento enviado ou ditado dele. Campo do modelo sem dado fica com o rótulo e nada depois, e ele completa ao canetar. Nunca escrever "[ ]", "não informado", "(revisar)", "?" ou reticências dentro da nota.
2. **Dose, via e posologia só com fonte** (prescrição, relatório, ditado). O item pode entrar sem dose se o nome tiver fonte.
3. **Julgamento acima da letra.** O modelo dá a estrutura. Contradição entre fontes, ou dentro do próprio modelo, se resolve com critério, sem perguntar. Só perguntar quando a resposta muda a nota e não há como decidir (ex.: leito não identificado).
4. **Nada de explicação dentro da nota:** sem mecanismo de ação, sem justificativa didática, sem comentário sobre fonte ou método.
5. **Estilo.** Acentuação completa; CAPS só em siglas e no rótulo ALERGIAS; decimal com vírgula; sem setas ou símbolos decorativos. O "=>" dele só como subitem de problema ou de exame, como nas evoluções.
6. **Não repetir:** alerta já dado na conversa não volta.

## Modelo

`{...}` é instrução e não vai para a nota.

```
{LL} - {NOME COMPLETO}
ADMISSÃO UTI {N} - {DD-MM-AA}

Paciente de {idade} anos{, descritor quando relevante}, em 1º dia de internação em UTI por quadro de:
1. {problema principal, com o dado que justifica UTI}
   => {subitem, quando ajuda}
2. {...}

Admissão ({DD/MM/AA}): {retrato da chegada à UTI}

HPMA: {história até a chegada}

Antecedentes: {...}

Medicamentos de uso domiciliar: {...}

ALERGIAS: {...}

Dispositivos:
IOT - 
CVC - 
Cateter arterial - 
SVD - 
SNE/SNG - 
{Outros - só se houver}

Uso:
Drogas Vasoativas: 
Sedação: 
Antibióticos: 
NPT: 
TNE: 

Sinais Vitais admissão:
PA: {PAS} x {PAD} ({PAM}) mmHg
FC: {valor} bpm
SpO2: {valor}%, {aa / cateter X l/min / VNI / VM FiO2 X% PEEP X}
FR: {valor} ipm
DX: {valor} mg/dl
Temp: {valor} °C

Exame Físico Geral:
- Geral: 
- Sistema Nervoso Central: 
- Sistema Cardiovascular: 
- Sistema Respiratório: 
- Sistema Digestório: 
- Extremidades: 

Exames Complementares:
- {Exame (data hora)}: {resultado resumido}

Plano terapêutico e Condutas:
1. {Sistema}:
- {ação};
2. {...}
{N}. Profilaxias: TEV: {...}; LAMG: {...}; cabeceira {30º ou 45º}.
```

## Como preencher

**Problemas.** Específicos e com o número que justifica UTI: "Urgência hipertensiva (PA {PAS}/{PAD} mmHg na origem)", "IRA - KDIGO I". Nunca diagnóstico nu.

**Admissão.** Retrato da chegada em 2 a 4 linhas, na voz dele: "Admito paciente em leito de UTI devido a ...", "Chega do PS em ar ambiente, orientado, PA {PAS}/{PAD} mmHg (PAM {PAM}), FC {valor} bpm, com SNG aberta e AVP em MSE." Inclui o achado-chave, o exame-âncora de entrada e a conduta inicial relevante (parecer pedido, ATB iniciado, IOT no PS). Não é a HPMA.

**HPMA.** Um parágrafo cronológico: início, evolução, atendimento de origem (com sinais vitais e exames de lá), indicação de UTI, chegada. Até 6 a 10 linhas; nunca encher para chegar no tamanho. Lacuna na cronologia não se preenche.

**Antecedentes.** Em ordem de relevância para o quadro, em linha única. Tabagismo e etilismo só entram se forem fator de risco do quadro.

**Medicamentos de uso domiciliar.** Genérico (Marca) dose posologia, separados por ";". Anticoagulante e antiagregante vêm primeiro. Sem posologia na fonte, só omitir, sem comentário.

**ALERGIAS.** "Nega", ou os agentes separados por " | ", com a reação quando houver.

**Dispositivos e Uso.** As cinco linhas sempre. "Não." ou "Sim, detalhe (data)." só com fonte. Sem fonte, a linha fica vazia: sem a prescrição, o paciente pode estar com vasodilatador ou sedação na bomba.

**Sinais Vitais admissão.** Primeira aferição na UTI, como escrita na folha. A PAM entre parênteses vem do monitor e é transcrita como está, mesmo que não bata com a fórmula. Valor ilegível: linha vazia. Os sinais vitais não se repetem no exame físico.

**Exame Físico Geral.** Se ele não ditou o exame, usar o histórico admissional da enfermagem (ele altera ao canetar). Vocabulário dele: "descorado 2+/4+, desidratado +/4, anictérico, acianótico, afebril"; "ECG 15, pupilas isocóricas, RFM+, sem déficits focais"; "RCR em 2T, BCNF, perfusão periférica preservada"; "MV+ bilateralmente, sem ruídos adventícios"; "abdome flácido, indolor à palpação, RHA+, DB negativo"; "panturrilhas livres, sem sinais de TVP". Normalidade só se a fonte disser normal. Glasgow só se anotado. Sedado: RASS e pupilas. VM: modo e parâmetros no Respiratório.

**Exames Complementares.** Só o que muda conduta, com data e laudo resumido; achado secundário relevante vai em "=> Demais achados:". ECG com os valores do aparelho; interpretação de traçado por foto não entra.

**Plano terapêutico e Condutas.** É a parte que mais pesa. Numerado por sistema, um item por linha com "- " e ";", com os verbos dele: Solicito, Mantido, Inicio, Suspendo, Reduzo, Aguarda, Realizo, Vigilância de, Seguimento com, Pendente discutir com diarista.
- Primeiro, a conduta que ele ditou, redigida nesse padrão e sem perder nada.
- Depois, o que tem lastro no material:
  - investigação pedida no relatório de origem ou no laudo;
  - consequência direta de dado documentado (alergia que interfere no tratamento esperado, duplicidade ou interação no uso domiciliar, dispositivo);
  - contingência "se X, Y" para problema documentado.
- Meta numérica quando a fonte der o número ou quando for a meta usual do problema (ex.: PAM >= 65 mmHg em choque, SpO2 >= 92%, BH neutro). Sem meta defensável, não inventar.
- A última linha é sempre "Profilaxias: TEV: ...; LAMG: ...; cabeceira 30º." Sem prescrição, os rótulos ficam vazios.

## Entrega

1. Escrever a nota em texto (nota.txt) e gerar o Word: `uv run plantao admissao nota.txt <pasta>`. A nota e a
   pasta ficam fora do repositório. O nome sai do cabeçalho (`DD-MM-AA-utiN-admissao-leitoLL.docx`); o comando já gera o
   PDF, conta as páginas e confere fonte, tamanho, cor, `(revisar)`, `?` e reticências. Saída 2 = nota recusada, 4 =
   reprovada na conferência: corrigir antes de mandar. A admissão anterior de mesmo nome vai para `historico/`.
2. Olhar as páginas do PDF antes de mandar. Se passar de uma folha, o plano vai inteiro para a segunda; isso é aceitável.
3. Mandar o .docx. No chat vão só duas coisas:
   - até 3 linhas de alerta, apenas o que muda conduta ou impediu preencher, sem repetir;
   - a **Conduta destilada**: ações-chave, doses e metas que tenham fonte.
   A nota inteira não vai para o chat, salvo se ele pedir o texto.

Formato, igual ao Word das evoluções dele:
- Página A4 (decisão de 19/10/2026); margens esq. 1,25, dir. 1,34, sup. e inf. 2,5 cm.
- Times New Roman 10 em tudo, espaçamento simples, linha em branco entre seções.
- Negrito só em: as duas linhas de cabeçalho, a frase "Paciente de...", os títulos de seção, os rótulos em linha (Admissão, HPMA, Antecedentes, Medicamentos, ALERGIAS), os rótulos dos sinais vitais, o nome do exame complementar e os sistemas numerados do plano.
- Sem cor, caixa, filete, rodapé ou escore.

A nota não ganha linha "Peso:" sozinha: o peso do 1º dia, se houver fonte, entra depois no JSON do plantão (`peso_kg`).

O Word e o PDF vão para a pasta de entrega do plantão pela skill `arquivos-do-plantao-onedrive`.

## Casos especiais

- **Reinternação na UTI:** "1º dia de reinternação em UTI". O motivo e a internação anterior entram no problema 1 e nos Antecedentes.
- **Transferência de outra UTI:** 1º dia nesta UTI; o histórico (hospital, datas, motivo) vai nos Antecedentes.
- **Pós-operatório imediato:** problema 1 = procedimento + intercorrência; cirurgia e data na HPMA.
- **Fontes conflitantes** (ex.: duas PA sem horário): usar a mais próxima da chegada à UTI. Se o conflito mudar a conduta, vira uma linha de alerta no chat.
