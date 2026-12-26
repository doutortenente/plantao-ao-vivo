'use strict';
/*
 * buscar_no_site.js — o fluxo n8n "Exames - Banco de Resultados" rodando na própria página do resultados.com.br, na aba
 * em que o Dr. já está logado (Claude in Chrome). Mesma busca, mesmo texto do PDF, o MESMO leitor (ler_laudo.js) e o
 * mesmo painel (montar_painel.js). Sem senha e sem credencial: quem autentica é a sessão da aba.
 *
 * Regras iguais às dos nós do fluxo (os testes comparam com fluxo-exames-banco-de-resultados.json):
 *   - lerPedido      = nó "Pacientes" (mais `dia_uti`: admissão = D1);
 *   - escolherLaudos = nó "Documentos" (nome exato, coleta ≥ admissão, sem repetir laudo);
 *   - textoDaPagina  = texto do nó "Extract from File" do n8n 2.46.6 (parseText de n8n-nodes-base/dist/utils/binary.js),
 *                      com o pdf.js da mesma versão (PDFJS_VERSAO).
 */
(function (raiz) {
  const PDFJS_VERSAO = '6.3.289'; // a do n8n 2.46.6 (n8n-nodes-base 2.46.6 → pdfjs-dist 6.3.289)

  // no node, por require; na aba, carregarDependencias() põe os dois arquivos na página e as funções ficam em window
  const noNode = typeof module !== 'undefined' && module.exports;
  const LEITOR = noNode ? require('./ler_laudo.js') : raiz;
  const PAINEL = noNode ? require('./montar_painel.js') : raiz;

  function dataIso(s) {
    s = String(s || '').trim();
    let m = s.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (m) return m[1] + '-' + m[2] + '-' + m[3];
    m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
    if (m) return m[3] + '-' + m[2].padStart(2, '0') + '-' + m[1].padStart(2, '0');
    return null;
  }

  // "D6" hoje = admissão há 5 dias (o dia da admissão é o D1, como no motor)
  function dataDaAdmissao(dia, ate) {
    const n = parseInt(String(dia == null ? '' : dia).replace(/\D/g, ''), 10);
    if (!(n >= 1)) return null;
    return new Date(Date.parse(ate + 'T12:00:00Z') - (n - 1) * 864e5).toISOString().slice(0, 10);
  }

  // nó "Pacientes"; hoje = aaaa-mm-dd em Brasília
  function lerPedido(corpo, hoje) {
    const b = corpo || {};
    const ate = /^\d{4}-\d{2}-\d{2}$/.test(String(b.ate || '')) ? b.ate : hoje;
    const lista = Array.isArray(b.pacientes) ? b.pacientes : (b.nome ? [b] : []);
    if (!lista.length) throw new Error('Pedido sem pacientes. Formato: {"pacientes":[{"leito":"08","nome":"NOME COMPLETO","desde":"AAAA-MM-DD"}]}');
    return lista.map((p, i) => {
      const nome = LEITOR.nomeChave(p.nome);
      const desde = dataIso(p.desde || p.admissao || p.admissao_uti) || dataDaAdmissao(p.dia_uti, ate);
      if (nome.split(' ').length < 2) throw new Error('Paciente ' + (i + 1) + ': mande o nome completo');
      if (!desde) throw new Error('Paciente ' + (i + 1) + ': falta "desde" (data da admissão, AAAA-MM-DD ou DD/MM/AAAA)');
      const limite = new Date(Date.parse(ate + 'T12:00:00Z') - 365 * 864e5).toISOString().slice(0, 10);
      return { leito: p.leito ? String(p.leito).padStart(2, '0') : '', nome, desde, ini: desde < limite ? limite : desde, ate, forcar: b.forcar === true };
    });
  }

  const num = (v) => { const m = String(v == null ? '' : v).match(/-?\d{10,}/); return m ? Number(m[0]) : null; };
  const isoMs = (n) => (n == null ? null : new Date(n).toISOString());
  const lerJson = (t) => { let d = t; for (let k = 0; k < 2 && typeof d === 'string'; k++) { try { d = JSON.parse(d); } catch (e) { break; } } return d; };

  function listaExames(s) {
    const d = lerJson(s);
    let e = d && d.SL_EXAMES && d.SL_EXAMES.EXAME;
    if (!e) return [];
    if (!Array.isArray(e)) e = [e];
    return e.map((x) => ({ nome: String((x && x.NOME) || '').trim(), pendente: String((x && x.PENDENTE) || 'N').trim().toUpperCase() !== 'N' }));
  }

  // nó "Documentos": paginas = o texto de cada página da busca
  function escolherLaudos(pacs, paginas) {
    const unicos = new Map();
    let npag = 0, falhas = 0;
    for (const texto of paginas) {
      npag++;
      const d = lerJson(texto);
      if (!d || typeof d !== 'object') { falhas++; continue; }
      for (const x of d.lista_docs || []) if (x && x.id_doc != null) unicos.set(String(x.id_doc), x);
    }
    const resumo = {};
    for (const p of pacs) resumo[p.nome] = { docs: 0, antes_da_admissao: 0, nome_parecido: 0 };
    const docs = [];
    for (const x of unicos.values()) {
      const nomeDoc = LEITOR.nomeChave(String(x.nm_doc_titulo || '').replace(/^.*?\d{6,}\s*-\s*/, ''));
      const p = pacs.find((q) => q.nome === nomeDoc);
      if (!p) {
        const td = new Set(nomeDoc.split(' '));
        for (const q of pacs) { const tq = q.nome.split(' '); if (tq.every((t) => td.has(t)) || [...td].every((t) => tq.includes(t))) resumo[q.nome].nome_parecido++; }
        continue;
      }
      const coletaMs = num(x.dt_doc_real);
      if (coletaMs == null || coletaMs < Date.parse(p.desde + 'T00:00:00-03:00')) { resumo[p.nome].antes_da_admissao++; continue; }
      const ex = listaExames(x.ds_doc_exames);
      resumo[p.nome].docs++;
      docs.push({ id_doc: String(x.id_doc), cd_doc: String(x.cd_doc || ''), leito: p.leito, paciente: p.nome, coleta: isoMs(coletaMs), inclusao: isoMs(num(x.dt_doc_incl)), exames: ex.map((e) => e.nome).join(' | '), pendente: ex.some((e) => e.pendente), pendentes: ex.filter((e) => e.pendente).map((e) => e.nome) });
    }
    docs.sort((a, b) => a.coleta.localeCompare(b.coleta));
    const minDesde = pacs.map((p) => p.desde).sort()[0] + 'T03:00:00.000Z';
    return { docs, minDesde, paginas: npag, falhas, pacientes: pacs.map((p) => Object.assign({ leito: p.leito, nome: p.nome, desde: p.desde }, resumo[p.nome])) };
  }

  // texto de uma página como o n8n monta (parseText de n8n-nodes-base/dist/utils/binary.js)
  function textoDaPagina(textContent) {
    let lastY;
    const text = [];
    for (const item of textContent.items) {
      if ('str' in item) {
        if (lastY == item.transform[5] || !lastY) text.push(item.str);
        else text.push('\n' + item.str);
        lastY = item.transform[5];
      }
    }
    return text.join('');
  }

  async function textoDoPdf(pdfjs, bytes) {
    const doc = await pdfjs.getDocument({ data: bytes }).promise;
    try {
      const paginas = [];
      for (let i = 1; i <= doc.numPages; i++) {
        const pagina = await doc.getPage(i);
        paginas.push(textoDaPagina(await pagina.getTextContent()));
      }
      return paginas.join('\n\n');
    } finally {
      if (typeof doc.destroy === 'function') doc.destroy();
    }
  }

  // resposta do POST /Lista/GetBase64/ (às vezes entre aspas, como JSON) -> bytes do PDF, ou null se não for PDF
  function base64ParaBytes(texto) {
    let s = String(texto == null ? '' : texto).trim();
    if (s.startsWith('"')) { try { s = JSON.parse(s); } catch (e) { /* fica como veio */ } }
    if (!/^JVBERi0/.test(s)) return null;
    const bin = atob(s);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return bytes;
  }

  const MAX_PAGINAS = 30; // como o "maxRequests" da busca no n8n
  const DIAS_VALORES = 4; // valores crus para a série de 72 h da ficha (plantao serie-72h), com folga
  const esperar = (ms) => new Promise((ok) => setTimeout(ok, ms));
  // sigla da ficha: a do leitor; cálcio total e albumina (só a série de 72 h usa) pelo nome do exame
  const SIGLA_FICHA = { CALCIO: 'CA', CALCIOTOTAL: 'CA', ALBUMINA: 'ALB' };
  // as que a série de 72 h imprime (src/plantao/exames/serie_de_72h.py, ORDEM_DOS_EXAMES); o resto não precisa ir no JSON do painel
  const SIGLAS_72H = new Set(['HB', 'PLAQ', 'LEUCO', 'UR', 'CR', 'NA', 'K', 'MG', 'P', 'CA', 'CAI', 'ALB', 'pH', 'pCO2', 'HCO3', 'Lactato', 'PCR', 'Troponina', 'INR', 'TTPA']);
  function siglaDaFicha(r) {
    if (/máquina/.test(String(r.obs || ''))) return '';
    const exame = LEITOR.chave(r.exame);
    const s = r.sigla || PAINEL.siglaPeloNome(r) || (LEITOR.chave(r.grupo) === exame ? (SIGLA_FICHA[exame] || '') : '');
    return SIGLAS_72H.has(s) ? s : '';
  }

  // [coleta, sigla, valor, grupo] dos últimos dias, para a série de 72 h da ficha
  function valoresDaFicha(linhas, nome, ref) {
    const fim = Date.parse(ref);
    const ini = fim - DIAS_VALORES * 864e5;
    const m = new Map(); // um valor por (coleta, sigla): laudo reemitido repete; fica o de liberação mais recente
    for (const r of linhas) {
      const t = Date.parse(r.coleta);
      const s = r.paciente === nome && t >= ini && t <= fim ? siglaDaFicha(r) : '';
      if (!s) continue;
      const atual = m.get(r.coleta + '|' + s);
      if (!atual || String(r.liberado || '') > String(atual.liberado || '')) m.set(r.coleta + '|' + s, Object.assign({}, r, { s }));
    }
    return [...m.values()].sort((a, b) => Date.parse(a.coleta) - Date.parse(b.coleta) || a.s.localeCompare(b.s))
      .map((r) => [r.coleta, r.s, r.valor, r.grupo]);
  }

  // a planilha lista todo pedido sem resultado; o painel só os dos últimos 7 dias
  function pendentesDaInternacao(docs, nome, ref) {
    return docs.filter((d) => d.paciente === nome && d.pendentes.length && Date.parse(d.coleta) <= Date.parse(ref))
      .map((d) => ({ coleta: PAINEL.dataBr(d.coleta), exames: d.pendentes }));
  }

  /*
   * O fluxo inteiro, com o site e o pdf.js de fora (deps), para rodar igual no navegador e nos testes:
   *   deps = {post(url, corpo) -> texto, pdfjs, agora?, cache?: Map, pausaMs?, aoProgresso?(texto)}
   * Devolve o painel do montarPainel (o mesmo do n8n) com `valores` e `pendentes_da_internacao` em cada paciente.
   */
  async function lerExamesDosPacientes(pedido, deps) {
    const agora = deps.agora || new Date().toISOString();
    const hoje = new Date(Date.parse(agora) - 3 * 3600e3).toISOString().slice(0, 10);
    const progresso = deps.aoProgresso || (() => {});
    const pacs = lerPedido(pedido, hoje);
    const paginas = [];
    for (const p of pacs) {
      for (let pagina = 1; pagina <= MAX_PAGINAS; pagina++) {
        progresso('buscando ' + p.nome);
        const texto = await deps.post('/Lista/PesquisarResultados/', { tipo: 'di', titulo: p.nome, data_ini: p.ini, data_fim: p.ate, pasta: 1, pagina });
        paginas.push(texto);
        const d = lerJson(texto);
        if (!d || typeof d !== 'object') {
          if (paginas.length === 1) throw new Error('o site não devolveu a busca (sessão encerrada?): entre no Banco de Resultados nesta aba e rode de novo');
          break; // vira "página da busca não veio em JSON" nos avisos
        }
        if (!String(texto).includes('id_doc') || pagina >= (Number(d.total_pages) || 1)) break;
      }
    }
    const escolhidos = escolherLaudos(pacs, paginas);
    const linhas = [];
    const lidos = [];
    for (let i = 0; i < escolhidos.docs.length; i++) {
      const d = escolhidos.docs[i];
      progresso('lendo laudo ' + (i + 1) + ' de ' + escolhidos.docs.length);
      const k = d.id_doc + '|' + d.inclusao;
      let texto = deps.cache ? deps.cache.get(k) : undefined;
      let erro = '';
      if (texto === undefined) {
        texto = '';
        const bytes = base64ParaBytes(await deps.post('/Lista/GetBase64/', { id_doc: /^\d+$/.test(d.id_doc) ? Number(d.id_doc) : d.id_doc }));
        if (!bytes) erro = 'o site não devolveu o PDF';
        else {
          try {
            texto = await textoDoPdf(deps.pdfjs, bytes);
            if (deps.cache) deps.cache.set(k, texto);
          } catch (e) { erro = 'leitor de PDF: ' + (e && e.message ? e.message : String(e)); }
        }
        if (deps.pausaMs) await esperar(deps.pausaMs);
      }
      const r = LEITOR.paraBanco(d, texto, erro, agora);
      linhas.push(...r.valores);
      lidos.push(r.laudo);
    }
    // referência como o nó "Montar resposta": pedida, ou o fim do dia "ate" no passado, ou agora
    let ref = agora;
    if (pedido && pedido.referencia && !isNaN(Date.parse(pedido.referencia))) ref = new Date(pedido.referencia).toISOString();
    else if (pacs.length && pacs[0].ate < hoje) ref = new Date(pacs[0].ate + 'T23:59:59-03:00').toISOString();
    const painel = PAINEL.montarPainel({ pacientes: pacs, documentos: escolhidos, linhas, lidos, agora, ref });
    for (const p of painel.pacientes) {
      p.valores = valoresDaFicha(linhas, p.nome, ref);
      p.pendentes_da_internacao = pendentesDaInternacao(escolhidos.docs, p.nome, ref);
    }
    return painel;
  }

  // JSON enxuto que o "plantao serie-72h" lê (série de 72 h da ficha)
  function jsonDaFicha(painel) {
    painel = painel || api.ultima;
    if (!painel) return '';
    return JSON.stringify({ gerado_em: painel.gerado_em, referencia: painel.referencia, pacientes: painel.pacientes.map((p) => ({ leito: p.leito, nome: p.nome, desde: p.desde, laboratorio: p.laboratorio, avisos: p.avisos, valores: p.valores || [] })) });
  }

  // painel inteiro, que o "plantao planilha-exames" lê: PlantaoExames.mostrarPainel(PlantaoExames.jsonDaPlanilha())
  function jsonDaPlanilha(painel) {
    painel = painel || api.ultima;
    return painel ? JSON.stringify(painel) : '';
  }

  // "HB, HT, UR 27/11 00:14 => 29/11 00:09 | CAI 29/11 05:40": coleta de cada sigla que está nas linhas
  function coletasUsadas(p) {
    const txt = ' ' + p.laboratorio.join(' ') + ' ';
    const grupos = new Map();
    for (const [k, c] of Object.entries(p.coletas || {})) {
      if (!new RegExp('[ |/(]' + k.replace(/[-]/g, '\\-') + '[: ]').test(txt)) continue;
      const quando = (c.anterior ? c.anterior + ' => ' : '') + c.atual;
      if (!grupos.has(quando)) grupos.set(quando, []);
      grupos.get(quando).push(k);
    }
    return [...grupos].map(([quando, ks]) => ks.join(', ') + ' ' + quando).join(' | ');
  }

  function textoDoPainel(painel) {
    const L = ['EXAMES DO BANCO DE RESULTADOS — referência ' + PAINEL.dataBr(painel.referencia) + ' — atual = coleta nas ' + painel.janela_atual_h
      + ' h antes; âncora = data da coleta', 'Laudos no site: ' + painel.laudos_no_site + ' | lidos agora: ' + painel.laudos_lidos_agora];
    if (painel.avisos.length) L.push('Avisos gerais: ' + painel.avisos.join(' | '));
    for (const p of painel.pacientes) {
      L.push('', 'LEITO ' + (p.leito || '?') + ' — ' + p.nome + ' — desde ' + p.desde.split('-').reverse().join('/'));
      if (p.laboratorio.length) L.push(...p.laboratorio);
      else L.push('(sem coleta nas ' + painel.janela_atual_h + ' h)');
      const col = coletasUsadas(p);
      if (col) L.push('Coletas: ' + col);
      if (p.culturas.length) L.push('Culturas: ' + p.culturas.map((c) => c.coleta + ' ' + c.exame + ': ' + c.resultado).join(' || '));
      if (p.pendentes.length) L.push('Pendentes: ' + p.pendentes.map((x) => x.coleta + ' ' + x.exames.join(', ')).join(' || '));
      L.push('Avisos: ' + (p.avisos.length ? p.avisos.join(' | ') : 'nenhum'));
    }
    L.push('', 'JSON para o plantao serie-72h (série de 72 h da ficha):', jsonDaFicha(painel));
    return L.join('\n');
  }

  // ---- só no navegador ----
  const CDN_PDFJS = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@' + PDFJS_VERSAO + '/build/';
  let baseScript = '';
  try { const s = raiz.document && raiz.document.currentScript; if (s && s.src) baseScript = s.src.replace(/[^/]*$/, ''); } catch (e) { /* sem DOM */ }

  function carregarScript(src) {
    return new Promise((ok, erro) => {
      const s = raiz.document.createElement('script');
      s.src = src;
      s.onload = ok;
      s.onerror = () => erro(new Error('não carregou ' + src));
      raiz.document.head.appendChild(s);
    });
  }

  // o leitor e o painel do repositório (mesma versão deste arquivo) e o pdf.js da versão do n8n
  async function carregarDependencias(base) {
    if (typeof raiz.paraBanco !== 'function') await carregarScript(base + 'ler_laudo.js');
    if (typeof raiz.montarPainel !== 'function') await carregarScript(base + 'montar_painel.js');
    if (!raiz.__pdfjsPlantao) {
      const pdfjs = await import(CDN_PDFJS + 'pdf.min.mjs');
      pdfjs.GlobalWorkerOptions.workerSrc = CDN_PDFJS + 'pdf.worker.min.mjs';
      raiz.__pdfjsPlantao = pdfjs;
    }
    return raiz.__pdfjsPlantao;
  }

  async function postSite(url, corpo) {
    const r = await fetch(url, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' }, body: JSON.stringify(corpo) });
    return r.text();
  }

  // painel fixo na página: o Dr. vê o resultado e o Claude lê com get_page_text (o javascript_exec devolve pouco)
  function mostrarPainel(texto) {
    const doc = raiz.document;
    let el = doc.getElementById('plantao-exames');
    if (!el) {
      el = doc.createElement('article');
      el.id = 'plantao-exames';
      el.setAttribute('style', 'position:fixed;right:8px;bottom:8px;z-index:2147483000;width:min(760px,62vw);max-height:72vh;overflow:auto;'
        + 'background:#fff;color:#111;border:2px solid #17283A;border-radius:8px;padding:8px 12px;font:12px/1.45 ui-monospace,Menlo,Consolas,monospace;'
        + 'box-shadow:0 6px 24px rgba(0,0,0,.3)');
      const barra = doc.createElement('div');
      barra.setAttribute('style', 'display:flex;gap:8px;justify-content:flex-end;margin-bottom:6px');
      const botao = (rotulo, acao) => { const b = doc.createElement('button'); b.type = 'button'; b.textContent = rotulo; b.onclick = acao; barra.appendChild(b); };
      const pre = doc.createElement('pre');
      pre.id = 'plantao-exames-texto';
      pre.setAttribute('style', 'white-space:pre-wrap;margin:0;font:inherit');
      botao('Copiar', () => { if (raiz.navigator.clipboard) raiz.navigator.clipboard.writeText(pre.textContent); });
      botao('Fechar', () => { el.hidden = true; });
      el.append(barra, pre);
      doc.body.appendChild(el);
    }
    el.querySelector('#plantao-exames-texto').textContent = texto;
    el.hidden = false;
  }

  // o que a skill chama: devolve 1 linha curta (o javascript_exec corta em ~1.000 caracteres); o resto vai no painel
  async function buscarExamesDosPacientes(pedido, opcoes) {
    try {
      if (!/(^|\.)resultados\.com\.br$/i.test(raiz.location.hostname)) throw new Error('abra o Banco de Resultados (www.resultados.com.br) nesta aba');
      mostrarPainel('Exames: carregando o leitor…');
      const pdfjs = await carregarDependencias((opcoes && opcoes.base) || api.base);
      const painel = await lerExamesDosPacientes(pedido, { post: postSite, pdfjs, cache: api.cache, pausaMs: 150, aoProgresso: (t) => mostrarPainel('Exames: ' + t + '…') });
      api.ultima = painel;
      mostrarPainel(textoDoPainel(painel));
      const avisos = painel.avisos.length + painel.pacientes.reduce((s, p) => s + p.avisos.length, 0);
      return 'ok: ' + painel.pacientes.length + ' leito(s), ' + painel.laudos_lidos_agora + ' laudo(s) lido(s), ' + avisos + ' aviso(s). Ler o painel com get_page_text.';
    } catch (e) {
      const msg = 'ERRO: ' + (e && e.message ? e.message : String(e));
      try { mostrarPainel(msg); } catch (_) { /* sem DOM */ }
      return msg;
    }
  }

  // rodar, json e mostrar: nomes antigos. A skill do repositório usa os novos; a exames-navegador antiga ainda chama rodar
  const anterior = raiz.PlantaoExames;
  const api = {
    PDFJS_VERSAO, lerPedido, escolherLaudos, textoDaPagina, textoDoPdf, base64ParaBytes, siglaDaFicha, valoresDaFicha, lerExamesDosPacientes,
    jsonDaFicha, jsonDaPlanilha, textoDoPainel, buscarExamesDosPacientes, mostrarPainel,
    rodar: buscarExamesDosPacientes, json: jsonDaFicha, mostrar: mostrarPainel,
    base: baseScript || (anterior && anterior.base) || '', cache: (anterior && anterior.cache) || new Map(), ultima: null,
  };
  if (noNode) module.exports = api;
  else raiz.PlantaoExames = api;
})(typeof window !== 'undefined' ? window : globalThis);
