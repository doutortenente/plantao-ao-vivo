'use strict';
/**
 * Site de mentira com as mesmas portas do Banco de Resultados, para os testes do n8n/exames/terminal.js e do
 * comando `exames`. Tudo fictício: usuário, senha, paciente e laudos.
 *
 *   criar({modo}) -> http.Server com .pedidos (o que chegou) e .endereco() depois do listen
 *   modo 'formulario' (padrão): a página de entrada tem o formulário e a entrada exige o campo oculto e o cookie
 *                               da visita, como um navegador mandaria;
 *   modo 'direto':              a página não mostra formulário e a entrada aceita só os dois campos (u, s),
 *                               como a credencial do n8n;
 *   modo 'sessao_falsa':        a entrada parece aceita (cookie e redirecionamento), mas a busca volta sem sessão.
 *
 * Sozinho (node tests/fixtures/site_ficticio.js [modo]) sobe numa porta livre, escreve {"porta": N} e fica no ar.
 */
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const USUARIO = 'medico_ficticio';
const SENHA = 'senha-ficticia-123';
const OCULTO = 'ficha&123'; // com "&": o valor vem escapado no HTML
const PACIENTE = 'PACIENTE FICTICIO DA SILVA';

const LAUDO = fs.readFileSync(path.join(__dirname, 'laudo-n8n-ficticio.txt'), 'utf8');
const laudoSimples = (coleta, ...blocos) => ['Instituto de Biomedicina do ABC', 'Paciente: PACIENTE FICTÍCIO DA SILVA', 'RESULTADO']
  .concat(...blocos.map(([nome, valor, un]) => [nome + ' ' + valor, un, 'Material de Coleta : Sangue', 'Amostra : Soro',
    'Data da Coleta: ' + coleta + ' Resultado liberado em: ' + coleta])).concat(['Folha: 1 de 1']).join('\n');
// os mesmos quatro laudos do tests/exames_navegador.test.js
const TEXTOS = {
  21: LAUDO,
  23: laudoSimples('10/01/2030 00:20:00', ['CÁLCIO', '8,9', 'mg/dL'], ['ALBUMINA', '3,1', 'g/dL']),
  24: laudoSimples('02/01/2030 04:00:00', ['UREIA', '35,0', 'mg/dL']),
  25: laudoSimples('08/01/2030 04:00:00', ['SÓDIO', '139,0', 'mmol/L']),
};
const exames = (...n) => JSON.stringify({ SL_EXAMES: { EXAME: n.map((x) => ({ NOME: x, PENDENTE: 'N' })) } });
const doc = (id, coleta, incl, ex) => ({ id_doc: id, cd_doc: 'A' + id, nm_doc_titulo: 'RE: 0000000000' + id + ' - ' + PACIENTE,
  dt_doc_real: '/Date(' + Date.parse(coleta) + ')/', dt_doc_incl: '/Date(' + Date.parse(incl) + ')/', ds_doc_exames: ex });
const DOCS = [
  doc(21, '2030-01-09T10:00:00Z', '2030-01-10T09:00:00Z', exames('UREIA - SANGUE', 'HEMOGRAMA - SANGUE')),
  doc(23, '2030-01-10T03:20:00Z', '2030-01-10T09:00:00Z', exames('CALCIO - SANGUE', 'ALBUMINA - SANGUE')),
  doc(24, '2030-01-02T07:00:00Z', '2030-01-02T09:00:00Z', exames('UREIA - SANGUE')),
  doc(25, '2030-01-08T07:00:00Z', '2030-01-08T09:00:00Z', exames('SODIO - SANGUE')),
];

/** Um PDF de verdade, com uma página por bloco do texto (blocos separados por linha em branco) e uma linha por linha. */
function pdf(texto) {
  const objetos = [];
  const novo = (corpo) => objetos.push(corpo) && objetos.length;
  const catalogo = novo('');
  const arvore = novo('');
  const fonte = novo('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>');
  const paginas = [];
  for (const bloco of String(texto).split('\n\n')) {
    const linhas = bloco.split('\n');
    const alto = 60 + 14 * linhas.length;
    const desenho = linhas.map((l, i) => 'BT /F1 10 Tf 40 ' + (alto - 40 - 14 * i) + ' Td (' + l.replace(/[\\()]/g, '\\$&') + ') Tj ET').join('\n');
    const conteudo = novo('<< /Length ' + Buffer.byteLength(desenho, 'latin1') + ' >>\nstream\n' + desenho + '\nendstream');
    paginas.push(novo('<< /Type /Page /Parent ' + arvore + ' 0 R /MediaBox [0 0 1000 ' + alto + '] /Resources << /Font << /F1 ' + fonte + ' 0 R >> >> /Contents ' + conteudo + ' 0 R >>'));
  }
  objetos[catalogo - 1] = '<< /Type /Catalog /Pages ' + arvore + ' 0 R >>';
  objetos[arvore - 1] = '<< /Type /Pages /Count ' + paginas.length + ' /Kids [' + paginas.map((p) => p + ' 0 R').join(' ') + '] >>';
  let saida = '%PDF-1.4\n';
  const onde = [];
  objetos.forEach((corpo, i) => {
    onde.push(Buffer.byteLength(saida, 'latin1'));
    saida += (i + 1) + ' 0 obj\n' + corpo + '\nendobj\n';
  });
  const xref = Buffer.byteLength(saida, 'latin1');
  saida += 'xref\n0 ' + (objetos.length + 1) + '\n0000000000 65535 f \n' + onde.map((n) => String(n).padStart(10, '0') + ' 00000 n \n').join('')
    + 'trailer\n<< /Size ' + (objetos.length + 1) + ' /Root ' + catalogo + ' 0 R >>\nstartxref\n' + xref + '\n%%EOF\n';
  return Buffer.from(saida, 'latin1');
}

