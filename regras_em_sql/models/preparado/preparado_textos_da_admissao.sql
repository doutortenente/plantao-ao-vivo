-- Problemas, exames e plano da admissão, uma linha por item.
select leito, parte, numero_do_tema, tema, ordem, texto, na_linha_do_tema, fonte, pagina
from {{ linhas_da_ultima_carga('textos_da_admissao') }}
