'use strict';
// Testes dos exames pelo terminal (n8n/exames/terminal.js): entrada no site sem navegador, busca, laudos em PDF
// lidos com o pdf.js de verdade e a mesma resposta do navegador.js. O site é o de mentira (fixtures/site_ficticio.js).
// Roda com: node --test tests/exames_terminal.test.js (o CI chama via tests/test_exames_terminal.py).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFile } = require('node:child_process');

const RAIZ = path.join(__dirname, '..');
const TERMINAL = path.join(RAIZ, 'n8n/exames/terminal.js');
const T = require(TERMINAL);
const SITE = require('./fixtures/site_ficticio.js');

const PEDIDO = { pacientes: [{ leito: '9', nome: 'Paciente Fictício da Silva', desde: '2030-01-01' }], ate: '2030-01-10', referencia: '2030-01-10T15:00:00.000Z' };
// as mesmas linhas que o tests/exames_navegador.test.js espera do navegador.js para estes laudos
const LINHAS = [
  'HB: 9,30 g/dl | HT: 27,90 % | PLAQ: 250.000 /mm3',
  'LEUCO: 10.300 /mm3 (seg 81 % / bast 2 %)',
  'UR: 35,0 => 40,0 mg/dl | CR: 1,3 mg/dl | K: 4,1',
  'Gaso (10/01 05:40): pH 7,456 / pCO2 34,2 / HCO3 24,3 / BE -3,2 / SatO2 96,2 / Lactato 2,7',
  'Outros: PCR 12,50 / INR 1.03',
];

const subir = (modo) => new Promise((ok) => { const s = SITE.criar({ modo }); s.listen(0, '127.0.0.1', () => ok(s)); });
const pasta = () => fs.mkdtempSync(path.join(os.tmpdir(), 'exames-terminal-'));

// roda o terminal.js como o comando roda: outro processo, com o site e as chaves no ambiente
function rodar(site, args, extra) {
  const env = Object.assign({}, process.env, { RESULTADOS_SITE: site, RESULTADOS_USUARIO: SITE.USUARIO, RESULTADOS_SENHA: SITE.SENHA, NO_PROXY: '127.0.0.1', no_proxy: '127.0.0.1' }, extra);
  for (const k of Object.keys(env)) if (env[k] === null) delete env[k];
  if (!(extra && 'RESULTADOS_CAMPOS' in extra)) delete env.RESULTADOS_CAMPOS;
  return new Promise((ok) => execFile(process.execPath, [TERMINAL, ...args], { env, timeout: 60000 },
    (erro, saida, erros) => ok({ codigo: erro ? erro.code : 0, saida, erros })));
}

// ---- o formulário de entrada lido do HTML ----
test('formulário: acha o de entrada entre outros, com campo oculto, e deixa a caixa de marcar de fora', () => {
  const f = T.formularioDeEntrada('<!-- <form><input type=password name=velho></form> -->'
    + '<form action="/busca"><input name=q></form>'
    + '<FORM method=post action="/Autenticacao/Auth?a=1&amp;b=2"><input type=hidden name="__Token" value="x&amp;y&#33;">'
    + '<input type="email" name="Login" /><input type=password name=Senha><input type=checkbox name=Lembrar value=true>'
    + '<button type=submit name=acao value=entrar>Entrar</button></FORM>');
  assert.deepEqual(f, { acao: '/Autenticacao/Auth?a=1&b=2', ocultos: [['__Token', 'x&y!']], usuario: 'Login', senha: 'Senha', botao: [['acao', 'entrar']] });
});

test('formulário: campos fora de <form>, usuário depois da senha, e ação vazia', () => {
  assert.deepEqual(T.formularioDeEntrada("<div><input type='password' name='s'><input name='u'></div>"), { acao: '', ocultos: [], usuario: 'u', senha: 's', botao: [] });
});

