// Teste da página de extração (extracao-web): leituras simuladas → bloco e JSON do plantão.
// Uso: node tests/pagina/teste_pagina.js <pagina.html> [textos.json]  → imprime, em JSON, {<cenário>: {beds, json}}, as
// tabelas da página (limiares, dicionário do balanço, história do suporte) e, em `suporte`, o que a página diz de cada
// texto de suporte de O2: os da lista tests/fixtures/suporte-casos.json e os do arquivo passado.
// O teste em Python (tests/test_pagina.py) roda o motor sobre o JSON e compara com o bloco da página.
const { chromium } = require("playwright");
const path = require("path");

const ident = { leito: "7", nome: "PACIENTE FICTICIO DE TESTE", idade: "68", sexo: "M", unidade: "UTI ADULTO 2" };
const horas = ["7", "9", "11", "13", "15", "17", "19", "21", "23", "1", "3", "5"];
const sv = Object.assign({}, ident, {
  data_folha: "31/12/2025", pendencias: [],
  afericoes: horas.map((h, i) => ({
    hora: h, t: ["37,9", "38,2", "37,6", "37,1", "36,8", "36,6", "36,5", "36,7", "36,9", "36,6", "36,4", "36,5"][i],
    fr: String(22 - (i % 4)), fc: String(96 + i), pa: [{ pas: String(130 - 4 * i), pad: String(70 - i), pam: String(90 - i) }],
    dx: { "7": "212", "13": "65", "19": "154" }[h] || null, spo2: h === "23" ? "?" : (h === "3" ? "90" : "94"), suporte: "2L",
  })),
});
const bal = Object.assign({}, ident, {
  data_folha: "31/12/2025", pendencias: [], dieta: "SNE", evacuacao: "1x (++, pastosa)",
  balanco: [
    { coluna: "SNE", rotulo: null, celulas: horas.map((h) => ({ hora: h, ml: "50" })) },
    { coluna: "Endovenoso", rotulo: "NORA", celulas: horas.map((h) => ({ hora: h, ml: "3" })) },
    { coluna: "Dil.", rotulo: null, celulas: [{ hora: "10", ml: "100" }, { hora: "16", ml: "1.000" }] },
    { coluna: "Diurese", rotulo: null, celulas: horas.map((h) => ({ hora: h, ml: h === "3" ? "?" : "60" })) },
    { coluna: "Dreno/SVD", rotulo: "penrose", celulas: [{ hora: "7", ml: "20" }] },
  ],
  rodape: { ganhos_24h: "1.836", perdas_24h: "680", diurese_24h: "660", bh_24h: "+ 1.156" },
});
const rx = Object.assign({}, ident, {
  data_folha: "01/01/2026", pendencias: [], hd: "PAC grave", alergias: "Dipirona", dieta_prescrita: "Enteral 50 ml/h",
  itens: [{ texto: "Tazocin — 4,5 g — EV — 6/6 h", bloco: "Infeccioso e Respiratório", revisar_ocr: true }],
  suspensos: [], procedimentos: [], recomendacoes: [], safety: "Nenhum risco imediato detectado com base nos dados fornecidos.",
});

const labs = Object.assign({}, ident, {
  data_folha: null, pendencias: [],
  exames: [
    { nome: "HB", unidade: "g/dL", serie: [{ data: "31/12", valor: "11.20" }, { data: "01/01", valor: "10,8" }] },
    { nome: "PLAQ", unidade: null, serie: [{ data: "01/01", valor: "180000" }, { data: "31/12", valor: "210.000" }] },
    { nome: "LEUCO", unidade: null, serie: [{ data: "31/12", valor: "16.200" }, { data: "01/01", valor: "18.400" }] },
    { nome: "SEG", unidade: "%", serie: [{ data: "01/01", valor: "82%" }] },
    { nome: "BAST", unidade: "%", serie: [{ data: "01/01", valor: "6,0" }] },
    // fora da ordem e sem o ano: 31/12 vem antes de 01/01
    { nome: "UR", unidade: "mg/dl", serie: [{ data: "01/01", valor: "72" }, { data: "31/12", valor: "58" }] },
    { nome: "CR", unidade: null, serie: [{ data: "31/12", valor: "1,30" }, { data: "01/01", valor: "1,7" }] },
    { nome: "NA", unidade: "mEq/L", serie: [{ data: "31/12", valor: "136" }, { data: "01/01", valor: "138,0" }] },
    { nome: "K", unidade: null, serie: [{ data: "01/01", valor: "4,8" }] },
    { nome: "PCR", unidade: null, serie: [{ data: "31/12", valor: "210" }, { data: "01/01", valor: "180" }] },
    { nome: "LACTATO", unidade: null, serie: [{ data: "01/01", valor: "2,4" }] },
  ],
  gasometrias: [
    { tipo: null, coleta: "01/01/2026 5:40", ph: "7.31", pco2: "34", po2: "78", hco3: "17", be: "-8", sato2: "94%", lactato: "3,1" },
    { tipo: "venosa", coleta: "31/12 22h10", ph: "7,29", pco2: "48", po2: "38", hco3: "20", be: null, sato2: "?", lactato: null },
    { tipo: null, coleta: "01/01", ph: "7,30", pco2: "44", po2: "41", hco3: null, be: null, sato2: null, lactato: null },
    { tipo: null, coleta: "01/01 11:00", ph: "7,33", pco2: "40", po2: null, hco3: null, be: null, sato2: null, lactato: null },
  ],
});

