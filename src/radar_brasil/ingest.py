"""Orquestração da ingestão: fontes -> validação Pandera -> raw Parquet.

Idempotente (dedupe por chave natural), incremental (watermarks por série)
e com verificação de frescor — falha de forma clara se a fonte estiver
desatualizada ou mudar de formato.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

import pandera.errors

from radar_brasil.connectors import bcb, ibge, siconfi, transparencia
from radar_brasil.connectors.base import Extraction, IngestContext
from radar_brasil.raw_store import (
    DatasetSpec,
    check_freshness,
    load_watermarks,
    merge_delta,
    read_raw,
    save_watermarks,
    write_raw,
)
from radar_brasil.schemas import (
    SCHEMA_MUNICIPIOS,
    SCHEMA_PIB,
    SCHEMA_POPULACAO,
    SCHEMA_SGS,
    SCHEMA_SICONFI_DESPESA,
    SCHEMA_TRANSPARENCIA,
)
from radar_brasil.settings import get_settings

logger = logging.getLogger(__name__)

DATASETS: dict[str, DatasetSpec] = {
    "bcb_sgs": DatasetSpec(
        "bcb_sgs",
        ("serie", "data"),
        SCHEMA_SGS,
        # Selic/câmbio são diários; o IPCA é mensal, datado no dia 1 do mês de
        # referência e divulgado ~10 dias após o fim dele: o frescor conta a
        # partir do fim do mês de referência.
        defasagem_maxima_dias={"selic_meta": 15, "usd_brl": 15, "ipca_mensal": 60},
        incremental=True,
        series_mensais=("ipca_mensal",),
    ),
    "ibge_municipios": DatasetSpec(
        "ibge_municipios", ("cod_ibge",), SCHEMA_MUNICIPIOS, defasagem_maxima_dias=730
    ),
    "ibge_populacao": DatasetSpec(
        "ibge_populacao", ("cod_ibge", "ano"), SCHEMA_POPULACAO, defasagem_maxima_dias=550
    ),
    # PIB municipal tem defasagem metodológica de ~2-3 anos (em 2026 o mais
    # recente é 2023); 1100 dias cobre o ciclo anual de divulgação.
    "ibge_pib": DatasetSpec(
        "ibge_pib", ("cod_ibge", "ano"), SCHEMA_PIB, defasagem_maxima_dias=1100
    ),
    "siconfi_despesa_funcao": DatasetSpec(
        "siconfi_despesa_funcao",
        # rotulo separa intra/extra-orçamentárias; conta = função/subfunção
        ("cod_ibge", "exercicio", "periodo", "rotulo", "conta", "coluna"),
        SCHEMA_SICONFI_DESPESA,
        defasagem_maxima_dias=400,
    ),
    "transparencia_despesas": DatasetSpec(
        "transparencia_despesas",
        ("documento",),
        SCHEMA_TRANSPARENCIA,
        defasagem_maxima_dias=None,  # amostra local quando sem chave
        # janela móvel: a amostra nunca se mistura aos documentos reais
        substituir=True,
    ),
}

FONTES: dict[str, Callable[[IngestContext], list[Extraction]]] = {
    "bcb": bcb.fetch,
    "ibge": ibge.fetch,
    "siconfi": siconfi.fetch,
    "transparencia": transparencia.fetch,
}


def _persistir(extracao: Extraction, spec: DatasetSpec, ctx: IngestContext) -> tuple[int, int]:
    """Valida, mescla e grava um dataset. Retorna (linhas_novas, total)."""
    if extracao.frame.empty:
        existente = read_raw(spec.dataset, ctx.settings.raw_dir)
        return 0, 0 if existente is None else len(existente)

    try:
        spec.schema.validate(extracao.frame)
    except (pandera.errors.SchemaError, pandera.errors.SchemaErrors) as exc:
        raise RuntimeError(
            f"Schema do dataset '{spec.dataset}' não corresponde ao esperado — "
            f"a fonte pode ter mudado de formato. Detalhe: {exc}"
        ) from exc

    existente = read_raw(spec.dataset, ctx.settings.raw_dir)
    merged = merge_delta(None if spec.substituir else existente, extracao.frame, spec.chave)
    path = write_raw(spec.dataset, merged, ctx.settings.raw_dir)
    novas = len(merged) - (0 if existente is None else len(existente))
    logger.info("%s -> %s (%d linhas novas, %d total)", spec.dataset, path, novas, len(merged))
    return novas, len(merged)


def run_ingest(source: str | None = None, full_refresh: bool = False) -> None:
    settings = get_settings()
    watermarks = {} if full_refresh else load_watermarks(settings.raw_dir)
    ctx = IngestContext(settings, watermarks)
    selecionadas = [source] if source else list(FONTES)

    try:
        for nome in selecionadas:
            if nome not in FONTES:
                validas = ", ".join(sorted(FONTES))
                raise SystemExit(f"Fonte desconhecida: '{nome}'. Válidas: {validas}")
            print(f"[{nome}] coletando...")
            for extracao in FONTES[nome](ctx):
                spec = DATASETS[extracao.dataset]
                novas, total = _persistir(extracao, spec, ctx)
                ctx.watermarks.update(extracao.referencias)
                for chave, ref in extracao.referencias.items():
                    lag = spec.defasagem_maxima_dias
                    if isinstance(lag, dict):
                        lag = next((v for k, v in lag.items() if k in chave), None)
                    if lag:
                        check_freshness(spec.dataset, spec.referencia_frescor(chave, ref), lag)
                print(f"  {extracao.dataset}: +{novas} linhas (total {total})")
    finally:
        ctx.close()

    save_watermarks(watermarks | ctx.watermarks, settings.raw_dir)
    print("Ingestão concluída.")
