-- As vazões que contam: as anotadas para depois do escaneamento ainda não aconteceram, e saem em aviso.
select * exclude (depois_do_escaneamento)
from {{ ref('preparado_vazoes_da_folha') }}
where not depois_do_escaneamento
