'use strict';
/*
 * montar_resposta.js — a partir das linhas do banco (tabela exames_valores do n8n), monta por paciente:
 *   - laboratorio: seção "Laboratório:" no formato do docs/BRIEFING.md (anterior => atual; eletrólitos só o atual;
 *     uma linha por gasometria, com o tipo, a data e a hora da coleta);
 *   - coletas: data/hora da coleta de cada valor usado nessas linhas (âncora = coleta, nunca a liberação);
 *   - culturas, pendentes, avisos e exames (série completa de cada exame da internação, com a data da coleta).
 * Mesmo código no nó "Montar resposta" do fluxo "Exames - Banco de Resultados" e nos testes.
 */

const UNIDADE_BRIEFING = { HB: 'g/dl', HT: '%', PLAQ: '/mm3', LEUCO: '/mm3', UR: 'mg/dl', CR: 'mg/dl' };
const RE_GRUPO_CULTURA = /CULTURA|SWAB|URINA C\/|ANTIBIOGRAMA|INIBIT|DIFFICILE/i;
const GASO = ['pH', 'pCO2', 'pO2', 'HCO3', 'BE', 'SatO2', 'Lactato'];
const PO2_ARTERIAL = 60; // mmHg: acima disso, a gasometria sem o tipo no título do laudo é arterial
const OUTROS = ['PCR', 'Troponina', 'D-dímero', 'INR', 'TTPA', 'Lactato']; // Lactato aqui é o sérico, fora da gasometria
// exame que o leitor deixa sem sigla, pela chave do nome (grupo|exame, chaveTexto). O TTPA vem com dois nomes:
// um exame só, uma série pela hora da coleta
const SIGLA_NOME = {
  'TEMPODETROMBOPLASTINAPARCIAL|TEMPODETROMBOPLASTINAPARCIALATIVADO': 'TTPA',
  'TEMPODETROMBOPLASTINAPARCIAL|PARCIALATIVADO': 'TTPA',
};
const JANELA_H = 36; // "atual" = colhido nas 36 h antes do pedido (cobre a coleta da madrugada nos dois turnos)
const PENDENTE_DIAS = 7; // pendência mais velha que isso vira só contagem nos avisos

// "dd/mm hh:mm" em Brasília
function dataBr(t) {
  const d = new Date(Date.parse(t) - 3 * 3600e3).toISOString();
  return d.slice(8, 10) + '/' + d.slice(5, 7) + ' ' + d.slice(11, 16);
}

function chaveTexto(s) {
  return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase().replace(/[^A-Z0-9]/g, '');
}

