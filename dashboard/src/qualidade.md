# Qualidade dos dados

Resultado da última bateria de verificações do pipeline: testes estruturais do
dbt sobre staging e marts, mais o frescor de cada fonte na camada raw.

```js
const qualidade = FileAttachment("data/qualidade.json").json();
```

<div class="grid grid-cols-3">
  <div class="card">
    <h2>Testes executados</h2>
    <span class="big">${qualidade.dbt.total}</span>
  </div>
  <div class="card">
    <h2>Aprovados</h2>
    <span class="big" style="color: #2ca02c">${qualidade.dbt.passaram}</span>
  </div>
  <div class="card">
    <h2>Reprovados</h2>
    <span class="big" style="color: ${qualidade.dbt.falharam > 0 ? "#d62728" : "inherit"}">${qualidade.dbt.falharam}</span>
  </div>
</div>

**Última execução:** ${new Date(qualidade.gerado_em).toLocaleString("pt-BR")} —
pipeline completo (ingestão → dbt build → exportação).

## Resultado dos testes

```js
Inputs.table(qualidade.dbt.testes, {
  columns: ["nome", "status", "falhas", "tempo_s"],
  header: {nome: "Teste", status: "Status", falhas: "Falhas", tempo_s: "Tempo (s)"},
  format: {
    status: (s) => s === "pass" ? "✅ aprovado" : `❌ ${s}`
  },
  rows: 40
})
```

**Fonte:** `run_results.json` gerado pelo `dbt build` (staging + marts).

> **Nota metodológica:** testes genéricos do dbt (`unique`, `not_null`,
> `accepted_values`), de chave composta via `dbt_utils` e testes singulares
> (ex.: funções e subfunções de cada UF fecham no total do RREO). Antes do dbt, a
> ingestão já valida cada linha com schemas Pandera — um arquivo que chegue
> aqui passou por duas barreiras independentes.

## Frescor das fontes

```js
const hoje = new Date();
const frescor = qualidade.frescor.map((d) => ({
  dataset: d.dataset,
  ultima_referencia: d.ultima_referencia,
  dias_atraso: Math.round((hoje - new Date(d.ultima_referencia)) / 86400000)
}));
display(Inputs.table(frescor, {
  columns: ["dataset", "ultima_referencia", "dias_atraso"],
  header: {dataset: "Dataset", ultima_referencia: "Referência mais recente", dias_atraso: "Defasagem (dias)"}
}));
```

**Fonte:** watermarks gravados pela ingestão em `data/raw/.watermarks.json`.

> **Nota metodológica:** cada dataset tem um limite de frescor próprio —
> séries diárias do BCB em ~15 dias, IPCA mensal em ~60, PIB municipal do IBGE
> em 1100 dias (a defasagem de ~2-3 anos é metodológica, não falha de coleta).
> Se uma fonte passar do limite, a ingestão falha explicitamente e a página
> deixa de receber dados novos.

---

_Radar Brasil — pipeline aberto, auditável e reproduzível._
