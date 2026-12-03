# Notas técnicas para estudo e validação da arquitetura

Estas são decisões propostas pela IA na implementação inicial. A equipe precisa entender, revisar e aprovar as escolhas. O texto do PDF acadêmico final deve ser de autoria da equipe, conforme a seção 8 do enunciado. A arquitetura abaixo descreve o código, não comprova implantação.

## Fluxo

```mermaid
flowchart TB
 U[Professor / navegador] -->|HTTP REST| ALB[Application Load Balancer]
 subgraph A[Zona de disponibilidade A]
  A1[API A - EC2]
  W1[Worker A - EC2 / 2 processos]
 end
 subgraph B[Zona de disponibilidade B]
  A2[API B - EC2]
  W2[Worker B - EC2 / 2 processos]
 end
 ALB -->|HTTP 8080| A1
 ALB -->|HTTP 8080| A2
 A1 -->|HTTPS SendMessage| Q[SQS Standard regional]
 A2 -->|HTTPS SendMessage| Q
 W1 -->|HTTPS Receive / Delete| Q
 W2 -->|HTTPS Receive / Delete| Q
 A1 -->|HTTPS SDK| D1[DynamoDB Jobs]
 A2 -->|HTTPS SDK| D1
 A1 -->|HTTPS leitura forte| D2[DynamoDB Batches]
 A2 -->|HTTPS leitura forte| D2
 W1 -->|HTTPS SDK| D2
 W2 -->|HTTPS SDK| D2
 A1 -->|HTTPS textos e leitura de resultados| S[S3 Standard regional]
 A2 -->|HTTPS textos e leitura de resultados| S
 W1 -->|HTTPS textos e resultados| S
 W2 -->|HTTPS textos e resultados| S
```

As AZs específicas são escolhidas pelo script conforme a VPC padrão (não presumir us-east-1a e 1b). S3, DynamoDB e SQS são regionais, replicados entre zonas, fora das EC2. No local, os contêineres simulam os serviços, mas não são AZs reais.

## Componentes e propriedade dos dados

| Componente | Responsabilidade | Dados que escreve | Chamado por / cópias |
|---|---|---|---|
| API (`api/app.py`, `api/service.py`) | Validar, reservar ID, armazenar entrada, dividir em lotes, enfileirar, expor status/relatório | Jobs, S3 `inputs/`, mensagens SQS | HTTP do ALB, 2 EC2 |
| Worker (`worker/worker.py`) | Retirar mensagens, comparar textos, gravar resultado, confirmar lote | Batches (atividade/conclusão), S3 `results/` | SQS (pull), 2 EC2 |
| `common/similarity.py` | Funções puras reutilizadas pelo worker, sem rede | Nenhum | Biblioteca, não um serviço |
| `common/store.py` | Adaptador boto3 compartilhado para chamadas de armazenamento | Conforme serviço chamador | Biblioteca, não um terceiro serviço |

## Algoritmo e paralelismo

1. Normalização Unicode NFKC, `casefold`, remoção de pontuação pela tokenização de palavras. Acentos são mantidos.
2. Trigramas de palavras consecutivas, conjuntos de elementos únicos. Texto com menos de 3 palavras vira uma única sequência. Textos sem tokens produzem conjunto vazio.
3. Jaccard = tamanho da interseção / tamanho da união; 0 quando união vazia. Retorno em percentual com 4 casas.
4. `itertools.combinations` gera pares não ordenados, sem autocomparação. 60*59/2 = 1.770. Lotes de 59 produzem 30 mensagens.
5. Cada worker recebe até 2 mensagens, entrega cada lote a um processo do `ProcessPoolExecutor`, aguarda e confirma cada mensagem separadamente. São até 4 processos de trabalho ao usar 2 EC2. O modo `spawn` é compatível com Windows e evita herdar conexões boto3 por fork.
6. O fator de carga 1 é o modo normal. Fator maior repete o cálculo de interseção para a mesma comparação como **teste sintético de CPU**, sem alterar a pontuação. Não é melhoria do algoritmo nem tempo de espera artificial. Use dados maiores e calibração; valide com o professor se esse modo é aceitável para o teste de falha.