// LEUCO e diferencial escritos de jeitos diferentes: [data, valor] de cada coleta
const leuco = (l, seg, bast) => [pagina("labs", Object.assign({}, labs, { gasometrias: [], exames: [["LEUCO", l], ["SEG", seg], ["BAST", bast]]
  .map(([nome, serie]) => ({ nome, unidade: null, serie: serie.map(([data, valor]) => ({ data, valor })) })) }))];

// gasometrias que só mudam no texto da coleta; o pH distingue uma da outra
const coletas = (...textos) => [pagina("labs", Object.assign({}, labs, { exames: [], gasometrias: textos.map((coleta, i) => (
  { tipo: "arterial", coleta, ph: `7,3${i}`, pco2: null, po2: null, hco3: null, be: null, sato2: null, lactato: null })) }))];

const pagina = (tipo, paciente) => ({ label: tipo, status: "ok", data: { tipo, pacientes: [paciente] } });
const afericao = (hora, resto) => Object.assign({ hora, t: "36,5", fr: "18", fc: "88", pa: [{ pas: "120", pad: "70", pam: "87" }], dx: null, spo2: "96", suporte: null }, resto);
const svCom = (afericoes) => pagina("sv", Object.assign({}, sv, { afericoes }));
const balCom = (balanco, resto) => pagina("balanco", Object.assign({}, bal, { balanco, rodape: {}, dieta: "VO", evacuacao: null }, resto));
const cel = (hs, ml) => hs.map((hora) => ({ hora, ml }));
const ate19 = horas.slice(0, 7);
const base = [pagina("sv", sv), pagina("balanco", bal), pagina("prescricao", rx)];

const semHora = [svCom([afericao("7", { pa: [{ pas: "120", pad: "70", pam: "80" }] })]
  .concat(["40", "41", "42"].map((pam) => afericao("?", { pa: [{ pas: "120", pad: "70", pam }] }))))];

