#!/usr/bin/env node
'use strict';
/**
 * Exames do Banco de Resultados pelo terminal, sem navegador: nuvem do Claude Code, CI ou PC.
 *
 * É o mesmo fluxo do navegador.js (PlantaoExames.ler) e do n8n: busca por nome, baixa cada laudo, lê com o
 * ler_laudo.js e monta com o montar_resposta.js. Aqui só muda quem fala com o site (o fetch do Node, com a sessão
 * aberta por usuário e senha, como o nó "Entrar no site" do n8n) e de onde vem o pdf.js (pdfjs-dist, na mesma
 * versão: PDFJS_VERSAO).
 *
 * Uso (quem chama é o comando `exames`, src/plantao_ao_vivo/exames/site.py):
 *   node n8n/exames/terminal.js --pedido pedido.json --saida resposta.json [--cache laudos-lidos.json]
 *   node n8n/exames/terminal.js --entrar        só confere se o site aceita o usuário e a senha
 *
 * Usuário e senha vêm do ambiente e não são escritos em lugar nenhum (quem põe é o Dr.):
 *   RESULTADOS_USUARIO, RESULTADOS_SENHA
 *   RESULTADOS_CAMPOS   opcional, "campoDoUsuario,campoDaSenha": pula a leitura da página de entrada e manda só os
 *                       dois campos, como a credencial do n8n
 *   RESULTADOS_SITE     opcional, só para teste (padrão: https://www.resultados.com.br)
 *
 * Saída: o arquivo de --saida com {resposta, painel, ficha}; na tela, uma linha "ok: ...".
 * Códigos: 0 certo; 2 pedido, chave ou instalação errada; 5 o site recusou a entrada ou não respondeu.
 */
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const NAV = require('./navegador.js');
const LEITOR = require('./ler_laudo.js');
const MONTAR = require('./montar_resposta.js');

const SITE = 'https://www.resultados.com.br';
const ENTRADA = '/Autenticacao/Auth';
const PAGINAS_DE_ENTRADA = ['/', '/Autenticacao'];
// o mesmo User-Agent dos nós do n8n
const AGENTE = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36';
const ESPERA_MS = 60000;
const PAUSA_MS = 150;
const SALTOS = 5;

class Parou extends Error {
  constructor(mensagem, codigo) {
    super(mensagem);
    this.codigo = codigo;
  }
}

const esperar = (ms) => new Promise((ok) => setTimeout(ok, ms));
const causa = (e) => String((e && e.cause && (e.cause.code || e.cause.message)) || (e && e.message) || e);

// ---- a sessão: os cookies que o navegador guardaria ----
function pote() {
  const m = new Map();
  return {
    guardar(resposta) {
      for (const c of resposta.headers.getSetCookie()) {
        const par = c.split(';')[0];
        const i = par.indexOf('=');
        if (i < 1) continue;
        const nome = par.slice(0, i).trim();
        const valor = par.slice(i + 1).trim();
        const vence = /;\s*expires=([^;]+)/i.exec(c);
        const vencido = /;\s*max-age=(0|-\d+)\b/i.test(c) || (vence && Date.parse(vence[1]) < Date.now());
        if (!valor || vencido) m.delete(nome);
        else m.set(nome, valor);
      }
    },
    cabecalho: () => [...m].map(([k, v]) => k + '=' + v).join('; '),
    vazio: () => m.size === 0,
  };
}

async function pedir(url, opcoes) {
  for (let tentativa = 1; ; tentativa++) {
    try {
      return await fetch(url, Object.assign({ redirect: 'manual', signal: AbortSignal.timeout(ESPERA_MS) }, opcoes));
    } catch (e) {
      // uma falha de rede não é resposta do site: tenta mais uma vez antes de desistir
      if (tentativa >= 2) throw new Parou('o site não respondeu (' + new URL(url).host + '): ' + causa(e), 5);
      await esperar(1500);
    }
  }
}

