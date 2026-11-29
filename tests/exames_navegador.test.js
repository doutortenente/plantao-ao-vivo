'use strict';
// Testes do leitor de exames no navegador (n8n/exames/navegador.js): mesmas regras do fluxo n8n
// "Exames - Banco de Resultados", rodando na página do site. Tudo fictício.
// Roda com: node --test tests/exames_navegador.test.js (o CI chama via tests/test_exames_navegador.py).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const RAIZ = path.join(__dirname, '..');
const NAV = require(path.join(RAIZ, 'n8n/exames/navegador.js'));
const FLUXO = JSON.parse(fs.readFileSync(path.join(RAIZ, 'n8n/exames/fluxo-exames-banco-de-resultados.json'), 'utf8'));

// roda o código de um nó Code do fluxo exportado, com $, $input e $now falsos
function rodarNo(nome, { nos = {}, entrada = [], hoje = '2030-01-10' } = {}) {
  const codigo = FLUXO.nodes.find((n) => n.name === nome).parameters.jsCode;
  const $ = (n) => ({ first: () => nos[n][0], all: () => nos[n] });
  const $input = { all: () => entrada, first: () => entrada[0] };
  const $now = { setZone: () => ({ toFormat: () => hoje }) };
  return new Function('$', '$input', '$now', codigo)($, $input, $now);
}

const PEDIDO = {
  pacientes: [
    { leito: '9', nome: 'Paciente Fictício da Silva', desde: '05/01/2030' },
    { leito: '10', nome: 'OUTRO PACIENTE FICTICIO', admissao_uti: '2029-01-01' },
  ],
  ate: '2030-01-10',
};

test('pedido: igual ao nó "Pacientes" do n8n', () => {
  const doN8n = rodarNo('Pacientes', { nos: { Pedido: [{ json: { body: PEDIDO } }] } }).map((x) => x.json);
  assert.deepEqual(NAV.pedidoPacientes(PEDIDO, '2030-01-10'), doN8n);
  assert.equal(doN8n[1].ini, '2029-01-10'); // 365 dias antes do "ate"
});

test('pedido: mesmos erros do nó "Pacientes"', () => {
  for (const corpo of [{}, { pacientes: [{ nome: 'FULANO', desde: '2030-01-01' }] }, { pacientes: [{ nome: 'FULANO DE TAL' }] }]) {
    let erroN8n = '';
    try { rodarNo('Pacientes', { nos: { Pedido: [{ json: { body: corpo } }] } }); } catch (e) { erroN8n = e.message; }
    assert.ok(erroN8n);
    assert.throws(() => NAV.pedidoPacientes(corpo, '2030-01-10'), { message: erroN8n });
  }
});

test('pedido: dia de UTI vira a data da admissão (admissão = D1)', () => {
  const [p] = NAV.pedidoPacientes({ pacientes: [{ leito: '02', nome: 'PACIENTE FICTICIO', dia_uti: 'D6' }], ate: '2030-01-10' }, '2030-01-10');
  assert.equal(p.desde, '2030-01-05');
  const [q] = NAV.pedidoPacientes({ pacientes: [{ leito: '02', nome: 'PACIENTE FICTICIO', dia_uti: 1 }] }, '2030-03-01');
  assert.equal(q.desde, '2030-03-01');
});

