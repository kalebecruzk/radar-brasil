# Panorama econômico

Selic, inflação e câmbio reunidos em um só lugar — os três indicadores que contam
a história macroeconômica do Brasil.

```js
const economia = FileAttachment("data/mart_economia_mensal.csv").csv({typed: true});
const qualidade = FileAttachment("data/qualidade.json").json();
```

```js
const selic = economia.filter((d) => d.indicador === "selic_meta");
const ipca = economia.filter((d) => d.indicador === "ipca_mensal");
const usd = economia.filter((d) => d.indicador === "usd_brl");
const ultima = d3.max(economia, (d) => d.ultima_data);
```

<div class="grid grid-cols-3">
  <div class="card">
    <h2>Selic (meta)</h2>
    <span class="big">${selic.at(-1).valor_fim_mes.toLocaleString("pt-BR")}% a.a.</span>
  </div>
  <div class="card">
    <h2>IPCA (mês)</h2>
    <span class="big">${ipca.at(-1).valor_fim_mes.toLocaleString("pt-BR")}%</span>
  </div>
  <div class="card">
    <h2>Dólar (fim do mês)</h2>
    <span class="big">R$ ${usd.at(-1).valor_fim_mes.toLocaleString("pt-BR", {minimumFractionDigits: 2})}</span>
  </div>
</div>

## Taxa Selic — meta anual

```js
Plot.plot({
  title: "Meta Selic (% a.a.) — média mensal",
  y: {grid: true, label: "% a.a."},
  marks: [
    Plot.lineY(selic, {x: "mes", y: "valor_fim_mes", stroke: "#1f77b4", strokeWidth: 2}),
    Plot.ruleY([0])
  ]
})
```

**Fonte:** Banco Central do Brasil, API SGS (série 432 — meta Selic definida pelo COPOM).
**Última atualização dos dados:** ${ultima.toLocaleDateString("pt-BR")}.

> **Nota metodológica:** valor de fim de mês da série diária da taxa-meta do
> Sistema Especial de Liquidação e de Custódia. A meta é definida nas reuniões
> do COPOM e pode diferir da Selic efetiva (over).

## Inflação — IPCA mensal

```js
Plot.plot({
  title: "IPCA — variação mensal (%)",
  y: {grid: true, label: "% ao mês"},
  marks: [
    Plot.barY(ipca.slice(-72), {
      x: "mes",
      y: "valor_fim_mes",
      fill: (d) => (d.valor_fim_mes < 0 ? "#2ca02c" : "#d62728")
    }),
    Plot.ruleY([0])
  ]
})
```

**Fonte:** Banco Central do Brasil, API SGS (série 433 — IPCA, variação % mensal).
**Última atualização dos dados:** ${d3.max(ipca, (d) => d.ultima_data).toLocaleDateString("pt-BR")}.

> **Nota metodológica:** últimos 72 meses do Índice Nacional de Preços ao
> Consumidor Amplo (IBGE), divulgado via SGS. Barras verdes indicam deflação
> mensal (variação negativa).

## Câmbio — dólar comercial

```js
Plot.plot({
  title: "USD/BRL — taxa de câmbio (R$/US$)",
  y: {grid: true, label: "R$/US$"},
  marks: [
    Plot.lineY(usd.slice(-120), {x: "mes", y: "valor_fim_mes", stroke: "#ff7f0e", strokeWidth: 2}),
    Plot.ruleY([0])
  ]
})
```

**Fonte:** Banco Central do Brasil, API SGS (série 1 — taxa de câmbio livre, dólar comercial, venda).
**Última atualização dos dados:** ${d3.max(usd, (d) => d.ultima_data).toLocaleDateString("pt-BR")}.

> **Nota metodológica:** cotação de fim de mês dos últimos 10 anos da taxa de
> câmbio livre de venda (boletim PTAX), em reais por dólar.

---

_Pipeline atualizado semanalmente via GitHub Actions.
Última verificação de qualidade: ${new Date(qualidade.gerado_em).toLocaleString("pt-BR")}._
