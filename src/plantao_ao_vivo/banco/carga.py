"""Guarda um plantão no banco (DuckDB).

Entra o JSON do plantão como foi escrito, o texto das evoluções que o motor fez dele e os exames que estão na
pasta do plantão. Guardar de novo o mesmo plantão (mesma unidade, data e turno) troca tudo o que havia dele, numa
transação só: ou entra o plantão inteiro, ou o banco fica como estava.
"""
import json
from datetime import datetime
from pathlib import Path

import duckdb

from plantao_ao_vivo import banco
from plantao_ao_vivo.entrega import entrega
from plantao_ao_vivo.exames import labs_72h

TABELAS = (
    "CREATE TABLE IF NOT EXISTS plantoes (plantao VARCHAR, unidade VARCHAR, data DATE, turno VARCHAR, "
    "ordem VARCHAR, pasta VARCHAR, leitos INTEGER, guardado_em TIMESTAMP, meta JSON)",
    "CREATE TABLE IF NOT EXISTS leitos (plantao VARCHAR, leito VARCHAR, nome VARCHAR, paciente VARCHAR, "
    "texto VARCHAR, dados JSON)",
    "CREATE TABLE IF NOT EXISTS exames (plantao VARCHAR, leito VARCHAR, paciente VARCHAR, coleta TIMESTAMP, "
    "fonte VARCHAR, sigla VARCHAR, valor VARCHAR)",
)
SITE, LAUDOS = "labs-site.json", Path("preparo") / "labs"  # dentro da pasta do plantão


