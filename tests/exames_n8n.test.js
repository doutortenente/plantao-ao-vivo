'use strict';
// Testes do leitor de laudo e da montagem da resposta do fluxo n8n "Exames - Banco de Resultados".
// Laudo 100% fictício (tests/fixtures/laudo-n8n-ficticio.txt), no formato que o leitor de PDF do n8n entrega.
// Roda com: node --test tests/exames_n8n.test.js (o CI chama via tests/test_exames_n8n.py).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const RAIZ = path.join(__dirname, '..');
const { lerLaudo, paraBanco, paraNumero } = require(path.join(RAIZ, 'n8n/exames/ler_laudo.js'));
const { montarResposta } = require(path.join(RAIZ, 'n8n/exames/montar_resposta.js'));
const TEXTO = fs.readFileSync(path.join(__dirname, 'fixtures/laudo-n8n-ficticio.txt'), 'utf8');
const NOME = 'PACIENTE FICTICIO DA SILVA';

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

test('resposta: seção Laboratório do BRIEFING, anterior => atual, janela de 36 h', () => {
  const meta = { id_doc: '1', paciente: NOME, leito: '09', coleta: '2030-01-09T10:00:00.000Z' };
  const linhas = paraBanco(meta, TEXTO, '', '').valores;
  linhas.push({ chave: '0|HB', paciente: NOME, grupo: 'HEMOGRAMA', exame: 'Hemoglobina', sigla: 'HB', valor: '10,1', coleta: '2030-01-09T03:00:00.000Z' });
  const pacientes = [{ leito: '09', nome: NOME, desde: '2030-01-01' }];
  const documentos = { docs: [], pacientes: [{ nome: NOME, docs: 1 }] };
  const R = montarResposta({ pacientes, documentos, linhas, lidos: [], agora: '2030-01-10T15:00:00.000Z', ref: '2030-01-10T15:00:00.000Z' });
  const p = R.pacientes[0];
  assert.deepEqual(p.laboratorio, [
    'HB: 10,1 => 9,30 g/dl | HT: 27,90 % | PLAQ: 250.000 /mm3',
    'LEUCO: 10.300 /mm3 (seg 81% / bast 2%)',
    'UR: 40,0 mg/dl | CR: 1,3 mg/dl',
    'K: 4,1',
    'Gaso (10/01 05:40): pH 7,456 / pCO2 34,2 / HCO3 24,3 / BE -3,2 / SatO2 96,2 / Lactato 2,7',
    'Outros: PCR 12,50 / INR 1.03',
  ]);
  assert.match(p.avisos.join(' '), /gasometria de 10\/01 05:40 sem pO2/); // título STAT, sem pO2: linha sem o tipo
  assert.deepEqual(p.coletas.HB, { atual: '10/01 00:20', anterior: '09/01 00:00' });
  assert.ok(p.exames.some((e) => /\[máquina\]/.test(e.nome)));
  assert.ok(p.culturas.some((c) => c.exame.startsWith('ANTIBIOGRAMA') && c.resultado === 'S: Amicacina | R: Ceftriaxona'));
  // 3 dias depois sem coleta nova: seção vazia + aviso (valor velho não passa por atual)
  const velho = montarResposta({ pacientes, documentos, linhas, lidos: [], agora: '2030-01-13T15:00:00.000Z', ref: '2030-01-13T15:00:00.000Z' });
  assert.deepEqual(velho.pacientes[0].laboratorio, []);
  assert.match(velho.pacientes[0].avisos.join(' '), /nenhuma coleta nas 36 h/);
});

// TTPA sem sigla e com dois nomes no laudo (leito 09, plantão de 15/12/2026: heparina em bomba e o TTPA sumiu da evolução)
const GRUPO_TTPA = 'TEMPO DE TROMBOPLASTINA PARCIAL';
const TTPA_A = 'Tempo de Tromboplastina Parcial Ativado';
const TTPA_B = 'Parcial Ativado';
const linhaTtpa = (exame, valor, dia, hora) => ({
  chave: 'x|' + dia + hora + '|' + exame, paciente: NOME, grupo: GRUPO_TTPA, exame, sigla: '', valor, unidade: 'seg.',
  coleta: new Date('2026-12-' + dia + 'T' + hora + ':00-03:00').toISOString(),
});
const LINHAS_TTPA = [
  ['33,80', '11', '22:02'], ['27,20', '12', '00:39'], ['97,00', '12', '15:18'], ['56,70', '13', '01:16'], ['61,30', '14', '00:21'], ['54,30', '15', '01:27'],
].map(([v, d, h]) => linhaTtpa(TTPA_A, v, d, h)).concat([
  ['51,00', '12', '09:15'], ['50,00', '13', '07:18'], ['56,10', '13', '11:17'], ['55,50', '14', '04:54'], ['61,90', '14', '11:53'], ['61,70', '14', '17:17'],
].map(([v, d, h]) => linhaTtpa(TTPA_B, v, d, h)));

