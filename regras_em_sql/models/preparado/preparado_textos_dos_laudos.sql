-- Plantão × laudo: o texto de todas as páginas do PDF de inputs/laudos/. escaneado: nenhuma página chega a
-- letras_da_pagina_com_texto letras e números (a marca d'água do aplicativo de escanear não é o laudo), então o valor
-- transcrito não se confere contra o texto, e o laudo precisa da segunda leitura.
select
    chave_plantao,
    identificador_do_laudo,
    string_agg(texto, ' ' order by pagina) as texto,
    max(length(regexp_replace(texto, '[^[:alnum:]]', '', 'g'))) < {{ parametro('letras_da_pagina_com_texto') }} as escaneado
from {{ linhas_da_ultima_carga('textos_dos_laudos', todos_os_plantoes=true) }}
group by chave_plantao, identificador_do_laudo