const PAGINA_DE_ENTRADA = '<!doctype html><html><head><title>Banco de Resultados (fictício)</title></head><body>'
  + '<!-- <form><input type="password" name="comentado"></form> -->'
  + '<form action="/Busca" method="get"><input type="search" name="q"><button>Buscar</button></form>'
  + '<form action="/Autenticacao/Auth" method="post">'
  + '<input type="hidden" name="__RequestVerificationToken" value="' + OCULTO.replace(/&/g, '&amp;') + '" />'
  + '<input type="text" name="Login" placeholder="Usuário"><input type=\'password\' name=\'Senha\'>'
  + '<input type="checkbox" name="Lembrar" value="true"> lembrar de mim <button type="submit">Entrar</button></form>'
  + '</body></html>';
const PAGINA_SEM_FORMULARIO = '<!doctype html><html><body><div id="app"></div><script>montar("<input type=password name=s>")</script></body></html>';

function criar({ modo = 'formulario' } = {}) {
  const pedidos = [];
  const servidor = http.createServer((req, res) => {
    const partes = [];
    req.on('data', (p) => partes.push(p));
    req.on('end', () => {
      const corpo = Buffer.concat(partes).toString('utf8');
      const cookies = Object.fromEntries(String(req.headers.cookie || '').split(';').map((c) => c.trim().split('=')).filter((c) => c[0]));
      pedidos.push({ metodo: req.method, url: req.url, corpo, cookie: req.headers.cookie || '' });
      const responder = (status, cabecalhos, texto) => { res.writeHead(status, cabecalhos); res.end(texto || ''); };
      const html = (status, texto) => responder(status, { 'Content-Type': 'text/html; charset=utf-8' }, texto);
      const json = (valor) => responder(200, { 'Content-Type': 'application/json; charset=utf-8' }, JSON.stringify(valor));

      if (req.method === 'GET' && req.url === '/') return responder(302, { Location: '/Autenticacao', 'Set-Cookie': 'visita=1; path=/' });
      if (req.method === 'GET' && req.url === '/Autenticacao') return html(200, modo === 'direto' ? PAGINA_SEM_FORMULARIO : PAGINA_DE_ENTRADA);
      if (req.method === 'POST' && req.url === '/Autenticacao/Auth') {
        const f = new URLSearchParams(corpo);
        const certo = modo === 'direto'
          ? f.get('u') === USUARIO && f.get('s') === SENHA
          : f.get('Login') === USUARIO && f.get('Senha') === SENHA && f.get('__RequestVerificationToken') === OCULTO && cookies.visita === '1' && !f.has('Lembrar');
        if (certo) return responder(302, { Location: '/Lista', 'Set-Cookie': ['sessao=' + (modo === 'sessao_falsa' ? 'outra' : 'aberta') + '; path=/; HttpOnly', 'antigo=; expires=Thu, 01 Jan 1970 00:00:00 GMT'] });
        return html(200, '<html><body><div class="erro">Usuário ou senha inválidos para ' + (f.get('Login') || f.get('u') || '') + ' com ' + (f.get('Senha') || f.get('s') || '') + '.</div>' + PAGINA_DE_ENTRADA + '</body></html>');
      }
      if (req.method === 'POST' && req.url.startsWith('/Lista/')) {
        if (cookies.sessao !== 'aberta' || req.headers['x-requested-with'] !== 'XMLHttpRequest') return html(200, PAGINA_DE_ENTRADA);
        let pedido = {};
        try { pedido = JSON.parse(corpo); } catch (e) { return html(400, 'pedido ruim'); }
        if (req.url === '/Lista/PesquisarResultados/') {
          if (pedido.titulo !== PACIENTE) return json({ total_pages: 1, lista_docs: [] });
          return json({ total_pages: 2, lista_docs: pedido.pagina === 1 ? DOCS.slice(0, 2) : DOCS.slice(2) });
        }
        if (req.url === '/Lista/GetBase64/') {
          const texto = TEXTOS[pedido.id_doc];
          return texto ? json(pdf(texto).toString('base64')) : json('PGh0bWw+');
        }
      }
      return html(404, 'não existe');
    });
  });
  servidor.pedidos = pedidos;
  servidor.endereco = () => 'http://127.0.0.1:' + servidor.address().port;
  return servidor;
}

module.exports = { USUARIO, SENHA, PACIENTE, TEXTOS, DOCS, pdf, criar };

if (require.main === module) {
  const servidor = criar({ modo: process.argv[2] || 'formulario' });
  servidor.listen(0, '127.0.0.1', () => process.stdout.write(JSON.stringify({ porta: servidor.address().port }) + '\n'));
}
