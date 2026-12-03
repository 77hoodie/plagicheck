# Manual de implantação — AWS Academy Learner Lab

## 1. Pré-requisitos e limites

O enunciado exige `us-east-1`, perfil `LabInstanceProfile` e recursos criados por script. Este protótipo usa CloudFormation (gerado por `infra/template.py`) e boto3 (`infra/deploy.py`). Precisa de permissão para CloudFormation, EC2, ALB, S3, SQS e DynamoDB. Não cria papéis IAM. O acesso real depende das restrições da turma; confirme o saldo, duração da sessão e a lista de serviços do Learner Lab. O ambiente de elaboração não tinha acesso a essa conta.

1. Acesse a disciplina AWS Academy, entre no Learner Lab e clique **Start Lab**.
2. Confira o saldo e o cronômetro. Não crie conta AWS pessoal para testar este projeto.
3. Em **AWS Details**, copie as credenciais temporárias para seu arquivo de credenciais da AWS, fora do repositório. No Windows, normalmente `%USERPROFILE%\.aws\credentials`. Use um perfil separado, por exemplo `[academy]`. O bloco precisa conter `aws_access_key_id`, `aws_secret_access_key` e `aws_session_token`. Se o portal mostrar `[default]`, renomeie apenas o cabeçalho para `[academy]` ao copiar. Não envie o conteúdo para outras pessoas, ChatGPT ou GitHub.
4. No PowerShell, dentro da raiz do projeto, prepare as dependências:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
aws sts get-caller-identity --profile academy --region us-east-1
```

Confira se o ID da conta retornado é o do laboratório. Se o comando der `ExpiredToken`, renove as três credenciais no portal. Se tiver AWS CLI ausente, use a própria mensagem de conta mostrada pelo script e confira antes de digitar a confirmação. O script sempre fixa a região em us-east-1.

## 2. Implantação

Descubra seu IPv4 público (por exemplo no navegador, pesquisando seu IP). Informe somente esse IP com máscara `/32` ao script; é o endereço autorizado a abrir a interface HTTP. Não use `0.0.0.0/0`. Se a rede do campus mudar seu IP, execute novamente com o novo IP. A aplicação não tem autenticação nem HTTPS, portanto não use documentos reais.

```powershell
# Substitua SEU_IP_PUBLICO por seu IPv4, mantendo /32.
.\.venv\Scripts\python.exe -m infra.deploy deploy --profile academy --cidr SEU_IP_PUBLICO/32
```

O script mostra a conta e pede que digite `plagicheck` para confirmar. Pode demorar vários minutos, conforme a AWS; não encerre a sessão do Learner Lab durante a criação. Em outra aba, CloudFormation > Stacks > plagicheck > Events mostra o progresso. A criação automatizada faz:

- Descobre VPC padrão e duas sub-redes públicas em AZs distintas com rota ao internet gateway; não cria VPC ou NAT.
- Descobre AMI Amazon Linux 2023 x86_64; cria bucket privado, criptografado e com tag de projeto; envia um ZIP determinístico com o código.
- Valida/usa o modelo de infraestrutura, cria duas tabelas DynamoDB sob demanda, uma fila SQS Standard (60 s de visibilidade, 4 dias de retenção), três grupos de segurança, quatro EC2 t3.micro (8 GiB gp3 cada), ALB e target group com health check `/saude`.
- User data baixa o código do S3 usando LabInstanceProfile, instala Python/pip e executa o serviço systemd. Não exige SSH. Todas as instâncias têm IP público para acesso aos endpoints AWS e download de dependências; somente a API aceita tráfego interno do ALB na porta 8080; workers não recebem conexões de entrada. Porta 22 não é aberta.

O script imprime a URL do ALB e os IDs das instâncias. Confira os estados e AZs:

```powershell
.\.venv\Scripts\python.exe -m infra.deploy status --profile academy
```

Abra a URL `http://...elb.amazonaws.com` **somente depois de os dois targets estarem healthy**. O CloudFormation pode ficar CREATE_COMPLETE antes de o user data concluir. A API não depende de credenciais de usuário: boto3 obtém as credenciais da role pelo IMDSv2.

## 3. Erros comuns

| Sintoma | Verificação |
|---|---|
| AccessDenied / UnauthorizedOperation | Confira se está na conta Academy; veja o evento exato do CloudFormation. Não tente ampliar IAM. Consulte o professor se o serviço estiver bloqueado. |
| Sem VPC padrão ou duas sub-redes | Este script não cria rede adicional automaticamente; confirme a configuração permitida na turma. |
| Stack em ROLLBACK_COMPLETE | Veja Events para identificar o recurso que falhou. Remova a stack com `destroy` e tente após corrigir a causa. |
| Targets unhealthy | EC2 > Monitor and troubleshoot > Get system log. Procure `plagicheck-bootstrap`, falhas de `dnf`, `aws s3 cp`, pip ou systemd. O bootstrap depende de acesso de saída à internet/S3. |
| URL não abre | Verifique o IPv4 `/32` autorizado, health check e sessão ativa. |
| Pedido parado | Veja a fila SQS, workers em execução e os registros ativos no painel; AWS Academy pode ter encerrado a sessão. |
| IP mudou | Repita `deploy` com novo CIDR e o mesmo código. O script atualiza apenas o acesso ao ALB. |
| Código mudou | A versão 0.1 não atualiza user data automaticamente; exporte evidências, `destroy` e novo `deploy`. |

## 4. Pausar, retomar e remover

A sessão pode parar EC2 automaticamente. O comando `start` liga as quatro instâncias da stack; o systemd retoma os programas. Se uma instância foi **terminada** (não apenas parada), o comando start não a recria; remova/reimplante a stack após guardar evidências. Para teste de falha prefira STOP.

```powershell
.\.venv\Scripts\python.exe -m infra.deploy stop --profile academy
.\.venv\Scripts\python.exe -m infra.deploy start --profile academy
```

**STOP não encerra todos os custos**: ALB, discos EBS e dados armazenados podem continuar cobrando créditos. Prefira remover a stack ao terminar o trabalho de um dia, depois de exportar os resultados e evidências.

```powershell
.\.venv\Scripts\python.exe -m infra.deploy destroy --profile academy
```

Confirme `plagicheck`. O script remove a stack e esvazia/apaga somente o bucket dedicado com tag `Project=PlagiCheck`. É irreversível: textos, status e resultados são apagados. Não utilize o bucket para outros dados. Se o deploy falhou antes da criação da tag, confira a propriedade do bucket e remova-o pelo console após garantir que pertence ao projeto. Caso a stack não consiga ser removida, veja Events. Confira EC2, EBS, Load Balancers, Target Groups, S3, SQS e DynamoDB na região us-east-1. Não deixe recursos órfãos. O encerramento da sessão não substitui a remoção.

## 5. Documentação oficial consultável

- AWS Academy Learner Lab (portal da disciplina; regras vigentes do seu laboratório).
- https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/Welcome.html
- https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html
- https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-files.html
- https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html
