-- Alertas clínicos escritos pelo leitor.
select leito, ordem, texto, fonte, pagina
from {{ linhas_da_ultima_carga('alertas_do_plantao') }}
