'use strict';
// Busca dos exames na aba do site (buscar_no_site.js): mesmas regras do fluxo n8n "Exames - Banco de Resultados".
// Tudo fictício. Roda com: npm test --prefix exames-laboratorio
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const vm = require('node:vm');

const PASTA = path.join(__dirname, '..');
const SITE = require('../buscar_no_site.js');
const FLUXO = JSON.parse(fs.readFileSync(path.join(PASTA, 'fluxo-exames-banco-de-resultados.json'), 'utf8'));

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
  assert.deepEqual(SITE.lerPedido(PEDIDO, '2030-01-10'), doN8n);
  assert.equal(doN8n[1].ini, '2029-01-10'); // 365 dias antes do "ate"
});

test('pedido: mesmos erros do nó "Pacientes"', () => {
  for (const corpo of [{}, { pacientes: [{ nome: 'FULANO', desde: '2030-01-01' }] }, { pacientes: [{ nome: 'FULANO DE TAL' }] }]) {
    let erroN8n = '';
    try { rodarNo('Pacientes', { nos: { Pedido: [{ json: { body: corpo } }] } }); } catch (e) { erroN8n = e.message; }
    assert.ok(erroN8n);
    assert.throws(() => SITE.lerPedido(corpo, '2030-01-10'), { message: erroN8n });
  }
});

test('pedido: dia de UTI vira a data da admissão (admissão = D1)', () => {
  const [p] = SITE.lerPedido({ pacientes: [{ leito: '02', nome: 'PACIENTE FICTICIO', dia_uti: 'D6' }], ate: '2030-01-10' }, '2030-01-10');
  assert.equal(p.desde, '2030-01-05');
  const [q] = SITE.lerPedido({ pacientes: [{ leito: '02', nome: 'PACIENTE FICTICIO', dia_uti: 1 }] }, '2030-03-01');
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
  const pacs = SITE.lerPedido(PEDIDO, '2030-01-10');
  const doN8n = rodarNo('Documentos', { nos: { Pacientes: pacs.map((json) => ({ json })) }, entrada: PAGINAS.map((data) => ({ json: { data } })) })[0].json;
  const nosso = SITE.escolherLaudos(pacs, PAGINAS);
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
  assert.equal(SITE.textoDaPagina(tc), 'UREIA 40,0\nmg/dL\nMétodo');
  // mesma peculiaridade do n8n: depois de um item em Y = 0, o seguinte não quebra a linha
  assert.equal(SITE.textoDaPagina({ items: [item('a', 0), item('b', 10), item('c', 20)] }), 'ab\nc');
});

test('texto do PDF: páginas unidas por linha em branco, como o "Extract from File"', async () => {
  const paginas = [[item('pág 1', 700), item('fim 1', 650)], [item('pág 2', 700)]];
  const pdfjs = { getDocument: ({ data }) => ({ promise: Promise.resolve({ numPages: paginas.length, data, getPage: async (i) => ({ getTextContent: async () => ({ items: paginas[i - 1] }) }) }) }) };
  assert.equal(await SITE.textoDoPdf(pdfjs, new Uint8Array([37, 80, 68, 70])), 'pág 1\nfim 1\n\npág 2');
});

test('base64 do GetBase64: aceita a string entre aspas e recusa o que não é PDF', () => {
  const b64 = Buffer.from('%PDF-1.4 fictício').toString('base64');
  assert.equal(Buffer.from(SITE.base64ParaBytes(b64)).toString(), '%PDF-1.4 fictício');
  assert.equal(Buffer.from(SITE.base64ParaBytes(JSON.stringify(b64))).toString(), '%PDF-1.4 fictício');
  assert.equal(SITE.base64ParaBytes('"PGh0bWw+"'), null);
  assert.equal(SITE.base64ParaBytes(''), null);
});

