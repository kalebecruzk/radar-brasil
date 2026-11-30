export default {
  title: "Radar Brasil",
  base: process.env.RADAR_BASE ?? "/",
  header: "<b>Radar Brasil</b> — dados públicos, transparência e desigualdade",
  footer: "Dados: Banco Central, IBGE e Tesouro Nacional (SICONFI). Atualização semanal automatizada.",
  toc: false,
  pager: false,
  pages: [
    {name: "Panorama econômico", path: "/"},
    {name: "Desigualdade regional", path: "/desigualdade"},
    {name: "Gastos públicos", path: "/gastos"},
    {name: "Qualidade dos dados", path: "/qualidade"}
  ]
};
