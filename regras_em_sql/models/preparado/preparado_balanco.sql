-- As células da folha que contam no balanço: as de depois do escaneamento ainda não aconteceram, e saem em aviso.
select * exclude (depois_do_escaneamento)
from {{ ref('preparado_balanco_da_folha') }}
where not depois_do_escaneamento