test('formulário: cadastro (duas senhas), página sem campo de senha e campo montado por script não servem', () => {
  assert.equal(T.formularioDeEntrada('<form><input name=u><input type=password name=a><input type=password name=b></form>'), null);
  assert.equal(T.formularioDeEntrada('<form><input name=u><input type=submit></form>'), null);
  assert.equal(T.formularioDeEntrada('<div id=app></div><script>x("<input type=password name=s><input name=u>")</script>'), null);
});

test('sessão: guarda, troca e apaga cookie vencido', () => {
  const p = T.pote();
  assert.ok(p.vazio());
  const resposta = (...c) => ({ headers: { getSetCookie: () => c } });
  p.guardar(resposta('a=1; path=/', 'b=2; HttpOnly'));
  p.guardar(resposta('a=3', 'b=; expires=Thu, 01 Jan 1970 00:00:00 GMT', 'c=9; Max-Age=0'));
  assert.equal(p.cabecalho(), 'a=3');
});

test('chaves: sem usuário ou senha para com código 2; RESULTADOS_CAMPOS tem de ter os dois nomes', () => {
  assert.throws(() => T.configuracao({}), (e) => e instanceof T.Parou && e.codigo === 2 && /RESULTADOS_USUARIO e RESULTADOS_SENHA/.test(e.message));
  assert.throws(() => T.configuracao({ RESULTADOS_USUARIO: 'u' }), (e) => e.codigo === 2);
  assert.throws(() => T.configuracao({ RESULTADOS_USUARIO: 'u', RESULTADOS_SENHA: 's', RESULTADOS_CAMPOS: 'so-um' }), (e) => e.codigo === 2);
  assert.deepEqual(T.configuracao({ RESULTADOS_USUARIO: 'u', RESULTADOS_SENHA: 's', RESULTADOS_CAMPOS: ' a , b ' }),
    { site: 'https://www.resultados.com.br', usuario: 'u', senha: 's', campos: ['a', 'b'] });
});

test('linha de comando: opção errada ou incompleta para com código 2', () => {
  for (const args of [[], ['--pedido', 'p.json'], ['--saida'], ['--outra']]) assert.throws(() => T.opcoes(args), (e) => e instanceof T.Parou && e.codigo === 2);
  assert.deepEqual(T.opcoes(['--pedido', 'p.json', '--saida', 's.json', '--cache', 'c.json']), { entrar: false, pedido: 'p.json', saida: 's.json', cache: 'c.json' });
  assert.deepEqual(T.opcoes(['--entrar']), { entrar: true });
});

test('usuário e senha não vão para a tela', () => {
  assert.equal(T.semSegredo('recusou fulano com segredo1', { RESULTADOS_USUARIO: 'fulano', RESULTADOS_SENHA: 'segredo1' }), 'recusou *** com ***');
});

test('o pdf.js instalado é o da versão calibrada e lê um PDF de verdade linha por linha', async () => {
  const NAV = require(path.join(RAIZ, 'n8n/exames/navegador.js'));
  const pdfjs = await T.carregarPdfjs();
  assert.equal(pdfjs.version, NAV.PDFJS_VERSAO);
  for (const texto of Object.values(SITE.TEXTOS)) {
    assert.equal(await NAV.textoDoPdf(pdfjs, new Uint8Array(SITE.pdf(texto))), texto.replace(/\n$/, ''));
  }
});

// ---- o programa inteiro contra o site de mentira ----
test('--entrar: lê o formulário da página, manda o campo oculto e o cookie da visita, e confere com uma busca', async () => {
  const site = await subir();
  try {
    const r = await rodar(site.endereco(), ['--entrar']);
    assert.equal(r.codigo, 0, r.erros);
    assert.equal(r.saida, 'ok: o site aceitou a entrada e respondeu à busca\n');
    assert.deepEqual(site.pedidos.map((p) => p.metodo + ' ' + p.url), ['GET /', 'GET /Autenticacao', 'POST /Autenticacao/Auth', 'POST /Lista/PesquisarResultados/']);
    const entrada = new URLSearchParams(site.pedidos[2].corpo);
    assert.deepEqual([...entrada.keys()], ['__RequestVerificationToken', 'Login', 'Senha']);
    assert.equal(site.pedidos[2].cookie, 'visita=1');
    assert.equal(site.pedidos[3].cookie, 'visita=1; sessao=aberta');
  } finally { site.close(); }
});

