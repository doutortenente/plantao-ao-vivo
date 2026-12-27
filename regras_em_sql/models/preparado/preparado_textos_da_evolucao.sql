-- Exame físico, eventos, impressão e plano, uma ordem por linha. O D do antibiótico entra no documento, não aqui.
select leito, secao, numero_do_tema, tema, ordem, texto, fonte, pagina
from {{ linhas_da_ultima_carga('textos_da_evolucao') }}
