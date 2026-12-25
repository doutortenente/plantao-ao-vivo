# Modelo da nota interpretativa

Texto copiável para o prontuário: emergências na frente, depois cada câmara e função, impressão e conduta. A nota leva
só achado, interpretação e conduta; o raciocínio da conversa fica no chat.

## Estrutura

```markdown
# EcoTT — {DATA} — Leito {LEITO} {UTI} — {POCUS à beira-leito | Laudo formal}

{RED FLAG: tamponamento, TEP ou cor pulmonale agudo, SAM com obstrução da VSVE, FEVE gravemente reduzida ou derrame
significativo. Bloco presente só quando há emergência.}

## Função sistólica do VE
FEVE {valor}% ({Simpson | olhômetro | EPSS}, {fonte}). {classe}. {alterações segmentares, se houver}.
VTI VSVE {valor} cm. {tendência, se seriado}.

## Função diastólica
{Modo B: grau {I | II | III} (Nagueh 2016), pressão de enchimento {normal | elevada}, E/e' {valor}, e' sept {x} / lat {y}, VAEi {z}, VRT {w}}
{Modo A: E/e' {valor} ({base}), {interpretação}}

## Ventrículo direito
TAPSE {valor} mm ({normal | disfunção}). S' {x} cm/s. VD/VE {valor}. PSAP {valor} mmHg (PAD {fonte}).

## Volume / VCI
VCI {máx} cm, {colapsabilidade | distensibilidade} {valor}%, PAD estimada {valor} mmHg. {responsividade}.

## Valvas
{só o relevante: EA, IAo, IM, IT com o grau. EA ou IAo significativa: débito por VTI invalidado}

## Hemodinâmica calculada
{saída do calcular-hemodinamica.py}
DC {valor} L/min | IC {valor} L/min/m² ({classe}) | RVS {valor} dynes·s·cm⁻⁵ ({classe}).
{diâmetro da VSVE estimado: aviso de erro quadrático, priorizar a tendência do VTI}
{PVC estimada pela VCI: RVS semiquantitativa}
Fluido-responsividade: {responsivo | não responsivo} ({teste e valor}).
Perfil provável: {perfil}.

## Impressão
{3 a 5 linhas que integram os achados: a foto hemodinâmica do paciente}

---
**CONDUTA**
{numerada, com doses e metas}

---
*POCUS/análise por Dr. Nicolas — Intensivista*
```

## Preenchimento

Fonte de cada número e campo sem dado: "Regras da leitura" em `skills/interpretar-ecocardiograma/SKILL.md`.

Aviso do diâmetro estimado:

> Diâmetro da VSVE estimado (Leye-Cox): erro quadrático no débito. Valor absoluto do DC com cautela; priorizar a
> tendência do VTI seriado.

Emergência, em bloco próprio no começo:

> **RED FLAG: SAM com gradiente na VSVE de 60 mmHg**, obstrução dinâmica. Conduta oposta ao reflexo: volume e suspender
> o inotrópico (a dobutamina aumenta o gradiente).

Impressão:

```
- VE hiperdinâmico (FEVE >70%, olhômetro) com VTI baixo (14 cm) e VCI colapsável: padrão hipovolêmico/distributivo.
- VD preservado (TAPSE 22 mm). Sem sinais de cor pulmonale agudo.
- RVS baixa (estimada), compatível com componente distributivo.
- Responsivo a volume (PLR ΔVTI +14%).
```

Conduta, no imperativo, com doses e metas:

```
1. Expandir 500 mL de cristaloide balanceado, reavaliar VTI em 15 min.
2. Se PAM mantém <65 após volume: noradrenalina 0,05 mcg/kg/min, titular PAM ≥65.
3. Reavaliar responsividade antes de cada novo bolus; parar se ΔVTI <10%.
4. POCUS de controle em 2 h (VTI, VCI e função do VE).
```

## Payload do banco

Com pedido de "salvar" ou "manda pro banco", as medidas saem no JSON descrito em
`skills/calcular-hemodinamica/references/eco-no-json-do-sasi.md`. A gravação é pelo MCP, na skill `gravar-no-banco-sasi`
(`skills/gravar-no-banco-sasi/SKILL.md`, seção "Gravação").
