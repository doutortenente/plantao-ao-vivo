-- Leito × hora × minuto × codigo (seed sinais_vitais). Célula em branco não vira linha; "?" vira linha com valor nulo.
-- posicao é a da hora cheia, também na aferição das 13:30; horario é o que se escreve ("13 h", "13:30 h").
select
    leito,
    hora,
    coalesce(minuto, 0) as minuto,
    {{ posicao_da_hora('hora') }} as posicao,
    {{ hora_da_posicao(posicao_da_hora('hora')) }} || {{ minuto_escrito('minuto') }} || ' h' as horario,
    codigo,
    {{ numero_lido('texto_lido') }} as valor,
    texto_lido,
    texto_lido = '?' as ilegivel,
    fonte,
    pagina
from (
    unpivot {{ linhas_da_ultima_carga('sinais_vitais') }}
    on pas, pad, pam, fc, fr, spo2, tax, dx
    into name codigo value texto_lido
)
