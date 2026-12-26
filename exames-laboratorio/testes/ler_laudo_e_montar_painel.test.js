'use strict';
// Leitor de laudo (ler_laudo.js) e painel por paciente (montar_painel.js). Laudo 100% fictício, no formato que o leitor
// de PDF do n8n entrega. Roda com: npm test --prefix exames-laboratorio
const test = require('node:test');
const assert = require('node:assert/strict');
const { lerLaudo, paraBanco, paraNumero } = require('../ler_laudo.js');
const { montarPainel } = require('../montar_painel.js');
const { siglaDaFicha } = require('../buscar_no_site.js');

const NOME = 'PACIENTE FICTICIO DA SILVA';
const TEXTO = `Instituto de Biomedicina do ABC
Análises Clínicas, Citopatologia, Teste de DNA e Pesquisa Clínicas.
Paciente: PACIENTE FICTÍCIO DA SILVA
Idade
70 (A)
Local Coleta
UTI-9
RESULTADO
UREIA 40,0
mg/dL
Método : Enzimático
Material de Coleta : Sangue
Amostra :
Soro
V.R. : 15 a 45 mg/dL
Comentário: * Atenção: Novos valores de referência a partir de 13/05/2025
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 03:00:00
CREATININA 1,3
mg/dL
Método :
Jaffé modificado
Material de Coleta : Sangue
Amostra : Soro
V.R. : 0,4 a 1,4 mg/dL
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 03:00:00
POTASSIO 4,1 mmol/L
Material de Coleta : Sangue
Amostra : Soro
Método : Eletrodo Seletivo
V.R. : 3,50 a 5,50
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 03:00:00
CÁLCIO IÔNICO 0,30 mmol/L
Material de Coleta : Sangue
Amostra : Soro
Método : Eletrodo Seletivo
V.R. : 1 - 18 anos..: 1,20 a 1,38 mmol/L
Adultos......: 1,15 a 1,35 mmol/L
Observação: MAQUINA
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 03:00:00
Os valores dos testes de laboratórios sofrem influência de estados fisiológicos, uso de medicamentos, incluindo regime alimentar e/ou
tempode jejum. Somente um profissional qualificado tem condições de interpretar corretamente estes resultados.
Folha: 1 de 2
Dra. Responsável Fictícia - CRBM: 00000 (Resp. Técnico) Laudo liberado eletronicamente

Instituto de Biomedicina do ABC
Paciente: PACIENTE FICTÍCIO DA SILVA
RESULTADO
HEMOGRAMA
Valores de Referência
Eritrograma
MULHER HOMEM
Hemácias em milhões: 3,10
milh/mm
3
( 3,9 - 5,0) (4,3 - 5,7)
Hemoglobina .......: 9,30
g/dL (12,0 - 15,5) (13,5 - 17,5)
Hematócrito .......: 27,90
% (35,0 - 45,0) (39,0 - 50,0)
Leucograma
Leucócitos ........: 10.300
/mm
3
(3500 - 10500)
Bastonetes ........: 2
% 0 - 5
206
/mm
3
(0 - 105)
Segmentados .......: 81
% (54 - 62%)
8.343
/mm
3
(1890 - 6510)
Plaquetas
Plaquetas .........: 250.000
/mm
3
150.000 - 450.000
Material de Coleta : SANGUE TOTAL EDTA
Amostra :SANGUE TOTAL EDTA
Método : Impedância elétrica e Dispersão a laser
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 02:10:00
GASOMETRIA STAT
SERINGA
pH
:
7,456
pCO2 :
34,2
mmHg
Lac
:
2,7
mmol/L
CALCULADO
HCO3
:
24,3
mmol/L
BE-ecf
:
-3,2
mmol/L
SO2% : 96,2
Valores de Referência
Parâmetros Arterial Venoso
pH 7,35 - 7,45 7,31 - 7,41
Data da Coleta: 10/01/2030 05:40:00 Resultado liberado em: 10/01/2030 05:50:00
TEMPO DE ATIVIDADE DA PROTROMBINA
Tempo de Protrombina
:
13.7
seg.
INR
:
1.03
Material de Coleta : Sangue
Amostra : Plasma
Método : Coagulométrico
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 02:47:19
PROTEÍNA C REATIVA 12,50
Material de Coleta : Sangue
Amostra : Soro
Método : Turbidimetria
V.R. : INFERIOR A 6,0 mg/L
Data da Coleta: 09/01/2030 Resultado liberado em: 09/01/2030 04:25:51
HEMOCULTURA
Resultado
:
Não houve crescimento bacteriano em 5 dias de
incubação.
Material de Coleta : Sangue
Amostra : Sangue
Data da Coleta: 03/01/2030 08:00:00 Resultado liberado em: 08/01/2030 10:00:00
ANTIBIOGRAMA
Microorganismo: Bactéria fictícia
Antibacterianos CIM Sensibilidade Antibacterianos CIM Sensibilidade
Amicacina
2 S
Ceftriaxona
.>=64 R
Método : Automação
Data da Coleta: 03/01/2030 08:00:00 Resultado liberado em: 08/01/2030 10:00:00
Folha: 2 de 2
`;

