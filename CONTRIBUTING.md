# Contribuindo

Obrigado pelo interesse! Este é um projeto de portfólio, mas contribuições são
bem-vindas.

## Setup

```bash
uv sync                 # instala dependências (Python 3.12 gerenciado pelo uv)
uv run pre-commit install
cd dashboard && npm ci  # apenas se for mexer no dashboard
```

## Fluxo

1. Crie uma branch a partir de `main`: `feat/minha-mudanca` ou `fix/...`.
2. Faça commits no padrão **Conventional Commits** (o hook de commit-msg
   valida): `feat(conectores): adiciona fonte X`.
3. Antes do push, rode `make check` (lint + tipos + testes).
4. Abra um PR descrevendo o quê e o porquê; inclua prints para mudanças
   visuais no dashboard.

## Regras de ouro

- Tipagem estrita (`mypy --strict`) e `ruff` limpos são obrigatórios.
- Testes não podem depender de rede — use `httpx.MockTransport` ou fixtures
  em `tests/fixtures/`.
- Cobertura mínima de 80% em `src/radar_brasil/connectors`.
- Textos voltados ao usuário em **português do Brasil**; código e identificadores
  em inglês ou português, seguindo o padrão do módulo.
