# PlagiCheck — Tema A · Verificação de plágio

**Versão 0.2.0 (interface renovada / versão anterior validada pelo usuário no Docker local; implantação AWS ainda não validada na conta Academy).** Projeto de Sistemas Distribuídos e Paralelos. O programa identifica similaridade textual, não comprova plágio. Use textos fictícios durante a demonstração.

**Atualização 0.2.0:** painel escuro responsivo, animações, métricas, distribuição por worker, linha do tempo, filtros e paginação. Veja [como atualizar sem apagar o histórico](docs/INTERFACE-V0.2.0.md) e [análise dos benchmarks recebidos](docs/BENCHMARK-LOCAL.md).

**Atualização 0.1.1:** dependências fixadas e Python 3.12 na EC2. Em caso de `ResolutionImpossible`, veja [o registro da correção](docs/CORRECAO-DOCKER.md).

## 1. Comece aqui (Windows / PowerShell)

Extraia o ZIP, abra a pasta `plagicheck` no VS Code e abra o terminal PowerShell nessa pasta (a mesma que contém este README). Verifique:

```powershell
py --version
docker --version
docker compose version
```

Python 3.10+ necessário para instalar as dependências (3.12 recomendado) para o desenvolvimento local. Se `py` não existir, substitua por `python` nos comandos. O ambiente Docker contém Python e dependências; não usa credenciais AWS reais.

### A. Teste imediato, sem Docker nem internet

```powershell
py -m scripts.quick_demo
```

Resultado esperado: 1.770 pares, três pares com 100% (01/02, 11/12, 21/22), variações com cerca de 79%. O tempo varia por máquina. Este comando verifica o algoritmo paralelo, não a arquitetura distribuída.

### B. Aplicação web com dois workers locais

Abra o Docker Desktop, aguarde o motor ficar disponível e execute:

```powershell
docker compose up -d --build
docker compose ps -a
docker compose logs -f init api worker-a worker-b
```

O contêiner `init` deve sair com código 0; `api`, `worker-a`, `worker-b` e `moto` devem estar em execução. `Ctrl+C` sai dos logs, não encerra os contêineres. O primeiro build baixa Python, dependências e a imagem Moto (precisa de internet, não de conta AWS). Abra **http://localhost:8080**.

1. Selecione todos os 60 arquivos em `data/sample` (Ctrl+A na janela de seleção).
2. Fator de carga = 1. Clique em **Iniciar verificação**.
3. Acompanhe o ID, os lotes, hosts e PIDs. Aguarde 1.770/1.770 pares. Veja as similaridades e exporte CSV.
4. Clique em **Repetir último envio (mesma chave)**: o ID deverá ser igual e o total não aumenta.

O histórico permite consultar pedidos antigos da sessão. O botão de repetição conserva a chave e o corpo apenas enquanto a página está aberta. Para finalizar:

```powershell
docker compose down
```

Os dados do Moto são voláteis; `down` remove o ambiente de teste. Moto não reproduz isolamento entre AZs, latência nem todas as garantias reais da AWS. Use somente para desenvolver, não como prova da avaliação.

### C. Testes automatizados

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Não precisa ativar o ambiente virtual nem mudar a política de execução do PowerShell. Os testes não fazem chamadas à AWS. Consulte `docs/testes-executados.txt` para o log da execução durante a elaboração.

### D. Implantação AWS Academy (custo em créditos)

**Leia `docs/AWS-ACADEMY.md` antes de executar.** A implantação cria quatro EC2, um ALB, duas tabelas DynamoDB, uma fila SQS, um bucket S3 e grupos de segurança usando a VPC padrão e duas AZs. Não cria IAM nem NAT Gateway. Ela precisa de credenciais temporárias de um Learner Lab ativo. Não utilize conta pessoal paga por engano.

## 2. Estrutura

```text
plagicheck/
  api/                Servidor HTTP, regras de entrada e frontend
  worker/             Consumo SQS, processos paralelos e confirmação
  common/             Algoritmo, configuração e acesso ao AWS SDK
  infra/              Inicialização local, template e automação AWS
  scripts/            Geração de textos, demo, benchmark e calibração
  tests/              Testes de algoritmo, serviço, HTTP e estrutura AWS
  data/sample/        60 textos sintéticos, prontos para upload
  docs/               Manuais, decisões propostas, requisitos e logs
  compose.yaml        Orquestração local (Moto + API + 2 workers)
  Dockerfile          Imagem da aplicação local
  requirements.txt    Dependência Python (boto3)
```

## 3. Documentação complementar

- [Manual AWS Academy](docs/AWS-ACADEMY.md) — credenciais, deploy, saúde, reinício e limpeza.
- [Como funciona cada componente](docs/ARQUITETURA-TECNICA.md) — fluxo, contratos, dados, consistência, idempotência e segurança.
- [Roteiro de testes e apresentação](docs/TESTES-E-DEMONSTRACAO.md) — benchmarks, falha real, evidências, critérios do professor.
- [Custos e entregas](docs/CUSTOS-E-ENTREGAS.md) — itens da calculadora, pendências e checklist.
- [Registro de desenvolvimento](docs/CHANGELOG.md) — o que foi feito, uso de IA, decisões e limites.

## 4. Estado atual

O código e o corpus foram criados; os 9 testes automatizados e a demonstração do algoritmo passaram em ambiente Linux durante a elaboração. O servidor HTTP foi testado com um adaptador de armazenamento em memória. Docker/Moto, a execução no Windows e a implantação CloudFormation no Learner Lab **não foram executados nesse ambiente de elaboração**. Não existem resultados medidos em EC2, link de estimativa salva ou prova de falha real ainda. Esses são os próximos passos antes da entrega acadêmica.

O documento de arquitetura final (até 8 páginas) deve ser redigido pela equipe, com as decisões de fato aprovadas e as medições reais, conforme a seção 8 do enunciado. Os arquivos `docs` são notas técnicas para estudo, não o PDF final.
