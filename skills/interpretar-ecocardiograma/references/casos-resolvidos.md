# Três casos resolvidos

Casos montados para mostrar a leitura. Cada um mostra o pedido, a leitura e o que abre a resposta.

## 1. POCUS à beira-leito

Pedido: "POCUS leito 9: VE batendo bem no olhômetro, VTI da via 14, VCI 1,2 colabando total, TAPSE 22. Ventilando
espontâneo. PAM 58."

1. Fonte: modo A. Emergências: nenhuma nos achados descritos.
2. Leitura: VE hiperdinâmico, VTI baixo e VCI colapsável, padrão hipovolêmico ou distributivo. VD preservado (TAPSE
   22 mm).
3. Conta: `calcular-hemodinamica.py` com VTI, VCI, PAM e `ventilado: false` devolve colapsabilidade de 100%, PAD
   estimada de 3 mmHg e resposta provável a volume. Débito e RVS saem `null`: faltam FC, peso e altura. Com eles, o
   script estima o diâmetro da VSVE e a nota leva o aviso do diâmetro estimado.
4. Conduta: volume e reavaliar o VTI; hipotensão que persiste com RVS baixa, vasopressor.

## 2. Laudo formal em foto

Pedido: foto do laudo e "lê pra mim".

1. Fonte: modo B. Da foto saem FEVE por Simpson, volumes, diástole graduada, PSAP e valvas, só o que está escrito.
2. FEVE gravemente reduzida abre a nota como emergência.
3. Com pedido de salvar, sai também o JSON do eco para o banco (`references/modelo-da-nota.md`, seção "Payload do
   banco").

## 3. SAM no pós-operatório

Pedido: "eco mostra VE hipercontrátil, gradiente na via de saída 60, SAM presente, paciente em choque pós-op".

1. Emergência que abre a resposta: obstrução dinâmica da VSVE, gradiente de 60 mmHg (grave).
2. Conduta: volume, suspender o inotrópico (dobutamina), rever o vasodilatador, considerar betabloqueio.
3. A resposta destaca o erro que mata neste caso: escalar o inotrópico.
