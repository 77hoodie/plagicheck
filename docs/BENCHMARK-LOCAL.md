# Análise dos benchmarks locais recebidos

Fonte: `benchmarks/runs.csv` do ZIP fornecido pelo usuário. O arquivo original foi preservado.

| Execução | Fator | Segundos | Pares únicos | Lotes A | Lotes B |
|---|---:|---:|---:|---:|---:|
| local-dois-workers (1) | 1 | 6,702 | 1770 | 15 | 15 |
| local-um-worker | 1 | 4,448 | 1770 | 30 | 0 |
| local-dois-workers (2) | 1 | 6,729 | 1770 | 19 | 11 |

Média de duas execuções com dois workers: 6,7155 s. Comparada à única execução com um worker: speedup de 0,662 (tempo de um / média de dois), ou cerca de 51,0% de aumento de duração. Comparação exploratória: a amostra é pequena, a opção `--repeat` não fica gravada no CSV e pode ter incluído o custo adicional do POST repetido na primeira execução. Compare novamente sob condições equivalentes, sem `--repeat`, idealmente três ou mais repetições por cenário, usando a mediana. Não invente resultados ou atribua causalidade sem medir.

Cada linha só é gravada pelo script após checagem de 1770 resultados e 1770 pares distintos. Os três IDs são diferentes (execuções independentes). Isso comprova a execução local e a ausência de pares duplicados nesses resultados, mas não demonstra por si só repetição da mesma requisição nem recuperação de falha em andamento. O teste de um worker parou o segundo antes do envio; é um benchmark, não teste de falha. Os contêineres compartilham recursos físicos e o mesmo Moto; não são prova de duas zonas AWS.

Na apresentação, use os resultados reais da AWS com a mesma carga nos dois cenários. Se a execução com dois workers não for mais rápida, explique os limites do experimento. A exigência do professor é medir e informar, não obter uma aceleração predeterminada.
