-- Os formatos que as células usam: elemento da seed, cor do grupo e casas do número. propriedades tem os nomes do
-- add_format do XlsxWriter; a nula fica no padrão dele.
with usados as (
    {% for bloco in ['resumo', 'exames', 'culturas', 'pendentes'] -%}
    select elemento, cor_do_fundo, formato_do_numero from {{ ref('documento_planilha_' ~ bloco) }}
    {% if not loop.last %}union{% endif %}
    {% endfor %}
)

select
    usados.elemento,
    usados.cor_do_fundo,
    usados.formato_do_numero,
    struct_pack(
        font_name := formatos.fonte,
        font_size := cast(formatos.tamanho as double),
        bold := formatos.negrito,
        italic := formatos.italico,
        font_color := '#' || formatos.cor_da_letra,
        bg_color := '#' || coalesce(usados.cor_do_fundo, formatos.cor_do_fundo),
        border := case when formatos.cor_do_fio is not null then 1 end,
        border_color := '#' || formatos.cor_do_fio,
        align := formatos.alinhamento,
        valign := formatos.alinhamento_vertical,
        text_wrap := formatos.quebra_de_linha,
        num_format := usados.formato_do_numero
    ) as propriedades
from usados
inner join {{ ref('formato_da_planilha') }} as formatos on formatos.elemento = usados.elemento
