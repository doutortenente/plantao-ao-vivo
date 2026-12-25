---
name: calcular-hemodinamica
description: >
  Calcula a hemodinâmica do adulto em UTI a partir das medidas do ecocardiograma, com script determinístico: débito e
  índice cardíaco, volume e índice sistólico, RVS e IRVS, PSAP, PAD estimada pela VCI, E/e', fluido-responsividade
  (ΔVpeak, variação da VCI, elevação passiva das pernas) e perfil de choque, com proposta de conduta e metas. Use
  quando o Dr. Nicolas pedir "calcula a hemodinâmica", "débito cardíaco pelo eco", "índice cardíaco", "RVS",
  "resistência vascular", "PSAP", "pressão pulmonar", "responde a volume?", "perfil hemodinâmico", ou mandar medidas
  como VTI e diâmetro da VSVE, VCI máxima e mínima, jato tricúspide ou velocidades aórticas, e quando a skill
  interpretar-ecocardiograma precisar desses números. Medida ausente fica sem resultado, com duas estimativas, que
  saem marcadas: o diâmetro da VSVE, por fórmula validada, e a PAD, pela VCI. A leitura do eco como um todo (função do
  VE e do VD, valvas, emergências) é da interpretar-ecocardiograma.
---

# Hemodinâmica calculada pelo eco

`scripts/calcular-hemodinamica.py` faz toda a conta. O agente coleta as medidas, roda o script, traduz o resultado e
propõe a conduta. Cada número dos cálculos é uma medida recebida ou um valor da saída do script; as doses e as metas da
conduta vêm de `references/perfis-de-choque-e-conduta.md`.

## Passos

1. **Montar o JSON** só com as medidas recebidas; a que falta fica fora do JSON. Campos e unidades:
   `references/formulas-e-cortes.md`. Decimal com ponto, ou com vírgula entre aspas (`2.1` ou `"2,1"`).
2. **Rodar** (fora do Claude Code, `${CLAUDE_SKILL_DIR}` é a pasta deste arquivo):

   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/calcular-hemodinamica.py --json '<JSON>'
   ```

   O JSON também entra pela entrada padrão. `--demo` roda o caso de validação.
3. **Ler a saída**: `antropometria`, `debito`, `resistencia`, `pressao_pulmonar`, `vci`, `fluido_resp`, `diastole`,
   `perfil_provavel`, `flags`, `warnings` e `fontes`. Medida que faltou aparece como grupo vazio, campo nulo
   ou campo que não saiu; `warnings` cita só parte delas. Número estranho: conferir a medida de entrada e rodar de novo.
4. **Classificar o perfil** pela matriz de `references/perfis-de-choque-e-conduta.md`. `perfil_provavel` é apoio e pode
   sair "Indeterminado"; contratilidade, VD e derrame, que vêm da `interpretar-ecocardiograma`, fecham a classificação.
5. **Responder** na forma pedida:
   - relatório de cálculo (padrão): texto clínico com os números, as ressalvas da tabela abaixo e o perfil;
   - payload para o banco ("salvar", "manda pro banco", "evento clínico"): `references/eco-no-json-do-sasi.md`;
   - os dois, quando pedidos.

   O bloco **CONDUTA FINAL**, com doses e metas, fecha a resposta, separado do resto.

## Ressalvas que entram no relatório

O script avisa as duas primeiras em `warnings`. As outras dependem do contexto e são do agente: o script calcula do mesmo
jeito e o campo `ritmo` fica sem efeito na saída.

| Situação | O que escrever |
|---|---|
| `lvot_estimado: true` | diâmetro da VSVE estimado: o erro dele entra ao quadrado no débito; vale a tendência do VTI |
| `pvc_fonte` "PAD estimada VCI" | RVS semiquantitativa: vale a tendência |
| FA ou respiração espontânea | ΔVpeak e distensibilidade da VCI perdem o corte: decidir pela elevação passiva das pernas |
| Estenose ou insuficiência aórtica | VTI inválido para o débito |
| PEEP alto ou volume corrente abaixo de 8 ml/kg | VCI e ΔVpeak menos confiáveis: em dúvida, elevação passiva das pernas |
| Pressão intra-abdominal alta | VCI menos confiável: em dúvida, elevação passiva das pernas |
| VD insuficiente | corte da VCI inválido |

## Referências

- `references/formulas-e-cortes.md`: campos de entrada, fórmulas, valores normais, cortes e fontes. Abrir ao montar o
  JSON e ao explicar um número.
- `references/estimativa-do-diametro-da-vsve.md`: como o diâmetro da VSVE é estimado e o tamanho do erro. Abrir quando
  `lvot_estimado` for `true`.
- `references/perfis-de-choque-e-conduta.md`: os quatro perfis de choque, a decisão entre volume, vasopressor e
  inotrópico, metas e doses de partida. Abrir para classificar e escrever a conduta.
- `references/eco-no-json-do-sasi.md`: as medidas do eco no JSON do banco SASI. Abrir quando o pedido for o payload.

## Exemplo

Pedido: "Leito 4, VTI da via 16, FC 110, PAM 60, VCI 2,5 sem colabar (mín 2,4), ventilado. Homem, 75 kg, 172 cm.
Calcula."

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/calcular-hemodinamica.py --json '{"sexo":"M","peso":75,"altura":172,"lvot_vti_cm":16,
  "fc_bpm":110,"pam_mmhg":60,"vci_max_cm":2.5,"vci_min_cm":2.4,"ventilado":true}'
```

Resposta:

- Débito 5,75 L/min e IC 3,06 L/min/m² (normal), com o diâmetro da VSVE estimado em 2,04 cm: vale a tendência do VTI.
- RVS 626 dynes·s·cm⁻⁵ (baixa), semiquantitativa: PVC de 15 mmHg estimada pela VCI.
- Distensibilidade da VCI 4,2%: não responsivo a volume.
- Perfil: o script dá "Indeterminado"; pela matriz, IC normal com RVS baixa = distributivo, a confirmar no eco.

**CONDUTA FINAL:** noradrenalina a partir de 0,05 - 0,1 mcg/kg/min, meta PAM ≥ 65 mmHg; sem novo bolus de volume. Se o IC
cair com a PAM corrigida, avaliar dobutamina 2,5 - 5 mcg/kg/min.
