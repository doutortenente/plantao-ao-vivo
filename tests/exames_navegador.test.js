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

// ---- PlantaoExames.ler(): busca + laudos + leitor e resposta do n8n, com o site e o pdf.js falsos ----
const LEITOR = require(path.join(RAIZ, 'n8n/exames/ler_laudo.js'));
const MONTAR = require(path.join(RAIZ, 'n8n/exames/montar_resposta.js'));
const LAUDO = fs.readFileSync(path.join(__dirname, 'fixtures/laudo-n8n-ficticio.txt'), 'utf8');
const laudoSimples = (coleta, ...blocos) => ['Instituto de Biomedicina do ABC', 'Paciente: PACIENTE FICTÍCIO DA SILVA', 'RESULTADO']
  .concat(...blocos.map(([nome, valor, un]) => [nome + ' ' + valor, un, 'Material de Coleta : Sangue', 'Amostra : Soro',
    'Data da Coleta: ' + coleta + ' Resultado liberado em: ' + coleta])).concat(['Folha: 1 de 1']).join('\n');
const TEXTOS = {
  'PDF-21': LAUDO,
  'PDF-23': laudoSimples('10/01/2030 00:20:00', ['CÁLCIO', '8,9', 'mg/dL'], ['ALBUMINA', '3,1', 'g/dL']),
  'PDF-24': laudoSimples('02/01/2030 04:00:00', ['UREIA', '35,0', 'mg/dL']),
  'PDF-25': laudoSimples('08/01/2030 04:00:00', ['SÓDIO', '139,0', 'mmol/L']),
};
// pdf.js falso: o "PDF" é "%PDF-<id>"; cada linha do texto vira um item com Y próprio (o parseText refaz as linhas)
const PDFJS = {
  getDocument: ({ data }) => {
    const id = Buffer.from(data).toString().replace('%', '');
    const paginas = TEXTOS[id].split('\n\n').map((p) => p.split('\n').map((l, i) => item(l, 1000 - i)));
    return { promise: Promise.resolve({ numPages: paginas.length, getPage: async (i) => ({ getTextContent: async () => ({ items: paginas[i - 1] }) }) }) };
  },
};
const SITE_DOCS = [
  doc(21, 'RE: 000000000021 - PACIENTE FICTICIO DA SILVA', '2030-01-09T10:00:00Z', '2030-01-10T09:00:00Z', exames('UREIA - SANGUE', 'HEMOGRAMA - SANGUE')),
  doc(23, 'RE: 000000000023 - PACIENTE FICTICIO DA SILVA', '2030-01-10T03:20:00Z', '2030-01-10T09:00:00Z', exames('CALCIO - SANGUE', 'ALBUMINA - SANGUE')),
  doc(24, 'RE: 000000000024 - PACIENTE FICTICIO DA SILVA', '2030-01-02T07:00:00Z', '2030-01-02T09:00:00Z', exames('UREIA - SANGUE')),
  doc(25, 'RE: 000000000025 - PACIENTE FICTICIO DA SILVA', '2030-01-08T07:00:00Z', '2030-01-08T09:00:00Z', exames('SODIO - SANGUE')),
];
function siteFalso({ busca = null, pdf = {} } = {}) {
  const chamadas = [];
  const post = async (url, corpo) => {
    chamadas.push([url, corpo]);
    if (url === '/Lista/PesquisarResultados/') {
      if (busca) return busca;
      const pag = corpo.pagina === 1 ? SITE_DOCS.slice(0, 2) : SITE_DOCS.slice(2);
      return JSON.stringify({ total_pages: 2, lista_docs: pag });
    }
    if (url === '/Lista/GetBase64/') {
      const id = String(corpo.id_doc);
      if (id in pdf) return pdf[id];
      return JSON.stringify(Buffer.from('%PDF-' + id).toString('base64'));
    }
    throw new Error('url inesperada ' + url);
  };
  return { post, chamadas };
}
const PEDIDO_LEITO = { pacientes: [{ leito: '9', nome: 'Paciente Fictício da Silva', desde: '2030-01-01' }], referencia: '2030-01-10T15:00:00.000Z' };
const deps = (site, extra) => Object.assign({ post: site.post, pdfjs: PDFJS, agora: '2030-01-10T15:00:00.000Z', leitor: LEITOR, montar: MONTAR }, extra);

