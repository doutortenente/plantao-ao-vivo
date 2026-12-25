# Prescrição ordenada por sistema

Lê a prescrição, põe cada droga em um dos 7 blocos e confere a segurança. A saída é texto, para ele revisar.
Sinais e forma dos números: `docs/BRIEFING.md`, seção "Sinais".

## Passos

1. **Cabeçalho:** diagnóstico, dieta e hidratação contínua, quando constam.
2. **Uma linha por droga:** `<nome> - <dose> - <via> - <frequência ou horário>`. Nome comercial leva o genérico entre
   parênteses.
   - Vias: `VO`, `EV`, `SNE`, `SNG`, `SC`, `IM`, `VR`. Unidades: `mg`, `mcg`, `g`, `ml`, `UI`, `gts`.
   - Anotação à mão vale: "modificado para" troca a linha; droga suspensa ou riscada vai em `Suspensos`.
   - `ACM` e `SN` ficam escritos na linha.
3. **Bloco** de cada droga, pela tabela.
4. **Segurança:** drogas contra o diagnóstico e entre si.
5. **Conferir:** dose estranha ou leitura duvidosa vai no rodapé `CONFERIR`, com o que está escrito na folha. Na linha
   da droga, o trecho ilegível é `?`.

| Bloco | O que entra |
|---|---|
| Cardiovascular e Hemodinâmica | anti-hipertensivo, vasopressor, inotrópico, antiarrítmico, diurético |
| SNC e Psiquiatria | sedativo, opioide, anticonvulsivante, antipsicótico, antidepressivo |
| Gastrointestinal e Endócrino | procinético, laxante, antiemético, insulina, hormônio tireoidiano, hipoglicemiante |
| Infeccioso e Respiratório | antibiótico, antifúngico, antiviral, broncodilatador, corticoide, VNI |
| Hematológico e Profilaxias | antitrombótico, anticoagulante, antiagregante, protetor gástrico |
| Nutrição, Eletrólitos e Soluções | dieta enteral ou parenteral, vitamina, soro, reposição de eletrólito |
| Sintomáticos e Se Necessário (SN) | analgésico simples, antitérmico, droga ACM ou SN |

## Segurança

Aponte só contraindicação clássica, que tenha regra conhecida: betabloqueador em choque cardiogênico, laxante em
obstrução intestinal, anti-inflamatório em LRA, duas drogas que prolongam o QT. Cada achado diz as drogas, o motivo e
fica como alerta: a linha da prescrição segue igual. Sem achado, escreva:
`Nenhum risco imediato detectado com base nos dados fornecidos.`

## Saída

O texto que ele cola é só o deste bloco. Bloco de sistema sem droga fica de fora, com o título.

```text
DIAGNÓSTICO: <diagnóstico | não consta>
DIETA: <dieta | não consta>

Cardiovascular e Hemodinâmica:
- <droga> - <dose> - <via> - <horário>

SNC e Psiquiatria:
- <...>

Gastrointestinal e Endócrino:
- <...>

Infeccioso e Respiratório:
- <...>

Hematológico e Profilaxias:
- <...>

Nutrição, Eletrólitos e Soluções:
- <...>

Sintomáticos e Se Necessário (SN):
- <...>

Suspensos: <droga; droga>

SEGURANÇA
- <achado | Nenhum risco imediato detectado com base nos dados fornecidos.>
```

Depois do bloco, fora dele, vem o rodapé `CONFERIR`, com `- <linha e o que está em dúvida>`. Sem nada a
conferir, o rodapé fica de fora.
