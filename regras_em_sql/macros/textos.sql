{# Um trecho de linha de documento. As colunas `partes` são listas deste struct; tamanho: 'corpo' ou 'rotulo'. #}
{% macro parte(texto, negrito=false, caixa=false, tamanho='corpo') -%}
struct_pack(texto := {{ texto }}, negrito := {{ negrito }}, caixa := {{ caixa }}, tamanho := '{{ tamanho }}')
{%- endmacro %}


{# Junta expressões de texto com o separador, sem as nulas; nenhuma → nulo. #}
{% macro juntar(textos, separador) -%}
nullif(array_to_string([{{ textos | join(', ') }}], '{{ separador }}'), '')
{%- endmacro %}


{# Minúsculo, sem acento e com espaço simples: é a chave de toda comparação de texto lido. #}
{% macro sem_acento(col) -%}
regexp_replace(lower(strip_accents(trim({{ col }}))), '\s+', ' ', 'g')
{%- endmacro %}


{#
  Escreve o D do antibiótico: "(I: 10/12/2026)" → "(D5, I: 10/12)", com o dia de início = D0. Início depois do plantão
  sai sem D. O suspenso não é recontado: "(D7 final, I: 10/12/2026)" → "(D7, I: 10/12)".
#}
{% macro dias_do_antibiotico(texto, data) -%}
regexp_replace(
    string_split({{ texto }}, '(I: ')[1]
    || coalesce(array_to_string([
        case
            when try_strptime(pedaco[1:10], '%d/%m/%Y') is null then '(I: ' || pedaco
            when cast(try_strptime(pedaco[1:10], '%d/%m/%Y') as date) > {{ data }}
                then '(I: ' || pedaco[1:5] || pedaco[11:]
            else '(D' || date_diff('day', cast(try_strptime(pedaco[1:10], '%d/%m/%Y') as date), {{ data }})
                || ', I: ' || pedaco[1:5] || pedaco[11:]
        end
        for pedaco in string_split({{ texto }}, '(I: ')[2:]
    ], ''), ''),
    '\(D(\d+) final, I: (\d{2}/\d{2})/\d{4}', '(D\1, I: \2', 'g')
{%- endmacro %}
