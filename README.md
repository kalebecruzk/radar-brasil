# radar-brasil

Pipeline automatizado que coleta dados abertos (IBGE, Banco Central, Portal da Transparência), valida, transforma e publica em um dashboard online que se atualiza sozinho.

> **Status:** projeto em fase inicial. Ainda não há código; as seções marcadas como *a definir* serão preenchidas à medida que o código for entrando no repositório.

## Objetivo

Reunir dados públicos brasileiros de diferentes fontes oficiais em um só lugar, garantindo que estejam validados e atualizados, e apresentá-los em um dashboard online que se atualiza automaticamente, sem intervenção manual.

## Fontes de dados planejadas

| Fonte | Órgão | Status |
| --- | --- | --- |
| IBGE | Instituto Brasileiro de Geografia e Estatística | Planejada |
| Banco Central | Banco Central do Brasil | Planejada |
| Portal da Transparência | Controladoria-Geral da União | Planejada |

Os conjuntos de dados, endpoints e frequências de atualização de cada fonte serão documentados no [dicionário de dados](docs/dicionario-de-dados.md) quando a coleta for implementada.

## Como funciona

O pipeline é organizado em quatro etapas:

1. **Coleta** — busca os dados nas fontes oficiais.
2. **Validação** — verifica a integridade e a consistência dos dados coletados.
3. **Transformação** — padroniza e prepara os dados para consulta.
4. **Publicação** — atualiza o dashboard online.

Detalhes de cada etapa: *a definir*.

## Arquitetura

*A definir.* As decisões de arquitetura são registradas em [`docs/adr/`](docs/adr/).

## Dashboard

*A definir.* Link e capturas de tela serão adicionados quando o dashboard for publicado.

## Como executar localmente

*A definir.* Pré-requisitos, instalação e comandos serão adicionados junto com o código.

## Agendamento e atualização automática

*A definir.*

## Estrutura do repositório

```
.
├── CHANGELOG.md               # histórico de mudanças
├── docs/
│   ├── adr/                   # registros de decisões de arquitetura (ADRs)
│   └── dicionario-de-dados.md # descrição das tabelas e campos
├── LICENSE
└── README.md
```

## Documentação

- [Dicionário de dados](docs/dicionario-de-dados.md) — tabelas, campos, tipos e origem de cada dado.
- [Decisões de arquitetura (ADRs)](docs/adr/) — o que foi decidido, quando e por quê.
- [Changelog](CHANGELOG.md) — mudanças relevantes de cada versão.

Ao abrir um PR que altere uma fonte de dados, uma tabela ou o dashboard, atualize também a documentação correspondente.

## Licença

Distribuído sob a licença MIT. Veja [LICENSE](LICENSE).
