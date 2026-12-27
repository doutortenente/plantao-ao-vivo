"""Lê uma tabela que o dbt deixa pronta. Os documentos leem só o esquema `documentos`: texto, negrito, ordem e nome."""
import dlt


def ler(pipeline: dlt.Pipeline, tabela: str, esquema: str = "documentos") -> list[dict]:
    """Uma linha por dicionário, na ordem das colunas da tabela, da esquerda para a direita."""
    with pipeline.sql_client() as banco, banco.execute_query(
            f"select * from {esquema}.{tabela} order by all") as linhas:
        return linhas.arrow().to_pylist()
