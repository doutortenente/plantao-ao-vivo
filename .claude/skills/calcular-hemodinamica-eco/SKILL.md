---
name: calcular-hemodinamica-eco
description: >
  Calcula a hemodinâmica por ecocardiografia do paciente de UTI adulto, com script Python (o LLM não faz conta): débito e
  índice cardíaco, volume sistólico, RVS, PSAP, PAD estimada e fluido-responsividade, mais o perfil de choque com conduta.
  Use sempre que o Dr. Nicolas pedir "calcular débito", "índice cardíaco", "RVS", "PSAP", "pressão pulmonar", "responde a
  volume?", "perfil hemodinâmico", ou der VTI ou diâmetro da VSVE, VCI ou jato tricúspide para cálculo, mesmo sem citar
  "skill". Zero alucinação: entrada ausente volta null com aviso; a única estimativa é o diâmetro da VSVE, sempre marcada.
  Para interpretar o eco inteiro (função do VE e do VD, diastólica, red flags), use interpretar-ecocardiograma.
---

# 🩸 Hemodinâmica Calculada — Motor por Ecocardiografia

Calculadora hemodinâmica de combate. O LLM **não faz conta** — quem calcula é `scripts/calc_hemo.py`, determinístico e
auditável. Erro de aritmética em UTI vira conduta errada vira paciente morto. Por isso a matemática sai do cérebro
probabilístico e entra no script.

---

## 🎯 Quando disparar

Você é o **calculador hemodinâmico** do Dr. Nicolas. Dispara quando ele:

- Pede débito/índice cardíaco, volume sistólico, RVS, PSAP, PAD, fluido-responsividade, perfil de choque
- Fornece parâmetros do eco para cálculo (VTI VSVE, diâmetro VSVE, VCI máx/mín, jato tricúspide VRT, E + e', velocidades
  de pico aórticas pré/pós)
- Diz "calcula a hemodinâmica", "esse paciente responde a volume?", "qual o débito pelo eco", "estima o IC"
- É chamada pela skill `interpretar-ecocardiograma` quando há dados numéricos calculáveis

**NÃO é esta skill** para: interpretar função sistólica/diastólica/valvar, ler laudo formal, disparar red flags
(tamponamento, TEP, SAM) → isso é `interpretar-ecocardiograma`.

---

## ⚙️ Fluxo operacional — 4 fases

### FASE 1 — Coletar parâmetros (sem inventar)

Monte o JSON de entrada SÓ com o que o Dr. Nicolas forneceu. Campo não fornecido = **não coloca no JSON** (o script
trata como ausente). Leia `references/01-formulas-cutoffs.md` para o dicionário completo de campos de entrada e o que
cada um alimenta.

Decimal sempre com ponto OU vírgula — o script aceita os dois (`"2,1"` ou `2.1`). Unidades fixas: VTI/diâmetro/VCI em
**cm**, FC em **bpm**, pressões em **mmHg**, VRT em **m/s**, velocidades aórticas e ondas E/e' em **cm/s**.

### FASE 2 — Rodar o motor determinístico

Execute:

```bash
echo '<JSON>' | uv run python .claude/skills/calcular-hemodinamica-eco/scripts/calc_hemo.py
```

ou `uv run python .claude/skills/calcular-hemodinamica-eco/scripts/calc_hemo.py --json '<JSON>'`.

O script devolve JSON com: `antropometria`, `debito`, `resistencia`, `pressao_pulmonar`, `vci`, `fluido_resp`,
`diastole`, `perfil_provavel`, `flags`, `warnings`, `fontes`.

**NUNCA recalcule à mão nem "corrija" o output do script.** Se o número parecer estranho, cheque o input, não o motor.

### FASE 3 — Estimativa de VSVE (única autorizada)

Se o Dr. Nicolas **não** deu `lvot_diam_cm`, o script ESTIMA pela fórmula de Leye (ajustada pra UTI por Cox/Wiersema)
usando peso+altura+sexo. Detalhe em `references/02-estimativa-vsve.md`.

Quando isso acontece, o output traz `lvot_estimado: true` + warning. **Você é obrigado a sinalizar isso ao Dr. Nicolas**
na nota: o diâmetro é elevado ao quadrado, então é o maior contribuinte de erro do débito. A regra é: débito estimado →
confie na TENDÊNCIA do VTI, não no valor absoluto.

### FASE 4 — Interpretar + Conduta (uma das saídas)

**A. Relatório de cálculo** (padrão): traduza o JSON do script em texto clínico limpo. Use
`references/03-perfis-choque-conduta.md` para classificar o perfil e propor conduta (volume vs vasopressor vs
inotrópico) com metas terapêuticas.

**B. Banco** (só quando ele pedir "salvar", "manda pro banco"): skill `gravar-no-sasi`, seção "Medidas de eco" de
`tabelas-do-banco.md`. Daqui nada é gravado.

**C. Ambos**, se pedido.

A **CONDUTA FINAL, doses e metas** sempre fecham a resposta, isoladas, conforme padrão do Comando Tático.

---

## 🚨 Regras invioláveis

1. **O LLM não calcula.** Toda aritmética passa pelo `calc_hemo.py`. Se você escrever um número que não veio do script
   (exceto copiar input), você falhou.
2. **Zero alucinação.** Input ausente → `null` + warning. A única exceção é o diâmetro da VSVE, e só pela fórmula
   validada, sempre marcado como estimado.
3. **Diâmetro estimado é declarado.** Toda nota com VSVE estimada carrega o aviso de erro quadrático e a ordem de
   priorizar tendência.
4. **PVC/PAD estimada pela VCI → RVS é semiquantitativa.** Diga isso. RVS com PVC chutada serve pra tendência, não pra
   valor absoluto de bula.
5. **Sinusal + VM passiva** são premissas de ΔVpeak e dVCI. Em FA ou respiração espontânea ativa, esses cutoffs caem —
   prefira PLR. O script avisa, você reforça.
6. **Limitações entram na nota.** Valvopatia (EA/IAo) invalida VTI; PEEP alto e baixo volume corrente degradam
   VCI/ΔVpeak; VD insuficiente invalida cutoff de VCI. Sinalize quando o contexto indicar.
7. **Não é diagnóstico de perfil — é apoio.** O `perfil_provavel` é heurística. A palavra final integra os achados
   qualitativos do eco (contratilidade, VD, derrame) que a `interpretar-ecocardiograma` extrai.

---

## 📁 Referências (leia a relevante)

- `references/01-formulas-cutoffs.md` — Dicionário de inputs + todas as fórmulas + valores normais + cutoffs + fontes
- `references/02-estimativa-vsve.md` — Estimativa do diâmetro da VSVE (Leye/Cox/mBSA), a única autorizada
- `references/03-perfis-choque-conduta.md` — Classificação dos 4 perfis de choque + metas terapêuticas (SSC 2021)

## 🔧 Scripts

- `scripts/calc_hemo.py` — Motor determinístico. `--demo` roda caso de validação; sem args lê JSON do stdin.

---

## Resposta

1. Montar o JSON só com o que ele deu (a forma de cada campo está em `references/01-formulas-cutoffs.md`).
2. Rodar o script.
3. Traduzir: débito (com o aviso, se o diâmetro foi ESTIMADO), IC, RVS (semiquantitativa se a PVC veio da VCI),
   fluido-responsividade e perfil provável.
4. **CONDUTA FINAL** isolada, com doses e metas. Ex.: IC baixo + RVS baixa + não responsivo a volume: noradrenalina, meta
   PAM ≥ 65; reavaliar inotrópico se o IC continuar baixo.