test('TTPA: os dois nomes do laudo viram um exame só, anterior => atual na linha Outros', () => {
  const linhas = LINHAS_TTPA.concat([{ chave: 'x|INR', paciente: NOME, grupo: 'TEMPO DE ATIVIDADE DA PROTROMBINA', exame: 'INR', sigla: 'INR',
    valor: '1.10', coleta: new Date('2026-12-15T01:27:00-03:00').toISOString() }]);
  const pacientes = [{ leito: '09', nome: NOME, desde: '2026-12-11' }];
  const documentos = { docs: [], pacientes: [{ nome: NOME, docs: 1 }] };
  const ref = new Date('2026-12-15T07:00:00-03:00').toISOString();
  const p = montarResposta({ pacientes, documentos, linhas, lidos: [], agora: ref, ref }).pacientes[0];
  assert.deepEqual(p.laboratorio, ['Outros: INR 1.10 / TTPA 61,7 => 54,3 s']);
  assert.deepEqual(p.coletas.TTPA, { atual: '15/12 01:27', anterior: '14/12 17:17' });
  const ttpa = p.exames.filter((e) => e.sigla === 'TTPA');
  assert.equal(ttpa.length, 1, 'uma série só, com as coletas dos dois nomes pela hora');
  assert.equal(ttpa[0].serie, '33,80 (11/12 22:02) | 27,20 (12/12 00:39) | 51,00 (12/12 09:15) | 97,00 (12/12 15:18) | 56,70 (13/12 01:16)'
    + ' | 50,00 (13/12 07:18) | 56,10 (13/12 11:17) | 61,30 (14/12 00:21) | 55,50 (14/12 04:54) | 61,90 (14/12 11:53)'
    + ' | 61,70 (14/12 17:17) | 54,30 (15/12 01:27)');
  assert.ok(!p.exames.some((e) => e.sigla !== 'TTPA' && /Tromboplastina|Parcial Ativado/.test(e.nome)));
});

test('TTPA: os dois nomes entram na série de 72 h da ficha (navegador.js -> labs_72h.py)', () => {
  const NAV = require(path.join(RAIZ, 'n8n/exames/navegador.js'));
  assert.equal(NAV.siglaFicha(linhaTtpa(TTPA_A, '54,30', '15', '01:27')), 'TTPA');
  assert.equal(NAV.siglaFicha(linhaTtpa(TTPA_B, '61,70', '14', '17:17')), 'TTPA');
  assert.equal(NAV.siglaFicha({ grupo: GRUPO_TTPA, exame: 'Relação', sigla: '', valor: '1,8' }), '');
});

// linhas do banco (exames_valores) de uma coleta: [sigla, valor], na hora de Brasília
const linhasDe = (grupo, quando, itens, extra) => itens.map(([sigla, valor]) => Object.assign({
  chave: [grupo, quando, sigla].join('|'), paciente: NOME, grupo, exame: sigla, sigla, valor, coleta: new Date(quando + ':00-03:00').toISOString(),
}, extra));
const responder = (linhas) => {
  const ref = new Date('2030-01-10T12:00:00-03:00').toISOString();
  return montarResposta({ pacientes: [{ leito: '09', nome: NOME, desde: '2030-01-01' }], documentos: { docs: [], pacientes: [{ nome: NOME, docs: 1 }] },
    linhas, lidos: [], agora: ref, ref }).pacientes[0];
};

