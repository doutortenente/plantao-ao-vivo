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
| Modelo da nota, o que entra em cada parte, linha sem fonte | `docs/BRIEFING.md`, seção `## Admissão` (abrir antes de escrever) |
| Leitura de manuscrito e fontes que divergem | `docs/BRIEFING.md`, seção `## Leitura` |
| Página, fonte e nomes dos arquivos Word | `docs/formato-entrega.md` |
| Folha de controle | `skills/controles-vitais-janela/SKILL.md` |
| Laboratório pelo Banco de Resultados | `skills/exames-navegador/SKILL.md` (Chrome) ou `skills/exames-lab/SKILL.md` (n8n) |

## Passos

1. **Arrumar o material.** Pôr os arquivos em `entrada/` e rodar
   `python3 gerador/preparar.py entrada/ --saida saida/preparo`. O `saida/preparo/manifest.json` diz o que cada arquivo
   é; relatório de origem, foto e o que sair como `outro` se leem no original.
2. **Preencher.** Leito ou paciente sem identificação: perguntar a ele antes de escrever. Percorrer as fontes da tabela
   abaixo até cada linha do modelo ter o seu dado; o que falta num documento se procura nos outros. O ditado dele vale
   sobre os documentos; entre documentos, vale o mais próximo da chegada à UTI.
3. **Contas.** Dose de bomba, D do antibiótico e ClCr saem do motor: escrever em `saida/contas.json` o `meta.data` e o
   leito com `idade_sexo`, `peso_kg`, `altura_cm`, `laboratorio`, `infusoes_continuas`, `uso`, `alergia`, `terapias`
   (a prescrição e o que ele mandou iniciar, com a profilaxia) e `conduta` (o plano), na forma de
   `gerador/schema-plantao.md`, e rodar
   `python3 gerador/motor/evolucao.py --file saida/contas.json`. Os `ALERTA:` da saída (alergia, TEV, duplicidade) vão
   para o chat.
4. **Escrever** a nota em `saida/nota.txt`, no modelo do BRIEFING. O título de seção fica sozinho na linha, com a
   grafia de lá: é por ele que o gerador reconhece a seção. Na admissão o gerador recusa `?`: valor ilegível conta como
   dado sem fonte e segue a seção `## Admissão`.
5. **Conferir a leitura.** `python3 gerador/evolucao_anterior.py saida/nota.txt` lê a nota como o plantão de amanhã vai
   ler. Certo: `"avisos": []`, cada bloco no seu campo e `alergia`, `dispositivos` e `uso` completos, como
   `gerador/schema-plantao.md` exige; o que falta nesses três sai sem aviso. Aviso cita a linha fora da forma: acertar
   e rodar de novo. A evolução de amanhã não sai sem esses três: o que nenhuma fonte traz, ou está ilegível, perguntar
   a ele antes de gerar.
6. **Gerar.** `python3 gerador/gerar_admissao.py saida/nota.txt saida/` escreve
   `saida/DD-MM-AA-utiN-admissao-leitoLL.docx`, com o nome tirado das duas primeiras linhas, e o PDF de conferência. Nota
   refeita: passar o nome com sufixo, `saida/DD-MM-AA-utiN-admissao-leitoLL-v2.docx`. Pronto quando a saída é 0; cada
   `ERRO:` diz a linha a acertar.
7. **Olhar** todas as páginas do PDF, contra `docs/formato-entrega.md`.
8. **Entregar** o Word. No chat:
   - até 3 linhas com o que muda conduta, cada alerta uma vez;
   - "Conferir";
   - conduta destilada: ações-chave, doses e metas com fonte.

## De onde sai cada dado

| Parte da nota | Fontes, na ordem |
|---|---|
| Problemas | ditado dele; indicação de UTI no relatório de origem; folha e laboratório (PA, lactato, FiO2) |
| Retrato da chegada | ditado; admissão da enfermagem; primeira coluna da folha de controle |
| História | relatório de origem, ficha do PS, ditado |
| Antecedentes, medicações de casa, alergias | relatório de origem, admissão da enfermagem, receita; nas medicações, anticoagulante e antiagregante primeiro |
| Peso e altura | folha de controle, prescrição, admissão da enfermagem, laudo de EcoTT |
| Dispositivos | admissão da enfermagem, folha de controle |
| Uso | prescrição do dia e folha de controle: a bomba correndo na folha conta como em uso |
| Sinais vitais da chegada | folha de controle; admissão da enfermagem |
| Exame físico | ditado; admissão da enfermagem |
| Exames | laudos; laboratório pelo Banco de Resultados; traçado do ECG (valores impressos pelo aparelho) |
| Plano | conduta ditada, inteira; depois o que o material sustenta (abaixo) |

O plano começa pela conduta que ele ditou. Somam-se a ela, com lastro no material:
- investigação pedida no relatório de origem ou no laudo;
- consequência de dado documentado: alergia que interfere no tratamento, duplicidade ou interação com a medicação de
  casa, dispositivo;
- contingência para problema documentado;
- meta numérica da fonte ou a usual do problema (PAM >= 65 mmHg no choque).

## Casos especiais

- **Reinternação na UTI:** a abertura leva a frase da reinternação (`docs/BRIEFING.md`, parte 2); o motivo entra no
  problema 1 e a internação anterior, com as datas, nos antecedentes.
- **Vindo de outra UTI:** conta 1º dia nesta UTI; hospital, datas e motivo da internação de lá entram nos antecedentes.
- **Pós-operatório imediato:** o problema 1 é o procedimento com a intercorrência; a cirurgia e a data entram na HPMA.