// ---- lerExamesDosPacientes(): busca + laudos + leitor e painel, com o site e o pdf.js falsos ----
const LAUDO = `Instituto de Biomedicina do ABC
Paciente: PACIENTE FICTÍCIO DA SILVA
Local Coleta
UTI-9
RESULTADO
UREIA 40,0
mg/dL
Material de Coleta : Sangue
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 03:00:00
CREATININA 1,3
mg/dL
Material de Coleta : Sangue
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 03:00:00
POTASSIO 4,1 mmol/L
Material de Coleta : Sangue
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 03:00:00
CÁLCIO IÔNICO 0,30 mmol/L
Material de Coleta : Sangue
Observação: MAQUINA
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 03:00:00
Folha: 1 de 2

Instituto de Biomedicina do ABC
Paciente: PACIENTE FICTÍCIO DA SILVA
RESULTADO
HEMOGRAMA
Hemoglobina .......: 9,30
g/dL (12,0 - 15,5) (13,5 - 17,5)
Hematócrito .......: 27,90
% (35,0 - 45,0) (39,0 - 50,0)
Leucócitos ........: 10.300
/mm
3
(3500 - 10500)
Bastonetes ........: 2
% 0 - 5
Segmentados .......: 81
% (54 - 62%)
Plaquetas .........: 250.000
/mm
3
Material de Coleta : SANGUE TOTAL EDTA
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 02:10:00
GASOMETRIA STAT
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
HCO3
:
24,3
mmol/L
BE-ecf
:
-3,2
mmol/L
SO2% : 96,2
Data da Coleta: 10/01/2030 05:40:00 Resultado liberado em: 10/01/2030 05:50:00
TEMPO DE ATIVIDADE DA PROTROMBINA
INR
:
1.03
Material de Coleta : Sangue
Data da Coleta: 10/01/2030 00:20:00 Resultado liberado em: 10/01/2030 02:47:19
PROTEÍNA C REATIVA 12,50
Material de Coleta : Sangue
Data da Coleta: 09/01/2030 Resultado liberado em: 09/01/2030 04:25:51
Folha: 2 de 2`;
const laudoSimples = (coleta, ...blocos) => ['Instituto de Biomedicina do ABC', 'Paciente: PACIENTE FICTÍCIO DA SILVA', 'RESULTADO']
  .concat(...blocos.map(([nome, valor, un]) => [nome + ' ' + valor, un, 'Material de Coleta : Sangue', 'Amostra : Soro',
    'Data da Coleta: ' + coleta + ' Resultado liberado em: ' + coleta])).concat(['Folha: 1 de 1']).join('\n');
const TEXTOS = {
  'PDF-21': LAUDO,
  'PDF-23': laudoSimples('10/01/2030 00:20:00', ['CÁLCIO', '8,9', 'mg/dL'], ['ALBUMINA', '3,1', 'g/dL']),
  'PDF-24': laudoSimples('02/01/2030 04:00:00', ['UREIA', '35,0', 'mg/dL']),
  'PDF-25': laudoSimples('08/01/2030 04:00:00', ['SÓDIO', '139,0', 'mmol/L']),
};
// pdf.js falso: o "PDF" é "%PDF-<id>"; cada linha do texto vira um item com Y próprio (o textoDaPagina refaz as linhas)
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
const deps = (site, extra) => Object.assign({ post: site.post, pdfjs: PDFJS, agora: '2030-01-10T15:00:00.000Z' }, extra);

