# 🪖 BRIEFING OBRIGATÓRIO — Extração e Compilação Clínica (UTI / SASI)

> Leia ISTO antes de tocar em QUALQUER folha/lab/prescrição do Dr. Nicolas.
> Revisado em 11/10/2026 (e em 21/11/2026: sem "Terapias vigentes"; em 29/11/2026: vitais um item por linha e
> laboratório do Banco de Resultados): janela padrão 24 h (evolução noturna: 07 - 19 h, 06/12/2026), evolução só
> com os blocos que mudam, entrega em Word
> (`docs/formato-entrega.md`), motor em `skills/sasi-ingest-export/scripts/build_passagem.py`.
> Output = instrumento clínico-legal que ele cola no prontuário. Sem explicação,
> sem preâmbulo, sem elogio. Só dado clínico limpo.

## 0. As 3 leis mais quebradas

1. **MODO EXTRAÇÃO PURA — zero explicação dentro do bloco clínico.** Nada de "(recalculado…)", "(soma das células…)", "(revisar)", "(em queda)" no meio. Toda observação/conferência/divergência vai FORA, num rodapé ("Flags táticos"). O bloco que ele cola no prontuário é limpo.

2. **Diurese e BH: some as células, NUNCA o total escrito à mão.** A última célula não é a diurese total. Motor: `skills/sasi-ingest-export/scripts/build_passagem.py`.

3. **Laboratório é SEÇÃO PRÓPRIA, com séries (`=>`).** Nunca embutir lab no exame físico.

## 1. Estrutura por leito (ordem fixa)

```
LEITO XX — Nome Completo — Dn UTI — DD/MM/AAAA TURNO

## Sinais vitais + balanço [janela real, ex.: 24 h]:
<!-- Diurna: 24 h (07 h do dia anterior até 05 h). Noturna (2ª parte do plantão de 24 h): 07 - 19 h do dia
(aferições de 07 a 19 h, células de 07 a 18 h); o motor corta a folha inteira (06/12/2026). -->
PAS: max - min mmHg [flag]
PAD: max - min mmHg [flag]
PAM: max - min mmHg [flag]
FC: max - min bpm [flag]
FR: max - min rpm [flag]
SpO2: max - min % (suporte se AA/cateter) [flag]
TAX: max - min ºC [flag]
Dx: v1 / v2 / v3 mg/dl [flag]
Dieta: ...
Evacuação: ...
Diurese: ... ml
BH: ± ... ml

(29/11/2026: um item por linha, nesta ordem; ele desfez à mão a linha única de 02/11/2026 nos leitos 02 e 03 de 28/11. Quando houver, entram no lugar deles: "Sup O2: ..." logo depois do Dx (VM, VNI, BiPAP ou CPAP, mesmo intermitente — 05/12/2026; nunca se AA/cateter); "Peso: ... kg | Altura: ... cm | Peso predito: ... kg (VC 6 - 8 ml/kg: ... - ... ml)" numa linha antes da Dieta (peso predito e VC só se VM); "Débito urinário: ... ml/kg/h em N h [KDIGO n pelo débito]" na MESMA linha da Diurese, depois de " | "; outras perdas (dreno, SNG, resíduo); e as bombas, "Noradrenalina: 16 mg/250 ml (64 mcg/ml), 3 => 2 ml/h (0,05 => 0,03 mcg/kg/min)", antes do BH. Peso, débito e bombas são do motor (`motor.compactar`). Sem "Ingesta hídrica" no bloco evolução; a grade de balanço da ficha-cola também não traz Ganhos (11/11/2026).)

## Laboratório:
HB: v1 => v2 g/dl | HT: v1 => v2 % | PLAQ: v1 => v2 /mm3
LEUCO: v1 => v2 /mm3 (seg/bast)
UR: v1 => v2 mg/dl | CR: v1 => v2 mg/dl | NA: .. | K: .. | MG: .. | CAI: .. | P: ..  ← eletrólitos SEM série (só o atual)
Gaso (dd/mm hh:mm): pH / pCO2 / pO2 / HCO3 / BE / SatO2 / Lactato   ← só estes 7, nesta ordem, da gasometria mais recente; data e hora da coleta no rótulo, SEMPRE
Outros: PCR / troponina / D-dímero / INR (se houver)
CLCR (Cockcroft-Gault): ... ml/min    ← motor, com peso e a linha CR (não escrever à mão)

(Gasometria, 05/12/2026: do bloco GASOMETRIA do laudo saem só pH, pCO2, pO2, HCO3, BE-ecf (= BE), SO2% (= SatO2) e
Lac (= Lactato). O resto que o gasômetro imprime (Hct, Na, K, Cl, iCa, Glu, TCO2, BE-b, SBC, O2Ct, O2Cap, PO2/FIO2,
Hb, nCa) não entra em linha nenhuma: nem em HB, HT, NA, K, CAI, nem como Glicose ou P/F, nem na série de 72 h da
ficha, nem em aviso ou alerta, e não se compara com o sérico. Dia só com gasometria: hemograma e eletrólitos desse
dia ficam sem valor. A data e a hora da coleta vão SEMPRE no rótulo, "Gaso (05/12 00:34): pH ...", e nunca saem
(ordem dele, 05/12/2026). Sem a hora no laudo, "Gaso (05/12 ?):"; sem data nem hora, "Gaso (?):" — nunca completar
de cabeça; o "?" vai para o Conferir. Linha Gaso sem a hora no rótulo é erro do `validar.py` (não gera). Exame de
urina não é gasometria: o pH, os leucócitos e a hemoglobina dele não entram (05/12/2026: o pH 5,5 da urina do leito
12 entrou como pH da gaso). O código cumpre a regra em todas as pontas: `labs.py` (laudo em PDF: só o bloco
GASOMETRIA, com a hora dele; bloco do exame de urina fora), `labs_72h.py` (série da ficha),
`n8n/exames/montar_resposta.js` (Banco de Resultados, também no nó do fluxo), o motor (`lab_limpo`, que deixa na linha
Gaso só os 7, nesta ordem, e não mexe no rótulo) e o `validar.py`.)

(Números, 05/12/2026: sem zero à direita no laboratório — UR 42,0 => 42, HB 15,50 => 15,5 —, menos CR, K e MG, que
ficam com uma casa: CR 1,0. O motor limpa.)

(Fonte do laboratório, 29/11/2026: o Banco de Resultados, pelo leitor do fluxo n8n — `skills/exames-navegador` no
Claude in Chrome, `skills/exames-lab` no Tijolão —, que já devolve estas linhas, presas à data da coleta. Laudo em PDF
solto: `labs.py`, BETA.)

## Exame físico:
Neurológico: ...
Cardiovascular: ...
Respiratório: ...
TGI: ...
Renal: ...
(SEM labs aqui — labs já foram na seção Laboratório)

## Evolução / Eventos 24 h:
{só o Δ do período — eventos, procedimentos, suspensões/introduções. Verbo de ação. Só fato que NÃO está nos blocos
de vitais e de laboratório; a interpretação vai na Impressão (21/11/2026).}

## Impressão / Problemas ativos:
1. {Problema}: {leitura de 1 linha}.

## Plano terapêutico e Condutas:
1. {Sistema/Tema}:
- {ação concreta};
- {ação concreta};
2. {Sistema}: {ação + meta}.
```

