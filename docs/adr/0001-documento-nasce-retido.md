# O documento nasce retido e só chega à raiz da saída quando passa

Os Word e o PDF de uma rodada são gerados na pasta de retidos e só vão para a raiz da pasta de saída depois da validação, do ajuste e da conferência. Rodada recusada ou reprovada deixa a raiz sem aquela entrega, e a versão boa anterior vai para o histórico da saída: pasta vazia não se confunde com entrega pronta, e o código de saída sozinho já se mostrou fácil de não ver.

## Consequences

Depois de uma reprovação, a última versão boa não está mais na raiz: está no histórico da saída, e a tela diz onde. A exceção é o arquivo que não é JSON ou de que não se tira o nome da entrega: sem saber qual entrega é, nada é movido, e a tela avisa que os documentos da pasta são da rodada anterior.
