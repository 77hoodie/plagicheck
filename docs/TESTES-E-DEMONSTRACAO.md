# Testes, medição de desempenho e apresentação

## 1. Evidências já disponíveis

- `testes-executados.txt`: log de 9 testes em Linux. Testes de API HTTP com adaptador em memória, contrato de idempotência, falha entre S3 e DynamoDB, recuperação de enfileiramento parcial, validação, algoritmo, paralelismo e estrutura do template.
- `demo-local-executada.txt`: execução real do algoritmo com 60 textos, 1.770 pares e 2 processos na máquina de elaboração; resultado de 1,177 s naquela máquina. Não é tempo de AWS e não deve ser usado na comparação de instâncias.
- O usuário validou a versão 0.1.1 no Docker/Moto e forneceu três benchmarks (veja BENCHMARK-LOCAL.md). A versão 0.2.0 e a AWS real ainda não foram validadas no computador/conta do usuário; o código foi compilado e o JavaScript verificado sintaticamente. Os testes com FakeStore não reproduzem a semântica de concorrência da AWS; validar os casos no ambiente real.

## 2. Teste de integração local

Com o Docker Compose em execução:

```powershell
py -m scripts.benchmark --label local-dois-workers --repeat
```

O programa imprime ID, progresso, quantidade de lotes por host e o tempo total, valida 1.770 pares únicos, grava `benchmarks/runs.csv`. A execução com `--repeat` mede também o custo do POST repetido; para comparação de desempenho, retire a opção nos dois testes.

Para testar com um worker local, sem pedido em andamento:

```powershell
docker compose stop worker-b
py -m scripts.benchmark --label local-um-worker
docker compose start worker-b
py -m scripts.benchmark --label local-dois-workers
```

A emulação é útil para depurar mas não comprova R5 (AZs e falha real da instância). Em particular Moto não tem as mesmas garantias de produção.

## 3. Benchmark obrigatório na AWS

Após a implantação, use o endereço do ALB e o mesmo conjunto de 60 textos, fator e tipo de instância nos dois cenários. Aguarde conclusão de qualquer pedido anterior. Faça três repetições, se houver crédito e tempo, e compare medianas; use chaves novas (o script gera automaticamente).

```powershell
$Url = 'http://SUBSTITUA-PELO-DNS-DO-ALB'
# Identifique os IDs reais de WorkerA e WorkerB pelo status da stack.
aws ec2 stop-instances --instance-ids i-ID-DO-WORKER-B --profile academy --region us-east-1
aws ec2 wait instance-stopped --instance-ids i-ID-DO-WORKER-B --profile academy --region us-east-1
py -m scripts.benchmark --url $Url --label aws-um-worker
aws ec2 start-instances --instance-ids i-ID-DO-WORKER-B --profile academy --region us-east-1
aws ec2 wait instance-status-ok --instance-ids i-ID-DO-WORKER-B --profile academy --region us-east-1
# Confirme no log que o serviço retomou antes de iniciar.
py -m scripts.benchmark --url $Url --label aws-dois-workers
```

Não use IDs de exemplo literalmente. Confirme no CSV que os dois hosts realmente processaram lotes. Se apenas um host trabalhar, repita com carga maior. O t3.micro é burstable: CPU credits, tempo de download, cold start e SQS podem afetar o resultado. Não prometa aceleração 2x. Compare o mesmo fator e corpus, sem alteração de algoritmo. Registre também o tempo de aceite HTTP se quiser avaliar a resposta inicial (a API enfileira os lotes antes de retornar 202).

| Medida | 1 worker | 2 workers |
|---|---:|---:|
| Tipo de instância | a preencher | a preencher |
| Pares | 1.770 | 1.770 |
| Processos por worker | 2 | 2 |
| Fator | a preencher | mesmo valor |
| Tempo medido | a medir | a medir |
| Lotes por host | a medir | a medir |

Speedup = tempo com 1 worker / tempo com 2 workers. Resultados dependem da execução real; não preencha com estimativas.

## 4. Teste de falha real (obrigatório)

O enunciado exige pedido de pelo menos 30 s, parar/encerrar a instância enquanto ela processa, conclusão na outra sem duplicata e tempo medido entre falha e conclusão (página 5). O professor reservou 2,5 minutos da apresentação a esse teste; ensaie para caber. Não use `sleep()` para fingir processamento.

### Calibrar a carga

O corpus de exemplo com fator 1 pode acabar em poucos segundos. O fator de carga aumenta trabalho real de CPU, repetindo o cálculo Jaccard; a pontuação final não muda. Verifique com o professor se ele aceita essa carga sintética. Se preferir textos maiores, gere outro conjunto:

```powershell
py -m scripts.generate_documents --out data/stress --words 8000
py -m scripts.calibrate --data data/stress --factor 100
```

O resultado da calibração é somente local e serial; ajuste com o benchmark real na AWS. Fator máximo 1000. Evite cargas tão longas que a recuperação ultrapasse o tempo da apresentação. Em `data/stress`, 60 x ~72 KiB cabe no limite de 8 MiB de texto. Execute o pedido sem falha antes para medir se de fato demora >=30 s.

### Ensaio local, não substitui EC2

```powershell
py -m scripts.benchmark --data data/stress --factor 100 --label local-falha
```

Em outro terminal, observe `docker compose logs -f worker-a worker-b` ou o painel pelo ID impresso. Enquanto um lote estiver ativo, faça `docker compose kill worker-a` ou `docker compose kill worker-b` (somente o worker que está processando). Aguarde retorno da mensagem e conclusão pelo outro. Depois faça `docker compose start worker-a worker-b`.

### Falha AWS

1. Mostre no console EC2 os dois IDs e zonas distintas. Abra a aplicação e a tela das instâncias em abas separadas.
2. Envie a carga calibrada (ou rode o benchmark com `--url $Url --data data/stress --factor VALOR --label aws-falha`). Anote a hora de envio. Acompanhe o job pelo painel.
3. Veja um lote com estado 'Em execução / aguardando retry', horário de início e ID de worker. Escolha um lote recém-iniciado (atividade pode ficar desatualizada). A coluna servidor usa o instance ID real na AWS. Acompanhe também o log de sistema quando disponível.
4. Enquanto houver pedido em andamento, pare **somente** o worker selecionado (EC2 > Instance state > Stop instance), ou execute o comando abaixo. Prefira STOP a terminate, para poder retomar. Anote a hora da solicitação e a hora em que a instância parou; use a mesma definição de falha em todas as medições.

```powershell
Get-Date -Format o
aws ec2 stop-instances --instance-ids i-ID-DO-WORKER-ATIVO --profile academy --region us-east-1
```

5. Não reinicie o worker até a verificação concluir. O SQS mantém a mensagem invisível por até 60 s desde a última renovação; depois a disponibiliza ao outro worker. Com outros lotes pendentes pode haver espera adicional. O tempo de recuperação é medido da falha à conclusão do pedido, não só até o retry.
6. Mostre 1.770/1.770 pares, 30 lotes concluídos, resultado CSV com 1.770 linhas de dados únicas e o mesmo job ID. Confirme que pelo menos um lote que estava no worker interrompido foi concluído pelo outro. A atividade não concluída é sobrescrita pelo novo worker; capture a evidência antes da falha. Se o worker parado já tiver concluído todos os seus lotes, o teste é inconclusivo: repita com carga calibrada.
7. Anote a hora da conclusão e a diferença. Guarde logs, capturas de apoio e CSV. Conforme atualização comunicada pelo usuário, a apresentação será enviada em vídeo: grave a execução real, preferencialmente sem cortes nesta etapa, não apenas capturas.
8. Reinicie o worker parado se for repetir os testes. Ao final, exporte tudo e remova os recursos.

| Registro | Valor real |
|---|---|
| Job ID | a medir |
| Instância interrompida / AZ | a medir |
| Instância sobrevivente / AZ | a medir |
| Hora de envio | a medir |
| Hora da falha | a medir |
| Hora de conclusão | a medir |
| Recuperação (conclusão - falha) | a medir |
| Pares únicos / lotes | a verificar (1.770 / 30) |

## 5. Roteiro de apresentação (10 minutos)

| Tempo | Evidência ao vivo |
|---|---|
| 1 min | Script ou stack e horários da implantação |
| 2 min | Diagrama, padrão e requisito que o justifica; explicar duas AZs e propriedade dos dados |
| 2 min | Envio, ID e repetição com mesma chave, sem novos resultados |
| 1,5 min | S3, DynamoDB e SQS no console; replicação automática e consistência |
| 2,5 min | Falha com pedido ativo, parada de uma EC2, recuperação e tempo medido |
| 1 min | Estimativa AWS Pricing Calculator salva e redução de custo |

A arguição foi cancelada segundo o usuário; os quatro integrantes continuam falando. Preserve a ordem do roteiro, com teoria gravada separadamente e demonstrações de execução real gravadas pelo responsável técnico. Perguntas de estudo: por que SQS Standard entrega pelo menos uma vez? O que acontece se cair antes de ACK? Por que consultar DynamoDB com leitura forte? Qual a diferença entre processo e instância? Por que o contador não é atualizado cegamente? Por que 60 documentos geram 1.770 pares? Por que S3 não deve ser substituído por disco local? O que o health check realmente verifica?
