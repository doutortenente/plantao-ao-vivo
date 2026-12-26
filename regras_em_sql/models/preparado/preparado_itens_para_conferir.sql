-- Dúvidas que o leitor deixou para o médico.
select leito, ordem, texto, fonte, pagina
from {{ linhas_da_ultima_carga('itens_para_conferir') }}
