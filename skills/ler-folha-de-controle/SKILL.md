---
name: ler-folha-de-controle
description: Use quando houver folha de controle de enfermagem da UTI para transcrever (scan, foto ou PDF manuscrito com sinais vitais, balanço hídrico, ganhos e perdas, vazão de bomba), quando uma célula da folha estiver ilegível ou duvidosa, quando o balanço transcrito não bater com o rodapé, ou quando `plantao gerar` disser que as duas leituras divergem.
---

# Ler a folha de controle

Transcrever o que está escrito, célula por célula, com a hora. Máximo, mínimo, soma, balanço, débito, dose e flag são do banco. O leitor não faz conta, nem para desempatar um algarismo.

Modelo da folha: Beneficência Portuguesa, Mod. 0120-01, 2 páginas por leito. Colunas, legenda e onde cada coisa vai: [references/mapa-da-folha.md](references/mapa-da-folha.md). Ler antes da primeira folha.

## Como olhar

1. Imagem da página inteira, 150 dpi:
   `uv run plantao paginas <folha.pdf> <destino> --pagina 1 --pagina 2`
2. Célula duvidosa, recorte a 300 dpi. As coordenadas são em pontos: pixel da imagem de 150 dpi × 0,48.
   `uv run plantao paginas <folha.pdf> <destino> --pagina 1 --dpi 300 --recorte 40 310 260 520`
3. Comparar o algarismo com outros da **mesma letra** na mesma folha: como essa pessoa faz o 3, o 5, o 8.
4. Decidiu: gravar. Não decidiu: `?`.

**De quem é a folha.** A frente tem a etiqueta (nome, atendimento, leito). O verso não tem identificação: é a página seguinte à frente. O leito da etiqueta pode ser outro: vai em `leito_na_folha`, e o `leito` é o da evolução. Confirmar o paciente pelo nome e pelo atendimento.

## O que gravar

| Arquivo (`.<leito>.json`) | Uma linha por | Regra |
|---|---|---|
| `sinais_vitais` | horário com algum dado | Pressão anotada em :30 vai em outra linha, com a mesma `hora` e `minuto` 30. Na hora cheia, `minuto` fica vazio |
| `balanco_celulas` | célula preenchida | `item` como está no cabeçalho manuscrito da coluna; `lado` é o da coluna |
| `rodape_do_balanco` | folha | Os totais escritos, sem corrigir, mesmo quando não fecham |
| `vazoes_das_bombas` | bomba e hora | A vazão da folha, sempre transcrita aqui, ainda que a mesma célula já esteja no balanço. Droga com duas colunas na folha: preencher `coluna` nas duas, como no cabeçalho ("Nora 1", "Nora 2") |
| `linhas_extras_do_balanco` | dado sem célula | O que a folha diz e não entra na soma, como a UF programada |
| `situacoes_da_alergia` | folha | O campo "Alergias": `nega`, `tem` ou `sem_registro` |
| `alergias` | alergia escrita | Só quando a situação é `tem` |

`suporte_de_o2`, `tipo_de_suporte`, `dieta`, `evacuacao`, `peso_kg` e `folha_escaneada_em` vão na linha do paciente, em `pacientes`.

## Regras de leitura

**Ilegível é `?`.** Nunca estimar, nunca completar por conta. A soma do rodapé, a PAM pela fórmula e o valor "que faria sentido" não são fonte. Hora em branco não vira linha.

| Situação | O que gravar |
|---|---|
| FR e FC trocadas de coluna | Pela fisiologia: 60 a 140 é FC, 8 a 35 é FR |
| PAM entre parênteses | Como está escrita: vem do monitor, e pode não bater com a fórmula |
| Sistólica ou diastólica ilegível, PAM legível | `?` na ilegível e a PAM lida |
| Fonte digitada contra manuscrita | Vale a digitada; a divergência vai em `itens_para_conferir` |
| Suporte escrito em coluna errada ou sem título | Vale o que está escrito ("AA", "2 L"), não a coluna |
| VNI ou CPAP intermitente, na folha ou na prescrição | Entra no suporte: "AA · VNI (CPAP) intermitente", `tipo_de_suporte` `vni` |
| Símbolo na coluna Dil. ou Infus. Rápida | Pela legenda impressa: + 10, ○ 20, * 50, △ 100, ▲ 250 ml |
| Evacuação com "++P" | Vai para `evacuacao`, como escrito. Célula do balanço, só se houver volume em ml |
| Evacuação em branco ou só com "-" nas 24 h | `evacuacao`: "ausente". Nenhuma célula |
| Outra coluna de perda (diurese, SNG, dreno, diálise) só com "-" ou traço no período inteiro | Cada marca vira uma célula `0` |
| "-", "jejum", traço solto em qualquer outro lugar | Não vira linha |
| Marca "I" ou risco junto da vazão | Pode ser "início", não o número 1. Sem certeza, `?` |
| Hora 24 | `hora` 0 |

**Célula adiantada também se transcreve.** Volume ou vazão anotados para uma hora depois do escaneamento (água da madrugada numa folha escaneada às 21:22) vão para a leitura como qualquer outra célula. Quem corta é o banco, por `folha_escaneada_em`, e o corte sai em aviso com os ml que ficaram fora. O leitor nunca descarta célula escrita.

