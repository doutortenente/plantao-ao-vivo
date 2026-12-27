-- Hipóteses, dispositivos, pendências e exames de imagem da ficha.
select leito, quadro, ordem, texto, fonte, pagina
from {{ linhas_da_ultima_carga('quadros_da_ficha') }}
