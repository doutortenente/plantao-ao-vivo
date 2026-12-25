---
name: controles-vitais-janela
description: >
  Lê a folha de controle de enfermagem da UTI (foto, scan ou PDF manuscrito: sinais vitais e balanço de
  ganhos e perdas) e transcreve cada célula, com a hora, para os campos do JSON do plantão; o motor faz as
  contas e escreve o texto. Use quando chegar folha de controles, sinais vitais manuscritos ou balanço
  hídrico, ou nos pedidos "transcreve os parâmetros", "controles", "folha de sinais vitais", "extrai os
  parâmetros", "passa o mapa de sinais vitais", "formata por janela", "só o noturno". Atende também o passo
  da folha de controle da skill plantao, que monta a evolução e a ficha-cola.
---

# Leitura da folha de controle

Entra a folha; saem, por leito, os campos `vitais`, `sup_o2`, `dieta`, `evacuacao`, `ganhos`, `perdas`,
`outros_balanco`, `conferencia_enfermagem`, `infusoes_continuas`, `avisos` e `fontes.vitais` do JSON do plantão. O
agente transcreve células; o motor calcula máximo e mínimo, contagens, somas, balanço, débito e doses.

- Contrato dos campos: `gerador/schema-plantao.md`.
- Formato do texto e limiares: `docs/BRIEFING.md`.

## Reconhecer a folha

Cada leito tem duas páginas; um PDF traz vários leitos.

| Página | Como reconhecer | O que traz |
|---|---|---|
| 1 | "PLANEJAMENTO ASSISTENCIAL TERAPIA INTENSIVA ADULTO" | sinais vitais e suporte ventilatório, por hora |
| 2 | "Controle de dor" e a grade Ganhos / Perdas | balanço, por hora, com os rodapés de cada turno |

Junte as duas páginas pelo nome e pelo leito do cabeçalho.

## Passos

1. **Imagens.** O nome do PDF da folha precisa ter `controle`, `sinais` ou `balan`: é por ele que o script reconhece
   o scan sem texto. Renomeie antes (`scan0001.pdf` vira `controles-scan0001.pdf`) e rode
   `python3 gerador/preparar.py entrada/ --saida saida/preparo`: de cada página de controle saem a imagem inteira a
   150 dpi e as metades de cima e de baixo a 300 dpi; `saida/preparo/manifest.json` lista os pares de páginas. Foto
   solta: leia direto.
2. **Leitos.** Liste os leitos e as páginas de cada um. Página que falta vai para `avisos`.
3. **Janela.** Defina as horas a transcrever (seção Janela).
4. **Células.** Transcreva pelo mapa abaixo, uma coluna por vez, cada valor na hora da linha dele.
5. **Releitura.** Volte à imagem ampliada nos valores fora da faixa de releitura (`references/mapa-folha.md`) e, depois
   de rodar o motor, nas colunas que ele aponta como "CONFERÊNCIA" (rodapé diferente da soma das células).
6. **Entrega.** No plantão, os campos entram no leito do JSON e a skill `skills/plantao/SKILL.md` segue. Pedido só dos
   controles: grave em `saida/controles.json` `{"meta": {…}, "leitos": [{…}]}` com `leito`, `nome` e os campos lidos, rode
   `python3 gerador/motor/evolucao.py --file saida/controles.json` e responda com o bloco de sinais vitais e balanço que ele
   escreve. Os avisos que saem junto vão fora do bloco, só os da folha: o alerta de TEV depende da prescrição, que
   esse JSON não traz.

## Janela

- Padrão: 24 h, da linha 07 h até a 05 h do dia seguinte, também na evolução diurna.
- Folha parcial: transcreva as horas preenchidas. O motor põe no título a janela que as células cobrem, com a dos
  sinais vitais e a do balanço separadas quando diferem.
- Recorte de turno, quando ele pede ("só o noturno", "12 h"): transcreva só as horas do turno e preencha
  `recorte` ("noturno"), `janela` ("12 h noturno (19 - 05 h)") e `horas_balanco` (12). Diurno: linhas 07 a 17 h;
  noturno: 19 a 05 h.

## Mapa de extração