// ---- a página de entrada: o formulário é lido do HTML do próprio site ----
const ENTIDADES = { amp: '&', quot: '"', apos: "'", lt: '<', gt: '>', nbsp: ' ' };
const desescapar = (s) => String(s).replace(/&(#x[0-9a-f]+|#\d+|\w+);/gi, (tudo, e) => {
  if (e[0] !== '#') return e.toLowerCase() in ENTIDADES ? ENTIDADES[e.toLowerCase()] : tudo;
  return String.fromCodePoint(e[1].toLowerCase() === 'x' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10));
});

// <input type="password" name=senha>  ->  {type: 'password', name: 'senha'}
function atributos(tag) {
  const a = {};
  const dentro = tag.replace(/^<[\w-]+/, '').replace(/\/?>$/, '');
  const re = /([\w:.-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?/g;
  let m;
  while ((m = re.exec(dentro))) {
    const valor = m[2] !== undefined ? m[2] : m[3] !== undefined ? m[3] : m[4] !== undefined ? m[4] : '';
    a[m[1].toLowerCase()] = desescapar(valor);
  }
  return a;
}

const tipo = (e) => String(e.type || '').toLowerCase();
const DE_TEXTO = ['', 'text', 'email', 'tel', 'number', 'search'];

/**
 * Acha o formulário de entrada (o que tem UM campo de senha) e devolve o que um navegador mandaria:
 *   {acao, ocultos: [[nome, valor]], usuario: nomeDoCampo, senha: nomeDoCampo, botao: [[nome, valor]]}
 * Caixa de marcar ("lembrar de mim") fica de fora. Sem formulário de entrada na página, devolve null.
 */
function formularioDeEntrada(html) {
  const limpo = String(html).replace(/<!--[\s\S]*?-->/g, '').replace(/<script\b[\s\S]*?<\/script>/gi, '');
  const blocos = limpo.match(/<form\b[^>]*>[\s\S]*?<\/form>/gi) || [];
  blocos.push(limpo); // página com os campos fora de um <form>
  for (const bloco of blocos) {
    const controles = (bloco.match(/<(?:input|button)\b[^>]*>/gi) || []).map((t) => Object.assign(atributos(t), { tag: t.slice(1, 6).toLowerCase() === 'input' ? 'input' : 'button' }));
    const campos = controles.filter((c) => c.tag === 'input');
    const senhas = campos.filter((c) => tipo(c) === 'password' && c.name);
    if (senhas.length !== 1) continue; // dois campos de senha = cadastro ou troca de senha, não entrada
    const iSenha = campos.indexOf(senhas[0]);
    const texto = (c) => c.name && DE_TEXTO.includes(tipo(c));
    const usuario = campos.slice(0, iSenha).reverse().find(texto) || campos.slice(iSenha + 1).find(texto);
    if (!usuario) continue;
    const ocultos = campos.filter((c) => tipo(c) === 'hidden' && c.name).map((c) => [c.name, c.value || '']);
    const enviar = controles.find((c) => c.name && (c.tag === 'input' ? tipo(c) === 'submit' : ['', 'submit'].includes(tipo(c))));
    const cab = /^<form\b[^>]*>/i.exec(bloco);
    return { acao: cab ? atributos(cab[0]).action || '' : '', ocultos, usuario: usuario.name, senha: senhas[0].name, botao: enviar ? [[enviar.name, enviar.value || '']] : [] };
  }
  return null;
}

// GET seguindo os redirecionamentos na mão, para guardar os cookies de cada passo e não sair do site
async function abrir(url, sessao) {
  const origem = new URL(url).origin;
  for (let salto = 0; salto <= SALTOS; salto++) {
    const r = await pedir(url, { headers: Object.assign({ 'User-Agent': AGENTE, Accept: 'text/html' }, sessao.vazio() ? {} : { Cookie: sessao.cabecalho() }) });
    sessao.guardar(r);
    const destino = r.headers.get('location');
    if (r.status < 300 || r.status >= 400 || !destino) return { url, status: r.status, html: await r.text() };
    url = new URL(destino, url).href;
    if (new URL(url).origin !== origem) throw new Parou('a página de entrada mandou para outro endereço (' + new URL(url).host + '): parei sem enviar a senha', 5);
  }
  throw new Parou('a página de entrada do site ficou redirecionando sem parar', 5);
}

const semTags = (html) => String(html).replace(/<(script|style)\b[\s\S]*?<\/\1>/gi, ' ').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
// o mesmo trecho que o nó "Sessao" do n8n mostra quando o site recusa
const pista = (html) => (desescapar(semTags(html)).match(/(inv.lid[^.]{0,80}|incorret[^.]{0,80}|bloquead[^.]{0,80}|n.o encontrad[^.]{0,80})/i) || [''])[0].trim();

/** Abre a sessão no site e devolve os cookies. cfg = {site, usuario, senha, campos?} */
async function entrar(cfg) {
  const sessao = pote();
  let alvo = new URL(ENTRADA, cfg.site).href;
  let pares;
  let pagina = '';
  if (cfg.campos) {
    pares = [[cfg.campos[0], cfg.usuario], [cfg.campos[1], cfg.senha]];
  } else {
    let f = null;
    for (const caminho of PAGINAS_DE_ENTRADA) {
      const p = await abrir(new URL(caminho, cfg.site).href, sessao);
      f = formularioDeEntrada(p.html);
      if (f) { pagina = p.url; break; }
    }
    if (!f) {
      throw new Parou('a página de entrada do site não mostrou o formulário de usuário e senha (o site mudou?). '
        + 'Dá para dizer os nomes dos dois campos em RESULTADOS_CAMPOS ("campoDoUsuario,campoDaSenha")', 5);
    }
    alvo = f.acao ? new URL(f.acao, pagina).href : pagina;
    if (new URL(alvo).origin !== new URL(cfg.site).origin) {
      throw new Parou('o formulário de entrada manda a senha para outro endereço (' + new URL(alvo).host + '): parei sem enviar', 5);
    }
    pares = [...f.ocultos, [f.usuario, cfg.usuario], [f.senha, cfg.senha], ...f.botao];
  }
  const cabecalhos = { 'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': AGENTE };
  if (!sessao.vazio()) cabecalhos.Cookie = sessao.cabecalho();
  if (pagina) Object.assign(cabecalhos, { Referer: pagina, Origin: new URL(pagina).origin });
  const r = await pedir(alvo, { method: 'POST', headers: cabecalhos, body: new URLSearchParams(pares).toString() });
  sessao.guardar(r);
  // como o nó "Sessao": o site aceita quando devolve cookie e manda seguir para outra página
  if (r.status >= 300 && r.status < 400 && r.headers.get('location') && !sessao.vazio()) return sessao;
  const dica = pista(await r.text());
  throw new Parou('o site recusou a entrada (status ' + r.status + ')' + (dica ? ': ' + dica : '') + '. Confira RESULTADOS_USUARIO e RESULTADOS_SENHA', 5);
}

// o POST dos nós "Buscar por nome" e "Laudo PDF" do n8n, com os cookies da sessão
function postDoSite(cfg, sessao) {
  return async (caminho, corpo) => {
    const r = await pedir(new URL(caminho, cfg.site).href, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Cookie: sessao.cabecalho(), 'User-Agent': AGENTE, 'X-Requested-With': 'XMLHttpRequest' },
      body: JSON.stringify(corpo),
    });
    sessao.guardar(r);
    return r.text();
  };
}

