# Protocolos focados e padrões de choque

Roteiros de eco focado para choque ou hipotensão indiferenciada, e o padrão do eco em cada choque. Mapa de varredura do
modo A (POCUS).

## RUSH (Rapid Ultrasound in SHock)

Bomba:

- Derrame pericárdico ou tamponamento.
- Contratilidade global do VE (olhômetro).
- Tamanho e sobrecarga do VD (VD/VE).

Tanque:

- VCI (volume e responsividade).
- FAST (líquido livre abdominal e pélvico).
- Pulmão: linhas B (edema), deslizamento pleural, derrame pleural.

Tubos:

- Aorta (aneurisma, dissecção).
- TVP (compressão venosa dos MMII).

Fonte: Perera P, Mailhot T, Riley D, Mandavia D. Emerg Med Clin North Am 2010;28:29-56.

## FATE (Focused Assessment with Transthoracic Echo)

1. Subcostal 4 câmaras.
2. Apical 4 câmaras.
3. Paraesternal eixo longo e curto.
4. Varredura pleural bilateral.

Imagens úteis em ~97% dos pacientes críticos; bom para monitorização cardiopulmonar seriada.

Fonte: Jensen MB, Sloth E, et al. Eur J Anaesthesiol 2004;21:700-707.

## Padrão do eco por tipo de choque

| Choque | Contratilidade | VCI | VTI e débito | RVS | Achado-chave |
|---|---|---|---|---|---|
| Hipovolêmico | hiperdinâmica, VE pequeno ("kissing walls") | colapsada, fina | baixo | alta | VTI baixo, VCI colapsável, responsivo a volume |
| Distributivo ou séptico | normal ou hiperdinâmica (pode estar deprimida) | variável | alto (ou normal) | baixa | DC alto, RVS baixa, VTI elevado (até ~30 cm) |
| Cardiogênico | deprimida, VE dilatado | pletórica, fixa | baixo | alta | FEVE baixa, linhas B, VCI dilatada, VTI baixo |
| Obstrutivo | VD dilatado (TEP) ou tamponamento | pletórica | baixo | alta | McConnell e septo em D (TEP) ou colapso de câmaras (tamponamento) |

## Do POCUS à decisão

1. Bomba boa, tanque vazio e VTI baixo: hipovolêmico. Volume, se responsivo.
2. Bomba boa ou forte, VTI alto e RVS baixa: distributivo. Vasopressor (noradrenalina).
3. Bomba fraca, VCI pletórica e linhas B: cardiogênico. Inotrópico, com ou sem redução da pós-carga.
4. VD agudo ou derrame com colapso: obstrutivo. Tratar a causa.

Choque misto é a regra na UTI (ex.: séptico e cardiogênico, por miocardiopatia da sepse): descrever os componentes e
priorizar a ameaça dominante.

IC, RVS, PSAP e fluido-responsividade saem do `calcular-hemodinamica.py` (passo 4 do `SKILL.md`).