Limitações: não busca internet, não reconhece plágio semântico/paráfrase profunda, não distingue citação correta de cópia. Não é um julgamento sobre o aluno. Não é preciso pagar API de IA.

## API REST

| Método e rota | Descrição |
|---|---|
| GET `/` | Interface HTML |
| GET `/saude` | Liveness da API, HTTP 200. Não verifica saúde de todos os serviços AWS. |
| POST `/api/jobs` | Recebe JSON e cabeçalho `Idempotency-Key`, retorna 202 com job_id |
| GET `/api/jobs/{id}` | Status, lotes ativos, concluídos, progresso |
| GET `/api/jobs/{id}/results` | Resultados após conclusão; 409 se ainda em processamento |
| GET `/api/jobs` | Histórico informativo, até 100 itens de uma página, sem paginação no protótipo |

Corpo de exemplo (somente para explicar o contrato):

```json
{"documents":[{"name":"a.txt","text":"computação em nuvem distribuída"},{"name":"b.txt","text":"computação em nuvem distribuída"}],"work_factor":1}
```

Validação: 2–100 arquivos TXT, nomes únicos, até 256 KiB por texto, 8 MiB total de texto, corpo HTTP até 20 MiB. Não há upload de PDF ou DOCX. Código 400 para entrada inválida, 409 para chave reutilizada com conteúdo diferente, 503 para falha interna transitória. A API aguarda a gravação e o enfileiramento, não o processamento. O tempo de resposta depende do tamanho dos textos, da rede e dos 30 envios SQS; não há garantia de retorno em menos de 1 segundo. Medir na AWS.

## Idempotência e ordem de gravação

- Cliente gera chave aleatória uma vez por pedido. `job_id` é o SHA-256 truncado da chave; hash do conteúdo normalizado evita reutilização com dados diferentes.
- `PutItem` condicional em Jobs impede duas reservas para a mesma chave. `PutObject IfNoneMatch=*` impede alteração do conteúdo S3, mesmo em concorrência.
- Se a API cair entre criar o registro e enfileirar todos os lotes, a repetição do POST com a mesma chave reenvia todos os lotes (inclusive os já enviados); a API só responde 202 após tentar todos e marcar `queued=true`. Se o cliente nunca repetir um POST interrompido antes do aceite, o pedido pode permanecer `submitting`; não há reconciliador automático nesta versão.
- Cada mensagem tem `(job_id, batch_id)` determinístico. Worker consulta conclusão com leitura forte. Processos concorrentes podem recalcular a mesma tarefa, mas o resultado S3 tem chave fixa e escrita condicional, seguido por `PutItem` condicional em Batches. Não há incremento cego de contador. Progresso é calculado sobre registros concluídos únicos.
- Se houver falha depois do S3 mas antes da conclusão DynamoDB, novo worker pode calcular de novo, verifica conteúdo imutável e grava o marcador que faltava. Se houver falha depois do marcador mas antes do ACK, novo worker encontra conclusão e confirma a mensagem sem regravar.
- Atividade do lote é registrada como `active#0000` etc. (não conta como conclusão). Pode permanecer aparecendo como ativo depois da falha até o próximo recebimento. Identifica o último host que iniciou a tentativa, não uma garantia de liveness. O worker vencedor da conclusão fica no registro definitivo.

## Comunicação, timeout e novas tentativas

| Chamada | Timeout | Tentativas | Espera / idempotência |
|---|---|---|---|
| Navegador → API POST | 60 s por tentativa | 3 totais | 0,5 s e 1 s; mesma chave/corpo |
| Navegador → status | 15 s por tentativa | 3 totais por consulta | 0,5 s e 1 s; GET sem efeito; nova consulta a cada ~2,5 s |
| Cliente benchmark → API | 60 s por tentativa | 3 totais | 0,5 s e 1 s; mesma chave |
| API/worker → S3 e DynamoDB | conexão 3 s, leitura 10 s | 3 totais pelo SDK | modo standard com backoff exponencial e jitter (não intervalo fixo); condições de escrita |
| API/worker → SQS | conexão 3 s, leitura 20 s | 3 totais pelo SDK | modo standard; `ReceiveMessage` long polling 10 s; duplicatas toleradas |
| ALB → API | health check 10 s; timeout padrão de health check (5 s) | 2 falhas consecutivas | retira target não saudável; cliente repete requisição |
| Worker ao processar falha | visibilidade 60 s, renovada a cada ~20 s | reentregas enquanto mensagem retida (4 dias) | não faz ACK em erro; ACK só após persistência; cada chamada SDK limitada |