// ---- o pdf.js no Node: a mesma versão do navegador e do n8n, sem os avisos de tela dele ----
async function carregarPdfjs() {
  const tela = { log: console.log, warn: console.warn };
  console.log = console.warn = () => {};
  let pdfjs;
  try {
    pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs');
  } catch (e) {
    throw new Parou('falta o leitor de PDF. Rode: npm ci --omit=optional --prefix n8n/exames (o preparo da nuvem faz isso)', 2);
  } finally {
    Object.assign(console, tela);
  }
  if (pdfjs.version !== NAV.PDFJS_VERSAO) {
    throw new Parou('o leitor de PDF instalado é o ' + pdfjs.version + ' e o calibrado é o ' + NAV.PDFJS_VERSAO + '. Rode: npm ci --omit=optional --prefix n8n/exames', 2);
  }
  return { version: pdfjs.version, getDocument: (o) => pdfjs.getDocument(Object.assign({ verbosity: 0 }, o)) };
}

// ---- linha de comando ----
function opcoes(args) {
  const o = { entrar: false };
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === '--entrar') o.entrar = true;
    else if (['--pedido', '--saida', '--cache'].includes(a) && args[i + 1]) o[a.slice(2)] = args[++i];
    else throw new Parou('opção desconhecida ou sem valor: ' + a + '. Uso: node terminal.js --pedido pedido.json --saida resposta.json [--cache laudos.json] | --entrar', 2);
  }
  if (!o.entrar && !(o.pedido && o.saida)) throw new Parou('faltam --pedido e --saida (ou --entrar). Uso: node terminal.js --pedido pedido.json --saida resposta.json [--cache laudos.json]', 2);
  return o;
}

