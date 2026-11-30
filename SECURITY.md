# Política de Segurança

## Reportando vulnerabilidades

Se você encontrar uma vulnerabilidade neste projeto, **não abra uma issue
pública**. Envie um e-mail para o mantenedor (veja o perfil do repositório no
GitHub) descrevendo o problema, o impacto e, se possível, como reproduzir.

Você receberá uma resposta em até 7 dias e, confirmado o problema, uma
correção será priorizada.

## Escopo e práticas

- Este projeto consome apenas **APIs públicas de leitura**; não coleta nem
  armazena dados pessoais.
- Nenhum segredo deve ser commitado. A chave do Portal da Transparência é
  opcional e lida exclusivamente de `RADAR_TRANSPARENCIA_API_KEY` (secret no
  GitHub Actions). O hook `detect-private-key` do pre-commit e a revisão de
  histórico ajudam a evitar vazamentos.
- Dependências são monitoradas pelo **Dependabot** (pip/uv, npm e Actions).
