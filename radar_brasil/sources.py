import json
import re
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

IBGE_URL = "https://servicodados.ibge.gov.br/api/v3/agregados/1737/periodos/-6/variaveis/63"
BCB_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados"
PORTAL_URL = "https://api.portaldatransparencia.gov.br/api-de-dados/despesas/por-orgao"
PORTAL_KEY = "PORTAL_TRANSPARENCIA_API_KEY"
PORTAL_ORGAN = "36000"
PORTAL_PAGE_LIMIT = 100
MAX_RESPONSE_BYTES = 5 * 1024 * 1024


class SourceError(Exception):
    pass


class InvalidData(SourceError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_json(url, params, headers=None):
    request = Request(
        f"{url}?{urlencode(params)}",
        headers={"Accept": "application/json", "User-Agent": "radar-brasil/1.0", **(headers or {})},
    )
    opener = build_opener(NoRedirect())
    for attempt in range(3):
        try:
            with opener.open(request, timeout=15) as response:
                if response.headers.get_content_type() == "text/html":
                    raise SourceError("A API respondeu com HTML em vez de JSON.")
                body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise SourceError("A resposta da API excedeu o limite de tamanho.")
            try:
                return json.loads(body, object_pairs_hook=unique_object)
            except (UnicodeError, ValueError):
                raise SourceError("A API não retornou JSON válido.") from None
        except HTTPError as error:
            code = error.code
            error.close()
            detail = f"A API respondeu com HTTP {code}."
            if code != 429 and not 500 <= code <= 599:
                raise SourceError(detail) from None
        except (URLError, OSError, HTTPException):
            detail = "Falha de conexão com a API."
        if attempt < 2:
            time.sleep(2 ** attempt)
    raise SourceError(detail)


def require(condition, message):
    if not condition:
        raise InvalidData(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Há campos ou períodos duplicados no JSON.")
        result[key] = value
    return result


def canonical_decimal(value):
    if not value:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def decimal_text(raw, *, brazilian=False):
    require(isinstance(raw, str) and len(raw) <= 40, "Valor decimal ausente ou inválido.")
    raw = raw.strip()
    if brazilian and "," in raw:
        require(
            re.fullmatch(r"-?(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+),[0-9]+", raw),
            "Valor monetário inválido.",
        )
        raw = raw.replace(".", "").replace(",", ".")
    require(re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", raw), "Valor decimal inválido.")
    return canonical_decimal(Decimal(raw))


@dataclass(frozen=True)
class Observation:
    indicator: str
    entity: str
    period: str
    unit: str
    value: str

    @property
    def key(self):
        return self.indicator, self.entity, self.period


def collect_ibge(today):
    payload = get_json(IBGE_URL, {"localidades": "N1[1]"})
    require(isinstance(payload, list) and len(payload) == 1, "Esperada uma variável do IBGE.")
    variable = payload[0]
    require(variable["id"] == "63" and variable["unidade"] == "%", "Variável ou unidade inesperada.")
    results = variable["resultados"]
    require(isinstance(results, list) and len(results) == 1, "Esperado um resultado do IBGE.")
    series = results[0]["series"]
    require(isinstance(series, list) and len(series) == 1, "Esperada a série nacional do IBGE.")
    location = series[0]["localidade"]
    require(location["id"] == "1" and location["nivel"]["id"] == "N1", "Localidade inesperada.")
    values = series[0]["serie"]
    require(isinstance(values, dict) and len(values) == 6, "Esperados seis meses de IPCA.")

    rows = []
    months = []
    for month, raw in values.items():
        require(re.fullmatch(r"[0-9]{6}", month), "Período mensal inválido.")
        day = date(int(month[:4]), int(month[4:]), 1)
        require(day < today.replace(day=1), "Período mensal ainda não encerrado.")
        months.append(day.year * 12 + day.month)
        rows.append(Observation("ipca_mensal", "BR", day.isoformat()[:7], "%", decimal_text(raw)))
    latest = max(months)
    require(latest - min(months) == 5, "A série do IPCA tem lacunas.")
    require(today.year * 12 + today.month - latest <= 2, "A série do IPCA está desatualizada.")
    return rows


def collect_bcb(today):
    days = [today - timedelta(days=offset) for offset in reversed(range(30))]
    payload = get_json(BCB_URL, {
        "formato": "json",
        "dataInicial": days[0].strftime("%d/%m/%Y"),
        "dataFinal": days[-1].strftime("%d/%m/%Y"),
    })
    require(isinstance(payload, list) and len(payload) == len(days), "Esperadas 30 observações da Selic.")
    rows = []
    for item in payload:
        require(
            isinstance(item["data"], str) and re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", item["data"]),
            "Data da Selic inválida.",
        )
        day = datetime.strptime(item["data"], "%d/%m/%Y").date()
        value = decimal_text(item["valor"])
        require(day <= today and Decimal(value) >= 0, "Data futura ou meta Selic negativa.")
        rows.append(Observation("meta_selic", "BR", day.isoformat(), "% a.a.", value))
    require({row.period for row in rows} == {day.isoformat() for day in days},
            "Há datas ausentes ou fora da janela solicitada ao SGS.")
    return rows


def collect_portal(year, key):
    rows = []
    for page in range(1, PORTAL_PAGE_LIMIT + 1):
        payload = get_json(
            PORTAL_URL,
            {"ano": year, "orgaoSuperior": PORTAL_ORGAN, "pagina": page},
            {"chave-api-dados": key},
        )
        require(isinstance(payload, list), "Esperada uma lista de despesas do Portal.")
        if not payload:
            return rows
        for item in payload:
            entity = item["codigoOrgao"]
            require(
                type(item["ano"]) is int and item["ano"] == year
                and isinstance(entity, str) and re.fullmatch(r"[0-9]{5}", entity)
                and (entity == PORTAL_ORGAN or item.get("codigoOrgaoSuperior") == PORTAL_ORGAN),
                "Ano ou órgão fora do escopo solicitado.",
            )
            rows.append(Observation("despesa_paga", entity, str(year), "BRL", decimal_text(item["pago"], brazilian=True)))
    raise InvalidData("A paginação do Portal não terminou dentro do limite.")
