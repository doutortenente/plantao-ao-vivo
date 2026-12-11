"""Exames do Banco de Resultados pelo terminal (comando `exames`), sem navegador.

Monta o pedido, chama o n8n/exames/terminal.js (mesma busca, mesmo leitor e mesma resposta do navegador.js e do
n8n) e grava na pasta do plantão o que a leitura e a ficha-cola usam:

  labs-pedido.json            quem buscar (opcional; sem ele, os leitos do plantao.json)
  labs-site.json              linhas do Laboratório e valores por leito (o JSON do painel)
  labs-site.txt               o painel para ler: linhas, coletas, culturas, pendentes e avisos de cada leito
  labs72.json, labs72.err     série de 72 h da ficha-cola por leito, e os avisos dela
  preparo/laudos-lidos.json   texto dos laudos já lidos, para não baixar de novo

Usuário e senha do site ficam no ambiente (RESULTADOS_USUARIO e RESULTADOS_SENHA): quem lê é só o terminal.js.
"""
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
from datetime import timedelta
from pathlib import Path

from plantao_ao_vivo.exames import labs_72h
from plantao_ao_vivo.motor import build_passagem as motor

RAIZ = Path(__file__).resolve().parents[3]
TERMINAL = RAIZ / "n8n" / "exames" / "terminal.js"
PEDIDO, PLANTAO = "labs-pedido.json", "plantao.json"
SITE, PAINEL, SERIE, AVISOS_DA_SERIE = "labs-site.json", "labs-site.txt", "labs72.json", "labs72.err"
LIDOS = Path("preparo") / "laudos-lidos.json"
FORMATO = '{"pacientes": [{"leito": "08", "nome": "NOME COMPLETO", "desde": "AAAA-MM-DD"}]}'
MARCA = "exames: "  # como o terminal.js começa cada linha que escreve
ESPERA_S = 1800


class Erro(Exception):
    """A busca não pode seguir. `codigo`: 2 = pedido, chave ou instalação; 5 = o site recusou ou não respondeu."""

    def __init__(self, mensagem, codigo=2):
        super().__init__(mensagem)
        self.codigo = codigo


def _json(caminho):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except ValueError as e:
        raise Erro(f"{caminho} não é um JSON legível ({e})") from None