test('senha errada: código 5, com o recado do site e sem mostrar usuário nem senha', async () => {
  const site = await subir();
  try {
    const r = await rodar(site.endereco(), ['--entrar'], { RESULTADOS_SENHA: 'senha-errada-999' });
    assert.equal(r.codigo, 5);
    assert.match(r.erros, /^exames: o site recusou a entrada \(status 200\): inválidos para \*\*\* com \*\*\*\. Confira RESULTADOS_USUARIO e RESULTADOS_SENHA\n$/);
    assert.ok(!r.erros.includes(SITE.USUARIO) && !r.erros.includes('senha-errada-999'));
    assert.equal(r.saida, '');
  } finally { site.close(); }
});

test('sem as chaves no ambiente: código 2 e nada chega ao site', async () => {
  const site = await subir();
  try {
    const r = await rodar(site.endereco(), ['--entrar'], { RESULTADOS_USUARIO: null, RESULTADOS_SENHA: null });
    assert.equal(r.codigo, 2);
    assert.match(r.erros, /faltam RESULTADOS_USUARIO e RESULTADOS_SENHA/);
    assert.equal(site.pedidos.length, 0);
  } finally { site.close(); }
});

test('pedido ruim: código 2, com o erro do navegador.js, e nada chega ao site', async () => {
  const site = await subir();
  const d = pasta();
  try {
    fs.writeFileSync(path.join(d, 'p.json'), JSON.stringify({ pacientes: [{ leito: '9', nome: 'FULANO', desde: '2030-01-01' }] }));
    const r = await rodar(site.endereco(), ['--pedido', path.join(d, 'p.json'), '--saida', path.join(d, 's.json')]);
    assert.equal(r.codigo, 2);
    assert.match(r.erros, /Paciente 1: mande o nome completo/);
    const semArquivo = await rodar(site.endereco(), ['--pedido', path.join(d, 'nao-existe.json'), '--saida', path.join(d, 's.json')]);
    assert.equal(semArquivo.codigo, 2);
    assert.equal(site.pedidos.length, 0);
    assert.ok(!fs.existsSync(path.join(d, 's.json')));
  } finally { site.close(); fs.rmSync(d, { recursive: true, force: true }); }
});

