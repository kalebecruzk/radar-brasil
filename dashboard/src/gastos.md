# Gastos públicos

Para onde vai o dinheiro dos governos estaduais: despesas empenhadas por
função/subfunção, conforme os relatórios RREO enviados ao Tesouro Nacional.

```js
const gastosUf = FileAttachment("data/mart_gastos_uf.csv").csv({typed: true});
const gastosFuncao = FileAttachment("data/mart_gastos_funcao_uf.csv").csv({typed: true});
const transp = FileAttachment("data/mart_transparencia_orgao.csv").csv({typed: true});
const qualidade = FileAttachment("data/qualidade.json").json();
```

```js
const exercicio = d3.max(gastosUf, (d) => d.exercicio);
const periodo = d3.max(gastosUf, (d) => d.periodo);
const total = gastosUf.filter((d) => d.conta.startsWith("TOTAL"));
const funcoes = gastosFuncao.filter((d) => d.nivel === "funcao");
const subfuncoes = gastosFuncao.filter((d) => d.nivel === "subfuncao");
const topFuncoes = d3.rollups(
  funcoes,
  (v) => d3.sum(v, (d) => d.valor_empenhado),
  (d) => d.funcao_subfuncao
).sort((a, b) => b[1] - a[1]).slice(0, 12);
const ufInput = Inputs.select(ufsLista, {label: "UF", value: "SP"});
const ufSel = Generators.input(ufInput);
```

```js
const ufsLista = [...new Set(gastosFuncao.map((d) => d.uf))].sort();
```

## Total empenhado por UF

```js
Plot.plot({
  title: `Despesa total empenhada até o ${periodo}º bimestre de ${exercicio} (R$ bilhões)`,
  x: {label: "R$ bilhões", grid: true},
  y: {label: null},
  marks: [
    Plot.barX(total, {
      y: "uf",
      x: (d) => d.valor_empenhado / 1e9,
      fill: "regiao",
      sort: {y: "-x"}
    })
  ]
})
```

**Fonte:** Tesouro Nacional — SICONFI, RREO Anexo 02 (despesa por função),
exercício ${exercicio}, ${periodo}º bimestre, entes estaduais (esfera E).
**Última atualização dos dados:** bimestre ${periodo}/${exercicio}.

> **Nota metodológica:** linha "TOTAL (III) = (I + II)" do RREO — soma das
> despesas intra-orçamentárias com as demais (restos a pagar, precatórios etc.).
> Valores acumulados no exercício, não comparáveis entre bimestres diferentes.

## Composição por função — UF selecionada

${ufInput}

```js
Plot.plot({
  title: `Despesa por subfunção — ${ufSel} (${exercicio})`,
  marginLeft: 190,
  x: {label: "R$ bilhões", grid: true},
  y: {label: null},
  marks: [
    Plot.barX(
      subfuncoes.filter((d) => d.uf === ufSel).sort((a, b) => b.valor_empenhado - a.valor_empenhado).slice(0, 15),
      {y: "funcao_subfuncao", x: (d) => d.valor_empenhado / 1e9, fill: "#1f77b4", sort: {y: "-x"}}
    )
  ]
})
```

**Fonte:** Tesouro Nacional — SICONFI, RREO Anexo 02, ${periodo}º bimestre de ${exercicio}.

> **Nota metodológica:** grão subfunção (nível mais detalhado do Anexo 02).
> O anexo lista cada função como subtotal das suas subfunções; aqui só as
> subfunções entram, para não contar a mesma despesa duas vezes (somadas,
> todas as subfunções fecham no total empenhado da UF). O gráfico mostra só
> as 15 maiores, portanto as barras cobrem parte do total. Linhas "FUxx -
> Demais Subfunções" agrupam subfunções não discriminadas pelo ente.

## As 12 maiores funções somando os estados

```js
Plot.plot({
  title: `Funções com maior despesa empenhada — ${ufsLista.length} de 27 UFs (${exercicio})`,
  marginLeft: 190,
  x: {label: "R$ bilhões", grid: true},
  y: {label: null},
  marks: [
    Plot.barX(topFuncoes.map(([nome, v]) => ({nome, v})), {
      y: "nome",
      x: (d) => d.v / 1e9,
      fill: "#2ca02c",
      sort: {y: "-x"}
    })
  ]
})
```

**Fonte:** Tesouro Nacional — SICONFI, RREO Anexo 02, ${periodo}º bimestre de ${exercicio}.

> **Nota metodológica:** somente as linhas de função (classificação funcional
> da Portaria MOG 42/1999), sem as subfunções que as detalham. Usa o último
> bimestre entregue por todas as UFs; se nenhum estiver completo, usa o de
> maior cobertura (o mais recente em caso de empate) e o título mostra quantas
> UFs entram na soma.

## Portal da Transparência (demonstração)

```js
display(Inputs.table(transp, {columns: ["orgao", "numero_documentos", "valor_total", "primeira_data", "ultima_data"], header: {orgao: "Órgão", numero_documentos: "Docs", valor_total: "Valor total (R$)", primeira_data: "Primeira", ultima_data: "Última"}}));
```

**Fonte:** Portal da Transparência / dados de exemplo versionados no repositório.

> **Nota metodológica:** sem chave `RADAR_TRANSPARENCIA_API_KEY`, o pipeline usa
> uma amostra de 24 documentos incluída no repositório para demonstrar o
> conector. Com a chave configurada, os dados reais são coletados da API.

---

_Última verificação de qualidade: ${new Date(qualidade.gerado_em).toLocaleString("pt-BR")}._
