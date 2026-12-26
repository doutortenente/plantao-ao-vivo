'use strict';
// Fluxo do n8n: o JSON versionado é o que montar_fluxo_n8n.js gera, e os nós rodam com o código injetado.
// Roda com: npm test --prefix exames-laboratorio
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { montarFluxo, FLUXO_MONTADO } = require('../montar_fluxo_n8n.js');
const { paraBanco } = require('../ler_laudo.js');
const { montarPainel } = require('../montar_painel.js');

const PASTA = path.join(__dirname, '..');
const ler = (arquivo) => fs.readFileSync(path.join(PASTA, arquivo), 'utf8');
const codigoDoNo = (nome) => JSON.parse(montarFluxo()).nodes.find((n) => n.name === nome).parameters.jsCode;

function rodarNo(nome, nos, entrada) {
  const $ = (n) => { if (!nos[n]) throw new Error('nó não executado: ' + n); return { first: () => nos[n][0], all: () => nos[n] }; };
  return new Function('$', '$input', codigoDoNo(nome))($, { all: () => entrada, first: () => entrada[0] });
}

const META = { id_doc: '1', paciente: 'PACIENTE FICTICIO', leito: '09', coleta: '2030-01-10T03:20:00.000Z', inclusao: '2030-01-10T09:00:00.000Z' };
const LAUDO = ['Instituto de Biomedicina do ABC', 'Paciente: PACIENTE FICTÍCIO', 'RESULTADO', 'UREIA 40,0', 'mg/dL', 'Material de Coleta : Sangue',
  'Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 03:00:00'].join('\n');

test('o fluxo versionado é igual ao gerado da fonte única', () => {
  assert.equal(ler(FLUXO_MONTADO), montarFluxo(), 'rode: node exames-laboratorio/montar_fluxo_n8n.js');
});

test('o modelo não traz cópia do leitor, e o fluxo montado não fica com marcador', () => {
  assert.ok(!ler('modelo-do-fluxo-n8n.json').includes('function lerLaudo'));
  assert.ok(!montarFluxo().includes('<<<'));
  assert.ok(codigoDoNo('Ler laudo').includes(ler('ler_laudo.js').trimEnd()));
  assert.ok(codigoDoNo('Montar resposta').includes(ler('montar_painel.js').trimEnd()));
});

test('nó "Ler laudo": os mesmos valores do ler_laudo.js', () => {
  const saida = rodarNo('Ler laudo', { 'PDF base64': [{ json: META }] }, [{ json: { text: LAUDO } }]).map((x) => x.json);
  const esperado = paraBanco(META, LAUDO, '', '').valores;
  assert.equal(esperado.length, 1);
  assert.deepEqual(saida.filter((x) => x.tipo === 'valor'), esperado.map((v) => Object.assign({ tipo: 'valor' }, v)));
  assert.equal(saida.filter((x) => x.tipo === 'laudo').length, 1);
});

test('nó "Montar resposta": o mesmo painel do montar_painel.js', () => {
  const referencia = '2030-01-10T12:00:00.000Z';
  const pacientes = [{ leito: '09', nome: 'PACIENTE FICTICIO', desde: '2030-01-09', ate: '2030-01-10' }];
  const documentos = { docs: [], pacientes: [{ nome: 'PACIENTE FICTICIO', docs: 1 }] };
  const linhas = paraBanco(META, LAUDO, '', '').valores;
  const nos = { Pacientes: pacientes.map((json) => ({ json })), Pedido: [{ json: { body: { referencia } } }], Documentos: [{ json: documentos }] };
  const [{ json }] = rodarNo('Montar resposta', nos, linhas.map((l) => ({ json: l })));
  assert.deepEqual(json, montarPainel({ pacientes, documentos, linhas, lidos: [], agora: json.gerado_em, ref: referencia }));
  assert.deepEqual(json.pacientes[0].laboratorio, ['UR: 40,0 mg/dl']);
});
