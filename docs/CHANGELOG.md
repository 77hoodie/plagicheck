# Registro de desenvolvimento e declaração de assistência

## v0.1.1 — 03/12/2026

- Relato do usuário: `ResolutionImpossible` durante `pip install` na construção Docker, envolvendo botocore e urllib3. A causa exata não é confirmável pelo trecho final do log.
- `requirements.txt`: fixadas as sete dependências diretas e transitivas em versões compatíveis com Python 3.10+; selecionadas a partir do ambiente de testes disponível.
- `Dockerfile`: instalação com timeout e tentativas limitadas e `pip check` após a instalação.
- `infra/template.py` e `infra/cloudformation.json`: Python 3.12 explícito na EC2 e verificação de dependências, mantendo o Python de sistema intacto.
- `README.md` e `docs/CORRECAO-DOCKER.md`: instruções de reconstrução e diagnóstico. Nenhuma alteração no algoritmo, interface ou dados de exemplo.
- Assistência: ChatGPT para diagnóstico, alteração dos arquivos e execução dos testes. Docker Desktop e AWS Academy ainda precisam de validação real.

## v0.1.0 — 01/12/2026

**Objetivo:** primeira versão executável, sem depender de serviços pagos de terceiros, para desenvolvimento no Windows e futura implantação no AWS Academy.

| Componente | Trabalho realizado |
|---|---|
| `common/similarity.py` | algoritmo Jaccard com trigramas, divisão dos pares e fator de carga |
| `common/config.py` | configuração por ambiente, boto3 com timeouts e retry limitado |
| `common/store.py` | adaptador S3/SQS/DynamoDB, gravação condicional, atividade e conclusão de lotes |
| `api/service.py` | validação, hash de chave e conteúdo, reserva, reenvio seguro, status e resultados |
| `api/app.py` | API HTTP, endpoints, arquivos estáticos, códigos de erro e health check |
| `api/templates`, `api/static` | interface em português, seleção de arquivos, progresso, retry, histórico e CSV |
| `worker/worker.py` | consumidor, pool de processos, visibilidade renovada, confirmação após gravação |
| `infra/local_init.py`, Dockerfile, Compose | emulador local, duas réplicas do worker e API |
| `infra/template.py`, `infra/cloudformation.json` | modelo AWS para 4 EC2, ALB, 2 AZs, DynamoDB, SQS e SG |
| `infra/deploy.py` | deploy, status, start/stop e limpeza do bucket/stack |
| `scripts` | gerador do corpus, demo sem dependências, benchmark e calibração |
| `tests/test_core.py` | 9 testes automatizados (contrato simulado, HTTP e estrutura) |
| `docs` | notas de arquitetura, instruções Windows/AWS, checklist, limites e evidências locais |

### Decisões tomadas nesta primeira implementação

- Nome provisório PlagiCheck. Mantido o padrão API + SQS + workers e DynamoDB propostos na conversa. Arquitetura exige aprovação da equipe.
- Em vez de Flask, HTTP da biblioteca padrão; menos dependências e teste possível no ambiente de elaboração. Não é servidor de produção.
- Em vez de LocalStack, Moto (emulador de código aberto); não precisa de conta ou licença paga para os serviços usados aqui. A versão local não prova replicação real.
- Em vez de scripts Bash dependentes de WSL, automação Python/boto3 e CloudFormation, invocável pelo PowerShell. Arquivo JSON também incluído; `template.py` é a fonte geradora.
- Não há RDS, API externa de IA, comparação com a internet nem upload de PDF. Texto sintético evita dados pessoais.
- Sem credenciais AWS no código. Valores `local/local` no adaptador são fictícios e usados somente com endpoint local explícito.
- Modo de carga de CPU explicitamente sintético; calibrar e validar com professor. Não há `sleep` no cálculo para fabricar tempo.

### Testes realizados e não realizados

- Executado: compilação Python, 9 testes unitários/contrato, servidor HTTP local com FakeStore, teste de processos reais, 60 arquivos/1.770 comparações, validação sintática JS. Consulte logs.
- Não executado: Docker/Moto (Docker indisponível no ambiente de elaboração), implantação AWS (sem acesso/credenciais), teste real de falha entre EC2, Windows, benchmark AWS e AWS Pricing Calculator salva. Não se afirma que a implantação está validada. As permissões do Learner Lab, disponibilidade de AMI/sub-redes, saúde do bootstrap e custo precisam ser confirmados.
- Limitações: sem DLQ ou reconciliador automático de pedidos interrompidos antes do aceite, sem autenticação/TLS, histórico limitado, sem monitoramento independente. Visibilidade renovada pelo worker; recuperação depende da fila e da carga. Ver `ARQUITETURA-TECNICA.md`.

### Uso de IA (registro para a equipe)

Ferramenta: ChatGPT. Apoio prestado: geração e revisão inicial de código Python, HTML/CSS/JS, scripts de benchmark e implantação, template CloudFormation, Docker, testes e notas de desenvolvimento. O trabalho foi testado no ambiente disponível conforme os logs. A equipe deve revisar e compreender o código e registrar de forma verdadeira quais partes utilizou ou modificou na seção 9 do PDF, além de tomar as próprias decisões de arquitetura e redigir o texto final. O enunciado autoriza apoio de IA para código/scripts, mas exige autoria da equipe nas decisões e no documento acadêmico.