def _palavras(nome):
    """As palavras do nome como o site compara: sem acento, só letras (o navegador.js faz igual)."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", str(nome or "")) if not unicodedata.combining(c))
    return re.sub(r"[^A-Z ]", " ", sem_acento.upper()).split()


def _desde(leito, data):
    """A admissão na UTI em AAAA-MM-DD: da admissao_uti, lida como o motor lê ("30/12" pega o ano da data do
    plantão), ou, sem ela, do dia de UTI ("D6 UTI" no plantão de 10/01/2030 = 05/01/2030: a admissão é o D1)."""
    admissao = motor._data(leito.get("admissao_uti"), data)
    if admissao and (not data or admissao <= data):
        return admissao.isoformat()
    n = re.search(r"\d+", str(leito.get("dia_uti") or ""))
    if data and n and int(n.group()) >= 1:
        return (data - timedelta(days=int(n.group()) - 1)).isoformat()
    return None


def pedido_da_pasta(pasta):
    """O pedido da busca: (pedido, avisos, de onde veio).

    Vale o labs-pedido.json da pasta, no formato da skill exames-navegador. Sem ele, um item por leito do
    plantao.json (nome e admissão na UTI; sem a admissão, o dia de UTI contado da data do plantão). Leito sem
    nome completo ou sem admissão fica de fora e vira aviso. Sem nenhum dos dois arquivos, para: paciente não se chuta."""
    pasta = Path(pasta)
    if (pasta / PEDIDO).exists():
        return _json(pasta / PEDIDO), [], PEDIDO
    if not (pasta / PLANTAO).exists():
        raise Erro(f"não sei de quem buscar os exames: falta {pasta / PEDIDO} (formato: {FORMATO}; no lugar de "
                   f"\"desde\" serve \"dia_uti\": \"D6\") ou o {PLANTAO} com os leitos")
    plantao = _json(pasta / PLANTAO)
    plantao = plantao if isinstance(plantao, dict) else {}
    meta = plantao["meta"] if isinstance(plantao.get("meta"), dict) else {}
    leitos = plantao["leitos"] if isinstance(plantao.get("leitos"), list) else []
    data, pacientes, avisos = motor._data(meta.get("data")), [], []
    for leito in leitos:
        if not isinstance(leito, dict):
            continue
        numero, nome = str(leito.get("leito") or "?"), " ".join(str(leito.get("nome") or "").split())
        desde = _desde(leito, data)
        if len(_palavras(nome)) < 2:
            avisos.append(f"L{numero}: sem nome completo no {PLANTAO}: exames não buscados")
        elif not desde:
            avisos.append(f"L{numero}: sem admissao_uti nem dia_uti no {PLANTAO}: exames não buscados")
        else:
            pacientes.append({"leito": numero, "nome": nome, "desde": desde})
    if not pacientes:
        raise Erro(f"nenhum leito do {PLANTAO} tem nome completo e admissão na UTI: nada a buscar"
                   + ("" if not avisos else " (" + "; ".join(avisos) + ")"))
    return {"pacientes": pacientes}, avisos, PLANTAO


def buscar(pedido, lidos, ao_progresso=None):
    """Roda o terminal.js com o pedido e devolve {resposta, painel, ficha, baixados}. `lidos` = arquivo dos laudos já lidos."""
    node = shutil.which("node")
    if not node:
        raise Erro("falta o Node nesta máquina: o comando exames lê os laudos com o mesmo código do navegador")
    with tempfile.TemporaryDirectory(prefix="plantao-exames-") as tmp:
        arq_pedido, arq_saida = Path(tmp) / "pedido.json", Path(tmp) / "resposta.json"
        arq_pedido.write_text(json.dumps(pedido, ensure_ascii=False), encoding="utf-8")
        proc = subprocess.Popen([node, str(TERMINAL), "--pedido", str(arq_pedido), "--saida", str(arq_saida),
                                 "--cache", str(lidos)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        ultima = ""
        try:
            for linha in proc.stderr:  # o andamento sai enquanto roda; a última linha é o motivo, se parar
                linha = linha.strip()
                if not linha:
                    continue
                ultima = linha[len(MARCA):] if linha.startswith(MARCA) else linha
                if ao_progresso and linha.startswith(MARCA):
                    ao_progresso(ultima)
            codigo = proc.wait(timeout=ESPERA_S)
        finally:
            if proc.poll() is None:
                proc.kill()
        if codigo != 0:
            raise Erro(ultima or f"o terminal.js parou com o código {codigo}", codigo if codigo in (2, 5) else 2)
        return _json(arq_saida)


def escrever(dados, pasta):
    """Grava na pasta do plantão o painel e a série de 72 h. Devolve o resumo: leitos, avisos, laudos e arquivos."""
    pasta, ficha = Path(pasta), dados["ficha"]
    serie, avisos_da_serie = labs_72h.serie_do_site(ficha)
    (pasta / SITE).write_text(json.dumps(ficha, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    painel = dados["painel"].split("\n\nJSON para o gerador")[0]  # o JSON do fim do painel já está no labs-site.json
    (pasta / PAINEL).write_text(painel + "\n", encoding="utf-8")
    (pasta / SERIE).write_text(json.dumps(serie, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (pasta / AVISOS_DA_SERIE).write_text("".join(f"aviso: {a}\n" for a in avisos_da_serie), encoding="utf-8")
    avisos = list(dados["resposta"].get("avisos") or [])
    for p in ficha["pacientes"]:
        avisos += [f"L{p.get('leito') or '?'}: {a}" for a in p.get("avisos") or []]
    return {"leitos": [p.get("leito") or "?" for p in ficha["pacientes"]], "avisos": avisos + avisos_da_serie,
            "laudos": dados["resposta"].get("laudos_no_site", 0), "baixados": dados.get("baixados", 0),
            "sem_coleta": [p.get("leito") or "?" for p in ficha["pacientes"] if not p.get("laboratorio")],
            "arquivos": [pasta / SITE, pasta / PAINEL, pasta / SERIE]}


def puxar(pasta, ao_progresso=None):
    """O comando inteiro: pedido, busca no site e arquivos na pasta. Devolve o resumo do `escrever` e a origem do pedido."""
    pasta = Path(pasta)
    if not pasta.is_dir():
        raise Erro(f"não achei a pasta do plantão {pasta}")
    pedido, avisos, origem = pedido_da_pasta(pasta)
    (pasta / LIDOS).parent.mkdir(parents=True, exist_ok=True)
    feito = escrever(buscar(pedido, pasta / LIDOS, ao_progresso), pasta)
    feito["avisos"] = avisos + feito["avisos"]
    feito["origem"] = origem
    return feito
