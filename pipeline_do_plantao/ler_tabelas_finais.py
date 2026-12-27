"""Lê uma tabela do esquema `documentos`, que o dbt deixa pronta: texto, negrito, ordem e nome do arquivo."""
import dlt


def ler(pipeline: dlt.Pipeline, tabela: str) -> list[dict]:
    """Uma linha por dicionário, na ordem das colunas da tabela, da esquerda para a direita."""
    with pipeline.sql_client() as banco, banco.execute_query(
            f"select * from documentos.{tabela} order by all") as linhas:
        return linhas.arrow().to_pylist()