test('leitura inteira: as mesmas linhas do navegador.js, o arquivo de saída e os laudos guardados', async () => {
  const site = await subir();
  const d = pasta();
  try {
    const arq = (n) => path.join(d, n);
    fs.writeFileSync(arq('p.json'), JSON.stringify(PEDIDO));
    const r = await rodar(site.endereco(), ['--pedido', arq('p.json'), '--saida', arq('sub/s.json'), '--cache', arq('sub/c.json')]);
    assert.equal(r.codigo, 0, r.erros);
    assert.equal(r.saida, 'ok: 1 leito(s), 4 laudo(s) no site, 4 baixado(s) agora, 0 aviso(s)\n'); // uma linha só: nada do pdf.js na tela
    const s = JSON.parse(fs.readFileSync(arq('sub/s.json'), 'utf8'));
    assert.deepEqual(Object.keys(s), ['resposta', 'painel', 'ficha', 'baixados']);
    assert.equal(s.baixados, 4);
    assert.deepEqual(s.resposta.pacientes[0].laboratorio, LINHAS);
    assert.deepEqual(s.ficha.pacientes[0].laboratorio, LINHAS);
    assert.equal(s.ficha.pacientes[0].leito, '09');
    assert.ok(s.ficha.pacientes[0].valores.some((x) => x[0] === '2030-01-10T03:20:00.000Z' && x[1] === 'HB' && x[2] === '9,30'));
    assert.ok(!s.ficha.pacientes[0].valores.some((x) => x[2] === '35,0'), 'coleta de 02/01 fica fora da série (mais de 4 dias)');
    assert.match(s.painel, /LEITO 09 — PACIENTE FICTICIO DA SILVA — desde 01\/01\/2030/);
    assert.equal(Object.keys(JSON.parse(fs.readFileSync(arq('sub/c.json'), 'utf8'))).length, 4);
    const busca = site.pedidos.filter((p) => p.url === '/Lista/PesquisarResultados/').map((p) => JSON.parse(p.corpo));
    assert.deepEqual(busca[0], { tipo: 'di', titulo: 'PACIENTE FICTICIO DA SILVA', data_ini: '2030-01-01', data_fim: '2030-01-10', pasta: 1, pagina: 1 });
    assert.equal(busca.length, 2);
    assert.equal(site.pedidos.filter((p) => p.url === '/Lista/GetBase64/').length, 4);

    // de novo, com os laudos já lidos: nenhum PDF é baixado e a resposta é a mesma
    site.pedidos.length = 0;
    const r2 = await rodar(site.endereco(), ['--pedido', arq('p.json'), '--saida', arq('s2.json'), '--cache', arq('sub/c.json')]);
    assert.equal(r2.codigo, 0, r2.erros);
    assert.equal(r2.saida, 'ok: 1 leito(s), 4 laudo(s) no site, 0 baixado(s) agora, 0 aviso(s)\n');
    assert.equal(site.pedidos.filter((p) => p.url === '/Lista/GetBase64/').length, 0);
    assert.deepEqual(JSON.parse(fs.readFileSync(arq('s2.json'), 'utf8')).ficha.pacientes, s.ficha.pacientes);
  } finally { site.close(); fs.rmSync(d, { recursive: true, force: true }); }
});

test('página de entrada sem formulário: para e diz como informar os campos; com RESULTADOS_CAMPOS entra direto, como o n8n', async () => {
  const site = await subir('direto');
  try {
    const sem = await rodar(site.endereco(), ['--entrar']);
    assert.equal(sem.codigo, 5);
    assert.match(sem.erros, /não mostrou o formulário de usuário e senha .*RESULTADOS_CAMPOS/);
    assert.ok(!site.pedidos.some((p) => p.metodo === 'POST'), 'sem formulário, a senha não é enviada');
    site.pedidos.length = 0;
    const com = await rodar(site.endereco(), ['--entrar'], { RESULTADOS_CAMPOS: 'u,s' });
    assert.equal(com.codigo, 0, com.erros);
    assert.deepEqual(site.pedidos.map((p) => p.metodo + ' ' + p.url), ['POST /Autenticacao/Auth', 'POST /Lista/PesquisarResultados/']);
  } finally { site.close(); }
});

test('entrada que parece aceita mas não abre sessão: código 5 na conferência e na leitura', async () => {
  const site = await subir('sessao_falsa');
  const d = pasta();
  try {
    const r = await rodar(site.endereco(), ['--entrar']);
    assert.equal(r.codigo, 5);
    assert.match(r.erros, /aceitou a entrada mas não devolveu a busca/);
    fs.writeFileSync(path.join(d, 'p.json'), JSON.stringify(PEDIDO));
    const l = await rodar(site.endereco(), ['--pedido', path.join(d, 'p.json'), '--saida', path.join(d, 's.json')]);
    assert.equal(l.codigo, 5);
    assert.match(l.erros, /aceitou a entrada mas não devolveu a busca/);
    assert.ok(!fs.existsSync(path.join(d, 's.json')));
  } finally { site.close(); fs.rmSync(d, { recursive: true, force: true }); }
});

test('site fora do ar: código 5 dizendo que não respondeu', async () => {
  const site = await subir();
  const endereco = site.endereco();
  await new Promise((ok) => site.close(ok));
  const r = await rodar(endereco, ['--entrar']);
  assert.equal(r.codigo, 5);
  assert.match(r.erros, /^exames: o site não respondeu \(127\.0\.0\.1:\d+\)/);
});