test('ler: seção Laboratório igual à do n8n, com a busca em 2 páginas', async () => {
  const site = siteFalso({ pdf: { 25: '"PGh0bWw+"' } });
  const R = await NAV.ler(PEDIDO_LEITO, deps(site));
  const p = R.pacientes[0];
  assert.equal(p.leito, '09');
  assert.deepEqual(p.laboratorio, [
    'HB: 9,30 g/dl | HT: 27,90 % | PLAQ: 250.000 /mm3',
    'LEUCO: 10.300 /mm3 (seg 81% / bast 2%)',
    'UR: 35,0 => 40,0 mg/dl | CR: 1,3 mg/dl',
    'K: 4,1',
    'Gaso (10/01 05:40): pH 7,456 / pCO2 34,2 / HCO3 24,3 / BE -3,2 / SatO2 96,2 / Lactato 2,7',
    'Outros: PCR 12,50 / INR 1.03',
  ]);
  assert.equal(site.chamadas.filter(([u]) => u === '/Lista/PesquisarResultados/').length, 2);
  assert.deepEqual(site.chamadas[0][1], { tipo: 'di', titulo: 'PACIENTE FICTICIO DA SILVA', data_ini: '2030-01-01', data_fim: '2030-01-10', pasta: 1, pagina: 1 });
  assert.equal(R.laudos_lidos_agora, 4);
});

test('ler: site sem sessão (busca em HTML) dá erro claro', async () => {
  await assert.rejects(NAV.ler(PEDIDO_LEITO, deps(siteFalso({ busca: '<html><form>Senha</form></html>' }))), /entre no Banco de Resultados/);
});

test('ler: laudo que não vem em PDF vira aviso e os outros são lidos', async () => {
  const R = await NAV.ler(PEDIDO_LEITO, deps(siteFalso({ pdf: { 25: '"PGh0bWw+"' } })));
  const p = R.pacientes[0];
  assert.match(p.avisos.join(' '), /PDF não lido: o site não devolveu o PDF/);
  assert.ok(p.laboratorio.length >= 4);
});

test('ler: valores para a ficha (72 h) — com sigla, CA e ALB pelo nome, sem a máquina, só os últimos 4 dias', async () => {
  const R = await NAV.ler(PEDIDO_LEITO, deps(siteFalso()));
  const v = R.pacientes[0].valores;
  assert.ok(v.some((x) => x[1] === 'HB' && x[2] === '9,30' && x[0] === '2030-01-10T03:20:00.000Z' && x[3] === 'HEMOGRAMA'));
  assert.ok(v.some((x) => x[1] === 'CA' && x[2] === '8,9'));
  assert.ok(v.some((x) => x[1] === 'ALB' && x[2] === '3,1'));
  assert.ok(!v.some((x) => x[1] === 'CAI'), 'cálcio iônico da máquina não entra');
  assert.ok(!v.some((x) => x[2] === '35,0'), 'coleta de 02/01 fica de fora (mais de 4 dias)');
  assert.ok(v.every((x) => x.length === 4 && x[1]));
  // só as siglas que a série de 72 h usa (gerador/labs_72h.py, ORDEM): o JSON fica menor no painel
  for (const fora of ['HT', 'SEG', 'BAST', 'pO2', 'BE', 'SatO2']) assert.ok(!v.some((x) => x[1] === fora), fora + ' não entra');
});

test('ler: laudo já lido na mesma aba não é baixado de novo', async () => {
  const cache = new Map();
  await NAV.ler(PEDIDO_LEITO, deps(siteFalso(), { cache }));
  const site = siteFalso();
  await NAV.ler(PEDIDO_LEITO, deps(site, { cache }));
  assert.equal(site.chamadas.filter(([u]) => u === '/Lista/GetBase64/').length, 0);
});

test('painel: leito, linhas, avisos e o JSON para o labs_72h.py', async () => {
  const R = await NAV.ler(PEDIDO_LEITO, deps(siteFalso({ pdf: { 25: '"PGh0bWw+"' } })));
  const t = NAV.textoDoPainel(R);
  assert.match(t, /LEITO 09 — PACIENTE FICTICIO DA SILVA — desde 01\/01\/2030/);
  assert.ok(t.includes('UR: 35,0 => 40,0 mg/dl | CR: 1,3 mg/dl\nK: 4,1\n'));
  assert.match(t, /Avisos: .*PDF não lido/);
  assert.match(t, /Coletas: .*10\/01 00:20/);
  const json = JSON.parse(t.split('\n').find((l) => l.startsWith('{"gerado_em"')));
  assert.equal(json.pacientes[0].leito, '09');
  assert.ok(json.pacientes[0].valores.length > 10);
  assert.equal(NAV.json(R), JSON.stringify(json));
});
