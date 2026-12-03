# Correção 0.1.1 — instalação de dependências

O erro `ResolutionImpossible` ocorreu durante o build, antes da execução da aplicação. O arquivo original permitia `boto3>=1.36,<2`, deixando o pip explorar muitas versões. O trecho disponível não prova a causa raiz (por exemplo, restrição externa, índice de pacotes ou falha de acesso). As versões fixadas são compatíveis entre si e com Python 3.10+. Docker e EC2 usam Python 3.12.

## Windows / PowerShell

Na raiz da nova versão, com Docker Desktop aberto:

```powershell
docker compose down
docker compose --progress plain build --no-cache
docker compose up -d --no-build
docker compose ps -a
```

Acesse http://localhost:8080. `init` deve sair com código 0; `moto`, `api`, `worker-a`, `worker-b` devem permanecer ativos. `down` pode descartar dados locais do emulador; não é necessário apagar volumes ou executar prune.

Se o build falhar novamente, teste separadamente o acesso a PyPI a partir de um contêiner (não usa AWS):

```powershell
docker run --rm python:3.12-slim python -m pip install --index-url https://pypi.org/simple --no-cache-dir -v urllib3==2.7.0
```

Se falhar, verifique mensagens de proxy, TLS, DNS, acesso ao índice e disponibilidade do pacote. Não desative a validação TLS. Se passar, mas o build falhar, guarde o log completo:

```powershell
docker compose --progress plain build --no-cache 2>&1 | Tee-Object -FilePath build.log
```

Não envie tokens ou credenciais que apareçam no log.

Referências: https://pip.pypa.io/en/stable/topics/dependency-resolution/ ; https://docs.aws.amazon.com/linux/al2023/ug/python.html .

Validação: metadados das dependências instaladas conferidos; testes do projeto executados no ambiente de elaboração (ver `testes-v0.1.1.txt`). Não foi possível construir a imagem Docker nem testar a EC2 neste ambiente.
