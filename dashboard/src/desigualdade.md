# Desigualdade regional

O PIB per capita varia quase 5x entre os estados brasileiros. Esta página mostra
a concentração econômica por UF e a heterogeneidade dentro de cada estado.

```js
const ufs = FileAttachment("data/mart_desigualdade_uf.csv").csv({typed: true});
const municipios = FileAttachment("data/mart_municipios_desigualdade.csv").csv({typed: true});
const qualidade = FileAttachment("data/qualidade.json").json();
```

```js
const anoPib = d3.max(ufs, (d) => d.ano_pib);
const anoPop = d3.max(ufs, (d) => d.ano_populacao);
const coresRegiao = {Norte: "#1f77b4", Nordeste: "#ff7f0e", "Centro-Oeste": "#2ca02c", Sudeste: "#d62728", Sul: "#9467bd"};
```

<div class="grid grid-cols-2">
  <div class="card">
    <h2>UF mais rica (PIB per capita)</h2>
    <span class="big">${ufs.find((d) => d.quartil_pib_per_capita === 1 && d.rank_pib === 1)?.uf ?? ufs.reduce((a, b) => (a.pib_per_capita_reais > b.pib_per_capita_reais ? a : b)).uf}</span>
  </div>
  <div class="card">
    <h2>Razão maior/menor PIB per capita</h2>
    <span class="big">${(d3.max(ufs, (d) => d.pib_per_capita_reais) / d3.min(ufs, (d) => d.pib_per_capita_reais)).toFixed(1)}x</span>
  </div>
</div>

## PIB per capita por UF

```js
Plot.plot({
  title: `PIB per capita por UF (R$, ${anoPib})`,
  marginLeft: 60,
  x: {label: "R$/habitante", grid: true},
  y: {label: null},
  color: {domain: Object.keys(coresRegiao), range: Object.values(coresRegiao), legend: true},
  marks: [
    Plot.barX(ufs, {
      y: "uf",
      x: "pib_per_capita_reais",
      fill: "regiao",
      sort: {y: "-x"}
    }),
    Plot.ruleX([ufs.reduce((a, d) => a + d.pib_mil_reais, 0) * 1000 / ufs.reduce((a, d) => a + d.populacao, 0)], {stroke: "#555", strokeDasharray: "4 3", strokeWidth: 2})
  ]
})
```

**Fonte:** IBGE — SIDRA, tabela 5938 (PIB dos municípios, preços correntes, ${anoPib})
e tabela 6579 (estimativas de população, ${anoPop}).
**Última atualização dos dados:** ${new Date().toLocaleDateString("pt-BR")}.

> **Nota metodológica:** o PIB municipal do IBGE é publicado com defasagem
> metodológica de ~2 anos (ano mais recente: ${anoPib}). A população usada no
> quociente é a estimativa de ${anoPop}; a razão é, portanto, uma aproximação.
> A linha tracejada marca o PIB per capita nacional.

## Participação no PIB nacional

```js
Plot.plot({
  title: `Concentração do PIB por UF (% do total, ${anoPib})`,
  x: {label: "% do PIB nacional", grid: true},
  y: {label: null},
  color: {domain: Object.keys(coresRegiao), range: Object.values(coresRegiao), legend: true},
  marks: [
    Plot.barX(ufs, {
      y: "uf",
      x: "share_pib_nacional_pct",
      fill: "regiao",
      sort: {y: "-x"}
    })
  ]
})
```

**Fonte:** IBGE — SIDRA, tabela 5938 (PIB dos municípios, ${anoPib}).

> **Nota metodológica:** soma do PIB municipal de cada UF dividida pelo total
> nacional. Sudeste + Sul concentram a maior parte da produção.

## Desigualdade dentro dos estados

Cada ponto é um município — posição no eixo vertical = PIB per capita; cor =
quartil dentro da própria UF (quartil 1 = mais ricos do estado).

```js
Plot.plot({
  title: "PIB per capita municipal por UF (escala log)",
  marginLeft: 60,
  x: {label: null},
  y: {type: "log", label: "R$/habitante (log)", grid: true},
  color: {scheme: "Blues", reverse: true, legend: true, label: "quartil na UF"},
  marks: [
    Plot.dot(municipios, {
      x: "uf",
      y: "pib_per_capita_reais",
      fill: "quartil_uf",
      r: 1.8,
      tip: {format: {x: true, y: true}}
    })
  ]
})
```

**Fonte:** IBGE — SIDRA, tabelas 5938 (PIB, ${anoPib}) e 6579 (população, ${anoPop}).

> **Nota metodológica:** apenas municípios presentes nas duas tabelas no ano
> mais recente de cada uma. A escala logarítmica comprime a cauda superior e
> evidencia a dispersão entre municípios pobres.

---

_Última verificação de qualidade: ${new Date(qualidade.gerado_em).toLocaleString("pt-BR")}._
