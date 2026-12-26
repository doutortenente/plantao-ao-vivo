-- Leito × hora × codigo (seed sinais_vitais). Célula em branco não vira linha; "?" vira linha com valor nulo.
select
    leito,
    hora,
    {{ posicao_da_hora('hora') }} as posicao,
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
