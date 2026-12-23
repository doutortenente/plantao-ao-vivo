# Liberar é um passo separado, e o sync só transporta

Quem decide o que entra na pasta de outputs do plantão é o comando de liberar, rodado depois que alguém olhou todas as páginas; ele confere o recibo (a prova do conteúdo conferido), copia só os documentos e nunca sobrescreve. O sync leva ao OneDrive o que estiver em outputs e acusa quando não levou, sem consultar recibo.

## Considered Options

- Sync que só sobe documento com recibo: recusado. O sync roda no computador do médico, com instalação que não se testa daqui e com agentes que podem não conhecer o recibo; uma trava ali seguraria entrega legítima no meio do plantão.
- Liberar sozinho ao fim da geração: recusado. A conferência automática não substitui olhar as páginas.