test('gaso: o título do laudo decide o tipo, mesmo contra a pO2', () => {
  const v = responder(linhasDe('GASOMETRIA VENOSA', '2030-01-10T05:40', [['pH', '7,31'], ['pO2', '72,0']]));
  assert.deepEqual(v.laboratorio, ['Gaso venosa (10/01 05:40): pH 7,31 / pO2 72,0']);
  assert.deepEqual(v.avisos, []);
  const a = responder(linhasDe('GASOMETRIA ARTERIAL', '2030-01-10T05:40', [['pH', '7,31'], ['pO2', '55,0']]));
  assert.deepEqual(a.laboratorio, ['Gaso arterial (10/01 05:40): pH 7,31 / pO2 55,0']);
  assert.deepEqual(a.avisos, []);
});

test('gaso sem o tipo no título: pO2 > 60 é arterial; até 60, venosa com aviso; sem pO2, sem o tipo com aviso', () => {
  const a = responder(linhasDe('GASOMETRIA STAT', '2030-01-10T05:40', [['pH', '7,31'], ['pO2', '60,1']]));
  assert.deepEqual([a.laboratorio, a.avisos], [['Gaso arterial (10/01 05:40): pH 7,31 / pO2 60,1'], []]);
  const v = responder(linhasDe('GASOMETRIA STAT', '2030-01-10T05:40', [['pH', '7,31'], ['pO2', '60,0']]));
  assert.deepEqual(v.laboratorio, ['Gaso venosa (10/01 05:40): pH 7,31 / pO2 60,0']);
  assert.equal(v.avisos.length, 1);
  assert.match(v.avisos[0], /10\/01 05:40.*venosa/);
  const s = responder(linhasDe('GASOMETRIA STAT', '2030-01-10T05:40', [['pH', '7,31']]));
  assert.deepEqual(s.laboratorio, ['Gaso (10/01 05:40): pH 7,31']);
  assert.equal(s.avisos.length, 1);
  assert.match(s.avisos[0], /sem pO2/);
});

test('gaso: duas na janela, uma linha cada; a de fora da janela não entra', () => {
  const p = responder([].concat(
    linhasDe('GASOMETRIA ARTERIAL', '2030-01-10T05:40', [['pH', '7,40'], ['pO2', '90,0']]),
    linhasDe('GASOMETRIA VENOSA', '2030-01-09T22:00', [['pH', '7,28'], ['pO2', '38,0'], ['Lactato', '1,6']]),
    linhasDe('GASOMETRIA ARTERIAL', '2030-01-07T22:00', [['pH', '7,10'], ['pO2', '80,0']]),
  ));
  assert.deepEqual(p.laboratorio, [
    'Gaso venosa (09/01 22:00): pH 7,28 / pO2 38,0 / Lactato 1,6',
    'Gaso arterial (10/01 05:40): pH 7,40 / pO2 90,0',
  ]);
});

test('gaso: arterial e venosa colhidas na mesma hora não se misturam; laudo reemitido não repete a linha', () => {
  const art = linhasDe('GASOMETRIA ARTERIAL', '2030-01-10T05:40', [['pH', '7,40'], ['pO2', '90,0']], { liberado: '2030-01-10T09:00:00.000Z' });
  const reemitido = linhasDe('GASOMETRIA ARTERIAL', '2030-01-10T05:40', [['pH', '7,41'], ['pO2', '90,0']], { liberado: '2030-01-10T10:00:00.000Z' });
  const ven = linhasDe('GASOMETRIA VENOSA', '2030-01-10T05:40', [['pH', '7,35'], ['pO2', '38,0']]);
  assert.deepEqual(responder(art.concat(ven, reemitido)).laboratorio, [
    'Gaso arterial (10/01 05:40): pH 7,41 / pO2 90,0',
    'Gaso venosa (10/01 05:40): pH 7,35 / pO2 38,0',
  ]);
});

test('lactato sérico avulso vai para Outros e não abre linha de gasometria', () => {
  const p = responder(linhasDe('GASOMETRIA ARTERIAL', '2030-01-10T05:40', [['pH', '7,40'], ['pO2', '90,0'], ['Lactato', '1,6']])
    .concat(linhasDe('LACTATO', '2030-01-10T08:00', [['Lactato', '2,1']])));
  assert.deepEqual(p.laboratorio, ['Gaso arterial (10/01 05:40): pH 7,40 / pO2 90,0 / Lactato 1,6', 'Outros: Lactato 2,1']);
  assert.deepEqual(p.avisos, []);
});