const daMaquina = (r) => /máquina/.test(String(r.obs || ''));
// "dd/mm hh:mm" da coleta; laudo sem hora e pedido também sem ela (o leitor deixa 00:00): "dd/mm ?"
const quandoColeta = (r) => (/laudo sem hora/.test(String(r.obs || '')) ? dataBr(r.coleta).replace(/ 00:00$/, ' ?') : dataBr(r.coleta));
const daGaso = (r) => chaveTexto(r.grupo).startsWith('GASOMETRIA');
// "#2", "#3"...: mesmo exame repetido no mesmo laudo, grupo e coleta (paraBanco, em ler_laudo.js)
const sufixo = (r) => (String(r.chave || '').match(/#\d+$/) || [''])[0];
const porNome = (r) => SIGLA_NOME[chaveTexto(r.grupo) + '|' + chaveTexto(r.exame)] || '';
const siglaDe = (r) => r.sigla || porNome(r);
const chaveSerie = (r) => (porNome(r) || chaveTexto(r.grupo) + '|' + chaveTexto(r.exame) + sufixo(r)) + (daMaquina(r) ? '|MAQ' : '');
// sem zero à direita (docs/BRIEFING.md, "8. Laboratório"): 61,70 => 61,7; 97,00 => 97
const semZero = (v) => String(v).replace(/^(-?\d[\d.]*),(\d*?)0+$/, (m, i, d) => (d ? i + ',' + d : i));
const isoTxt = (v) => {
  const d = v instanceof Date ? v : new Date(String(v || ''));
  return isNaN(d) ? String(v || '') : d.toISOString();
};

// gasometrias sem hora, no mesmo dia e com o mesmo título, em laudos diferentes: valor divergente é outra gasometria
// (outroLaudo = '|id_doc', que entra nas chaves); valores iguais são o laudo reemitido
function separarGasoSemHora(linhas) {
  const dias = new Map(); // coleta + título -> {id_doc: linhas do laudo}
  for (const r of linhas) {
    if (!daGaso(r) || !quandoColeta(r).endsWith('?')) continue;
    const k = r.coleta + '|' + chaveTexto(r.grupo);
    if (!dias.has(k)) dias.set(k, new Map());
    const laudos = dias.get(k);
    laudos.set(r.id_doc, (laudos.get(r.id_doc) || []).concat(r));
  }
  for (const laudos of dias.values()) {
    const distintas = []; // {marca, valores: {analito: valor}}
    for (const [id, rs] of laudos) {
      let g = distintas.find((x) => rs.every((r) => (x.valores.get(chaveSerie(r)) || r.valor) === r.valor));
      if (!g) distintas.push(g = { marca: distintas.length ? '|' + id : '', valores: new Map() });
      for (const r of rs) {
        g.valores.set(chaveSerie(r), r.valor);
        r.outroLaudo = g.marca;
      }
    }
  }
}

// um valor por (exame, coleta): laudo reemitido repete o mesmo valor; fica o de liberação mais recente
function semRepetir(linhas, chaveDe) {
  const m = new Map();
  for (const r of linhas) {
    const k = chaveDe(r) + '|' + r.coleta + (r.outroLaudo || '');
    const v = m.get(k);
    if (!v || String(r.liberado || '') > String(v.liberado || '')) m.set(k, r);
  }
  return [...m.values()].sort((a, b) => Date.parse(a.coleta) - Date.parse(b.coleta) || String(a.chave).localeCompare(String(b.chave)));
}

// {sigla: [linhas em ordem de coleta]}
function porSigla(linhas) {
  const S = {};
  for (const r of semRepetir(linhas, siglaDe)) (S[siglaDe(r)] = S[siglaDe(r)] || []).push(r);
  return S;
}

// {tipo, aviso} da gasometria: o título do laudo decide; sem ele, a pO2; sem pO2, a linha sai sem o tipo
function tipoGaso(titulo, pO2, quando) {
  const t = chaveTexto(titulo);
  const arterial = t.includes('ARTERIAL');
  if (arterial !== t.includes('VENOS')) return { tipo: arterial ? 'arterial' : 'venosa' };
  const n = parseFloat(String(pO2 || '').replace(/[<>=\s]/g, '').replace(',', '.'));
  if (isNaN(n)) return { tipo: '', aviso: 'gasometria de ' + quando + ' sem pO2 e sem o tipo no título do laudo: a linha sai sem "arterial" ou "venosa", ler no laudo' };
  if (n > PO2_ARTERIAL) return { tipo: 'arterial' };
  return { tipo: 'venosa', aviso: 'gasometria de ' + quando + ' sem o tipo no título do laudo e com pO2 ' + pO2 + ' (até ' + PO2_ARTERIAL + ' mmHg): saiu como venosa, conferir' };
}

// uma linha por gasometria (coleta + título do laudo) colhida a partir de janelaIni (ms), da mais velha para a mais nova.
// O mesmo título repetido na coleta só é outra gasometria quando o pH também se repete; sem pH, é analito repetido no bloco
function gasometrias(linhas, janelaIni) {
  const tituloDe = (r) => chaveTexto(r.grupo) + (r.outroLaudo || '');
  const chaveGaso = (r) => tituloDe(r) + sufixo(r);
  const numero = (r) => Number(sufixo(r).slice(1)) || 1;
  const meus = semRepetir(linhas.filter((x) => Date.parse(x.coleta) >= janelaIni), (x) => siglaDe(x) + '|' + chaveGaso(x))
    .sort((a, b) => Date.parse(a.coleta) - Date.parse(b.coleta) || chaveTexto(a.grupo).localeCompare(chaveTexto(b.grupo)) || numero(a) - numero(b));
  const comPH = new Set(meus.filter((r) => siglaDe(r) === 'pH').map((r) => r.coleta + '|' + chaveGaso(r)));
  const grupos = new Map();
  const out = { linhas: [], avisos: [] };
  for (const r of meus) {
    const propria = r.coleta + '|' + chaveGaso(r);
    const k = comPH.has(propria) ? propria : r.coleta + '|' + tituloDe(r);
    if (!grupos.has(k)) grupos.set(k, { titulo: r.grupo, quando: quandoColeta(r), valores: {} }); // data e hora da coleta no rótulo, sempre
    const { quando, valores } = grupos.get(k);
    const s = siglaDe(r);
    if (!(s in valores)) valores[s] = r.valor;
    else if (valores[s] !== r.valor) out.avisos.push('gasometria de ' + quando + ': ' + s + ' aparece com ' + valores[s] + ' e ' + r.valor + ' no laudo, ficou o primeiro');
  }
  for (const g of grupos.values()) {
    const semHora = 'gasometria sem a hora da coleta no laudo: o rótulo sai "(' + g.quando + ')", ler no PDF';
    if (g.quando.endsWith('?') && !out.avisos.includes(semHora)) out.avisos.push(semHora);
    const { tipo, aviso } = tipoGaso(g.titulo, g.valores.pO2, g.quando);
    if (aviso) out.avisos.push(aviso);
    out.linhas.push('Gaso ' + (tipo ? tipo + ' ' : '') + '(' + g.quando + '): '
      + GASO.filter((k) => k in g.valores).map((k) => k + ' ' + g.valores[k]).join(' / '));
  }
  return out;
}

// mesmo desenho do montar() de gerador/motor/labs.py; S sem os valores da gasometria, que já vem em linhas (gaso)
// "atual" só se colhido a partir de janelaIni (ms); valor mais velho fica fora das linhas (continua em exames)
function laboratorio(S, janelaIni, gaso) {
  const ult = (k) => {
    const s = S[k] || [];
    const u = s[s.length - 1];
    return u && Date.parse(u.coleta) >= (janelaIni || 0) ? u : null;
  };
  const ant = (k) => (ult(k) && S[k].length > 1 ? S[k][S[k].length - 2] : null);
  const serie = (k) => {
    const u = ult(k);
    if (!u) return null;
    const a = ant(k);
    return k + ': ' + (a ? a.valor + ' => ' : '') + u.valor + (UNIDADE_BRIEFING[k] ? ' ' + UNIDADE_BRIEFING[k] : '');
  };
  const atual = (k) => (ult(k) ? k + ': ' + ult(k).valor : null);
  const linhas = [];
  let g = ['HB', 'HT', 'PLAQ'].map(serie).filter(Boolean);
  if (g.length) linhas.push(g.join(' | '));
  const leu = ult('LEUCO');
  if (leu) {
    const mesma = (k) => (S[k] || []).filter((r) => r.coleta === leu.coleta).pop();
    const seg = mesma('SEG');
    const bast = mesma('BAST');
    linhas.push(serie('LEUCO') + (seg && bast ? ' (seg ' + seg.valor + '% / bast ' + bast.valor + '%)' : ''));
  }
  for (const grupo of [['UR', 'CR'].map(serie), ['NA', 'K', 'MG', 'CAI', 'P'].map(atual)]) {
    g = grupo.filter(Boolean);
    if (g.length) linhas.push(g.join(' | '));
  }
  linhas.push(...(gaso || []));
  const o = OUTROS.filter((k) => ult(k)).map((k) => {
    const v = (r) => (k === 'TTPA' ? semZero(r.valor) : r.valor);
    return k + ' ' + (ant(k) ? v(ant(k)) + ' => ' : '') + v(ult(k)) + (k === 'TTPA' ? ' s' : '');
  });
  if (o.length) linhas.push('Outros: ' + o.join(' / '));
  return linhas;
}

// extras = {avisos, pendentes, ref (ISO: momento do pedido ou fim do dia "ate")}
function montarPaciente(p, linhasBrutas, extras) {
  const ex = extras || {};
  const avisos = (ex.avisos || []).slice();
  const refMs = Date.parse(ex.ref || new Date().toISOString());
  const janelaIni = refMs - JANELA_H * 3600e3;
  const linhas = linhasBrutas.map((r) => Object.assign({}, r, { coleta: isoTxt(r.coleta), liberado: r.liberado ? isoTxt(r.liberado) : null }))
    .filter((r) => Date.parse(r.coleta) <= refMs);
  separarGasoSemHora(linhas);
  const comSigla = linhas.filter((x) => siglaDe(x) && !daMaquina(x));
  const S = porSigla(comSigla.filter((x) => !daGaso(x)));
  const G = porSigla(comSigla.filter(daGaso));
  const gaso = gasometrias(comSigla.filter(daGaso), janelaIni);
  avisos.push(...gaso.avisos);
  const coletas = {};
  for (const k of new Set(Object.keys(S).concat(Object.keys(G)))) {
    // o lactato existe nos dois: vale o sérico quando ele está na janela (linha Outros); senão, o da gasometria
    const doSoro = S[k] && (!G[k] || Date.parse(S[k][S[k].length - 1].coleta) >= janelaIni);
    const s = doSoro ? S[k] : G[k];
    coletas[k] = { atual: quandoColeta(s[s.length - 1]), anterior: s.length > 1 ? quandoColeta(s[s.length - 2]) : null };
  }
  const todas = semRepetir(linhas, chaveSerie);
  const series = new Map();
  const cult = new Map();
  for (const r of todas) {
    if (RE_GRUPO_CULTURA.test(r.grupo)) {
      const k = r.coleta + '|' + r.grupo;
      if (!cult.has(k)) cult.set(k, { coleta: dataBr(r.coleta), liberado: r.liberado ? dataBr(r.liberado) : null, exame: r.grupo, itens: [] });
      cult.get(k).itens.push(r);
      continue;
    }
    const k = chaveSerie(r);
    if (!series.has(k)) {
      const nome = porNome(r) ? porNome(r) + ' (' + r.grupo + ')' : chaveTexto(r.grupo) === chaveTexto(r.exame) ? r.exame : r.exame + ' (' + r.grupo + ')';
      series.set(k, { nome: nome + (daMaquina(r) ? ' [máquina]' : ''), sigla: daMaquina(r) ? '' : siglaDe(r), unidade: '', referencia: '', serie: [] });
    }
    const s = series.get(k);
    s.serie.push(r.valor + ' (' + dataBr(r.coleta) + ')');
    s.unidade = r.unidade || s.unidade;
    s.referencia = r.referencia || s.referencia;
  }
  const culturas = [...cult.values()].map((c) => {
    let resultado;
    if (/^ANTIBIOGRAMA/i.test(c.exame) && c.itens.every((r) => /^[SIR]$/.test(r.valor))) {
      const por = { S: [], I: [], R: [] };
      for (const r of c.itens) por[r.valor].push(r.exame);
      resultado = ['S', 'I', 'R'].filter((k) => por[k].length).map((k) => k + ': ' + por[k].join(', ')).join(' | ');
    } else {
      resultado = c.itens.map((r) => (chaveTexto(r.exame) === chaveTexto(c.exame) ? '' : r.exame + ': ') + r.valor
        + (r.unidade ? ' ' + r.unidade : '') + (r.obs ? ' (' + r.obs + ')' : '')).join(' | ');
    }
    return { coleta: c.coleta, liberado: c.liberado, exame: c.exame, resultado: resultado.slice(0, 1200) };
  });
  if (!linhas.length) avisos.push('nenhum valor de laboratório desde ' + String(p.desde).split('-').reverse().join('/'));
  else {
    const ultima = linhas.reduce((m, r) => (r.coleta > m ? r.coleta : m), '');
    if (Date.parse(ultima) < janelaIni) {
      avisos.push('nenhuma coleta nas ' + JANELA_H + ' h antes de ' + dataBr(new Date(refMs).toISOString()) + ' (última: ' + dataBr(ultima)
        + '); seção Laboratório vazia, ver a série em exames');
    }
  }
  return {
    leito: p.leito, nome: p.nome, desde: p.desde, laboratorio: laboratorio(S, janelaIni, gaso.linhas), coletas, culturas,
    pendentes: ex.pendentes || [], avisos, exames: [...series.values()].map((s) => Object.assign({}, s, { serie: s.serie.join(' | ') })),
  };
}

// e = {pacientes (nó Pacientes), documentos (nó Documentos), linhas (banco), lidos (laudos lidos agora), agora, ref}
function montarResposta(e) {
  const D = e.documentos || {};
  const ref = e.ref || e.agora;
  const limitePend = Date.parse(ref) - PENDENTE_DIAS * 864e5;
  const pacientes = e.pacientes.map((p) => {
    const desdeMs = Date.parse(p.desde + 'T00:00:00-03:00');
    const meus = e.linhas.filter((r) => r.paciente === p.nome && Date.parse(isoTxt(r.coleta)) >= desdeMs);
    const resumo = (D.pacientes || []).find((x) => x.nome === p.nome) || {};
    const avisos = [];
    if (!resumo.docs) {
      avisos.push('nenhum laudo com o nome exato desde ' + p.desde.split('-').reverse().join('/')
        + (resumo.nome_parecido ? ': ' + resumo.nome_parecido + ' laudo(s) com nome parecido, conferir a grafia' : ''));
    }
    for (const l of e.lidos || []) if (l.paciente === p.nome && l.aviso) avisos.push('laudo colhido em ' + dataBr(l.coleta) + ': ' + l.aviso);
    const comPend = (D.docs || []).filter((d) => d.paciente === p.nome && d.pendentes && d.pendentes.length && Date.parse(d.coleta) <= Date.parse(ref));
    const velhos = comPend.filter((d) => Date.parse(d.coleta) < limitePend).length;
    if (velhos) avisos.push(velhos + ' pedido(s) colhido(s) há mais de ' + PENDENTE_DIAS + ' dias ainda com exame sem resultado no site');
    const pendentes = comPend.filter((d) => Date.parse(d.coleta) >= limitePend)
      .map((d) => ({ coleta: dataBr(d.coleta), exames: [...new Set(d.pendentes)] }));
    return montarPaciente(p, meus, { avisos, pendentes, ref });
  });
  const avisos = [];
  if (D.falhas) avisos.push(D.falhas + ' página(s) da busca não vieram em JSON');
  return {
    gerado_em: e.agora, referencia: ref, janela_atual_h: JANELA_H, ancora: 'data da coleta (nunca a da liberação)', laudos_no_site: (D.docs || []).length,
    laudos_lidos_agora: (e.lidos || []).length, avisos, pacientes,
  };
}

if (typeof module !== 'undefined' && module.exports) module.exports = { montarResposta, montarPaciente, laboratorio, dataBr };