def chave(meta):
    """A identidade do plantão: {"plantao": "UTI2|2026-01-01|diurno", "unidade", "data", "turno", "ordem"}.

    `ordem` põe os plantões em fila: pela data e, no mesmo dia, o diurno antes do noturno."""
    unidade = " ".join(str(meta.get("unidade") or "").split())
    turno = str(meta.get("turno") or "").strip().lower()
    try:
        data = datetime.strptime(str(meta.get("data") or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        raise banco.Erro(f"a data do plantão ({meta.get('data')!r}) não está como dd/mm/aaaa: nada foi guardado") \
            from None
    if not unidade or not turno:
        raise banco.Erro("o plantão está sem unidade ou sem turno na meta: nada foi guardado")
    return {"plantao": f"{banco.unidade(unidade)}|{data.isoformat()}|{turno}", "unidade": unidade, "data": data,
            "turno": turno, "ordem": f"{data.isoformat()} {2 if turno.startswith('not') else 1}"}


def _nomes(plantao):
    """{leito: nome} do JSON do plantão."""
    return {banco.leito(l.get("leito")): " ".join(str(l.get("nome") or "").split())
            for l in plantao.get("leitos") or []}


def exames_da_pasta(pasta, plantao):
    """Os exames que estão na pasta do plantão: ({leito: [(coleta, {sigla: valor}, fonte)]}, avisos).

    Vêm do painel do site (labs-site.json) e dos laudos em texto do preparo (preparo/labs/LL-....txt). Só entra o
    exame cujo paciente é o do leito no JSON do plantão: no painel, o nome tem de ser o mesmo; no laudo, o nome
    tem de estar escrito no texto. O que não bate fica de fora e vira aviso."""
    pasta, nomes = Path(pasta), _nomes(plantao)
    coletas, avisos = {}, []

    site = pasta / SITE
    if site.exists():
        try:
            dados = json.loads(site.read_text(encoding="utf-8"))
        except ValueError:
            dados = None
            avisos.append(f"{SITE} não é JSON: os exames do site não foram guardados")
        if isinstance(dados, dict):
            do_site = {}
            for p in dados.get("pacientes") or []:
                do_site.setdefault(banco.leito(p.get("leito")), set()).add(banco.paciente(p.get("nome")))
            lidos, av = labs_72h.ler_valores(dados)
            avisos += [f"{SITE}: {a}" for a in av]
            for n, lista in sorted(lidos.items()):
                if n not in nomes:
                    avisos.append(f"{SITE}: leito {n} não está no plantão: exames não guardados")
                elif do_site.get(n) != {banco.paciente(nomes[n])}:
                    avisos.append(f"{SITE}: o nome do leito {n} não é o do plantão ({nomes[n] or 'sem nome'}): "
                                  "exames não guardados")
                else:
                    coletas.setdefault(n, []).extend(lista)

    arquivos = sorted((pasta / LAUDOS).glob("*.txt")) if (pasta / LAUDOS).is_dir() else []
    lidos, av = labs_72h.ler(arquivos)
    avisos += av
    for n, lista in sorted(lidos.items()):
        for quando, valores, arquivo in lista:
            texto = banco.paciente((pasta / LAUDOS / arquivo).read_text(encoding="utf-8", errors="ignore"))
            if n not in nomes:
                avisos.append(f"{arquivo}: leito {n} não está no plantão: exames não guardados")
            elif not nomes[n] or banco.paciente(nomes[n]) not in texto:
                avisos.append(f"{arquivo}: o nome do leito {n} ({nomes[n] or 'sem nome'}) não aparece no laudo: "
                              "exames não guardados")
            else:
                coletas.setdefault(n, []).append((quando, valores, arquivo))
    return coletas, avisos


def _abrir(arquivo):
    arquivo = Path(arquivo)
    try:
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        con = duckdb.connect(str(arquivo))
    except (OSError, duckdb.Error) as erro:
        raise banco.Erro(f"não consegui abrir o banco {arquivo} para escrever (outro programa com ele aberto, ou "
                         f"pasta sem permissão): {str(erro).splitlines()[0][:200]}") from None
    for tabela in TABELAS:
        con.execute(tabela)
    return con


def guardar(arquivo, plantao, texto, coletas=None, pasta=""):
    """Guarda o plantão no arquivo do banco e devolve o que entrou:
    {"arquivo", "plantao", "unidade", "data", "turno", "leitos", "coletas", "valores"}.

    plantao: o JSON como foi escrito; texto: as evoluções do motor; coletas: {leito: [(coleta, {sigla: valor},
    fonte)]} já conferidas com o nome do paciente (exames_da_pasta); pasta: o nome da pasta do plantão, para saber
    depois de onde ele veio."""
    k = chave(plantao.get("meta") or {})
    blocos = {banco.leito(n): "\n".join(linhas) for n, linhas in entrega.por_leito(texto).items()}
    leitos, exames = {}, {}
    for dados in plantao.get("leitos") or []:
        n = banco.leito(dados.get("leito"))
        if n in leitos:
            raise banco.Erro(f"o leito {n} aparece duas vezes no plantão: nada foi guardado")
        nome = " ".join(str(dados.get("nome") or "").split())
        leitos[n] = [k["plantao"], n, nome, banco.paciente(nome), blocos.get(n, ""),
                     json.dumps(dados, ensure_ascii=False)]
        for quando, valores, fonte in (coletas or {}).get(n, []):
            for sigla, valor in valores.items():
                exames[(n, quando, str(fonte), str(sigla))] = [k["plantao"], n, banco.paciente(nome), quando,
                                                               str(fonte), str(sigla), str(valor)]
    if not leitos:
        raise banco.Erro("o plantão não tem leito: nada foi guardado")

    con = _abrir(arquivo)
    try:
        con.execute("BEGIN")
        for tabela in ("plantoes", "leitos", "exames"):
            con.execute(f"DELETE FROM {tabela} WHERE plantao = ?", [k["plantao"]])
        con.execute("INSERT INTO plantoes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [k["plantao"], k["unidade"], k["data"], k["turno"], k["ordem"], str(pasta), len(leitos),
                     datetime.now().replace(microsecond=0), json.dumps(plantao.get("meta") or {}, ensure_ascii=False)])
        con.executemany("INSERT INTO leitos VALUES (?, ?, ?, ?, ?, ?)", list(leitos.values()))
        if exames:
            con.executemany("INSERT INTO exames VALUES (?, ?, ?, ?, ?, ?, ?)", list(exames.values()))
        con.execute("COMMIT")
    except duckdb.Error as erro:
        con.execute("ROLLBACK")
        raise banco.Erro(f"o banco {arquivo} recusou o plantão e ficou como estava: "
                         f"{str(erro).splitlines()[0][:200]}") from None
    finally:
        con.close()
    return {"arquivo": Path(arquivo), "plantao": k["plantao"], "unidade": k["unidade"], "data": k["data"],
            "turno": k["turno"], "leitos": len(leitos), "valores": len(exames),
            "coletas": len({(n, quando, fonte) for n, quando, fonte, _ in exames})}