// cada cenário: [páginas lidas, janela marcada]
const CENARIOS = {
  completo: [base, "24"],
  noturno: [base, "n"],
  laboratorio: [base.concat([pagina("labs", labs)]), "24"],
  folha_parcial: [[
    svCom(ate19.map((h, i) => afericao(h, { suporte: i < 3 ? "cateter O2 2 L/min" : "CNAF 50 L/min FiO2 40%" }))),
    balCom([{ coluna: "VO", rotulo: null, celulas: cel(ate19.slice(0, 6), "100") }, { coluna: "Diurese", rotulo: null, celulas: cel(ate19.slice(0, 6), "80") }]),
  ], "24"],
  suporte_ilegivel_no_meio: [[svCom(["cateter O2 2 L/min", "?", "Cateter O2 2 L/min"].map((suporte, i) => afericao(horas[i], { suporte })))], "24"],
  suporte_ilegivel_e_troca: [[svCom(["AA", "?", "cateter O2 2 L/min"].map((suporte, i) => afericao(horas[i], { suporte })))], "24"],
  coleta_lida: [coletas("01/01 5h", "01/01 06h", "07:40 01/01", "8h 01/01", "9h40 01/01/2026", "01-01 10:40", "01/01/2026 às 11h40min", "12:40, 01-01-26"), "24"],
  coleta_incompleta: [coletas("01/01 5h4", "01/01 25:00", "05:40", "2026-01-01", "manhã", null), "24"],
  so_balanco: [[
    balCom([
      { coluna: "VO", rotulo: null, celulas: cel(horas, "50") },
      { coluna: "outra (perda)", rotulo: "fezes", celulas: cel(["9"], "150") },
      { coluna: "outra (perda)", rotulo: "xyz", celulas: cel(["9"], "70") },
      { coluna: "Diurese", rotulo: null, celulas: cel(horas, "60,5").concat(cel(["?"], "100")) },
      { coluna: "Resíduo Gástrico", rotulo: null, celulas: cel(["9"], "50") },
    ]),
  ], "24"],
  so_vitais: [[
    svCom([
      afericao("7h", { t: "37", pa: [{ pas: "88.0", pad: "?", pam: "60" }], dx: "?", spo2: "?", suporte: "PCV PEEP 8 FiO2 40%" }),
      afericao("9:30", { t: "38.2", pa: [{ pas: "110", pad: "?", pam: "70" }], dx: "250", spo2: "?", suporte: "PCV PEEP 8 FiO2 40%" }),
      afericao("?", { t: "39,9", pa: [{ pas: "60", pad: "?", pam: "40" }], spo2: null }),
    ].concat(horas.slice(2).map((h) => afericao(h, { pa: [{ pas: "120", pad: "?", pam: "80" }], spo2: "?", suporte: "PCV PEEP 8 FiO2 40%" })))),
    pagina("prescricao", rx),
  ], "24"],
  sem_hora: [semHora, "24"],
  sem_hora_recorte: [semHora, "d"],
  sem_hora_fc_spo2_dx: [[svCom([afericao("7", { fc: "110", spo2: "90", suporte: "2L", dx: "260", pa: [{ pas: "120", pad: "70", pam: "80" }] })]
    .concat([1, 2].map(() => afericao("?", { fc: "120", spo2: "88", suporte: "2L", dx: "300", pa: [{ pas: "90", pad: "50", pam: "60" }] }))))], "24"],
  dif_sem_data: [leuco([["01/01", "18400"]], [[null, "82"]], [[null, "6"]]), "24"],
  dif_ano_so_no_leuco: [leuco([["01/01/2026", "18400"]], [["01/01", "82"]], [["01/01", "6"]]), "24"],
  dif_hora_so_no_leuco: [leuco([["01/01/2026 05:40", "18400"]], [["01/01", "82"]], [["01/01 5h40", "6"]]), "24"],
  dif_outra_coleta: [leuco([["31/12", "16200"], ["01/01", "18400"]], [["31/12", "80"], [null, "82"]], [["31/12", "9"]]), "24"],
  dif_leuco_sem_data: [leuco([[null, "18400"]], [["01/01", "82"]], [[null, "6"]]), "24"],
  // a mesma coleta em duas páginas, com a data escrita de dois jeitos; coleta de outra hora continua na série
  lab_repetido: [[
    ["HB", [["31/12", "11,2"], ["01/01", "10,8"]]], ["HB", [["01/01/2026", "10,8"]]],
    ["PLAQ", [["01/01", "180000"], ["01/01 05:40", "180.000"], ["01/01/26 18:00", "180.000"]]],
    ["UR", [["01/01", "58"], ["01/01 05:40", "72"], ["01/01 18:00", "58"]]],
    ["PCR", [["01/01/2026 5h40", "180"], ["01/01 05:40", "180"]]],
    ["CR", [[null, "1,3"], ["01/01", "1,7"], [null, "1,3"]]],
  ].map(([nome, serie]) => pagina("labs", Object.assign({}, labs, { gasometrias: [],
    exames: [{ nome, unidade: null, serie: serie.map(([data, valor]) => ({ data, valor })) }] }))), "24"],
  gaso_entre_exames: [[["PH", null, [["01/01 05:40", "7.31"], ["01/01 18:00", "7,35"]]], ["pO2", "mmHg", [["01/01", "80"]]],
    ["pCO2", null, [[null, "34"]]], ["HCO3-", null, [["01/01", "17"]]], ["BE-ecf", null, [["01/01", "-8"]]], ["SatO2", "%", [["01/01", "94%"]]],
    ["pH da urina", null, [["01/01", "5,5"]]], ["PCR", null, [["01/01", "180"]]],
  ].map(([nome, unidade, serie]) => pagina("labs", Object.assign({}, labs, { gasometrias: [],
    exames: [{ nome, unidade, serie: serie.map(([data, valor]) => ({ data, valor })) }] }))), "24"],
  // a hora antes da data também separa e ordena as coletas da série
  lab_hora_antes_da_data: [[pagina("labs", Object.assign({}, labs, { gasometrias: [], exames: [
    { nome: "UR", unidade: null, serie: [["18:00 01/01", "58"], ["05:40 01/01", "72"], ["5h 01/01", "58"]].map(([data, valor]) => ({ data, valor })) }] }))], "24"],
  // hora de 4 dígitos sem separador; "01/01 2026" pode ser 20:26 ou o ano: só ordena
  gaso_hhmm: [coletas("01/01 1800", "01/01 0540h", "0700 01/01", "01/01/2026 1130", "01/01 2026h"), "24"],
  gaso_hhmm_duvida: [coletas("01/01 2026", "01/01 540", "01/01/2026"), "24"],
  lab_hhmm: [[pagina("labs", Object.assign({}, labs, { gasometrias: [], exames: [
    ["UR", [["01/01 1800", "58"], ["01/01 0540", "58"]]],
    ["K", [["01/01 1800", "3,0"], ["01/01 0540", "5,0"]]],
    ["CR", [["01/01 0550h", "1,7"], ["01/01 0510h", "1,3"], ["01/01 05:50", "1,7"]]],
    ["NA", [["01/01 2026", "138"], ["01/01 1800", "136"]]],
    ["PCR", [["1800 01/01", "180"], ["0540 01/01", "210"]]],
  ].map(([nome, serie]) => ({ nome, unidade: null, serie: serie.map(([data, valor]) => ({ data, valor })) })) }))], "24"],
  gaso_outros_nomes: [[pagina("labs", Object.assign({}, labs, { gasometrias: [], exames: [
    "PaO2", "PaCO2", "PvO2", "PvCO2", "SaO2", "SvO2", "Bicarbonato", "pH arterial", "pH venoso", "Excesso de base", "Excesso de bases",
    "pO₂", "pCO²", "HCO₃⁻", "Mg²⁺", "K⁺", "PCR",
  ].map((nome, i) => ({ nome, unidade: null, serie: [{ data: "01/01", valor: String(i + 1) }] })) }))], "24"],
  rotulos_ev: [[balCom([
    { coluna: "Endovenoso", rotulo: "SF", celulas: cel(horas, "10") },
    { coluna: "Endovenoso", rotulo: "NORA", celulas: cel(horas, "3") },
  ])], "24"],
  dx_ilegivel: [[svCom(horas.map((h) => afericao(h, { dx: "?", spo2: "?", suporte: "AA" })))], "24"],
};