| Na folha | Campo | Como escrever |
|---|---|---|
| T, FR, FC, Saturação, Glicemia | `vitais.TAX`, `FR`, `FC`, `SpO2`, `Dx` | série por hora: `{"07": 88, "09": 92}` |
| PA `Sist/Diast (Méd)` | `vitais.PAS`, `PAD`, `PAM` | uma série para cada; :00h e :30h na mesma hora viram lista: `"13": [96, 88]` |
| Suporte ventilatório | `sup_o2` | o suporte atual com os parâmetros: `AA`, `cateter O2 2 L/min`, `VM por TQT, PCV, PEEP 7, FiO2 40 %` |
| PVC | `outros_balanco` | `PVC: 8 mmHg` |
| Nutrição | `dieta` e `ganhos` | texto com tipo, via e vazão em `dieta`; as células em `ganhos` (`dieta SNE`, `água SNE`, `medicação VO`) |
| Endovenoso (bomba) | `ganhos` | o rótulo manuscrito com "(bomba)": `NORA (bomba)`, `BIC ilegível (bomba)` |
| Infus. Rápida, Dil. | `ganhos` | `infusão rápida`, `diluição` |
| Diurese, SNG/SNE, Resíduo Gástrico, UF | `perdas` | o nome da folha: `diurese`, `resíduo gástrico` |
| Dreno/SVD | `perdas` | o nome sai do rótulo manuscrito: sonda vesical é `diurese (SVD)`; dreno é `dreno de <tipo>`, como `dreno de tórax` |
| Evacuação | `evacuacao` | episódios, aspecto e quantidade: `2x líquida (++)`; com volume medido, a célula vai também em `perdas` |
| Rodapés de total | `conferencia_enfermagem` | `ganhos`, `perdas`, `diurese` e `bh` da janela transcrita |
| Data da folha | `fontes.vitais` | `{"documento": "folha de controle", "data": "31/12/25"}` |

- **Balanço:** entram as células de `ganhos` e `perdas`, uma a uma, com a hora. O total escrito à mão vai só em
  `conferencia_enfermagem`, e o motor aponta a diferença.
- **Nome do item:** o da folha, com uma palavra que o motor reconhece (guia do contrato, seção Balanço). Coluna
  abreviada ganha a palavra que falta: "SNE" em Ganhos é `dieta SNE`, "Med" é `medicação`.
- **Bomba:** as células dão a vazão em ml/h. Droga vasoativa, sedativo e bloqueador entram também em
  `infusoes_continuas`, com ampolas e diluente da prescrição (guia do contrato, seção Bombas). Sem prescrição, a bomba
  fica em `ganhos`, e `infusoes_continuas` fica fora do JSON. Droga vasoativa sem prescrição vai também para
  `avisos`, com a hora em que começa na folha: `Noradrenalina em bomba desde 13 h, sem prescrição`.
- **Dreno/SVD:** o motor soma na diurese todo nome com "SVD"; por isso o nome do dreno leva só o tipo. Rótulo em branco
  ou ilegível: `dreno`, com a dúvida em `avisos`.
- **Célula em branco:** a hora fica fora da série.

## Leitura segura

- Célula ilegível: `"?"`. O motor tira da conta e avisa. Cada valor transcrito tem uma célula legível na folha.
- FR e FC trocadas pela caligrafia: decida pela fisiologia (60 a 140 é FC; 8 a 35 é FR).
- PA com sistólica ou diastólica duvidosa: a PAM entre parênteses vale; o duvidoso é `"?"`.
- Valor digitado vale sobre o manuscrito; a diferença vai para `avisos`.
- Rótulo de bomba duvidoso: transcreva como está e ponha a dúvida em `avisos`.
- `avisos` leva só a dúvida que depende do médico, em frase curta com a hora. Célula `"?"`, rodapé divergente e janela
  incompleta já saem do motor.

## Referências

- `references/mapa-folha.md`: colunas, rodapés, legendas e faixa de releitura de cada página. Abrir antes da primeira
  folha do plantão e quando uma coluna for duvidosa.
- `references/exemplo-resolvido.md`: uma folha fictícia de 24 h e o JSON dela, com FR e FC trocadas, célula ilegível,
  bomba e rodapé divergente. Abrir ao montar o primeiro leito.
- `references/amostras/`: três PDFs convertidos em texto (duas folhas de controle e uma prescrição). Abrir para ver os
  cabeçalhos impressos de cada documento.