test('ler: seção Laboratório igual à do n8n, com a busca em 2 páginas', async () => {
  const site = siteFalso({ pdf: { 25: '"PGh0bWw+"' } });
  const R = await SITE.lerExamesDosPacientes(PEDIDO_LEITO, deps(site));
  const p = R.pacientes[0];
  assert.equal(p.leito, '09');
  assert.deepEqual(p.laboratorio, [
    'HB: 9,30 g/dl | HT: 27,90 % | PLAQ: 250.000 /mm3',
    'LEUCO: 10.300 /mm3 (seg 81 % / bast 2 %)',
    'UR: 35,0 => 40,0 mg/dl | CR: 1,3 mg/dl | K: 4,1',
    'Gaso (10/01 05:40): pH 7,456 / pCO2 34,2 / HCO3 24,3 / BE -3,2 / SatO2 96,2 / Lactato 2,7',
    'Outros: PCR 12,50 / INR 1.03',
  ]);
  assert.equal(site.chamadas.filter(([u]) => u === '/Lista/PesquisarResultados/').length, 2);
  assert.deepEqual(site.chamadas[0][1], { tipo: 'di', titulo: 'PACIENTE FICTICIO DA SILVA', data_ini: '2030-01-01', data_fim: '2030-01-10', pasta: 1, pagina: 1 });
  assert.equal(R.laudos_lidos_agora, 4);
});

test('ler: site sem sessão (busca em HTML) dá erro claro', async () => {
  await assert.rejects(SITE.lerExamesDosPacientes(PEDIDO_LEITO, deps(siteFalso({ busca: '<html><form>Senha</form></html>' }))), /entre no Banco de Resultados/);
});

test('ler: laudo que não vem em PDF vira aviso e os outros são lidos', async () => {
  const R = await SITE.lerExamesDosPacientes(PEDIDO_LEITO, deps(siteFalso({ pdf: { 25: '"PGh0bWw+"' } })));
  const p = R.pacientes[0];
  assert.match(p.avisos.join(' '), /PDF não lido: o site não devolveu o PDF/);
  assert.ok(p.laboratorio.length >= 4);
});

test('ler: valores para a ficha (72 h) — com sigla, CA e ALB pelo nome, sem a máquina, só os últimos 4 dias', async () => {
  const R = await SITE.lerExamesDosPacientes(PEDIDO_LEITO, deps(siteFalso()));
  const v = R.pacientes[0].valores;
  assert.ok(v.some((x) => x[1] === 'HB' && x[2] === '9,30' && x[0] === '2030-01-10T03:20:00.000Z' && x[3] === 'HEMOGRAMA'));
  assert.ok(v.some((x) => x[1] === 'CA' && x[2] === '8,9'));
  assert.ok(v.some((x) => x[1] === 'ALB' && x[2] === '3,1'));
  assert.ok(!v.some((x) => x[1] === 'CAI'), 'cálcio iônico da máquina não entra');
  assert.ok(!v.some((x) => x[2] === '35,0'), 'coleta de 02/01 fica de fora (mais de 4 dias)');
  assert.ok(v.every((x) => x.length === 4 && x[1]));
  // só as siglas que a série de 72 h usa (src/plantao/exames/serie_de_72h.py, ORDEM_DOS_EXAMES): o JSON fica menor no painel
  for (const fora of ['HT', 'SEG', 'BAST', 'pO2', 'BE', 'SatO2']) assert.ok(!v.some((x) => x[1] === fora), fora + ' não entra');
});

test('ler: laudo já lido na mesma aba não é baixado de novo', async () => {
  const cache = new Map();
  await SITE.lerExamesDosPacientes(PEDIDO_LEITO, deps(siteFalso(), { cache }));
  const site = siteFalso();
  await SITE.lerExamesDosPacientes(PEDIDO_LEITO, deps(site, { cache }));
  assert.equal(site.chamadas.filter(([u]) => u === '/Lista/GetBase64/').length, 0);
});

test('painel: leito, linhas, avisos e o JSON da série de 72 h', async () => {
  const R = await SITE.lerExamesDosPacientes(PEDIDO_LEITO, deps(siteFalso({ pdf: { 25: '"PGh0bWw+"' } })));
  const t = SITE.textoDoPainel(R);
  assert.match(t, /LEITO 09 — PACIENTE FICTICIO DA SILVA — desde 01\/01\/2030/);
  assert.ok(t.includes('UR: 35,0 => 40,0 mg/dl | CR: 1,3 mg/dl | K: 4,1'));
  assert.match(t, /Avisos: .*PDF não lido/);
  assert.match(t, /Coletas: .*10\/01 00:20/);
  const json = JSON.parse(t.split('\n').find((l) => l.startsWith('{"gerado_em"')));
  assert.equal(json.pacientes[0].leito, '09');
  assert.ok(json.pacientes[0].valores.length > 10);
  assert.equal(SITE.jsonDaFicha(R), JSON.stringify(json));
});

