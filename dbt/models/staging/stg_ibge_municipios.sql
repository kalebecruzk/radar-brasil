select
    cod_ibge,
    nome as municipio,
    uf_sigla as uf,
    uf_nome,
    regiao
from {{ source("raw", "ibge_municipios") }}
