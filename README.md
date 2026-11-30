# radar-brasil

Pipeline que coleta, valida e normaliza dados abertos brasileiros. A saída
aprovada, `data/latest.json`, pode alimentar um dashboard; este repositório
não hospeda nem atualiza um dashboard por conta própria.

## Fontes

| Fonte | Recorte e unidade | Validação |
| --- | --- | --- |
| [IBGE, SIDRA 1737](https://sidra.ibge.gov.br/tabela/1737) | Seis últimas variações mensais do IPCA Brasil (%) | Variável, unidade, localidade, meses consecutivos e atualidade |
| [Banco Central, SGS 432](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom/resource/2cb57a62-49de-405d-938b-482051a6e166) | Meta Selic (% a.a.) dos últimos trinta dias corridos, até a data da coleta | Janela sem lacunas, datas válidas e valores não negativos |
| [Portal da Transparência](https://api.portaldatransparencia.gov.br/swagger-ui/index.html) | Despesa paga (R$) por órgão vinculado ao Ministério da Saúde (SIAFI 36000), no ano corrente | Ano, órgão, paginação completa e números monetários |

Todas as fontes rejeitam dados vazios, duplicados ou fora do contrato.
Os valores são strings decimais com ponto e sem separador de milhar; os
períodos são `AAAA-MM`, `AAAA-MM-DD` ou `AAAA`, conforme a fonte.
O ano do Portal e o relógio da coleta usam UTC.

## Executar

Requer Python 3.10 ou superior; não há dependências externas. Solicite a
[chave do Portal](https://portaldatransparencia.gov.br/api-de-dados/cadastrar-email)
e disponibilize-a como variável de ambiente `PORTAL_TRANSPARENCIA_API_KEY`
via seu gerenciador de segredos. Não grave a chave no repositório.

```sh
python3 -m radar_brasil
python3 -m unittest discover -s tests -v
```

A coleta grava `report.json` e `candidate.json` em `data/runs/<execução>/`
(ignorados pelo Git), inclusive quando algumas fontes falham. O relatório
mostra quantas linhas passaram na validação em cada fonte, os erros e as
contagens de inclusões, remoções, alterações e linhas inalteradas em relação
ao último `data/latest.json`. Ausência de chave não impede IBGE e Banco
Central de executar, mas impede a promoção do resultado.
Se o SGS retornar HTML de rejeição em vez de JSON, mesmo com HTTP 200,
execute novamente em uma rede autorizada a acessar a API oficial.

## Rotina semanal

1. Execute em uma branch baseada no último snapshot aprovado, com
   `python3 -m radar_brasil --publish`. A opção só atualiza `data/latest.json`
   localmente se as três fontes passarem e não houver alertas. Não há
   publicação remota automática.
2. Em caso de sucesso (código **0**), revise o diff de dados, inclua
   `data/latest.json` no PR e resuma a validação, as inclusões, as remoções
   e as revisões. A primeira execução completa não tem base de comparação.
3. Se alguma fonte falhar ou for pulada (código **1**), investigue o erro e
   mantenha a base anterior. Quando uma API mudar, adicione um teste de
   regressão com a resposta representativa.
4. Se houver alertas (código **2** quando todas as fontes passaram), encaminhe
   os valores anterior e atual para revisão, sem incluir o candidato em um PR
   de dados. Em uma coleta incompleta, verifique também os alertas das fontes
   que passaram. Nenhum desses casos sobrescreve a base.

Os alertas cobrem revisões e novas observações que variem pelo menos 1 ponto
percentual em IPCA/Selic, revisões da despesa no mesmo ano de pelo menos 25%
e R$ 1 milhão (com base zero, vale o limite absoluto), e remoções dentro da
janela atual. A troca de ano fiscal não compara o acumulado novo ao anterior.
A CI executa testes determinísticos com um servidor HTTP local, sem chave
real ou acesso às APIs oficiais.