function configuracao(env) {
  const usuario = env.RESULTADOS_USUARIO || '';
  const senha = env.RESULTADOS_SENHA || '';
  if (!usuario || !senha) {
    throw new Parou('faltam RESULTADOS_USUARIO e RESULTADOS_SENHA no ambiente: o usuário e a senha do Banco de Resultados, que só o Dr. põe', 2);
  }
  let campos = null;
  if (env.RESULTADOS_CAMPOS) {
    campos = env.RESULTADOS_CAMPOS.split(',').map((c) => c.trim());
    if (campos.length !== 2 || !campos[0] || !campos[1]) throw new Parou('RESULTADOS_CAMPOS tem de ser "campoDoUsuario,campoDaSenha"', 2);
  }
  let site;
  try { site = new URL(env.RESULTADOS_SITE || SITE).origin; } catch (e) { throw new Parou('RESULTADOS_SITE não é um endereço: ' + env.RESULTADOS_SITE, 2); }
  return { site, usuario, senha, campos };
}

function lerArquivoJson(caminho, oQue) {
  try { return JSON.parse(fs.readFileSync(caminho, 'utf8')); } catch (e) { throw new Parou(oQue + ' não é um JSON legível (' + caminho + '): ' + e.message, 2); }
}

const hojeBrasilia = () => new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 10);

