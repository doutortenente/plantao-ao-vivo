"""Lê o banco do plantão (sempre só leitura).

  plantoes()           os plantões guardados, do mais recente para o mais antigo
  anterior()           o último plantão guardado antes do de agora
  evolucao_anterior()  a evolução de cada leito desse plantão, no formato do preparo/evolucao_anterior.py
  coletas()            os exames guardados de um paciente, para o laboratório seriado (exames/labs_72h.py)

Banco que ainda não existe não é erro: as consultas voltam vazias.

Na linha de comando, sem nada, diz onde está o banco e o que há nele; com uma consulta SQL, mostra o resultado:
  uv run python -m plantao_ao_vivo.banco.consulta
  uv run python -m plantao_ao_vivo.banco.consulta "SELECT leito, nome FROM leitos WHERE plantao LIKE 'UTI2|2026-01-01%'"
"""
import argparse
import json
import sys
from pathlib import Path

import duckdb

from plantao_ao_vivo import banco
from plantao_ao_vivo.preparo import evolucao_anterior as leitor


def ler(arquivo, sql, valores=()):
    """As linhas da consulta, cada uma como {coluna: valor}. Sem o arquivo ou sem as tabelas: lista vazia."""
    arquivo = Path(arquivo)
    if not arquivo.exists():
        return []
    try:
        con = duckdb.connect(str(arquivo), read_only=True)
    except duckdb.Error as erro:
        raise banco.Erro(f"não consegui abrir o banco {arquivo} (não é um banco DuckDB, ou outro programa está "
                         f"escrevendo nele): {str(erro).splitlines()[0][:200]}") from None
    try:
        cursor = con.execute(sql, list(valores))
        colunas = [c[0] for c in cursor.description]
        return [dict(zip(colunas, linha)) for linha in cursor.fetchall()]
    except duckdb.CatalogException as erro:
        if "does not exist" in str(erro) and any(t in str(erro) for t in ("plantoes", "leitos", "exames")):
            return []  # banco criado, mas ainda sem plantão guardado
        raise banco.Erro(f"a consulta não rodou: {str(erro).splitlines()[0][:300]}") from None
    except duckdb.Error as erro:
        raise banco.Erro(f"a consulta não rodou: {str(erro).splitlines()[0][:300]}") from None
    finally:
        con.close()


def plantoes(arquivo):
    """Os plantões guardados, do mais recente para o mais antigo."""
    return ler(arquivo, "SELECT plantao, unidade, data, turno, ordem, pasta, leitos, guardado_em FROM plantoes "
                        "ORDER BY ordem DESC, guardado_em DESC")


def anterior(arquivo, unidade=None, fora_da_pasta=None):
    """O plantão guardado mais recente (ou None), sem contar o que veio da pasta `fora_da_pasta`.

    Sem `unidade`, com plantões de mais de uma unidade no banco, não escolhe: levanta `banco.Erro` pedindo a
    unidade."""
    guardados = [p for p in plantoes(arquivo) if not fora_da_pasta or p["pasta"] != fora_da_pasta]
    if unidade:
        guardados = [p for p in guardados if banco.unidade(p["unidade"]) == banco.unidade(unidade)]
    else:
        unidades = sorted({p["unidade"] for p in guardados})
        if len({banco.unidade(u) for u in unidades}) > 1:
            raise banco.Erro(f"o banco tem plantões de mais de uma unidade ({', '.join(unidades)}): diga qual com "
                             "--params=unidade=<unidade> para trazer a evolução anterior")
    return guardados[0] if guardados else None


def descricao(plantao):
    """"UTI 2, 01/01/2026 diurno", para dizer de qual plantão veio um dado."""
    return f"{plantao['unidade']}, {plantao['data']:%d/%m/%Y} {plantao['turno']}"


def evolucao_anterior(arquivo, plantao):
    """({leito: o que o preparo/evolucao_anterior.py lê, mais "nome" e "origem"}, {leito: texto guardado}).

    `plantao` é uma linha de plantoes() (a do anterior()). Lê o texto guardado com o mesmo leitor do arquivo de
    evolução, para o resultado ter a mesma forma. Leito que o leitor não reconhece fica só no texto."""
    linhas = ler(arquivo, "SELECT leito, nome, texto FROM leitos WHERE plantao = ? ORDER BY leito",
                 [plantao["plantao"]])
    origem = "banco: " + descricao(plantao)
    lidos, textos = {}, {}
    for linha in linhas:
        textos[linha["leito"]] = linha["texto"]
        do_leito, _ = leitor.ler(linha["texto"].splitlines())
        if linha["leito"] in do_leito:
            lidos[linha["leito"]] = {**do_leito[linha["leito"]], "nome": linha["nome"], "origem": origem}
    return lidos, textos


def coletas(arquivo, unidade, nome, desde=None):
    """Os exames guardados do paciente `nome` na `unidade`: [(coleta, {sigla: valor}, fonte)], da mais antiga para
    a mais nova, no formato do exames/labs_72h.py. `desde` (datetime) corta as coletas mais antigas.

    O paciente é achado pelo nome (sem acento, em maiúsculas): nome escrito de outro jeito não acha nada. A mesma
    coleta guardada em mais de um plantão sai uma vez só, com o valor do plantão mais recente."""
    sql = ("SELECT e.coleta, e.fonte, e.sigla, e.valor FROM exames e JOIN plantoes p ON p.plantao = e.plantao "
           "WHERE e.paciente = ? AND split_part(e.plantao, '|', 1) = ?" + (" AND e.coleta >= ?" if desde else "") +
           " QUALIFY row_number() OVER (PARTITION BY e.coleta, e.fonte, e.sigla "
           "ORDER BY p.ordem DESC, p.guardado_em DESC) = 1 ORDER BY e.coleta, e.fonte, e.sigla")
    chave = banco.paciente(nome)
    if not chave:
        return []
    juntas = {}
    for linha in ler(arquivo, sql, [chave, banco.unidade(unidade)] + ([desde] if desde else [])):
        juntas.setdefault((linha["coleta"], linha["fonte"]), {})[linha["sigla"]] = linha["valor"]
    return [(quando, valores, fonte) for (quando, fonte), valores in sorted(juntas.items())]


def _texto(valor):
    if isinstance(valor, str):
        return valor.replace("\n", "\\n")
    return "" if valor is None else str(valor)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Lê o banco do plantão (só leitura).")
    ap.add_argument("sql", nargs="?", help="consulta SQL; sem ela, diz onde está o banco e o que há nele")
    ap.add_argument("--banco", help="arquivo do banco; padrão: PLANTAO_BANCO ou o da pasta dos plantões")
    ap.add_argument("--json", action="store_true", help="resultado em JSON")
    a = ap.parse_args(argv)
    arquivo = banco.caminho(a.banco)
    try:
        if a.sql:
            linhas = ler(arquivo, a.sql)
        else:
            linhas = plantoes(arquivo)
            print(f"Banco: {arquivo}" + ("" if arquivo.exists() else " (ainda não existe)"))
            print(f"{len(linhas)} plantão(ões) guardado(s)")
    except banco.Erro as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(linhas, ensure_ascii=False, indent=1, default=str))
    elif linhas:
        print("\t".join(linhas[0]))
        for linha in linhas:
            print("\t".join(_texto(v) for v in linha.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
