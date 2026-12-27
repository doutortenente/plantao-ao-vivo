{# Número escrito pelo leitor → decimal. Vazio ou "?" → nulo; "<20" conta como 19,9 e ">20" como 20,1. #}
{% macro numero_lido(col) -%}
cast(
    try_cast(replace(ltrim({{ col }}, '<> '), ',', '.') as decimal(12, 3))
    + case when starts_with({{ col }}, '<') then -0.1 when starts_with({{ col }}, '>') then 0.1 else 0 end
as decimal(12, 3))
{%- endmacro %}


{# Posição da hora na folha: 07 h = 0, 06 h = 23. #}
{% macro posicao_da_hora(col) -%}
(({{ col }} - 7 + 24) % 24)
{%- endmacro %}


{# O contrário: posição na folha → hora com dois dígitos ("07"). #}
{% macro hora_da_posicao(posicao) -%}
format('{:02d}', ({{ posicao }} + 7) % 24)
{%- endmacro %}


{# ":30" para juntar à hora; vazio na hora cheia, escrita com 0 ou sem minuto. #}
{% macro minuto_escrito(minuto) -%}
coalesce(':' || lpad(cast(nullif({{ minuto }}, 0) as varchar), 2, '0'), '')
{%- endmacro %}


{# Valor da seed parametros_das_regras. #}
{% macro parametro(nome) -%}
(select valor from {{ ref('parametros_das_regras') }} where parametro = '{{ nome }}')
{%- endmacro %}


{# round() sobre decimal: no meio, afasta do zero ("1,005" → "1,01"). Sobre double, sairia 1,00. #}
{% macro arredondar(expr, casas) -%}
round(cast({{ expr }} as decimal(24, 9)), {{ casas }})
{%- endmacro %}


{# Troca o separador do format(): 1,234.5 → 1.234,5. #}
{% macro separadores_br(texto) -%}
translate({{ texto }}, ',.', '.,')
{%- endmacro %}


{# Número no padrão BR. Com casas, casas fixas; sem, inteiro sem casa e decimal com 1. #}
{% macro numero_br(expr, casas=none) -%}
{%- if casas is not none -%}
{{ separadores_br("format('{:,." ~ casas ~ "f}', cast(" ~ arredondar(expr, casas) ~ " as double))") }}
{%- else -%}
case
    when {{ expr }} = floor({{ expr }}) then {{ separadores_br("format('{:,}', cast(" ~ expr ~ " as bigint))") }}
    else {{ numero_br(expr, 1) }}
end
{%- endif -%}
{%- endmacro %}


{# Tira os zeros à direita do decimal: "4,50" → "4,5"; "4,00" → "4"; "400" fica. #}
{% macro sem_zeros(texto) -%}
regexp_replace({{ texto }}, '(,\d*[1-9])0+$|,0+$', '\1')
{%- endmacro %}


{# "<20" → "< 20". #}
{% macro sinal_com_espaco(texto) -%}
regexp_replace(trim({{ texto }}), '^([<>≥≤])\s*', '\1 ')
{%- endmacro %}


{#
  Texto de um número brasileiro → decimal. "21.700" é milhar (1 a 3 dígitos e grupos de 3 depois do ponto);
  "1.7", "0.125" e "12,3" são decimais.
#}
{% macro decimal_do_texto(texto) -%}
try_cast(
    case
        when regexp_full_match({{ texto }}, '-?[1-9]\d{0,2}(\.\d{3})+(,\d+)?') then replace(replace({{ texto }}, '.', ''), ',', '.')
        else replace({{ texto }}, ',', '.')
    end
as decimal(18, 6))
{%- endmacro %}


{#
  Os números de um texto corrido só com a vírgula decimal: "1.450 ml" → "1450 ml", "9.8 L" → "9,8 L", "0.125" → "0,125";
  o que começa por ela depois de espaço ou de sinal ganha o zero: " .9" → " 0,9", "(,9" → "(0,9".
#}
{% macro numeros_com_virgula(texto) -%}
regexp_replace(
    regexp_replace(
        regexp_replace({{ texto }}, '(^|[\s(<>=~:/+–-])[.,](\d)', '\10,\2', 'g'),
        '\b([1-9]\d{0,2})\.(\d{3})\b', '\1\2', 'g'),
    '(\d)\.(\d)', '\1,\2', 'g')
{%- endmacro %}


{# Valor de exame para comparar duas transcrições: "4,10" = "4,1" e "21.700" = "21700"; o que não é número, sem_acento. #}
{% macro valor_comparado(texto) -%}
coalesce(
    {{ sem_zeros("replace(cast(" ~ decimal_do_texto('trim(' ~ texto ~ ')') ~ " as varchar), '.', ',')") }},
    {{ sem_acento(texto) }})
{%- endmacro %}


{# Unidade para comparar duas transcrições: "mg/dL" = "mg/dl", "/mm³" = "/mm3", "µg/mL" = "ug/ml". Vazia → nulo. #}
{% macro unidade_comparada(texto) -%}
nullif(translate(replace({{ sem_acento(texto) }}, ' ', ''), '²³µμ', '23uu'), '')
{%- endmacro %}


{# Todos os números de um texto, em decimal. #}
{% macro numeros_do_texto(texto) -%}
[{{ decimal_do_texto('numero') }} for numero in regexp_extract_all({{ texto }}, '\d+(?:[.,]\d+)*')]
{%- endmacro %}


{#
  Valor de exame como o documento imprime: zeros à direita saem até casas_minimas (nula = as casas ficam como no laudo);
  com decimal_obrigatorio, inteiro ganha a casa ("1" → "1,0"); com casas_fixas, arredonda ("7,297" → "7,30"; no empate,
  como o round do Python: "7,305" → "7,30"); milhar com ponto; "<" e ">" com espaço antes do número. O que não é número
  passa como está. Os três argumentos aceitam coluna da seed `analitos`.
#}
{% macro valor_de_exame(texto, casas_minimas=0, decimal_obrigatorio='false', casas_fixas='null') -%}
[
    case
        when p.inteiro = '' then {{ texto }}
        else
            case when p.sinal <> '' then p.sinal || ' ' else '' end || p.menos
            || case
                when {{ casas_fixas }} is not null then {{ separadores_br(
                    "format('{:,.' || " ~ casas_fixas
                    ~ " || 'f}', cast(replace(p.inteiro, '.', '') || '.' || p.decimais || '0' as double))") }}
                else {{ separadores_br("format('{:,}', cast(replace(p.inteiro, '.', '') as bigint))") }}
                    || case
                        when p.decimais = '' and not {{ decimal_obrigatorio }} then ''
                        when {{ casas_minimas }} is null and p.decimais <> '' then ',' || p.decimais
                        when rtrim(p.decimais, '0') = '' and {{ casas_minimas }} = 0 then ''
                        else ',' || rpad(
                            rtrim(p.decimais, '0'),
                            cast(greatest(length(rtrim(p.decimais, '0')), {{ casas_minimas }}) as integer), '0')
                    end
            end
    end
    for p in [regexp_extract(
        trim({{ texto }}), '^([<>≥≤]?)\s*(-?)([1-9]\d{0,2}(?:\.\d{3})+|\d+)(?:[,.](\d+))?$',
        ['sinal', 'menos', 'inteiro', 'decimais'])]
][1]
{%- endmacro %}