### O que NÃO entra na evolução do dia

Identificação, HPMA/admissão, antecedentes, medicações de uso domiciliar, dispositivos, exames complementares
antigos e "Terapias vigentes" (a ficha-cola traz a prescrição: 21/11/2026). Já estão no prontuário. Entram só as 6
seções acima.

## 2. Formatação inegociável

- Máx – Mín com `" - "` (espaço-hífen-espaço). NUNCA `–` nem `—`. SpO2 incluso (max primeiro).
- Sup O2: AA/cateter → entre parênteses no fim do SpO2. VM, VNI, BiPAP ou CPAP (também intermitente, como "CNAF
  FiO2 40 % · VNI às 11 e 17 h") → linha própria após Dx (05/12/2026). NUNCA na diurese.
- Exame físico: os rótulos ficam como ele escreveu na evolução anterior; o motor (`exame_limpo`) só tira espaço
  sobrando e fecha a linha com ponto (05/12/2026).
- Evolução / Eventos 24 h: sem fonte (nenhuma nota de enfermagem ou de plantão), sai só o título com a linha, para ele
  escrever à mão (05/12/2026). As outras seções sem fonte continuam omitidas.
- Plano (05/12/2026): tema com mais de uma ação vira tópicos, um por linha ("- Mantida diureticoterapia;"), o último
  com ponto; ação única fica na linha do tema ("2. Infeccioso: mantido Rocefin (D10, I: 25/11)."); Profilaxias numa
  linha só. O motor (`conduta_limpa`) quebra "Tema: a; b." sozinho.
- Nada de nota de leitura no bloco ("ilegível", "rasurado", "não registrado"): o valor ilegível vira `?` e a nota vai
  para o Conferir do chat. `gerador/conferir.py` dá erro (05/12/2026).
- Valores seriais com `" => "` (labs e vazão/dose das bombas; trocado de `->` em 02/11/2026). Só com valores REAIS
  da fonte — não inventar coleta anterior. Eletrólitos (NA, K, MG, CAI, P) vão sem série, só o valor atual.
- Sinais vitais + balanço: um item por linha, com o Débito urinário na linha da Diurese; sem "Ingesta hídrica"
  (29/11/2026; de 02/11 a 28/11 foi uma linha só).
- Abreviações MAIÚSCULAS. Decimal com vírgula BR.
- Flags `[Nx > limiar]` só quando ≥1. Limiares: PAS<90 PAD<50 PAM<65 FC>100 FR>20 SpO2<92 TAX<35,5 DX>180.
  Acrescentados em 11/10/2026: DX<70 e TAX>37,8 (hipoglicemia e febre não passam calados).
- **Impressão SEM setinhas ↑/↓/=** (o Dr. detesta). Texto limpo.
- Campo sem fonte → OMITE a linha. Nunca inventa.
- Dias (19/10/2026): ATB com dia de início = D0 ("1 dia completo de ATB" = D1). Dia de UTI com dia da admissão = D1
  (como a nota de admissão: "1º dia de UTI"). Os dois são calculados pelo motor a partir de `I: dd/mm` e de
  `admissao_uti`; não contar de cabeça.
- Peso e doses (01/11/2026): tudo o que é por kg sai do motor, nunca de cabeça. O JSON leva o peso
  (`peso`) e cada bomba com a diluição DA PRESCRIÇÃO (`infusoes_continuas`: droga, ampolas, diluente); o motor
  escreve a dose (mcg/kg/min e afins, contas do app calculadoras-uti), o débito urinário em ml/kg/h com o KDIGO
  pelo débito, o ClCr de Cockcroft-Gault e, em VM, o peso predito com o VC de 6 a 8 ml/kg. A linha do peso sai só
  com o número (`Peso: 90 kg`, com `| Altura` se houver), sem fonte nem data, na evolução, na ficha e em qualquer
  bloco (06/12/2026). Sem peso, nada
  por kg: a linha sai só com a vazão. No campo `terapias` do JSON (não impresso na evolução desde 21/11/2026) a
  bomba vai sem dose ("CV: Noradrenalina em BIC."): a dose da bomba é a do bloco, feita pelo motor. Contrato: `gerador/schema-plantao.md`, seções "Peso" e "Bombas".

## 3. Plano terapêutico é a ALMA — não seja raso

Padrão-ouro (mão do próprio Dr.):

```
## Plano terapêutico e Condutas:
1. Neurológico:
- Aguarda laudo RM e angio RM;
- Aguarda USG doppler de carótidas;
- Aguarda avaliação Neuro-clínica.
2. Cardio: Solicito Avaliação Cardiologia e EcoTT (investigação etiologia cardioembólica).
3. Manejo AVCi:
- Mantida Dapt (AAS + Clopidogrel) + Rosuvastatina;
- Normoglicemia, Normotermia e Normotensão;
- Se RNC / novo déficit focal: TC de crânio na urgência.
4. Metabólico: Correção hipoMg (1,4).
5. Seguimento especialidades: Neuro-clínica e Cardiologia.
```

Verbo de comando (Solicito/Mantida/Correção/Aguarda), contingência (Se X → Y), meta numérica quando cabível, profilaxias
sempre (TEV/LAMG/cabeceira). Cada problema da Impressão tem sua conduta. Raso = reprovado.
Concisão e assertividade (21/11/2026, "sou oficial militar"): ordens curtas, sem justificativa (o porquê está na
Impressão), sem "encher linguiça" e sem "Mantenho cuidados intensivos". Profilaxias por último.

## 4. Diurese/BH

- Some TODAS as células de diurese (não a última). BH = Σganhos − Σperdas.
- Nunca confie no total manuscrito. Conferir com `skills/sasi-ingest-export/scripts/build_passagem.py`.
- Caso 11/10/2026 L10: UF de CVVHDF 70 ml/h × 4 + 80 ml/h × 8 = 920 ml no diurno; o rodapé dizia 960.
- Resíduo gástrico e débito de SNG são perdas e entram na soma, mesmo quando o rodapé da folha não os soma.
- Caso 04/07 L04: última célula 600, mas diurese total 780 (100+30+10+40+600) → BH +1369 (folha escreveu +1449 com
  perdas 700). No bloco vai só 780/+1369; divergência no rodapé.

## 5. Checklist final (todos ou refaz)

- [ ] `" - "` nos vitais (SpO2 incluso). [ ] Sup O2 no lugar certo, nunca na diurese.
- [ ] Laboratório seção própria, séries `=>` onde há; eletrólitos sem série. [ ] Diurese somada célula-a-célula.
- [ ] Zero explicação no bloco (obs no rodapé). [ ] Impressão sem setinhas.
- [ ] Plano acionável e curto. [ ] Campo sem fonte omitido. [ ] 6 seções na ordem (cabeçalho + 6).
- [ ] Janela 24 h (07 h a 05 h) na diurna e 07 - 19 h na noturna, salvo pedido explícito. [ ] Ficha-cola: 1 folha por leito, com todos os vitais e o balanço.
- [ ] Peso, se houver. [ ] Bombas em `infusoes_continuas` com a diluição da prescrição; nenhuma
  dose de bomba calculada de cabeça.
