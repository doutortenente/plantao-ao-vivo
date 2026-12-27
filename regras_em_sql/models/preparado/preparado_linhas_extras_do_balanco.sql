-- Dado do balanço que não é célula da folha e não entra na conta (UF programada da diálise).
select leito, ordem, rotulo, texto, fonte, pagina
from {{ linhas_da_ultima_carga('linhas_extras_do_balanco') }}