**`folha_escaneada_em`** ("2026-12-15 21:22"): a hora do arquivo da folha no OneDrive, passada de UTC para Brasília (3 h a menos). Vai em cada leito que está nessa folha; folha escaneada em outra hora leva a hora dela. Sem a hora, o campo fica nulo, nada é cortado e o banco avisa.

**Janela.** Transcrever tudo o que a folha cobre. Quem recorta é o banco, por `janela_pedida` em `plantao.json`: `24h`, salvo pedido dele. O título sai com a janela real.

**Bomba na folha.** Em `vazoes_das_bombas` entra só droga da tabela `regras_em_sql/seeds/drogas_em_bomba.csv`, pelo código (`noradrenalina`). "Reposição", soro e o resto ficam só no balanço. Se corre sem diluição prescrita, gravar a vazão assim mesmo: o banco avisa. Rótulo ilegível não vira nome de droga.

**Duas colunas da mesma droga.** O banco soma as vazões da mesma hora e avisa. Transcrever as duas, sem escolher. Se parece troca de bolsa, com a mesma hora escrita nas duas, a dose dessa hora sai em dobro: pôr uma linha em `itens_para_conferir`.

**Dose e unidade.** A folha não traz dose. Nunca escrever mcg/kg/min.

## Segunda leitura às cegas

Outro agente transcreve as mesmas folhas sem abrir a primeira leitura e grava em `P/leitura/segunda-leitura/`, com os mesmos nomes de arquivo: `sinais_vitais`, `balanco_celulas`, `rodape_do_balanco` e `vazoes_das_bombas`. Da folha, só esses quatro; o laudo escaneado também tem segunda leitura, em `ler-exames-do-laboratorio`. O leito que entra na segunda leitura entra inteiro.

A comparação é do banco. As duas leituras são carregadas, e `gerar` sai com 2 enquanto houver valor diferente:

`L02: as duas leituras divergem em sinais_vitais.json, fc (primeira × segunda): 9 h 88 × 98, 15 h ? × 91`

1. Cada diferença se decide no recorte de 300 dpi, pelo traço, e não por quem leu nem pela soma.
2. Corrigir a leitura que errou, seja a primeira ou a segunda. O que o traço não decide fica `?` nas duas.
3. Anotar em `P/leitura/conferencia-da-leitura.md`: leito, página, hora, campo, as duas leituras, o que ficou e por quê. É onde fica o que cada um tinha lido.
4. Coluna inteira "em branco" de um lado, com os mesmos números em outra coluna do outro: é o nome da coluna que mudou. Reler o cabeçalho e igualar o `item`. Maiúscula, acento e ponto não contam.

Sem ferramenta de agente não há segunda leitura: o que fazer está no passo 4 de `rodar-plantao`.

## O que olhar primeiro

O leitor não aplica limiar. Os que valem estão em `regras_em_sql/seeds/limiares_dos_sinais_vitais.csv` e em `regras_em_sql/seeds/degraus_do_kdigo.csv`, e a flag é o banco que põe. Aqui eles só dizem onde reler com mais cuidado: célula perto de um limiar, sinal alterado em várias horas seguidas, diurese em branco ou baixa, vasopressor correndo.

Em `alertas_do_plantao` (até 3 por leito, frase curta, sem "ALERTA:") vai só o fato grave que o banco não tem como ver: o que está escrito em palavras na folha e a célula ilegível que pode ser grave.

Glicemia que pode ser "40" ou "LO" é risco imediato: avisar no chat na hora, gravar `?` e escrever o alerta em `alertas_do_plantao`. Se o alerta faltar, o banco avisa.

## Exemplo

Na folha: "○" na coluna Dil. às 10 h; às 24 h, saturação que o recorte não resolve; coluna SNG/SNE só com "-", às 8 e às 14 h.

```json
[{"leito": "02", "lado": "ganho", "item": "Dil.", "hora": 10, "valor_ml": "20", "fonte": "folha_de_controle", "pagina": 2},
 {"leito": "02", "lado": "perda", "item": "SNG/SNE", "hora": 8, "valor_ml": "0", "fonte": "folha_de_controle", "pagina": 2},
 {"leito": "02", "lado": "perda", "item": "SNG/SNE", "hora": 14, "valor_ml": "0", "fonte": "folha_de_controle", "pagina": 2}]
```
```json
[{"leito": "02", "hora": 0, "spo2": "?", "fonte": "folha_de_controle", "pagina": 1}]
```

## Erros que já aconteceram

| Pensamento | O que vale |
|---|---|
| "Com o total do rodapé, este 6 só pode ser 5" | O total também erra. Decide o traço |
| "Este número fecha com a PAM, vou gravar" | Isso é conta. Se o papel não mostra, é `?` |
| "O rodapé não bate com as células, corrijo o rodapé" | Transcrever os dois. O banco avisa a divergência |
| "Só a noite basta, a evolução é diurna" | A janela é de 24 h. Transcrever a folha toda |
| "As duas leituras concordam, está certo" | Traço frágil continua frágil: anotar em `conferencia-da-leitura.md` |
