"""Os comandos do Kedro: uma pasta por comando (`uv run kedro run --pipelines=<pasta>`).

  preparar  arruma o material que chegou (antes da leitura)
  exames    busca os exames dos leitos no Banco de Resultados (precisa do usuário e da senha do site no ambiente)
  validar   confere o JSON do plantão, sem gerar nada
  calcular  só a conta: prévia do texto das evoluções e dos avisos, sem Word
  gerar     valida, gera os Word e o PDF, confere e monta a entrega (é o `kedro run` sem dizer qual)
  guardar   guarda o plantão entregue no banco, para o próximo plantão consultar
  sasi      só quando ele pede o SASI: escreve os números do plantão com os nomes de campo do SASI (não grava lá)

Aqui não mora regra. Cada nó (nos.py) chama a função da etapa e conta no log o que ela fez.
"""
