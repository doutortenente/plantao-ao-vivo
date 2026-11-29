'use strict';
/*
 * navegador.js — o fluxo n8n "Exames - Banco de Resultados" rodando na própria página do resultados.com.br, na aba
 * em que o Dr. já está logado (Claude in Chrome). Mesma busca, mesmo PDF, mesmo texto do PDF e o MESMO leitor
 * (ler_laudo.js) e a mesma resposta (montar_resposta.js), sem mudar uma linha deles: o que sai aqui é o que o n8n
 * devolveria. Sem senha e sem credencial: quem autentica é a sessão da aba.
 *
 * Regras copiadas dos nós do fluxo (os testes comparam com o código exportado em fluxo-exames-banco-de-resultados.json):
 *   - pedidoPacientes = nó "Pacientes" (mais `dia_uti`: admissão = D1);
 *   - documentos      = nó "Documentos" (nome exato, coleta ≥ admissão, sem repetir laudo);
 *   - parseText       = texto do nó "Extract from File" do n8n 2.46.6 (n8n-nodes-base/dist/utils/binary.js),
 *                       com o pdf.js da mesma versão (PDFJS_VERSAO).
 * Skill: skills/exames-navegador/SKILL.md.
 */
(function (raiz) {
  const PDFJS_VERSAO = '6.3.289'; // a do n8n 2.46.6 (n8n-nodes-base 2.46.6 → pdfjs-dist 6.3.289)

  const norm = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toUpperCase().replace(/[^A-Z ]/g, ' ').replace(/\s+/g, ' ').trim();

  function dataIso(s) {
    s = String(s || '').trim();
    let m = s.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (m) return m[1] + '-' + m[2] + '-' + m[3];
    m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
    if (m) return m[3] + '-' + m[2].padStart(2, '0') + '-' + m[1].padStart(2, '0');
    return null;
  }

  // "D6" hoje = admissão há 5 dias (o dia da admissão é o D1, como no motor)
  function desdeDoDia(dia, ate) {
    const n = parseInt(String(dia == null ? '' : dia).replace(/\D/g, ''), 10);
    if (!(n >= 1)) return null;
    return new Date(Date.parse(ate + 'T12:00:00Z') - (n - 1) * 864e5).toISOString().slice(0, 10);
  }

  // nó "Pacientes"; hoje = aaaa-mm-dd em Brasília
  function pedidoPacientes(corpo, hoje) {
    const b = corpo || {};
    const ate = /^\d{4}-\d{2}-\d{2}$/.test(String(b.ate || '')) ? b.ate : hoje;
    const lista = Array.isArray(b.pacientes) ? b.pacientes : (b.nome ? [b] : []);
    if (!lista.length) throw new Error('Pedido sem pacientes. Formato: {"pacientes":[{"leito":"08","nome":"NOME COMPLETO","desde":"AAAA-MM-DD"}]}');
    return lista.map((p, i) => {
      const nome = norm(p.nome);
      const desde = dataIso(p.desde || p.admissao || p.admissao_uti) || desdeDoDia(p.dia_uti, ate);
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
  function documentos(pacs, paginas) {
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
      const nomeDoc = norm(String(x.nm_doc_titulo || '').replace(/^.*?\d{6,}\s*-\s*/, ''));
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
  function parseText(textContent) {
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
        paginas.push(parseText(await pagina.getTextContent()));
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

  const api = { PDFJS_VERSAO, pedidoPacientes, documentos, parseText, textoDoPdf, base64ParaBytes, desdeDoDia };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else raiz.PlantaoExames = Object.assign(raiz.PlantaoExames || {}, api);
})(typeof window !== 'undefined' ? window : globalThis);
