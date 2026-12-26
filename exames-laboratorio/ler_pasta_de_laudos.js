#!/usr/bin/env node
'use strict';
/*
 * ler_pasta_de_laudos.js — painel dos laudos em PDF que já estão numa pasta, sem o site:
 *   node exames-laboratorio/ler_pasta_de_laudos.js <pasta com PDFs> [--referencia ISO] > painel.json
 * O texto sai do PDF como na aba do site (textoDoPdf) e passa pelo mesmo leitor e pelo mesmo painel. O paciente vem do
 * cabeçalho do laudo; o leito, do começo do nome do arquivo ("09-..."). Sem --referencia, vale a hora de agora.
 */
const fs = require('node:fs');
const path = require('node:path');
const { parseArgs } = require('node:util');
const { lerLaudo, paraBanco, nomeChave } = require('./ler_laudo.js');
const { montarPainel } = require('./montar_painel.js');
const { textoDoPdf, valoresDaFicha } = require('./buscar_no_site.js');

const RECUSADO = 2;
const USO = 'uso: ler_pasta_de_laudos.js <pasta com PDFs> [--referencia ISO]';

function argumentos() {
  const { values, positionals } = parseArgs({ allowPositionals: true, options: { referencia: { type: 'string' }, help: { type: 'boolean' } } });
  if (values.help) return { ajuda: true };
  if (positionals.length !== 1) throw new Error(USO);
  if (values.referencia && isNaN(Date.parse(values.referencia))) throw new Error('--referencia não é data ISO: ' + values.referencia);
  return { pasta: positionals[0], ref: new Date(values.referencia || Date.now()).toISOString() };
}

function pdfsDaPasta(pasta) {
  const nomes = fs.readdirSync(pasta).filter((n) => /\.pdf$/i.test(n)).sort();
  if (!nomes.length) throw new Error('nenhum PDF em ' + pasta);
  return nomes;
}

const diaDeBrasilia = (iso) => new Date(Date.parse(iso) - 3 * 3600e3).toISOString().slice(0, 10);

async function lerPdfs(pasta, nomes, agora) {
  const pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs');
  const semAvisosNaSaida = { getDocument: (origem) => pdfjs.getDocument(Object.assign({ verbosity: pdfjs.VerbosityLevel.ERRORS }, origem)) };
  const laudos = [];
  const avisos = [];
  for (const arquivo of nomes) {
    let texto;
    try {
      texto = await textoDoPdf(semAvisosNaSaida, new Uint8Array(fs.readFileSync(path.join(pasta, arquivo))));
    } catch (e) {
      avisos.push(arquivo + ': PDF não lido: ' + e.message);
      continue;
    }
    const nome = nomeChave(lerLaudo(texto).paciente);
    if (!nome) { avisos.push(arquivo + ': sem o nome do paciente no cabeçalho: ignorado'); continue; }
    const comeco = arquivo.match(/^(\d{1,2})\s*-/);
    const leito = comeco ? comeco[1].padStart(2, '0') : '';
    const { valores, laudo } = paraBanco({ id_doc: arquivo, paciente: nome, leito }, texto, '', agora);
    laudos.push({ arquivo, nome, leito, valores, aviso: laudo.aviso });
  }
  return { laudos, avisos };
}

function painelDosLaudos(laudos, avisos, agora, ref) {
  const linhas = laudos.flatMap((l) => l.valores);
  const pacientes = [...new Set(laudos.map((l) => l.nome))].map((nome) => {
    const coletas = linhas.filter((r) => r.paciente === nome).map((r) => r.coleta).sort();
    const comLeito = laudos.find((l) => l.nome === nome && l.leito);
    return { leito: comLeito ? comLeito.leito : '', nome, desde: diaDeBrasilia(coletas[0] || ref) };
  }).sort((a, b) => a.leito.localeCompare(b.leito));
  const documentos = { docs: [], pacientes: pacientes.map((p) => ({ nome: p.nome, docs: laudos.filter((l) => l.nome === p.nome).length })) };
  const painel = montarPainel({ pacientes, documentos, linhas, lidos: [], agora, ref });
  for (const p of painel.pacientes) {
    p.valores = valoresDaFicha(linhas, p.nome, ref);
    p.avisos.push(...laudos.filter((l) => l.nome === p.nome && l.aviso).map((l) => l.arquivo + ': ' + l.aviso));
  }
  painel.laudos_lidos_agora = laudos.length;
  painel.avisos.push(...avisos);
  return painel;
}

async function principal() {
  const { ajuda, pasta, ref } = argumentos();
  if (ajuda) {
    process.stdout.write(USO + '\n');
    return;
  }
  const agora = new Date().toISOString();
  const { laudos, avisos } = await lerPdfs(pasta, pdfsDaPasta(pasta), agora);
  process.stdout.write(JSON.stringify(painelDosLaudos(laudos, avisos, agora, ref), null, 1) + '\n');
}

principal().catch((e) => {
  process.stderr.write('ERRO: ' + e.message + '\n');
  process.exitCode = RECUSADO;
});
