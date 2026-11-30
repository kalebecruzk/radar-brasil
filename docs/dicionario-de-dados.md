# Dicionário de dados

Este documento descreve os conjuntos de dados coletados pelo radar-brasil e as tabelas produzidas pelo pipeline: origem, campos, tipos e regras de validação.

> **Status:** ainda não há tabelas implementadas. Ao adicionar ou alterar uma fonte ou tabela, copie o modelo abaixo e preencha com os dados reais.

## Fontes

| Fonte | Órgão | Conjuntos de dados | Frequência de atualização |
| --- | --- | --- | --- |
| IBGE | Instituto Brasileiro de Geografia e Estatística | *a definir* | *a definir* |
| Banco Central | Banco Central do Brasil | *a definir* | *a definir* |
| Portal da Transparência | Controladoria-Geral da União | *a definir* | *a definir* |

## Tabelas

*Nenhuma tabela documentada ainda.*

---

## Modelo de tabela

Copie esta seção para cada tabela, substituindo os valores de exemplo.

### `nome_da_tabela`

- **Descrição:** o que a tabela representa.
- **Fonte:** órgão e conjunto de dados de origem (com link para a documentação oficial).
- **Etapa do pipeline:** coleta | validação | transformação | publicação.
- **Frequência de atualização:** diária, mensal etc.
- **Granularidade:** o que cada linha representa (ex.: um município por mês).
- **Chave primária:** campo(s) que identificam uma linha de forma única.

| Campo | Tipo | Obrigatório | Descrição | Exemplo | Origem |
| --- | --- | --- | --- | --- | --- |
| `campo` | texto / inteiro / decimal / data / booleano | sim / não | Significado do campo e unidade de medida. | `valor` | Campo de origem na fonte ou regra de cálculo. |

**Regras de validação:**

- Regras aplicadas na etapa de validação (ex.: valores não nulos, intervalos aceitos, formatos de data).

**Observações:**

- Limitações conhecidas, mudanças de metodologia na fonte, dados ausentes.