async function principal(args, env) {
  const o = opcoes(args);
  let pedido = null;
  if (!o.entrar) {
    pedido = lerArquivoJson(o.pedido, 'o pedido');
    try { NAV.pedidoPacientes(pedido, hojeBrasilia()); } catch (e) { throw new Parou(e.message, 2); }
  }
  const cfg = configuracao(env);
  const pdfjs = o.entrar ? null : await carregarPdfjs();
  const sessao = await entrar(cfg);
  const post = postDoSite(cfg, sessao);
  const recusa = 'o site aceitou a entrada mas não devolveu a busca: sem sessão válida. Confira RESULTADOS_USUARIO e RESULTADOS_SENHA';

  if (o.entrar) {
    // uma busca que não acha ninguém: só para ver se a sessão vale
    const hoje = hojeBrasilia();
    const texto = await post('/Lista/PesquisarResultados/', { tipo: 'di', titulo: 'CONFERENCIA DE ENTRADA', data_ini: hoje, data_fim: hoje, pasta: 1, pagina: 1 });
    let d = null;
    try { d = JSON.parse(texto); if (typeof d === 'string') d = JSON.parse(d); } catch (e) { d = null; }
    if (!d || typeof d !== 'object') throw new Parou(recusa, 5);
    return 'ok: o site aceitou a entrada e respondeu à busca';
  }

  const cache = new Map(o.cache && fs.existsSync(o.cache) ? Object.entries(lerArquivoJson(o.cache, 'o arquivo de laudos já lidos')) : []);
  const antes = cache.size;
  let ultimo = '';
  const aoProgresso = (t) => {
    const m = /^lendo laudo (\d+) de (\d+)$/.exec(t);
    if (m && Number(m[1]) % 10 && m[1] !== m[2]) return;
    if (t !== ultimo) process.stderr.write('exames: ' + t + '\n');
    ultimo = t;
  };
  let R;
  try {
    R = await NAV.ler(pedido, { post, pdfjs, leitor: LEITOR, montar: MONTAR, cache, pausaMs: PAUSA_MS, aoProgresso });
  } catch (e) {
    if (e instanceof Parou) throw e;
    if (/sessão encerrada/.test(e.message)) throw new Parou(recusa, 5);
    throw e;
  } finally {
    if (o.cache && cache.size !== antes) {
      fs.mkdirSync(path.dirname(path.resolve(o.cache)), { recursive: true });
      fs.writeFileSync(o.cache, JSON.stringify(Object.fromEntries(cache)));
    }
  }
  const painel = NAV.textoDoPainel(R);
  fs.mkdirSync(path.dirname(path.resolve(o.saida)), { recursive: true });
  const baixados = cache.size - antes; // os outros já estavam no arquivo de laudos lidos
  fs.writeFileSync(o.saida, JSON.stringify({ resposta: R, painel, ficha: JSON.parse(NAV.json(R)), baixados }));
  const avisos = R.avisos.length + R.pacientes.reduce((n, p) => n + p.avisos.length, 0);
  return 'ok: ' + R.pacientes.length + ' leito(s), ' + R.laudos_no_site + ' laudo(s) no site, ' + baixados + ' baixado(s) agora, ' + avisos + ' aviso(s)';
}

// O fetch do Node só passa pelo proxy da máquina (HTTPS_PROXY) com NODE_USE_ENV_PROXY=1, e isso se lê na partida:
// atrás de um proxy, o programa se chama de novo com a variável ligada.
function chamarComProxy(env) {
  if (!(env.HTTPS_PROXY || env.https_proxy) || env.NODE_USE_ENV_PROXY) return null;
  const [maior, menor] = process.versions.node.split('.').map(Number);
  if (!((maior === 22 && menor >= 21) || maior >= 24)) {
    throw new Parou('esta máquina sai para a internet por um proxy e o Node ' + process.versions.node + ' não o usa no fetch: precisa do Node 22.21 ou mais novo', 2);
  }
  // sem o aviso de "experimental" que o Node escreve a cada chamada com o proxy ligado
  const r = spawnSync(process.execPath, ['--disable-warning=UNDICI-EHPA', ...process.argv.slice(1)], { stdio: 'inherit', env: Object.assign({}, env, { NODE_USE_ENV_PROXY: '1' }) });
  return r.status === null ? 1 : r.status;
}

// usuário e senha nunca vão para a tela, nem dentro de um recado do site
function semSegredo(texto, env) {
  for (const s of [env.RESULTADOS_SENHA, env.RESULTADOS_USUARIO]) if (s) texto = texto.split(s).join('***');
  return texto;
}

if (require.main === module) {
  (async () => {
    try {
      const codigo = chamarComProxy(process.env);
      if (codigo !== null) process.exit(codigo);
      console.log(await principal(process.argv.slice(2), process.env));
    } catch (e) {
      process.stderr.write('exames: ' + semSegredo(e instanceof Parou ? e.message : (e && e.stack) || String(e), process.env) + '\n');
      process.exitCode = e instanceof Parou ? e.codigo : 1;
    }
  })();
}

module.exports = { Parou, pote, atributos, formularioDeEntrada, pista, entrar, postDoSite, carregarPdfjs, opcoes, configuracao, principal, semSegredo };
