"""Plantão ao Vivo: do material do plantão aos documentos de passagem.

Um subpacote por etapa:
  preparo   organiza o que chegou do plantão (inventário, recortes, evolução anterior)
  exames    lê laudo de laboratório e monta a linha de exames
  contrato  confere o JSON do plantão antes de qualquer conta
  motor     faz toda a conta (vitais, balanço, dias, alertas)
  gerador   escreve os Word e o PDF e confere o que saiu
  entrega   histórico, diferença para a versão anterior e sincronia com o OneDrive

A pasta `pipelines` só liga essas etapas no Kedro; a regra clínica mora nos subpacotes.
"""

__version__ = "0.1.0"
