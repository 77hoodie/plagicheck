# Interface 0.2.0 — atualização e validação

## Atualize a pasta existente (recomendado)

1. Guarde o ZIP anterior e faça backup dos arquivos que você modificou. Não apague `.git` nem `benchmarks/runs.csv` da pasta em que você trabalha.
2. Extraia o novo ZIP em outra pasta temporária. Copie `api/`, `docs/`, `tests/` e `README.md` da pasta extraída para a sua pasta de trabalho existente, substituindo os arquivos correspondentes. O restante do projeto é igual. Se você tiver alterações próprias nesses arquivos, revise o diff antes de sobrescrever.
3. Com Docker Desktop aberto, rode na pasta existente:

```powershell
docker compose build api
docker compose up -d --no-deps api
docker compose ps -a
```

Isso recria apenas a API; não use `docker compose down` se quiser preservar o estado do Moto da sessão corrente. Se o ambiente não estiver mais em execução, use `docker compose up -d --build` normalmente. Atualize o navegador com Ctrl+F5 em http://localhost:8080. Os dados locais não são permanentes; o CSV de benchmarks é independente do Moto.

Alternativa: extraia o ZIP inteiro em pasta nova e inicie com `docker compose up -d --build` (encerre a versão antiga antes, se a porta 8080 estiver ocupada). Essa alternativa pode perder o estado local do Moto. O ZIP não contém `.git`: não substitua a pasta inteira do repositório sem preservar `.git` e suas alterações.

## O que mudou

- Tema escuro em azul-petróleo, cartões, navegação fixa, upload com arrastar e soltar, animação de entrada, transições de botões e progresso, suporte a redução de movimento.
- Métricas: documentos, pares concluídos, lotes concluídos e duração. Durante a execução, a duração é estimada pelo relógio do navegador; concluída, é a diferença entre a criação do pedido e o último registro de conclusão de lote. Não é a mesma métrica do benchmark (tempo ponta a ponta até detectar a conclusão). Não é tempo de recuperação de falha.
- Distribuição por servidor e PID, lotes registrados e pendentes; eventos baseados em `created`, `started`, `finished`. O painel não faz health check dos workers nem prova que uma instância está ativa: registros de início podem persistir durante uma falha. O banco guarda somente a atividade pendente mais recente por lote, não um log de todas as tentativas. Zonas e recuperação devem ser comprovadas no console e com evidências antes/depois da falha.
- A indicação de ambiente usa GET `/api/info`, baseado em `PC_ENDPOINT`. É uma indicação de configuração, não uma confirmação da conectividade AWS.
- A repetição de uma solicitação conserva a chave e o conteúdo da requisição enquanto a página está aberta; quando a resposta retorna o ID anteriormente aceito, mostra confirmação explícita. Confirme também a quantidade de resultados únicos.
- Resultados com barras de similaridade, busca textual, filtro mínimo e paginação de 25 registros. As cores indicam intervalos ilustrativos (70% e 90%), não uma classificação de plágio. CSV sempre exporta todos os resultados.
- Polling a cada 1,8 s após a resposta, em vez de 2,5 s, para acompanhamento visual. Isso aumenta um pouco o número de consultas durante as demonstrações; não há chamadas contínuas após conclusão. Nenhuma dependência nova de produção.

## Checklist de validação local

- [ ] Tela abre, indica Local · Moto e não apresenta métricas inventadas.
- [ ] Envio dos 60 documentos, fator 1: 1.770 pares e 30/30 lotes.
- [ ] Dois workers aparecem na distribuição, se ambos receberem lotes.
- [ ] Filtro de 100%: três pares do corpus de exemplo; busca, paginação e exportação funcionam.
- [ ] Repetir último envio: mesmo ID, mesmo total, mensagem de idempotência.
- [ ] Atualizar histórico e consultar uma verificação anterior.
- [ ] Ensaio de falha local com carga calibrada (ver TESTES-E-DEMONSTRACAO.md).

Testes automatizados realizados na elaboração: 10 Python, sintaxe JS e teste de lógica em DOM simulado. Veja `testes-v0.2.0.txt`. Tentativa de teste de navegador bloqueada pelo ambiente (ERR_BLOCKED_BY_ADMINISTRATOR); não houve validação visual ou teste de integração Docker da nova interface. Os testes anteriores fornecidos pelo usuário referem-se à versão 0.1.1.