test('coletas: o lactato de Outros leva a hora do sérico, sem misturar com o da gasometria', () => {
  const gaso = (quando, v) => linhasDe('GASOMETRIA ARTERIAL', quando, [['pH', '7,40'], ['pO2', '90,0'], ['Lactato', v]]);
  const serico = (quando, v) => linhasDe('LACTATO', quando, [['Lactato', v]]);
  const p = responder(serico('2030-01-10T00:20', '2,1').concat(gaso('2030-01-10T05:40', '1,6')));
  assert.ok(p.laboratorio.includes('Outros: Lactato 2,1'));
  assert.deepEqual(p.coletas.Lactato, { atual: '10/01 00:20', anterior: null });
  assert.deepEqual(p.coletas.pH, { atual: '10/01 05:40', anterior: null });
  // sem sérico na janela, o lactato das linhas é o da gasometria
  const g = responder(serico('2030-01-07T00:20', '2,1').concat(gaso('2030-01-10T05:40', '1,6')));
  assert.ok(!g.laboratorio.some((l) => l.startsWith('Outros')));
  assert.deepEqual(g.coletas.Lactato, { atual: '10/01 05:40', anterior: null });
});

// laudo de gasometria no formato do leitor: um bloco por lista de "rótulo : valor"
const laudoGaso = (...blocos) => paraBanco({ id_doc: '7', paciente: NOME, leito: '09' },
  blocos.map((itens) => ['GASOMETRIA ARTERIAL', ...itens, 'Data da Coleta: 10/01/2030 05:40:00'].join('\n')).join('\n'), '', '').valores;

test('gaso: analito repetido no bloco não vira segunda gasometria; fica o primeiro, com aviso se divergir', () => {
  const p = responder(laudoGaso(['pH : 7,40', 'pO2 : 90,0', 'SO2% : 95', 'SO2 : 96']));
  assert.deepEqual(p.laboratorio, ['Gaso arterial (10/01 05:40): pH 7,40 / pO2 90,0 / SatO2 95']);
  assert.equal(p.avisos.length, 1);
  assert.match(p.avisos[0], /10\/01 05:40.*SatO2.*95.*96.*primeiro/);
  const igual = responder(laudoGaso(['pH : 7,40', 'pO2 : 90,0', 'SO2% : 95', 'SO2 : 95']));
  assert.deepEqual([igual.laboratorio, igual.avisos], [['Gaso arterial (10/01 05:40): pH 7,40 / pO2 90,0 / SatO2 95'], []]);
});

test('gaso: dois blocos com pH, mesmo título e mesma coleta, são duas gasometrias', () => {
  const p = responder(laudoGaso(['pH : 7,40', 'pO2 : 90,0'], ['pH : 7,30', 'pO2 : 80,0']));
  assert.deepEqual(p.laboratorio, ['Gaso arterial (10/01 05:40): pH 7,40 / pO2 90,0', 'Gaso arterial (10/01 05:40): pH 7,30 / pO2 80,0']);
  assert.deepEqual(p.avisos, []);
});

test('gaso sem hora da coleta no laudo nem no pedido: "?" no rótulo e aviso, nunca 00:00', () => {
  const laudo = (data, coleta) => paraBanco({ id_doc: '7', paciente: NOME, leito: '09', coleta },
    ['GASOMETRIA ARTERIAL', 'pH : 7,40', 'pO2 : 90,0', 'Data da Coleta: ' + data].join('\n'), '', '').valores;
  // sem pedido do mesmo dia; pedido do mesmo dia também só com a data (00:00 de Brasília)
  for (const pedido of [undefined, '2030-01-10T03:00:00.000Z']) {
    const p = responder(laudo('10/01/2030', pedido));
    assert.deepEqual(p.laboratorio, ['Gaso arterial (10/01 ?): pH 7,40 / pO2 90,0']);
    assert.equal(p.avisos.length, 1);
    assert.match(p.avisos[0], /gasometria sem a hora da coleta no laudo.*\(10\/01 \?\).*ler no PDF/);
    assert.deepEqual(p.coletas.pH, { atual: '10/01 ?', anterior: null });
  }
  // hora do pedido, ou meia-noite escrita no laudo: é hora de verdade, fica
  const doPedido = responder(laudo('10/01/2030', '2030-01-10T08:40:00.000Z'));
  assert.deepEqual([doPedido.laboratorio, doPedido.avisos], [['Gaso arterial (10/01 05:40): pH 7,40 / pO2 90,0'], []]);
  const meiaNoite = responder(laudo('10/01/2030 00:00:00'));
  assert.deepEqual([meiaNoite.laboratorio, meiaNoite.avisos], [['Gaso arterial (10/01 00:00): pH 7,40 / pO2 90,0'], []]);
});