// cada suporte da lista, na folha com e sem SpO2, e os textos com história
const CASOS = require("../fixtures/suporte-casos.json").map((c) => c.texto);
const comSuporte = (suporte, resto) => [[svCom(horas.map((h) => afericao(h, Object.assign({ suporte }, resto))))], "24"];
CASOS.forEach((texto, i) => {
  CENARIOS[`suporte_${i}`] = comSuporte(texto);
  CENARIOS[`suporte_${i}_sem_spo2`] = comSuporte(texto, { spo2: null });
});
["extubado 27/12 em cateter, reintubado", "VNI, re-IOT", "cateter 2 L/min, saiu da VM", "Cateter 2 L/min, IOT prévia"].forEach((texto, i) => {
  CENARIOS[`suporte_historia_${i}`] = comSuporte(texto);
});
CENARIOS.suporte_so_peep = comSuporte("PEEP 8 FiO2 40%");
CENARIOS.dessaturacao_em_ar_ambiente = comSuporte("Ar ambiente", { spo2: "90" });
const TEXTOS = CASOS.concat(process.argv[3] ? JSON.parse(require("fs").readFileSync(process.argv[3], "utf8")) : []);

const SEM_CHROMIUM = 77;  // código de saída só para o navegador que não abre; test_pagina.py pula o teste com ele

(async () => {
  const browser = await chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {})
    .catch((e) => { console.error(e); process.exit(SEM_CHROMIUM); });
  const page = await browser.newPage();
  await page.route(/^https?:/, (r) => r.abort());  // sem rede: fontes e pdf.js não carregam, e não precisam
  await page.goto("file://" + path.resolve(process.argv[2]), { waitUntil: "domcontentloaded" });
  const out = await page.evaluate(([cenarios, textos]) => {
    const X = window.__extracao;
    const saida = { limiares: X.LIMIARES, canon: X.CANON, historia: X.SUP_HISTORIA.source, pressao: X.SUP_PRESSAO.source,
      plano: X.SUP_PLANO && X.SUP_PLANO.source,
      suporte: textos.map((t) => [X.supEhVM(t), X.supLinhaPropria(t)]) };
    for (const [nome, [paginas, janela]] of Object.entries(cenarios)) {
      X.S.pages = paginas.map((p, i) => Object.assign({ id: i + 1 }, p));
      document.querySelector(`input[name="jan"][value="${janela}"]`).checked = true;
      const R = X.assemble();
      saida[nome] = { beds: R.beds.map((b) => ({ titulo: b.titulo, texto: b.texto, pend: b.pend, flags: b.flags })), json: X.jsonOrdenado(X.plantaoJSON(R)) };
    }
    return saida;
  }, [CENARIOS, TEXTOS]);
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
