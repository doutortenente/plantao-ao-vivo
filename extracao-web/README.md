# Página de extração do plantão

Uma página de um arquivo só, `extracao-web/extracao-controles-labs-prescricao.html`, que roda dentro do Claude como
artefato. Ela lê as folhas escaneadas e devolve, por leito, o bloco de controles, laboratório e prescrição e o JSON do
plantão para o motor. Link: https://claude.ai/artifact/BzQ4t9onXKaWn9EGtGxYCy

Entra: folha de controle (sinais vitais e balanço), prescrição e exames anotados à mão, em PDF ou foto (JPG, PNG, WEBP),
tudo misturado.

## Como usar

1. Abrir o link dentro do Claude, numa conta que envie imagem por artefato.
2. Escolher os arquivos, a janela (24 h, 12 h diurno ou 12 h noturno) e a leitura (precisão máxima ou padrão).
3. Tocar em Extrair e conferir as pendências de cada leito. O bloco é editável.
4. Copiar o leito, todos os leitos ou o JSON do plantão. O JSON vai para o chat do projeto e sai da leitura: correção
   feita no bloco se repete no JSON.

Cada página lida gasta o limite de uso do Claude de quem usa.

## O que sai por leito

| Saída | Regra |
|---|---|
| Linha do paciente, sinais vitais, balanço e laboratório | iguais às do motor para o mesmo JSON; formato e limiares em `docs/BRIEFING.md` |
| Prescrição do dia, em 7 blocos por sistema | doses como na folha; droga riscada vai para "Suspensos à mão" |
| Pendências, fora do bloco | leitura incerta, hora ilegível, valor fora do plausível, rodapé que diverge das células |
| Flags críticos, fora do bloco | PAM abaixo do limiar em 3 ou mais aferições, PAM ≤ 55, taquicardia com PAM baixa, dessaturação com O2, Dx acima de 250 em 2 ou mais, bomba com nome de droga vasoativa |
| Conduta final, em bloco próprio | leitos com flag crítico e metas numéricas |

## Como funciona

1. O PDF.js transforma cada página em imagem, e a página a corta em 4 partes com sobreposição, para o manuscrito
   chegar legível.
2. O Claude transcreve as imagens para JSON. Ilegível vira `?`; campo vazio fica de fora.
3. A página monta o JSON do leito e escreve o bloco a partir dele, com as contas do motor
   (`gerador/motor/evolucao.py`):
   - janela do título, balanço, suporte de O2 e tipo da gasometria: `docs/BRIEFING.md`, partes 7 e 8 e "Leitura";
   - vão para as pendências o suporte que mudou na janela, o que traz história, plano ou negação de tubo (os avisos do
     `gerador/validar.py`), o que só tem a modalidade ou a PEEP e a gasometria sem tipo na folha que sai venosa ou sem pO2;
   - volume em linha sem hora legível entra no total das 24 h; sinal vital sem hora vai para as
     pendências e, nas 24 h, conta nos flags críticos com a marca "hora ilegível";
   - o rótulo da coluna Endovenoso vai para as pendências, para conferir a droga da bomba;
   - o mesmo valor da mesma coleta, lido em duas páginas, entra uma vez na série do laboratório;
   - segmentados e bastões acompanham o LEUCO da mesma coleta (sem data, contam como da atual); os de outra coleta vão
     para as pendências;
   - a hora da coleta em quatro dígitos (`0540`, `1800h`) é lida como hora; a que pode ser o ano (`01/01 2026`) só ordena;
   - a coleta da gasometria sem data ou sem hora legível sai com `?` no rótulo, e o texto lido vai para as pendências;
   - pH, pCO2, pO2, HCO3, BE e SatO2 lidos entre os exames, também com outro nome (PaO2, bicarbonato, excesso de base),
     vão para as pendências, com valor e data.

## JSON do plantão

Segue o contrato versão 2 (`gerador/schema-plantao.md`). A página preenche:

- `meta`: contrato, unidade, data (a da prescrição; sem ela, a da folha + 1 dia, com aviso), turno, janela e, em 12 h,
  `recorte`;
- em cada leito: número, nome, idade e sexo, `hd`, `alergia`, `dieta`, `evacuacao`, `vitais`, `sup_o2`, `ganhos`,
  `perdas`, `conferencia_enfermagem`, `laboratorio`, `avisos` (as pendências) e `prescricao_lida`.

Quem monta o plantão completa:

| Campo | De onde vem |
|---|---|
| `problemas`, `historia`, `antecedentes`, `muc`, `dispositivos`, `uso`, `exames_complementares`, `fontes`, peso e altura | evolução ou admissão anterior, lida por `gerador/evolucao_anterior.py` |
| `infusoes_continuas` | diluição da prescrição; a vazão é a série da bomba em `ganhos` (item `EV <rótulo>`); o rótulo também está nas pendências |
| `admissao_uti`, `exame_fisico`, `evolucao`, `impressao`, `conduta` | evolução anterior e fatos do plantão |
| `ficha` | `prescricao_lida` e a série de 72 h |

## Mudar a página

`tests/test_pagina.py` abre a página no Chromium com leituras simuladas (`tests/pagina/teste_pagina.js`) e compara o
bloco com o do motor, linha a linha, e os limiares e o dicionário do balanço com os do código. O suporte de O2 segue a
lista `tests/fixtures/suporte-casos.json`, que o motor também cumpre: forma nova de suporte entra nela. Fora da lista,
três formas ainda dão resultado diferente:

- texto com história: a página julga a VM pelo tubo citado e escreve tudo em `Sup O2:`, com o aviso; o motor segue a
  ordem dos fatos e pode pôr o texto no parêntese do SpO2;
- "desmame de VM" ao lado de outro suporte (AA, cateter, máscara, CNAF, VNI ou BiPAP), sem mais nada: VM na página, o outro
  suporte no motor, sem aviso;
- "ventilação não invasiva sem IOT" ou "sem indicação de IOT", sem vírgula: VNI na página, VM no motor, com o aviso.

O teste precisa de node, playwright e Chromium; sem eles, é pulado. Página com erro reprova.

```
python3 -m unittest discover -s tests -p test_pagina.py
```

Mudou o motor ou o contrato: rodar o teste, acertar a página e republicar o HTML no mesmo link.
