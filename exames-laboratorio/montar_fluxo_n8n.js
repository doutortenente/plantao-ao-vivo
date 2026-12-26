#!/usr/bin/env node
'use strict';
/*
 * montar_fluxo_n8n.js — gera fluxo-exames-banco-de-resultados.json (o que se importa no n8n) a partir de
 * modelo-do-fluxo-n8n.json, trocando cada marcador <<<arquivo.js>>> dos nós Code pelo conteúdo do arquivo:
 *   node exames-laboratorio/montar_fluxo_n8n.js
 * O leitor e o painel moram só nos .js; no modelo ficam os marcadores e as linhas que ligam o código ao n8n.
 */
const fs = require('node:fs');
const path = require('node:path');

const MODELO = 'modelo-do-fluxo-n8n.json';
const FLUXO_MONTADO = 'fluxo-exames-banco-de-resultados.json';
const MARCADOR = /<<<([\w.-]+\.js)>>>/g;

const lerArquivo = (nome) => fs.readFileSync(path.join(__dirname, nome), 'utf8');

function montarFluxo() {
  const fluxo = JSON.parse(lerArquivo(MODELO));
  for (const no of fluxo.nodes) {
    const codigo = no.parameters.jsCode;
    if (codigo) no.parameters.jsCode = codigo.replace(MARCADOR, (_, arquivo) => lerArquivo(arquivo).trimEnd());
  }
  return JSON.stringify(fluxo, null, 1) + '\n';
}

if (require.main === module) fs.writeFileSync(path.join(__dirname, FLUXO_MONTADO), montarFluxo());

module.exports = { montarFluxo, FLUXO_MONTADO };