test('gaso sem hora: a marca "laudo sem hora" não cai no corte de 500 caracteres do obs', () => {
  const linhas = paraBanco({ id_doc: '7', paciente: NOME, leito: '09' }, ['GASOMETRIA ARTERIAL', 'pH : 7,40', 'pO2 : 90,0',
    'Material de Coleta: Sangue', 'Observação: ' + 'x'.repeat(600), 'Data da Coleta: 10/01/2030'].join('\n'), '', '').valores;
  assert.ok(linhas.every((l) => l.obs.length === 500));
  const p = responder(linhas);
  assert.deepEqual(p.laboratorio, ['Gaso arterial (10/01 ?): pH 7,40 / pO2 90,0']);
  assert.equal(p.avisos.length, 1);
  assert.match(p.avisos[0], /gasometria sem a hora da coleta no laudo/);
});

test('gaso sem hora: dois laudos do mesmo dia com valores diferentes são duas gasometrias; iguais, uma', () => {
  const laudo = (id, pH, pO2) => paraBanco({ id_doc: id, paciente: NOME, leito: '09' },
    ['GASOMETRIA ARTERIAL', 'pH : ' + pH, 'pO2 : ' + pO2, 'Data da Coleta: 10/01/2030'].join('\n'), '', '').valores;
  const p = responder([].concat(laudo('7', '7,40', '90,0'), laudo('8', '7,10', '90,0'), laudo('9', '7,40', '90,0')));
  assert.deepEqual(p.laboratorio, ['Gaso arterial (10/01 ?): pH 7,40 / pO2 90,0', 'Gaso arterial (10/01 ?): pH 7,10 / pO2 90,0']);
  assert.equal(p.avisos.length, 1); // o mesmo aviso da hora não se repete
  const serie = p.exames.filter((e) => e.sigla === 'pH').map((e) => e.serie);
  assert.equal(serie.length, 1);
  assert.match(serie[0], /^7,40 \([^)]*\) \| 7,10 \([^)]*\)$/);
  // laudo reemitido com os mesmos valores
  assert.deepEqual(responder(laudo('7', '7,40', '90,0').concat(laudo('8', '7,40', '90,0'))).laboratorio,
    ['Gaso arterial (10/01 ?): pH 7,40 / pO2 90,0']);
});

test('Outros: série anterior => atual quando há valor anterior', () => {
  const p = responder([].concat(linhasDe('PROTEÍNA C REATIVA', '2030-01-09T00:20', [['PCR', '120,0']]),
    linhasDe('PROTEÍNA C REATIVA', '2030-01-10T00:20', [['PCR', '80,0']]),
    linhasDe('TEMPO DE ATIVIDADE DA PROTROMBINA', '2030-01-10T00:20', [['INR', '1.10']])));
  assert.deepEqual(p.laboratorio, ['Outros: PCR 120,0 => 80,0 / INR 1.10']);
});

test('fluxo exportado: os nós "Ler laudo" e "Montar resposta" começam com o código dos arquivos .js', () => {
  const fluxo = JSON.parse(fs.readFileSync(path.join(RAIZ, 'n8n/exames/fluxo-exames-banco-de-resultados.json'), 'utf8'));
  // o n8n guarda o intervalo de acentos como caractere (n8n/exames/README.md)
  const igualar = (s) => s.replace(/\\u0300-\\u036f/g, '\u0300-\u036f');
  for (const [no, arquivo] of [['Ler laudo', 'ler_laudo.js'], ['Montar resposta', 'montar_resposta.js']]) {
    const codigo = igualar(fluxo.nodes.find((n) => n.name === no).parameters.jsCode);
    const fonte = igualar(fs.readFileSync(path.join(RAIZ, 'n8n/exames', arquivo), 'utf8'));
    assert.ok(codigo.startsWith(fonte), no + ': o nó do fluxo está diferente de n8n/exames/' + arquivo);
    assert.match(codigo.slice(fonte.length), /^\s*\/\/ ---- nó "/, no + ': depois do arquivo vêm só as linhas que ligam ao n8n');
  }
});