O SDK aplica backoff e jitter, e pode não repetir erros definitivos. Os loops de polling são atividade normal do serviço; não uma única requisição com tentativas infinitas. SQS Standard fornece entrega ao menos uma vez, não exatamente uma vez. Não há DLQ nessa primeira versão: erros permanentes precisam ser diagnosticados pelo operador, e pedidos podem ficar incompletos até expirar a mensagem. Melhorias futuras: DLQ, monitoramento, reconciliador, índices e cache de textos.

## Dados e consistência

| Dado | Onde | Escrita | Leitura | Cópia | Frescor |
|---|---|---|---|---|---|
| Manifesto/ID e chave | DynamoDB Jobs | API | API | 3 AZs automáticas | leitura forte para status e reserva |
| Status do enfileiramento | DynamoDB Jobs | API | API | 3 AZs | leitura forte |
| Atividades/conclusões | DynamoDB Batches | Worker | API/worker | 3 AZs | leitura forte; atividade pode não representar host vivo |
| Textos | S3 Standard `inputs/` | API | Worker | >=3 AZs | forte após PUT bem-sucedido |
| Resultados | S3 Standard `results/` | Worker | API | >=3 AZs | forte após PUT; só expostos ao completar |
| Mensagens | SQS Standard | API; worker confirma | Worker | várias AZs | não aplicável; entrega ao menos uma vez |
| Histórico | DynamoDB Jobs | API | API | 3 AZs | leitura forte por item a cada atualização manual; a lista pode envelhecer depois da leitura. |
| Pacote de código | S3 `deploy/` | script | EC2 no bootstrap | >=3 AZs | forte após PUT |

DynamoDB não expõe primário/réplica para leitura direcionada como RDS: usar `ConsistentRead=True` na tabela base equivale a solicitar a versão mais recente das escritas confirmadas. Não é uma transação única abrangendo todas as consultas; a API pode observar progresso entre operações e a lista exibida é um retrato da última atualização, não um snapshot transacional.

## Segurança e limitações

Sem credenciais reais no código; perfil LabInstanceProfile, IMDSv2, S3 privado e criptografado, SQS criptografada, discos criptografados. As duas tabelas usam criptografia padrão do DynamoDB. HTTP público apenas para o IP /32 do operador. Sem porta SSH aberta. A role compartilhada do Lab não fornece isolamento IAM por serviço; a separação de propriedade é lógica. A aplicação é protótipo acadêmico, sem login, TLS, autorização de múltiplos usuários, limitação de taxa ou proteção contra abuso sofisticado. Use somente dados sintéticos. Python HTTP server escolhido por simplicidade; para produção utilizar framework/servidor robusto e autenticação/TLS.

## Alternativas para a equipe avaliar

- REST síncrono entre API e worker: descartável porque prenderia a requisição do usuário e exigiria outro mecanismo de persistência/reentrega. SQS atende à recuperação.
- RDS Multi-AZ: válido, mas DynamoDB sob demanda tem menos recursos dedicados e permite leituras fortes e escrita condicional. Verificar aceitação com o docente, que usa RDS em exemplo, mas permite DynamoDB no R4.
- Um único processo/instância: não demonstra distribuição e falha de máquina; dois serviços separados e duas AZs são exigidos.
- Framework Flask: pode ser adotado mais tarde; a versão inicial usa HTTP da biblioteca padrão para reduzir dependências.

Fontes de consulta: enunciado, páginas 1–6; material de apoio, páginas 4, 7, 11–19 e 21–23. Documentação oficial: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html ; https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues.html ; https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html ; https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html ; https://docs.aws.amazon.com/boto3/latest/guide/retries.html .
