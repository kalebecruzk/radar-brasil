# Changelog

Todas as mudanças relevantes deste projeto são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adota o [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não publicado]

### Adicionado

- Ingestão das séries Selic, IPCA e câmbio do Banco Central, das tabelas de população e PIB municipal e da dimensão de municípios do IBGE, e do RREO de entes estaduais e do DF no SICONFI.
- Coleta opcional de documentos de pagamento no Portal da Transparência, com amostra versionada quando não há chave.
- Validação com Pandera, persistência em Parquet com deduplicação por chave natural e consultas incrementais ao SGS.
- Modelos dbt em DuckDB para economia mensal, desigualdade regional e gastos públicos, com testes e exportação de CSVs e dados de qualidade.
- Dashboard estático com páginas de economia, desigualdade, gastos e qualidade; publicação no GitHub Pages a cada push na `main`, semanalmente e sob demanda.
- CI com lint, tipagem, testes, ingestão com APIs públicas e build do dashboard.
- Dicionário de dados e ADRs para documentar os contratos e as decisões do pipeline.

### Corrigido

- O frescor do IPCA passa a contar do fim do mês de referência, não do primeiro dia.
- Os marts de gastos usam o par exercício/bimestre mais recente que existe nos dados, inclusive na virada do ano.
- Os gráficos de gastos separam as funções das subfunções para evitar dupla contagem. O ranking da UF selecionada mostra só as 15 maiores subfunções, não todo o gasto da UF.
