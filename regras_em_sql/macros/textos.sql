{# Um trecho de linha de documento. As colunas `partes` são listas deste struct; tamanho: 'corpo' ou 'rotulo'. #}
{% macro parte(texto, negrito=false, caixa=false, tamanho='corpo') -%}
struct_pack(texto := {{ texto }}, negrito := {{ negrito }}, caixa := {{ caixa }}, tamanho := '{{ tamanho }}')
{%- endmacro %}


{# O texto de uma lista de `parte`, sem o negrito. #}
{% macro texto_das_partes(partes) -%}
array_to_string([trecho.texto for trecho in {{ partes }}], '')
{%- endmacro %}


{# Junta expressões de texto com o separador, sem as nulas; nenhuma → nulo. #}
{% macro juntar(textos, separador) -%}
nullif(concat_ws('{{ separador }}', {{ textos | join(', ') }}), '')
{%- endmacro %}


{# Minúsculo, sem acento e com espaço simples: é a chave de toda comparação de texto lido. #}
{% macro sem_acento(col) -%}
regexp_replace(lower(strip_accents(trim({{ col }}))), '\s+', ' ', 'g')
{%- endmacro %}


{# O nome aparece no texto com as palavras inteiras e na mesma ordem? "ferro" não está em "ferroso". Nome sem letra → nulo. #}
{% macro contem_o_nome(texto, nome) -%}
contains(
    ' ' || {{ so_palavras(texto) }} || ' ',
    ' ' || nullif({{ so_palavras(nome) }}, '') || ' ')
{%- endmacro %}


{# sem_acento, com espaço no lugar de tudo que não é letra nem número: "Crestor® (20 mg)" → "crestor 20 mg". #}
{% macro so_palavras(texto) -%}
trim(regexp_replace({{ sem_acento(texto) }}, '[^a-z0-9]+', ' ', 'g'))
{%- endmacro %}


{#
  Resultado de cultura para comparar duas transcrições: sem acento, e só palavras, números e sinais ("+", "<", "="), com
  ou sem espaço em volta do sinal e antes da unidade.
#}
{% macro resultado_comparado(texto) -%}
{%- set numeros = numeros_com_virgula("replace(replace(" ~ sem_acento(texto) ~ ", '≤', '<='), '≥', '>=')") -%}
{%- set so_o_que_conta -%}
    {# "_" guarda a vírgula decimal enquanto a pontuação sai #}
    regexp_replace(regexp_replace({{ numeros }}, '(\d),(\d)', '\1_\2', 'g'), '[^a-z0-9_+<>=/%]+', ' ', 'g')
{%- endset -%}
trim(replace(
    regexp_replace(regexp_replace({{ so_o_que_conta }}, '\s*([<>=]+)\s*', ' \1 ', 'g'), '(\d)([a-z])', '\1 \2', 'g'),
    '_', ','))
{%- endmacro %}


{# Fecha a frase com o sinal (";" ou "."), menos a que acaba em ":", que anuncia a linha seguinte. #}
{% macro fechar_frase(texto, sinal) -%}
{{ texto }} || case when ends_with({{ texto }}, ':') then '' else {{ sinal }} end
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


{# "25/11 13:40"; coleta sem hora no laudo sai "25/11 ?". O dia é um formato do strftime. #}
{% macro dia_e_hora(momento, com_hora, dia='%d/%m', separador="' '") -%}
strftime({{ momento }}, '{{ dia }}') || {{ separador }}
    || case when {{ com_hora }} then strftime({{ momento }}, '%H:%M') else '?' end
{%- endmacro %}
