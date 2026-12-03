# Custos e entregáveis do projeto

## 1. Créditos e custo

O AWS Academy Learner Lab disponibiliza crédito para uso acadêmico, mas saldo e duração da sessão dependem da turma. Não foi possível verificar sua conta. Evite usar conta pessoal. Teste local não consome créditos AWS; primeiro build Docker precisa baixar imagens/dependências. Nenhuma API paga de IA é necessária.

A infraestrutura proposta usa quatro EC2 t3.micro Linux, ALB, S3 Standard, SQS Standard, duas tabelas DynamoDB on-demand e discos gp3. Não usa RDS, NAT Gateway ou Elastic IP. EC2 usa IPv4 público automático e ALB internet-facing também utiliza IPv4 públicos (tipicamente pelo menos um por AZ; quantidade pode variar). A tabela abaixo é **modelo de planejamento**, não uma estimativa oficial já salva. Preencher com preços atuais no AWS Pricing Calculator e consumo planejado.

| Recurso | Configuração sugerida para estimativa mensal |
|---|---|
| EC2 | 4 x t3.micro Linux On-Demand, 730 h/mês |
| EBS | 4 x 8 GiB gp3 |
| ALB | 1 x ALB, 730 h/mês; estimar LCUs por tráfego real |
| IPv4 público | 4 EC2 + pelo menos 2 endereços ALB; 730 h cada |
| S3 Standard | 1 GB/mês estimado, estimar GET/PUT e transferência |
| SQS Standard | estimar Send/Receive/Delete/ChangeVisibility; polling gera requisições |
| DynamoDB | 2 tabelas on-demand; estimar leituras fortes, escritas e armazenamento |
| Transferência | internet e tráfego regional entre AZs conforme arquitetura |
| CPU credits | t3 é burstable; créditos excedentes no modo unlimited podem gerar custo; controlar carga |

Como referência, o material de apoio (p. 23) mostra US$ 83,21/mês para uma arquitetura diferente com RDS Multi-AZ e 50 GB S3. A versão atual substitui RDS por DynamoDB e precisa contabilizar IPv4/EBS e transferências. Não trate essa referência como o custo desta versão.

### Como obter a estimativa obrigatória

1. Abra https://calculator.aws/ e crie uma estimativa.
2. Região **US East (N. Virginia)** para todos os recursos. Adicione os itens da tabela, confira unidade e quantidade. Use as premissas de uso real e registre-as.
3. Inclua custo mensal total, custo por recurso e qual é o maior custo. Use uma segunda estimativa para cenário econômico, se desejar.
4. Salve/compartilhe a estimativa e coloque o **link gerado** no documento (R7). O link genérico da calculadora não atende R7.
5. Proposta de redução: remover a stack entre sessões; para produção, avaliar instâncias menores e escala por demanda, considerando disponibilidade. Não desative a redundância no teste obrigatório.

Custos do laboratório são abatidos do saldo acadêmico conforme recursos usados. Parar EC2 não apaga discos nem ALB. Remova a infraestrutura ao terminar, exportando evidências primeiro. Confira saldo/recursos órfãos. Não há garantia de desembolso zero caso se use outra conta ou se excedam as condições do laboratório.

## 2. Rastreamento de requisitos do enunciado

| Requisito | Implementação / evidência atual | Falta verificar |
|---|---|---|
| R1 serviços separados | API e worker; processos distintos e rede por SQS | EC2 reais em execução |
| R2 paralelismo | ProcessPoolExecutor; 30 lotes de 59; teste de 1.770 pares | tempo real com uma e duas instâncias |
| R3 comunicação | timeouts, retries, idempotência e escrita condicional | repetição ao vivo e falhas AWS |
| R4 dados replicados | S3, DynamoDB, SQS; leitura forte no status | mostrar console e justificar modelo |
| R5 tolerância a falha | duas AZs no template; SQS, visibilidade e ACK | parar EC2 em processamento e medir |
| R6 automação | infra/deploy.py + template.py; remoção | executar no Learner Lab |
| R7 custo | modelo de recursos acima | calculadora oficial salva, link e valores |
| R8 segurança | role, sem SSH, S3 privado, /32, sem credenciais reais | verificar permissões, SG e git |

## 3. Checklist de entrega

- [ ] Confirmar arquitetura e alternativas com a equipe.
- [ ] Executar testes locais (Windows + Docker).
- [ ] Implantar na AWS Academy; guardar logs de criação e AZs.
- [ ] Validar 60 textos, 1.770 pares e idempotência ao vivo.
- [ ] Medir com 1 e 2 workers usando a mesma carga.
- [ ] Medir recuperação após parada real de EC2 durante processamento.
- [ ] Criar estimativa na AWS Pricing Calculator, salvar e obter link.
- [ ] Revisar o código, README e scripts; publicar no Git da equipe (sem credenciais).
- [ ] Redigir PDF de arquitetura da equipe, até 8 páginas, com as 9 seções exigidas: tema, arquitetura, serviços, comunicação, dados/consistência, falhas, custo, alternativas descartadas, uso de IA.
- [ ] Preparar a apresentação de 10 min e arguição individual; garantir que cada pessoa saiba explicar o código.
- [ ] Enviar link Git e PDF no Google Classroom antes do encontro de apresentação.
- [ ] Após a apresentação, remover os recursos da AWS.

As notas técnicas deste repositório não são o documento acadêmico final: o enunciado exige que a equipe decida a arquitetura e escreva o documento. Não há medições de AWS nem link oficial salvo ainda. Não inventar resultados.