test('JSON da planilha: internação inteira e pendentes sem o corte dos 7 dias do painel', async () => {
  const antigo = doc(26, 'RE: 000000000026 - PACIENTE FICTICIO DA SILVA', '2030-01-01T07:00:00Z', '2030-01-01T09:00:00Z', exames('CULTURA A*', 'CULTURA A*'));
  const site = siteFalso({ busca: JSON.stringify({ total_pages: 1, lista_docs: SITE_DOCS.concat([antigo]) }), pdf: { 26: '""' } });
  const R = await SITE.lerExamesDosPacientes(PEDIDO_LEITO, deps(site));
  assert.deepEqual(R.pacientes[0].pendentes, []);
  const p = JSON.parse(SITE.jsonDaPlanilha(R)).pacientes[0];
  assert.deepEqual(p.pendentes_da_internacao, [{ coleta: '01/01 04:00', exames: ['CULTURA A*', 'CULTURA A*'] }]);
  assert.equal(p.exames.find((e) => e.sigla === 'UR').serie, '35,0 (02/01 04:00) | 40,0 (10/01 00:20)');
});

// a aba do site: sem require nem module; os arquivos entram por <script> e o pdf.js já está carregado
function abrirAba(hostname) {
  const el = () => ({ setAttribute() {}, append() {}, appendChild() {}, querySelector: () => el.texto, style: {} });
  el.texto = { textContent: '' };
  const painel = Object.assign(el(), { hidden: true });
  const aba = vm.createContext({ console, URL, setTimeout, atob, __pdfjsPlantao: PDFJS, location: { hostname } });
  aba.window = aba;
  const rodarScript = (arquivo) => vm.runInContext(fs.readFileSync(path.join(PASTA, arquivo), 'utf8'), aba);
  aba.document = {
    currentScript: { src: 'https://cdn.exemplo/exames-laboratorio/buscar_no_site.js' },
    createElement: el, getElementById: () => painel, body: el(),
    head: { appendChild: (s) => { rodarScript(s.src.replace('https://cdn.exemplo/exames-laboratorio/', '')); s.onload(); } },
  };
  const site = siteFalso();
  aba.fetch = async (url, { body }) => ({ text: () => site.post(url, JSON.parse(body)) });
  rodarScript('buscar_no_site.js');
  return { aba, textoDoPainel: () => el.texto.textContent };
}

test('na aba do site: PlantaoExames.rodar (nome antigo) carrega o leitor, busca e mostra o painel', async () => {
  const { aba, textoDoPainel } = abrirAba('www.resultados.com.br');
  assert.equal(aba.PlantaoExames.rodar, aba.PlantaoExames.buscarExamesDosPacientes);
  assert.equal(aba.PlantaoExames.json, aba.PlantaoExames.jsonDaFicha);
  const retorno = await aba.PlantaoExames.rodar(PEDIDO_LEITO);
  assert.match(retorno, /^ok: 1 leito\(s\), 4 laudo\(s\) lido\(s\)/);
  assert.ok(textoDoPainel().includes('UR: 35,0 => 40,0 mg/dl | CR: 1,3 mg/dl | K: 4,1'));
  assert.equal(JSON.parse(aba.PlantaoExames.json()).pacientes[0].leito, '09');
});

test('na aba de outro site: erro claro, sem buscar nada', async () => {
  const { aba } = abrirAba('exemplo.com');
  assert.match(await aba.PlantaoExames.rodar(PEDIDO_LEITO), /^ERRO: abra o Banco de Resultados/);
});