const lido = lerLaudo(TEXTO);
const valores = lido.blocos.flatMap((b) => b.valores.map((v) => Object.assign({ grupo: b.grupo, coleta: b.coleta, liberado: b.liberado }, v)));
const achar = (exame, grupo) => valores.find((v) => v.exame === exame && (!grupo || v.grupo.startsWith(grupo)));

test('cabeçalho: nome do paciente e local de coleta', () => {
  assert.equal(lido.paciente, 'PACIENTE FICTÍCIO DA SILVA');
  assert.equal(lido.local, 'UTI-9');
  assert.deepEqual(lido.avisos, []);
});

test('âncora = Data da Coleta do bloco, nunca a liberação', () => {
  const ur = achar('UREIA');
  assert.equal(ur.coleta, '2030-01-10T03:20:00.000Z'); // 00:20 de Brasília
  assert.equal(ur.liberado, '2030-01-10T06:00:00.000Z');
  assert.equal(achar('pH').coleta, '2030-01-10T08:40:00.000Z'); // gaso colhida 05:40, bloco próprio
  assert.equal(achar('Resultado', 'HEMOCULTURA').coleta, '2030-01-03T11:00:00.000Z');
});

test('valor na linha do nome, unidade na linha seguinte ou na mesma', () => {
  assert.deepEqual([achar('UREIA').valor, achar('UREIA').unidade, achar('UREIA').sigla], ['40,0', 'mg/dL', 'UR']);
  assert.deepEqual([achar('CREATININA').valor, achar('CREATININA').sigla], ['1,3', 'CR']);
  assert.deepEqual([achar('POTASSIO').valor, achar('POTASSIO').unidade, achar('POTASSIO').sigla], ['4,1', 'mmol/L', 'K']);
  const pcr = achar('PROTEÍNA C REATIVA');
  assert.deepEqual([pcr.valor, pcr.unidade, pcr.sigla], ['12,50', 'mg/L', 'PCR']); // unidade tirada do V.R.
});

test('cálcio iônico da máquina (circuito) não vira CAI do paciente', () => {
  const cai = achar('CÁLCIO IÔNICO');
  assert.equal(cai.sigla, '');
  assert.match(cai.obs, /máquina/);
});

test('hemograma em tabela: siglas, unidade /mm3, diferencial % e absoluto', () => {
  assert.deepEqual([achar('Hemoglobina').valor, achar('Hemoglobina').valor_num, achar('Hemoglobina').sigla], ['9,30', 9.3, 'HB']);
  assert.equal(achar('Hematócrito').sigla, 'HT');
  const leu = achar('Leucócitos');
  assert.deepEqual([leu.valor, leu.valor_num, leu.unidade, leu.sigla], ['10.300', 10300, '/mm3', 'LEUCO']);
  assert.deepEqual([achar('Bastonetes').valor, achar('Bastonetes').unidade, achar('Bastonetes').sigla], ['2', '%', 'BAST']);
  assert.deepEqual([achar('Bastonetes (abs)').valor, achar('Bastonetes (abs)').unidade], ['206', '/mm3']);
  assert.equal(achar('Segmentados').sigla, 'SEG');
  assert.deepEqual([achar('Plaquetas').valor_num, achar('Plaquetas').sigla], [250000, 'PLAQ']);
});

