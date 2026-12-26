'use strict';
// Pasta com PDFs -> painel. Os PDFs são fictícios, escritos pelo próprio teste e lidos pelo pdf.js de verdade.
// Roda com: npm test --prefix exames-laboratorio
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const COMANDO = path.join(__dirname, '..', 'ler_pasta_de_laudos.js');
const SEM_PDFJS = fs.existsSync(path.join(__dirname, '..', 'node_modules', 'pdfjs-dist')) ? false : 'rode "npm ci" em exames-laboratorio/';
const { PDFJS_VERSAO } = require('../buscar_no_site.js');

// PDF de uma página, uma linha de texto por item
function pdfComLinhas(linhas) {
  const texto = 'BT /F1 10 Tf 40 800 Td ' + linhas.map((l) => '(' + l.replace(/([()\\])/g, '\\$1') + ') Tj 0 -14 Td').join(' ') + ' ET';
  const objetos = ['<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    '<< /Length ' + texto.length + ' >>\nstream\n' + texto + '\nendstream',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>'];
  let pdf = '%PDF-1.4\n';
  const posicoes = objetos.map((o, i) => { const p = pdf.length; pdf += (i + 1) + ' 0 obj\n' + o + '\nendobj\n'; return p; });
  const inicioDaTabela = pdf.length;
  pdf += 'xref\n0 6\n0000000000 65535 f \n' + posicoes.map((p) => String(p).padStart(10, '0') + ' 00000 n \n').join('')
    + 'trailer << /Size 6 /Root 1 0 R >>\nstartxref\n' + inicioDaTabela + '\n%%EOF';
  return Buffer.from(pdf, 'latin1');
}

const laudo = (nome, coleta, exame, valor) => pdfComLinhas(['Instituto de Biomedicina do ABC', 'Paciente: ' + nome, 'RESULTADO', exame + ' ' + valor,
  'mg/dL', 'Material de Coleta : Sangue', 'Data da Coleta: ' + coleta + ' Resultado liberado em: ' + coleta, 'Folha: 1 de 1']);

function lerPasta(arquivos, ...opcoes) {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), 'laudos-'));
  try {
    for (const [nome, conteudo] of Object.entries(arquivos)) fs.writeFileSync(path.join(pasta, nome), conteudo);
    return spawnSync(process.execPath, [COMANDO, pasta, ...opcoes], { encoding: 'utf8' });
  } finally {
    fs.rmSync(pasta, { recursive: true });
  }
}

test('o pdf.js instalado é o mesmo que a aba do site carrega', () => {
  assert.equal(require('../package.json').dependencies['pdfjs-dist'], PDFJS_VERSAO);
});

test('junta os laudos por paciente, com o leito do nome do arquivo', { skip: SEM_PDFJS }, () => {
  const r = lerPasta({
    '09-ureia-1.pdf': laudo('PACIENTE FICTÍCIO', '09/01/2030 00:10:00', 'UREIA', '35,0'),
    '09-ureia-2.pdf': laudo('PACIENTE FICTÍCIO', '10/01/2030 00:20:00', 'UREIA', '40,0'),
    'solto.pdf': laudo('OUTRA PESSOA', '10/01/2030 01:00:00', 'CREATININA', '1,3'),
  }, '--referencia', '2030-01-10T15:00:00Z');
  assert.equal(r.status, 0, r.stderr);
  const [semLeito, leito09] = JSON.parse(r.stdout).pacientes;
  assert.deepEqual([semLeito.leito, semLeito.nome, semLeito.laboratorio], ['', 'OUTRA PESSOA', ['CR: 1,3 mg/dl']]);
  assert.deepEqual([leito09.leito, leito09.nome, leito09.desde], ['09', 'PACIENTE FICTICIO', '2030-01-09']);
  assert.deepEqual(leito09.laboratorio, ['UR: 35,0 => 40,0 mg/dl']);
  assert.deepEqual(leito09.valores.map((v) => v.slice(0, 3)), [['2030-01-09T03:10:00.000Z', 'UR', '35,0'], ['2030-01-10T03:20:00.000Z', 'UR', '40,0']]);
  assert.equal(leito09.exames[0].serie, '35,0 (09/01 00:10) | 40,0 (10/01 00:20)');
});

test('PDF ilegível ou sem nome vira aviso e os outros são lidos', { skip: SEM_PDFJS }, () => {
  const r = lerPasta({ 'quebrado.pdf': 'isto não é um PDF', 'vazio.pdf': pdfComLinhas(['sem laudo']),
    '09-ok.pdf': laudo('PACIENTE FICTÍCIO', '10/01/2030 00:20:00', 'UREIA', '40,0') }, '--referencia', '2030-01-10T15:00:00Z');
  assert.equal(r.status, 0, r.stderr);
  const painel = JSON.parse(r.stdout);
  assert.equal(painel.pacientes.length, 1);
  assert.match(painel.avisos.join('\n'), /quebrado\.pdf: PDF não lido/);
  assert.match(painel.avisos.join('\n'), /vazio\.pdf: sem o nome do paciente/);
});

test('pasta sem PDF ou referência inválida: erro claro e código 2', () => {
  const vazia = lerPasta({});
  assert.equal(vazia.status, 2);
  assert.match(vazia.stderr, /nenhum PDF/);
  const invalida = lerPasta({ 'a.pdf': '' }, '--referencia', 'ontem');
  assert.equal(invalida.status, 2);
  assert.match(invalida.stderr, /--referencia/);
});

test('--help mostra o uso e sai com 0', () => {
  const r = spawnSync(process.execPath, [COMANDO, '--help'], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /^uso: ler_pasta_de_laudos\.js <pasta com PDFs> \[--referencia ISO\]/);
  assert.equal(r.stderr, '');
});

test('sem a pasta, o uso vai para o erro e sai com 2', () => {
  const r = spawnSync(process.execPath, [COMANDO], { encoding: 'utf8' });
  assert.deepEqual([r.status, r.stdout], [2, '']);
  assert.match(r.stderr, /^ERRO: uso: /);
});
