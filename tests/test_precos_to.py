"""Testes da base auditável de preços do Tocantins (GET /precos/to)."""

from fastapi.testclient import TestClient

from src.api import app
from src.precos_base_to import PRECOS_BASE_TO, PROTOCOLO, ids as precos_ids
from src.presets_to import PRESETS_TO

client = TestClient(app)

REQUIRED_KEYS = {
    "id",
    "produto",
    "unidade",
    "faixa_min_rs",
    "mediana_rs",
    "faixa_max_rs",
    "uf",
    "data_observacao",
    "fonte",
    "categoria",
    "metodo_extracao",
}

REQUIRED_FONTE_KEYS = {"orgao", "titulo", "url", "tier"}

VALID_UNIDADES = {
    "kg",
    "@",
    "saca_50kg",
    "milheiro",
    "litro",
    "peca",
    "m2",
    "Wp",
    "salario_mensal",
}

VALID_CATEGORIAS = {
    "materia_prima",
    "produto_final",
    "capex_obras",
    "mao_de_obra",
    "insumo",
}


def test_precos_to_endpoint_200():
    resp = client.get("/precos/to")
    assert resp.status_code == 200
    body = resp.json()
    assert body["protocolo"] == PROTOCOLO == "prisma_precos_base_to_v1"
    assert body["n"] == len(body["entries"])
    assert body["n"] == len(PRECOS_BASE_TO)


def test_precos_to_min_20_entries():
    assert len(PRECOS_BASE_TO) >= 20


def test_entries_required_keys_and_types():
    seen_ids = set()
    for e in PRECOS_BASE_TO:
        missing = REQUIRED_KEYS - set(e)
        assert not missing, f"entrada {e.get('id')} sem chaves: {missing}"
        assert e["id"] not in seen_ids, f"id duplicado: {e['id']}"
        seen_ids.add(e["id"])
        assert e["unidade"] in VALID_UNIDADES, f"{e['id']}: unidade inválida {e['unidade']}"
        assert e["categoria"] in VALID_CATEGORIAS, f"{e['id']}: categoria inválida"
        assert REQUIRED_FONTE_KEYS <= set(e["fonte"]), f"{e['id']}: fonte incompleta"
        for campo in ("faixa_min_rs", "mediana_rs", "faixa_max_rs"):
            assert isinstance(e[campo], (int, float)), f"{e['id']}.{campo} não numérico"
            assert e[campo] > 0, f"{e['id']}.{campo} não positivo"


def test_entries_valid_tier():
    for e in PRECOS_BASE_TO:
        assert e["fonte"]["tier"] in (1, 2, 3), f"{e['id']}: tier inválido {e['fonte']['tier']}"


def test_entries_faixa_coerente():
    for e in PRECOS_BASE_TO:
        assert e["faixa_min_rs"] <= e["mediana_rs"] <= e["faixa_max_rs"], (
            f"{e['id']}: faixa incoerente "
            f"{e['faixa_min_rs']} <= {e['mediana_rs']} <= {e['faixa_max_rs']}"
        )


def test_entries_sem_fonte_primaria_marcadas():
    """Entradas tier 3 sem URL devem se declarar 'estimativa sem fonte primária'."""
    for e in PRECOS_BASE_TO:
        if e["fonte"]["tier"] == 3 and not e["fonte"]["url"]:
            assert "estimativa" in e["metodo_extracao"].lower(), (
                f"{e['id']}: tier 3 sem URL deve declarar estimativa"
            )


def test_precos_to_endpoint_entries_match_schema():
    resp = client.get("/precos/to")
    for e in resp.json()["entries"]:
        assert REQUIRED_KEYS <= set(e)
        assert e["fonte"]["tier"] in (1, 2, 3)


def test_presets_precos_refs_resolve():
    """Todo precos_refs de preset deve apontar para id real de PRECOS_BASE_TO."""
    valid = precos_ids()
    for preset in PRESETS_TO:
        refs = preset.get("precos_refs")
        assert refs, f"preset {preset['id']} sem precos_refs"
        assert isinstance(refs, list)
        for ref in refs:
            assert ref in valid, f"preset {preset['id']}: precos_ref inexistente '{ref}'"


def test_cobertura_categorias():
    """As cinco categorias exigidas pelo protocolo devem estar cobertas."""
    cats = {e["categoria"] for e in PRECOS_BASE_TO}
    for esperada in ("materia_prima", "produto_final", "capex_obras", "mao_de_obra", "insumo"):
        assert esperada in cats, f"categoria '{esperada}' sem nenhuma entrada"
