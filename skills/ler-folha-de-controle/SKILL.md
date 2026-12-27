---
name: ler-folha-de-controle
description: Use quando houver folha de controle de enfermagem da UTI para transcrever (scan, foto ou PDF manuscrito com sinais vitais, balanço hídrico, ganhos e perdas, vazão de bomba), quando uma célula da folha estiver ilegível ou duvidosa, ou quando o balanço transcrito não bater com o rodapé.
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
| `sinais_vitais` | hora com algum dado | Pressão anotada em :30 vai em outra linha, com a mesma hora |
| `balanco_celulas` | célula preenchida | `item` como está no cabeçalho manuscrito da coluna; `lado` é o da coluna |
| `rodape_do_balanco` | folha | Os totais escritos, sem corrigir, mesmo quando não fecham |
| `vazoes_das_bombas` | bomba e hora | A vazão da folha, sempre transcrita aqui, ainda que a mesma célula já esteja no balanço |
| `linhas_extras_do_balanco` | dado sem célula | O que a folha diz e não entra na soma, como a UF programada |
| `situacoes_da_alergia` | folha | O campo "Alergias": `nega`, `tem` ou `sem_registro` |
| `alergias` | alergia escrita | Só quando a situação é `tem` |

`suporte_de_o2`, `tipo_de_suporte`, `dieta`, `evacuacao` e `peso_kg` vão na linha do paciente, em `pacientes`.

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
| Coluna de perda só com "-" ou traço no período inteiro | Cada marca vira uma célula `0` |
| "-", "jejum", traço solto em outra coluna | Não vira linha |
| "++P" na evacuação | Vai para `evacuacao`, como escrito |
| Evacuação em branco nas 24 h | `evacuacao`: "ausente" |
| Marca "I" ou risco junto da vazão | Pode ser "início", não o número 1. Sem certeza, `?` |
| Hora 24 | `hora` 0 |

**Célula adiantada não se transcreve.** Volume anotado para uma hora depois do escaneamento (água da madrugada numa folha escaneada às 22 h) ainda não aconteceu. Se entrar, o balanço vira "24 h" e o débito sai errado. A hora do escaneamento é a do arquivo no OneDrive.

**Janela.** Transcrever tudo o que a folha cobre. Quem recorta é o banco, por `janela_pedida` em `plantao.json`: `24h`, salvo pedido dele. O título sai com a janela real.

**Bomba na folha.** Em `vazoes_das_bombas` entra só droga da tabela `regras_em_sql/seeds/drogas_em_bomba.csv`, pelo código (`noradrenalina`). "Reposição", soro e o resto ficam só no balanço. Se corre sem diluição prescrita, gravar a vazão assim mesmo: o banco avisa. Rótulo ilegível não vira nome de droga.

**Dose e unidade.** A folha não traz dose. Nunca escrever mcg/kg/min.

## Segunda leitura às cegas

Um segundo leitor transcreve as mesmas folhas sem abrir a primeira leitura e grava em `P/leitura/segunda-leitura/`, com os mesmos nomes. O comando não lê essa subpasta. Depois, na pasta `P`:

```bash
for nome in sinais_vitais balanco_celulas rodape_do_balanco vazoes_das_bombas; do
  echo "== $nome"
  diff <(jq -cS '.[] | del(.pagina, .fonte) | with_entries(select(.value != null))' leitura/$nome.*.json | sort) \
       <(jq -cS '.[] | del(.pagina, .fonte) | with_entries(select(.value != null))' leitura/segunda-leitura/$nome.*.json | sort)
done
```

Cada diferença se decide no recorte de 300 dpi, pelo traço, e não por quem leu nem pela soma. Corrigir a primeira leitura e anotar em `P/leitura/conferencia-da-leitura.md`: leito, página, hora, campo, as duas leituras, o que ficou e por quê. O que o traço não decide fica `?`.

## O que olhar primeiro

Orientação de leitura, não regra calculada: serve para reler com mais cuidado e escolher o que vai em `alertas_do_plantao` (até 3 por leito, frase curta, sem "ALERTA:"). As flags dos documentos são do banco.

- PAM < 65 em 3 aferições ou mais, ou ≤ 55 em qualquer uma
- Diurese baixa com balanço muito positivo (acima de +1000)
- FC > 100 sustentada com hipotensão na mesma janela
- SpO2 < 92 repetida apesar de O2
- Dx > 250 repetida
- Vasopressor correndo

Glicemia que pode ser "40" ou "LO" é risco imediato: avisar no chat na hora e gravar `?`.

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