test('gasometria "rótulo : valor" em linhas soltas; tabela de referência não vira valor', () => {
  const sig = (s) => valores.find((v) => v.sigla === s);
  assert.deepEqual(['pH', 'pCO2', 'Lactato', 'HCO3', 'BE', 'SatO2'].map((s) => sig(s).valor), ['7,456', '34,2', '2,7', '24,3', '-3,2', '96,2']);
  assert.equal(sig('BE').valor_num, -3.2);
  assert.equal(valores.filter((v) => v.grupo === 'GASOMETRIA STAT').length, 6);
});

test('coagulação com ponto decimal (INR 1.03, TP 13.7)', () => {
  assert.deepEqual([achar('INR').valor, achar('INR').valor_num, achar('INR').sigla], ['1.03', 1.03, 'INR']);
  assert.deepEqual([achar('Tempo de Protrombina').valor_num, achar('Tempo de Protrombina').unidade], [13.7, 'seg.']);
  assert.equal(paraNumero('1.010', 'Densidade'), 1.01);
  assert.equal(paraNumero('8.343', 'Segmentados (abs)'), 8343);
});

test('cultura em texto e antibiograma S/I/R', () => {
  assert.equal(achar('Resultado', 'HEMOCULTURA').valor, 'Não houve crescimento bacteriano em 5 dias de incubação.');
  const ami = achar('Amicacina');
  assert.deepEqual([ami.valor, ami.referencia, ami.grupo], ['S', 'CIM 2', 'ANTIBIOGRAMA - Bactéria fictícia']);
  assert.equal(achar('Ceftriaxona').valor, 'R');
});

test('coleta sem hora: usa a hora do pedido do mesmo dia e avisa', () => {
  const meta = { id_doc: '1', paciente: NOME, leito: '09', coleta: '2030-01-09T10:00:00.000Z', inclusao: '2030-01-10T09:00:00.000Z', exames: 'x', pendente: false };
  const { valores: linhas, laudo } = paraBanco(meta, TEXTO, '', '2030-01-10T12:00:00.000Z');
  const pcr = linhas.find((l) => l.sigla === 'PCR');
  assert.equal(pcr.coleta, meta.coleta);
  assert.match(pcr.obs, /hora da coleta tirada do pedido/);
  assert.equal(new Set(linhas.map((l) => l.chave)).size, linhas.length);
  assert.equal(laudo.n_valores, linhas.length);
});

test('nome do PDF diferente do pedido: laudo descartado', () => {
  const { valores: linhas, laudo } = paraBanco({ id_doc: '1', paciente: 'OUTRA PESSOA' }, TEXTO, '', '');
  assert.equal(linhas.length, 0);
  assert.match(laudo.aviso, /nome no PDF diferente/);
});

test('painel: seção Laboratório do texto clínico, anterior => atual, janela de 36 h', () => {
  const meta = { id_doc: '1', paciente: NOME, leito: '09', coleta: '2030-01-09T10:00:00.000Z' };
  const linhas = paraBanco(meta, TEXTO, '', '').valores;
  linhas.push({ chave: '0|HB', paciente: NOME, grupo: 'HEMOGRAMA', exame: 'Hemoglobina', sigla: 'HB', valor: '10,1', coleta: '2030-01-09T03:00:00.000Z' });
  const pacientes = [{ leito: '09', nome: NOME, desde: '2030-01-01' }];
  const documentos = { docs: [], pacientes: [{ nome: NOME, docs: 1 }] };
  const R = montarPainel({ pacientes, documentos, linhas, lidos: [], agora: '2030-01-10T15:00:00.000Z', ref: '2030-01-10T15:00:00.000Z' });
  const p = R.pacientes[0];
  assert.deepEqual(p.laboratorio, [
    'HB: 10,1 => 9,30 g/dl | HT: 27,90 % | PLAQ: 250.000 /mm3',
    'LEUCO: 10.300 /mm3 (seg 81 % / bast 2 %)',
    'UR: 40,0 mg/dl | CR: 1,3 mg/dl | K: 4,1',
    'Gaso (10/01 05:40): pH 7,456 / pCO2 34,2 / HCO3 24,3 / BE -3,2 / SatO2 96,2 / Lactato 2,7',
    'Outros: PCR 12,50 / INR 1.03',
  ]);
  assert.deepEqual(p.coletas.HB, { atual: '10/01 00:20', anterior: '09/01 00:00' });
  assert.ok(p.exames.some((e) => /\[máquina\]/.test(e.nome)));
  assert.ok(p.culturas.some((c) => c.exame.startsWith('ANTIBIOGRAMA') && c.resultado === 'S: Amicacina | R: Ceftriaxona'));
  // 3 dias depois sem coleta nova: seção vazia + aviso (valor velho não passa por atual)
  const velho = montarPainel({ pacientes, documentos, linhas, lidos: [], agora: '2030-01-13T15:00:00.000Z', ref: '2030-01-13T15:00:00.000Z' });
  assert.deepEqual(velho.pacientes[0].laboratorio, []);
  assert.match(velho.pacientes[0].avisos.join(' '), /nenhuma coleta nas 36 h/);
});

