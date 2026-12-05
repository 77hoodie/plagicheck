<div align="center">

# PlagiCheck

**Similaridade textual. Processamento distribuído.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![AWS](https://img.shields.io/badge/AWS-Learner%20Lab-232F3E)](https://aws.amazon.com/)
![Versão](https://img.shields.io/badge/versão-0.2.0-0D9488)

Projeto acadêmico de Sistemas Distribuídos e Paralelos · CESUPA · 2026.2  
**Tema A — Verificação de plágio**

[Arquitetura](#arquitetura) · [Execução local](#execução-local) · [AWS](#implantação-na-aws) · [Resultados](#resultados-experimentais) · [Documentação](#documentação)

</div>

---

## Sobre o projeto

O PlagiCheck compara trabalhos acadêmicos de uma turma e identifica pares de textos semelhantes. A aplicação recebe os documentos, distribui as comparações entre servidores independentes e apresenta os resultados em um painel interativo.

O objetivo do projeto é demonstrar processamento paralelo, comunicação assíncrona, replicação de dados, idempotência e tolerância a falhas em uma arquitetura distribuída na AWS.

A versão 0.2.0 foi executada no Windows com Docker e implantada no AWS Academy Learner Lab, com testes de desempenho, idempotência e interrupção de uma instância durante o processamento.

| Documentos de teste | Comparações únicas | Lotes | Zonas na AWS |
| :---: | :---: | :---: | :---: |
| **60** | **1.770** | **30** | **2** |

### Funcionalidades

- Envio de 2 a 100 arquivos TXT em UTF-8, com suporte a arrastar e soltar.
- Acompanhamento do progresso, tempo registrado e distribuição de lotes por servidor e processo.
- Comparação textual por trigramas de palavras e índice de Jaccard.
- Resultados ordenados por similaridade, com busca, filtros, paginação e exportação CSV.
- Histórico de verificações e repetição de solicitações sem criar um novo pedido.
- Processamento paralelo em workers independentes, com recuperação de tarefas pendentes pela fila.
- Implantação e remoção automatizadas da infraestrutura.

> **Nota:** o sistema indica similaridade entre os textos enviados. Não consulta fontes externas, não detecta toda forma de paráfrase e não comprova plágio. O resultado deve ser interpretado por uma pessoa.

## Arquitetura

O projeto segue o padrão **serviço de entrada → fila de mensagens → trabalhadores**, evitando que o usuário precise esperar pelo processamento completo em uma única requisição HTTP.

```mermaid
flowchart TB
    U[Professor / navegador] -->|HTTP REST| ALB[Application Load Balancer]
    subgraph AWS["AWS · us-east-1"]
        subgraph AZA["us-east-1a"]
            A[API A · EC2]
            W1[Worker A · EC2]
        end
        subgraph AZB["us-east-1b"]
            B[API B · EC2]
            W2[Worker B · EC2]
        end
        Q[Amazon SQS · Standard]
        S[(Amazon S3 · Textos e resultados)]
        D[(DynamoDB · Jobs e Batches)]
        A -->|Enfileira| Q
        B -->|Enfileira| Q
        Q -->|Consumo| W1
        Q -->|Consumo| W2
        A <-->|HTTPS| S
        B <-->|HTTPS| S
        A <-->|HTTPS| D
        B <-->|HTTPS| D
        W1 <-->|HTTPS| S
        W2 <-->|HTTPS| S
        W1 <-->|HTTPS| D
        W2 <-->|HTTPS| D
    end
    ALB -->|HTTP 8080| A
    ALB -->|HTTP 8080| B
```

*Zonas observadas na implantação de validação. O script seleciona duas zonas disponíveis na VPC padrão.*

| Componente | Responsabilidade |
| --- | --- |
| API HTTP | Recebe documentos, cria a verificação, enfileira lotes e disponibiliza status e resultados. |
| Workers | Consomem mensagens do SQS, processam lotes em paralelo e persistem os resultados. |
| Application Load Balancer | Distribui requisições entre as duas APIs e verifica sua saúde em `/saude`. |
| Amazon SQS | Distribui tarefas de forma assíncrona e permite reentrega de mensagens. |
| Amazon S3 | Armazena textos, resultados e pacote de implantação. |
| Amazon DynamoDB | Mantém registros das verificações e dos lotes, com leituras fortes para o acompanhamento. |
| CloudFormation | Automatiza a criação da infraestrutura em conjunto com o script Python de implantação. |

S3 Standard, DynamoDB e SQS Standard oferecem redundância gerenciada entre zonas. As EC2 não são responsáveis pela persistência definitiva dos resultados.

### Como funciona a comparação

Os textos são normalizados e transformados em conjuntos de trigramas (sequências de três palavras). Para cada par, o índice de Jaccard calcula a proporção entre as sequências em comum e todas as sequências distintas:

$$J(A,B)=\frac{|A\cap B|}{|A\cup B|}\times 100$$

Para 60 documentos, são gerados `60 × 59 / 2 = 1.770` pares distintos, divididos em 30 lotes de 59. Cada worker utiliza até dois processos de trabalho através de `ProcessPoolExecutor`.

O fator de carga permite repetir operações de cálculo para testes sintéticos de CPU, sem alterar a similaridade final. O fator `1` é o modo normal.

### Comunicação e recuperação

O cliente utiliza timeouts, tentativas limitadas e espera exponencial. A chave `Idempotency-Key` identifica uma solicitação repetida; cada lote também possui um identificador determinístico e proteção por escritas condicionais.

A fila SQS entrega mensagens **pelo menos uma vez**. Um lote pode ser recalculado em caso de falha, mas os resultados persistidos não devem ser duplicados. A confirmação da mensagem ocorre somente após a persistência do resultado e do registro de conclusão.

O tempo de invisibilidade é de 60 segundos, renovado periodicamente durante o processamento. Se um worker parar sem confirmar uma mensagem, ela poderá voltar a ficar disponível para outro consumidor.

## Tecnologias

| Camada | Tecnologias |
| --- | --- |
| Backend e workers | Python, servidor HTTP da biblioteca padrão, Boto3, multiprocessing |
| Frontend | HTML, CSS e JavaScript nativos |
| Nuvem | Amazon EC2, S3, SQS, DynamoDB e Elastic Load Balancing |
| Infraestrutura como código | AWS CloudFormation e scripts Python |
| Desenvolvimento local | Docker Compose e Moto |
| Testes | unittest, scripts de benchmark e geração de documentos sintéticos |

## Execução local

O ambiente local emula os serviços AWS com Moto e não consome créditos do Learner Lab.

**Pré-requisitos:** Docker Desktop com Docker Compose; Python 3.10+ para executar os scripts fora dos contêineres (3.12 recomendado).

Abra um terminal na raiz do repositório, onde está o arquivo `compose.yaml`.

```powershell
docker compose up -d --build
docker compose ps -a
```

Acesse **[http://localhost:8080](http://localhost:8080)**.

O serviço `init` deve terminar com código 0; `moto`, `api`, `worker-a` e `worker-b` devem permanecer em execução.

1. Selecione os 60 textos de `data/sample/`.
2. Mantenha o fator de carga em `1` e inicie a verificação.
3. Acompanhe as 1.770 comparações e consulte os resultados.
4. Use **Repetir último envio** para testar a idempotência da solicitação.

Para visualizar os logs e, posteriormente, encerrar o ambiente:

```powershell
docker compose logs -f worker-a worker-b
# Ctrl+C encerra apenas a visualização dos logs.
docker compose down
```

> Os dados do Moto são voláteis. Exporte resultados importantes antes de remover os contêineres. A emulação não substitui os testes reais em zonas distintas da AWS.

### Testes automatizados

Para executar apenas o algoritmo, sem Docker nem dependências externas:

```powershell
py -m scripts.quick_demo
```

Para executar a suíte de testes:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A versão 0.2.0 registra **10 testes Python aprovados**, além de verificações de sintaxe e lógica do frontend. Consulte o [registro de testes](docs/testes-v0.2.0.txt). Caso o inicializador `py` não esteja disponível, utilize o comando `python` correspondente à instalação local.

## Implantação na AWS

A infraestrutura foi validada no **AWS Academy Learner Lab**, região `us-east-1`, com quatro instâncias `t3.micro`, dois grupos de serviços distribuídos em duas zonas, um ALB, duas tabelas DynamoDB, uma fila SQS e um bucket privado.

Antes de executar, leia o [manual de implantação](docs/AWS-ACADEMY.md). É necessário ter uma sessão ativa, permissões para os serviços utilizados, VPC padrão com sub-redes públicas em duas zonas, perfil de instância `LabInstanceProfile` e credenciais temporárias configuradas no perfil `academy` da AWS CLI.

### Criar a infraestrutura

No PowerShell, na raiz do projeto, com o ambiente virtual preparado:

```powershell
aws configure set region us-east-1 --profile academy
aws sts get-caller-identity --profile academy

$MeuIP = (Invoke-RestMethod 'https://checkip.amazonaws.com').Trim() + '/32'
.\.venv\Scripts\python.exe -m infra.deploy deploy --profile academy --cidr $MeuIP
```

Confira a conta retornada e confirme a implantação digitando `plagicheck` quando solicitado. O script prepara o bucket, envia o código e cria a stack; o user data configura os serviços nas EC2.

```powershell
.\.venv\Scripts\python.exe -m infra.deploy status --profile academy
```

Abra a URL do balanceador retornada pelo comando depois que a stack estiver `CREATE_COMPLETE` e os dois targets da API estiverem `healthy`.

### Remover a infraestrutura

> [!IMPORTANT]
> A infraestrutura real consome créditos. Parar as EC2 ou encerrar o laboratório não garante que todos os recursos parem de gerar custos. Salve os resultados antes da remoção, pois os dados do projeto serão apagados.

```powershell
.\.venv\Scripts\python.exe -m infra.deploy destroy --profile academy
```

Confirme a remoção digitando `plagicheck` e verifique se não restaram recursos do projeto no console AWS.

**Segurança:** não publique credenciais no repositório. O acesso HTTP é restrito ao IPv4 autorizado, a porta SSH não é aberta e as instâncias utilizam o perfil de acesso do laboratório. Por ser um protótipo sem autenticação de usuários ou HTTPS, utilize exclusivamente documentos sintéticos.

## Resultados experimentais

Os resultados abaixo foram obtidos durante a validação do projeto em dezembro de 2026, em ambiente local e na AWS. Cada benchmark registrado concluiu 1.770 comparações únicas.

### Desempenho

| Ambiente | Fator de carga | Workers | Tempo (s) |
| --- | ---: | ---: | ---: |
| Docker | 1 | 2 | 6,702 |
| Docker | 1 | 1 | 4,448 |
| Docker | 1 | 2 | 6,729 |
| AWS | 100 | 2 | 25,686 |
| AWS | 100 | 1 | 59,860 |
| AWS | 100 | 2 | 73,074 |

Na AWS, a média das duas execuções com dois workers foi de **49,38 s**, frente a 59,86 s com um worker. Isso corresponde a um speedup observado de aproximadamente **1,21×** e a uma redução média de 17,51% no tempo.

O resultado local foi diferente: um worker terminou mais rapidamente. A amostra é pequena e os tempos variaram entre execuções; não é possível garantir ganho constante de desempenho. As cargas locais e da AWS são diferentes e não devem ser comparadas diretamente.

### Idempotência e tolerância a falhas

| Evidência na AWS | Resultado |
| --- | --- |
| Idempotência, fator 1 | Mesmo ID após repetição; 9,522 s; 1.770 pares únicos |
| Calibração, fator 150 | 53,343 s; 15 lotes por worker |
| Teste com interrupção de uma instância | 64,45 s entre a solicitação de parada e a conclusão |
| Distribuição final no teste de falha | Worker A: 6 lotes; Worker B: 24 lotes |
| Resultados após a interrupção | 1.770 pares, todos únicos |

O tempo de 64,45 s foi medido separadamente no terminal e não corresponde à duração total do pedido. A listagem final não identificou individualmente os lotes reentregues; portanto, os registros confirmam a conclusão sem duplicatas após a interrupção, mas não permitem reconstruir sozinhos todo o histórico de tentativas.

### Reproduzir um benchmark

Com a aplicação local em funcionamento:

```powershell
py -m scripts.benchmark --label local-idempotencia --repeat
```

Para gerar uma carga maior e testar o ambiente AWS, substitua `$Url` pela URL real retornada pelo script de implantação:

```powershell
py -m scripts.generate_documents --out data/stress --words 8000
py -m scripts.benchmark --url $Url --data data/stress --factor 100 --label aws-dois-workers
```

O script grava as execuções em `benchmarks/runs.csv` e verifica se existem exatamente 1.770 pares distintos. Para comparar uma e duas instâncias, mantenha os mesmos documentos e fator de carga.

## Estimativa de custos

Estimativa exportada da AWS Pricing Calculator em 03/12/2026, para a região Norte da Virgínia, considerando funcionamento contínuo de baixo tráfego:

| Recurso | Configuração | US$/mês |
| --- | --- | ---: |
| Amazon EC2 + EBS | 4 × t3.micro; 8 GB por instância | 32,93 |
| Amazon VPC | 6 IPv4 públicos em uso | 21,90 |
| Elastic Load Balancing | 1 Application Load Balancer | 16,66 |
| Amazon DynamoDB | 1 GB; classe Standard | 0,27 |
| Amazon SQS | 600 mil solicitações mensais | 0,24 |
| Amazon S3 | 1 GB Standard e requisições | 0,05 |
| **Total** | | **72,05** |

[Consultar a estimativa salva na AWS Pricing Calculator](https://calculator.aws/#/estimate?id=6fa08e38c27eeb42e30b4b1c115242d086a3f4c6)

O custo mensal teórico não é o valor efetivamente consumido no laboratório. O uso por sessões curtas e a remoção dos recursos reduzem os gastos; cobranças reais dependem da utilização. A estimativa exportada não contabiliza transferência de dados EC2, impostos ou eventuais excedentes de CPU.

## Estrutura do repositório

```text
plagicheck/
├── api/                  # API HTTP, interface e serviço de entrada
├── worker/               # Consumo de mensagens e processamento paralelo
├── common/               # Algoritmo, configuração e integração AWS
├── infra/                # CloudFormation, deploy, status e remoção
├── scripts/              # Geração de textos, demonstração e benchmarks
├── tests/                # Testes automatizados
├── data/sample/          # 60 documentos sintéticos
├── benchmarks/           # Resultados dos benchmarks
├── docs/                 # Documentação técnica e registros de desenvolvimento
├── compose.yaml          # Orquestração local
├── Dockerfile            # Imagem da aplicação
├── requirements.txt      # Dependências Python
└── README.md
```

## API REST

| Método | Rota | Finalidade |
| --- | --- | --- |
| `GET` | `/` | Interface web |
| `GET` | `/saude` | Verificação de saúde da API |
| `POST` | `/api/jobs` | Cria uma verificação com `Idempotency-Key` |
| `GET` | `/api/jobs/{id}` | Consulta situação e lotes da verificação |
| `GET` | `/api/jobs/{id}/results` | Consulta resultados após a conclusão |
| `GET` | `/api/jobs` | Histórico de verificações |

## Documentação

| Documento | Conteúdo |
| --- | --- |
| [Arquitetura técnica](docs/ARQUITETURA-TECNICA.md) | Fluxo, algoritmo, comunicação e consistência |
| [AWS Academy](docs/AWS-ACADEMY.md) | Credenciais, implantação e solução de problemas |
| [Testes e demonstração](docs/TESTES-E-DEMONSTRACAO.md) | Procedimentos de benchmark e teste de falha |
| [Interface v0.2.0](docs/INTERFACE-V0.2.0.md) | Painel e melhorias de usabilidade |
| [Benchmark local](docs/BENCHMARK-LOCAL.md) | Análise dos primeiros resultados |
| [Changelog](docs/CHANGELOG.md) | Histórico de desenvolvimento e decisões técnicas |
| [Resultados dos testes](docs/testes-v0.2.0.txt) | Registro dos testes automatizados |

Os arquivos técnicos em `docs/` preservam o histórico de desenvolvimento e podem conter pendências que já foram resolvidas. Este README consolida o estado após a validação na AWS; o relatório acadêmico e o vídeo de apresentação complementam as evidências do projeto.

## Contexto acadêmico

Desenvolvido para a disciplina **Sistemas Distribuídos e Paralelos**, do CESUPA, no semestre 2026.2, sob orientação do professor Fábio Rocha de Araújo.

O ChatGPT foi utilizado como apoio à implementação, revisão de código, scripts de infraestrutura, testes e materiais de preparação. A equipe realizou a validação local, a implantação e os experimentos na AWS, além da revisão do documento acadêmico e da apresentação.

---

<div align="center">

**PlagiCheck** · Projeto acadêmico de sistemas distribuídos

</div>
