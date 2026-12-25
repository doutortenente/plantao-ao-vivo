# Passagem de turno

Uma folha A4 por paciente, ou um painel da UTI inteira. Sinais: `docs/BRIEFING.md`, seção "Sinais".

De onde sai cada número: sinais vitais, diurese, BH, dose das bombas, dia de UTI e D do antibiótico, do motor; SOFA,
do banco; tarefas, do array `pendencias`. Campo sem fonte: a linha fica de fora.

## Um paciente ("passar turno leito 7")

```text
PASSAGEM - Leito <LL> UTI <n> - <dd/mm/aa> <TURNO>
<NOME>, <idade> anos, <peso> kg | UTI <N>º dia | DH <N>º | HD: <hipóteses>
Alergias: <agentes | Nega>
SOFA <total> (<+n | -n> em 24 h) | qSOFA <n> | Gravidade: <gravidade>

POR SISTEMA (pior valor em 24 h)
Neuro: <GCS ou RASS> | <sedação em uso>
Resp: <suporte> | FiO2 <n> % | SpO2 <mín> % | P/F <n>
Hemo: PAM <mín> | FC <máx> | <droga vasoativa, dose e tendência>
Renal: diurese <n> ml/kg/h | BH <sinal> <n> ml | CR <a> => <b> | <KDIGO n>
Hemato: HB <n> | PLAQ <n> | INR <n>
Infec: <antibiótico> D<n> | <cultura em andamento>

ATENÇÃO
1. <o que muda decisão no próximo turno>

TAREFAS
[ ] <tarefa, com a hora quando tem>

SE PIORAR
<sinal com número>: <ação com dose ou meta>
```

- **qSOFA:** o da fonte (evolução, painel ou o que ele ditou). Fonte sem qSOFA: o item sai da linha.
- **Pior valor:** PAM e SpO2, o menor; FC e creatinina, o maior; dose de droga vasoativa, a atual.
- **Droga vasoativa:** `Nora 0,20 em desmame`, `Vaso 0,04 em escalada`. Dose em mcg/kg/min (vasopressina, UI/min), sem
  escrever a unidade. Tendência em palavra.
- **Dias:** dia de UTI e D do antibiótico são os que o motor escreve (seção "Dias pelo motor"). DH é o dia de
  hospital: entra só quando a fonte o traz escrito.
- **Atenção:** até 3 itens.
- **Tarefas:** uma linha por item de `pendencias`, na ordem de `prioridade`. Tarefa nova entra primeiro no array.
- **Se piorar:** só o que a evolução ou ele definiu. Exemplo: `PAM < 60: retomar Nora 0,25 e SF 500 ml`.

## Dias pelo motor

`python3 gerador/motor/evolucao.py --file leito.json`, com a data do plantão, a admissão na UTI (`data_adm` no banco)
e o início de cada antibiótico (`data_inicio` no banco). As duas colunas do banco são ISO (`2025-12-30`); passe para o
formato do motor: `meta.data` e `admissao_uti` em `dd/mm/aaaa`, `inicio` em `dd/mm/aa`.

```json
{
  "meta": {"data": "01/01/2026"},
  "leitos": [{
    "leito": "07", "nome": "PACIENTE FICTÍCIO", "idade_sexo": "60M", "admissao_uti": "30/12/2025",
    "problemas": ["Choque séptico"],
    "uso": {"antibioticos": [{"nome": "Tazocin", "inicio": "30/12/25"}]}
  }]
}
```

A abertura traz o dia de UTI (`em 3º dia`) e a linha de antibióticos traz o D (`D2`). Antibiótico citado em texto, como
em `conduta`, leva `(I: dd/mm)`, e o motor escreve o D ali. Os sinais vitais do leito entram no mesmo arquivo.

## Painel ("passar turno UTI", "passagem geral")

```markdown
# Passagem UTI <n> - <dd/mm/aa> <TURNO>

| Leito | Paciente | Idade | HD | SOFA | Suporte | Droga vasoativa | Alerta |
|---|---|---|---|---|---|---|---|
| 01 | Silva, M. | 72 | Choque cardiogênico | 12 (+2) | VM | Nora 0,60 / Dobuta 10 | Lactato 3,8 => 5,2 |
| 02 | Souza, A. | 45 | TCE grave | 8 (0) | VM | - | PIC 18, estável |

## Cinco mais graves
1. L01, Silva, M.: SOFA 12 (+2), Nora 0,60 em escalada, lactato em ascensão.

## Agenda do turno
- 09 h: TC de abdome, L07.
- 10 h: SBT, L07.
```

Uma tabela por UTI. Os cinco mais graves e a agenda valem para o painel inteiro.

## Para caber em uma página

- Só o dado: `PAM 62`, sem frase em volta.
- Série no lugar de cronologia: `PAM 62 => 70`.
- Unidade só quando foge da usual (mmHg, mg/dl, ×10³/µL nas plaquetas).
- Siglas: VM, CN (cateter nasal), BH, HD (hipótese diagnóstica), DH (dia de hospitalização), SBT.