// TTPA: vem sem sigla e com dois nomes no laudo; os dois são o mesmo exame
const GRUPO_TTPA = 'TEMPO DE TROMBOPLASTINA PARCIAL';
const TTPA_ATIVADO = 'Tempo de Tromboplastina Parcial Ativado';
const PARCIAL_ATIVADO = 'Parcial Ativado';
const emBrasilia = (dia, hora) => new Date('2030-01-' + dia + 'T' + hora + ':00-03:00').toISOString();
const linhaTtpa = (exame, valor, dia, hora) => ({
  chave: 'x|' + dia + hora + '|' + exame, paciente: NOME, grupo: GRUPO_TTPA, exame, sigla: '', valor, unidade: 'seg.', coleta: emBrasilia(dia, hora),
});

test('TTPA: os dois nomes do laudo viram um exame só, anterior => atual na linha Outros', () => {
  const linhas = [
    linhaTtpa(TTPA_ATIVADO, '30,00', '08', '01:00'), linhaTtpa(TTPA_ATIVADO, '44,50', '10', '01:00'),
    linhaTtpa(PARCIAL_ATIVADO, '40,00', '08', '09:00'), linhaTtpa(PARCIAL_ATIVADO, '52,20', '09', '17:00'),
    { chave: 'x|INR', paciente: NOME, grupo: 'TEMPO DE ATIVIDADE DA PROTROMBINA', exame: 'INR', sigla: 'INR', valor: '1.20', coleta: emBrasilia('10', '01:00') },
  ];
  const ref = emBrasilia('10', '07:00');
  const p = montarPainel({
    pacientes: [{ leito: '09', nome: NOME, desde: '2030-01-08' }], documentos: { docs: [], pacientes: [{ nome: NOME, docs: 1 }] },
    linhas, lidos: [], agora: ref, ref,
  }).pacientes[0];
  assert.deepEqual(p.laboratorio, ['Outros: INR 1.20 / TTPA 52,2 => 44,5 s']);
  assert.deepEqual(p.coletas.TTPA, { atual: '10/01 01:00', anterior: '09/01 17:00' });
  const ttpa = p.exames.filter((e) => e.sigla === 'TTPA');
  assert.equal(ttpa.length, 1, 'uma série só, com as coletas dos dois nomes pela hora');
  assert.equal(ttpa[0].serie, '30,00 (08/01 01:00) | 40,00 (08/01 09:00) | 52,20 (09/01 17:00) | 44,50 (10/01 01:00)');
  assert.ok(!p.exames.some((e) => e.sigla !== 'TTPA' && /Tromboplastina|Parcial Ativado/.test(e.nome)));
});

test('TTPA: os dois nomes entram na série de 72 h da ficha', () => {
  assert.equal(siglaDaFicha(linhaTtpa(TTPA_ATIVADO, '44,50', '10', '01:00')), 'TTPA');
  assert.equal(siglaDaFicha(linhaTtpa(PARCIAL_ATIVADO, '52,20', '09', '17:00')), 'TTPA');
  assert.equal(siglaDaFicha({ grupo: GRUPO_TTPA, exame: 'Relação', sigla: '', valor: '1,8' }), '');
});