// páginas da busca do site (POST /Lista/PesquisarResultados/), no formato que o site devolve
const exames = (...n) => JSON.stringify({ SL_EXAMES: { EXAME: n.map((x) => ({ NOME: x, PENDENTE: x.endsWith('*') ? 'S' : 'N' })) } });
const doc = (id, titulo, coleta, incl, ex) => ({ id_doc: id, cd_doc: 'A' + id, nm_doc_titulo: titulo, dt_doc_real: '/Date(' + Date.parse(coleta) + ')/', dt_doc_incl: '/Date(' + Date.parse(incl) + ')/', ds_doc_exames: ex });
const PAGINAS = [
  JSON.stringify({ total_pages: 2, lista_docs: [
    doc(11, 'RE: 000000000011 - PACIENTE FICTICIO DA SILVA', '2030-01-10T03:20:00Z', '2030-01-10T09:00:00Z', exames('UREIA - SANGUE', 'HEMOGRAMA - SANGUE*')),
    doc(12, 'RE: 000000000012 - PACIENTE FICTICIO DA SILVA', '2030-01-04T03:00:00Z', '2030-01-04T09:00:00Z', exames('UREIA - SANGUE')),
  ] }),
  JSON.stringify(JSON.stringify({ total_pages: 2, lista_docs: [
    doc(13, 'RE: 000000000013 - PACIENTE FICTICIO SILVA', '2030-01-09T03:00:00Z', '2030-01-09T09:00:00Z', exames('SODIO - SANGUE')),
    doc(11, 'RE: 000000000011 - PACIENTE FICTICIO DA SILVA', '2030-01-10T03:20:00Z', '2030-01-10T09:00:00Z', exames('UREIA - SANGUE', 'HEMOGRAMA - SANGUE*')),
  ] })),
  '<html>sessão expirada</html>',
];

test('documentos: igual ao nó "Documentos" do n8n (nome exato, coleta ≥ admissão, sem repetir)', () => {
  const pacs = NAV.pedidoPacientes(PEDIDO, '2030-01-10');
  const doN8n = rodarNo('Documentos', { nos: { Pacientes: pacs.map((json) => ({ json })) }, entrada: PAGINAS.map((data) => ({ json: { data } })) })[0].json;
  const nosso = NAV.documentos(pacs, PAGINAS);
  assert.deepEqual(nosso, doN8n);
  assert.deepEqual(nosso.docs.map((d) => d.id_doc), ['11']);
  assert.deepEqual(nosso.docs[0].pendentes, ['HEMOGRAMA - SANGUE*']);
  assert.equal(nosso.falhas, 1);
  assert.equal(nosso.pacientes[0].nome_parecido, 1);
  assert.equal(nosso.pacientes[0].antes_da_admissao, 1);
});

// itens como os do getTextContent() do pdf.js (transform[5] = Y)
const item = (str, y) => ({ str, transform: [1, 0, 0, 1, 0, y] });

test('texto do PDF: parseText do n8n (Y repetido = mesma linha; Y novo = linha nova)', () => {
  const tc = { items: [item('UREIA ', 700), item('40,0', 700), item('mg/dL', 690), { type: 'beginMarkedContent' }, item('Método', 680)] };
  assert.equal(NAV.parseText(tc), 'UREIA 40,0\nmg/dL\nMétodo');
  // mesma peculiaridade do n8n: depois de um item em Y = 0, o seguinte não quebra a linha
  assert.equal(NAV.parseText({ items: [item('a', 0), item('b', 10), item('c', 20)] }), 'ab\nc');
});

test('texto do PDF: páginas unidas por linha em branco, como o "Extract from File"', async () => {
  const paginas = [[item('pág 1', 700), item('fim 1', 650)], [item('pág 2', 700)]];
  const pdfjs = { getDocument: ({ data }) => ({ promise: Promise.resolve({ numPages: paginas.length, data, getPage: async (i) => ({ getTextContent: async () => ({ items: paginas[i - 1] }) }) }) }) };
  assert.equal(await NAV.textoDoPdf(pdfjs, new Uint8Array([37, 80, 68, 70])), 'pág 1\nfim 1\n\npág 2');
});

test('base64 do GetBase64: aceita a string entre aspas e recusa o que não é PDF', () => {
  const b64 = Buffer.from('%PDF-1.4 fictício').toString('base64');
  assert.equal(Buffer.from(NAV.base64ParaBytes(b64)).toString(), '%PDF-1.4 fictício');
  assert.equal(Buffer.from(NAV.base64ParaBytes(JSON.stringify(b64))).toString(), '%PDF-1.4 fictício');
  assert.equal(NAV.base64ParaBytes('"PGh0bWw+"'), null);
  assert.equal(NAV.base64ParaBytes(''), null);
});
