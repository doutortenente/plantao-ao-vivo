---
name: admissao-uti
description: >
  Monta a nota de admissão em UTI (1º dia de UTI) do Dr. Nicolas, preenchida a partir do material do paciente
  recém-chegado, e entrega em Word. Use quando ele pedir admissão, nota de admissão, "admitir leito X" ou primeiro dia
  de UTI, ou mandar material de paciente recém-chegado, mesmo sem citar a skill. A evolução dos dias seguintes é da
  skill plantao.
---

# Admissão em UTI

Entra o material do paciente recém-chegado; sai a nota de admissão em Word, preenchida e pronta para o prontuário.

| O quê | Onde está |
|---|---|
| Modelo da nota, forma de cada linha, sinais | `docs/BRIEFING.md`, seção `## Admissão` (abrir antes de escrever) |
| Leitura de manuscrito e valor ilegível | `docs/BRIEFING.md`, seção `## Leitura` |
| Página, fonte e nomes dos arquivos Word | `docs/formato-entrega.md` |
| Folha de controle | `skills/controles-vitais-janela/SKILL.md` |
| Laboratório pelo Banco de Resultados | `skills/exames-navegador/SKILL.md` (Chrome) ou `skills/exames-lab/SKILL.md` (n8n) |

## Passos

1. **Arrumar o material.** Pôr os arquivos em `entrada/` e rodar
   `python3 gerador/preparar.py entrada/ --saida saida/preparo`. O `saida/preparo/manifest.json` diz o que cada arquivo
   é; relatório de origem, foto e o que sair como `outro` se leem no original.
2. **Preencher.** Percorrer as fontes da tabela abaixo até cada linha do modelo ter o seu dado. Dose, via e intervalo
   saem como a fonte escreve. O ditado dele vale sobre os documentos.
3. **Contas.** Dose de bomba, D do antibiótico e ClCr saem do motor: escrever em `saida/contas.json` o `meta.data` e o
   leito com `idade_sexo`, `peso_kg`, `altura_cm`, `laboratorio`, `infusoes_continuas`, `uso`, `alergia`, `terapias`
   (a prescrição e o que ele mandou iniciar, com a profilaxia) e `conduta` (o plano), na forma de
   `gerador/schema-plantao.md`, e rodar
   `python3 gerador/motor/evolucao.py --file saida/contas.json`. Os `ALERTA:` da saída (alergia, TEV, duplicidade) vão
   para o chat.
4. **Escrever** a nota em `saida/nota.txt`, no modelo do BRIEFING. O título de seção fica sozinho na linha, com a
   grafia de lá: é por ele que o gerador reconhece a seção.
5. **Conferir a leitura.** `python3 gerador/evolucao_anterior.py saida/nota.txt` lê a nota como o plantão de amanhã vai
   ler. Certo: `"avisos": []` e cada bloco no seu campo. Aviso cita a linha fora da forma: acertar e rodar de novo.
6. **Gerar.** `python3 gerador/gerar_admissao.py saida/nota.txt saida/` escreve
   `saida/DD-MM-AA-utiN-admissao-leitoLL.docx`, com o nome tirado das duas primeiras linhas, e o PDF de conferência. Nota
   refeita: passar o nome com sufixo, `saida/DD-MM-AA-utiN-admissao-leitoLL-v2.docx`. Pronto quando a saída é 0; cada
   `ERRO:` diz a linha a acertar.
7. **Olhar** todas as páginas do PDF. Em duas páginas, o plano fica inteiro na segunda.
8. **Entregar** o Word. No chat:
   - até 3 linhas com o que muda conduta, cada alerta uma vez;
   - `Falta:` com os dados que nenhuma fonte trouxe, numa linha;
   - conduta destilada: ações-chave, doses e metas com fonte.

## De onde sai cada dado

A nota chega preenchida: o dado que falta num documento se procura nos outros. A linha cujo dado nenhuma fonte traz sai
da nota e entra em `Falta:`.

| Parte da nota | Fontes, na ordem |
|---|---|
| Problemas | ditado dele; indicação de UTI no relatório de origem; o número que justifica a UTI (PA, lactato, FiO2) |
| Retrato da chegada | ditado; admissão da enfermagem; primeira coluna da folha de controle |
| História | relatório de origem, ficha do PS, ditado; em ordem de data, com os sinais e exames da origem |
| Antecedentes, medicações de casa, alergias | relatório de origem, admissão da enfermagem, receita; anticoagulante e antiagregante primeiro |
| Peso e altura | folha de controle, prescrição, admissão da enfermagem, laudo de EcoTT |
| Dispositivos | admissão da enfermagem, folha de controle; a data é a da passagem |
| Uso | prescrição do dia e folha de controle: a bomba correndo na folha conta como em uso |
| Sinais vitais da chegada | primeira aferição na UTI, com a PAM que a folha traz |
| Exame físico | ditado; admissão da enfermagem, nos rótulos do BRIEFING |
| Exames | laudos com a data; laboratório pelo Banco de Resultados; ECG com os valores impressos pelo aparelho |
| Plano | conduta ditada, inteira; depois o que o material sustenta (abaixo) |

O plano começa pela conduta que ele ditou. Somam-se a ela, com lastro no material:
- investigação pedida no relatório de origem ou no laudo;
- consequência de dado documentado: alergia que interfere no tratamento, duplicidade ou interação com a medicação de
  casa, dispositivo;
- contingência para problema documentado;
- meta numérica da fonte ou a usual do problema (PAM >= 65 mmHg no choque).

## Casos

- **Reinternação na UTI:** a abertura diz 1º dia de reinternação; o motivo entra no problema 1 e a internação anterior,
  nos antecedentes.
- **Vindo de outra UTI:** 1º dia nesta UTI; hospital, datas e motivo entram nos antecedentes.
- **Pós-operatório imediato:** problema 1 = procedimento e intercorrência; cirurgia e data na história.
- **Fontes em conflito:** vale a mais próxima da chegada à UTI; conflito que muda conduta vira linha no chat.
- **Leito ou paciente sem identificação:** perguntar a ele antes de escrever.
