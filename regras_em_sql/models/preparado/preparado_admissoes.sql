-- Uma admissão por leito. Os números ficam como texto lido: a admissão transcreve ("≥ 38") e não faz conta.
select
    * exclude (chave_plantao, _dlt_load_id, _dlt_id, pas, pad, pam, fc, spo2, fr, dx, temperatura),
    {% for campo in ['pas', 'pad', 'pam', 'fc', 'spo2', 'fr', 'dx', 'temperatura'] -%}
    {{ sinal_com_espaco(campo) }} as {{ campo }}{{ ',' if not loop.last }}
    {% endfor %}
from {{ linhas_da_ultima_carga('admissoes') }}
