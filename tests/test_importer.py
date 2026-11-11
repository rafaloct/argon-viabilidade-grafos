"""Testes do módulo de ingestão e parsing de planilhas/catálogos de projetos."""

from src.engine import FinancialViabilityDAG
from src.importer import build_inputs_from_raw_catalog, extract_equipment_list, extract_labor_roles


def test_extract_equipment_list():
    raw = [
        {"descricao": "Câmara Fria 50m³", "qtd": 2, "valor_unitario": 40000.0},
        {"descricao": "Mesa de Desossa Inox", "qtd": 5, "valor_unitario": 2000.0},
    ]
    eqs = extract_equipment_list(raw)
    assert len(eqs) == 2
    assert eqs[0].total == 80000.0
    assert eqs[1].total == 10000.0
    assert sum(e.total for e in eqs) == 90000.0


def test_extract_labor_roles():
    raw = [
        {"cargo": "Desossador", "qtd": 4, "salario_unitario_mensal": 2000.0, "indireta": False},
        {"cargo": "Gerente de Planta", "qtd": 1, "salario_unitario_mensal": 5000.0, "indireta": True},
    ]
    roles = extract_labor_roles(raw)
    assert len(roles) == 2
    # 4 desossadores x 2000 x 13 meses = 104000
    assert roles[0].salario_anual_com_13 == 104000.0
    # 1 gerente x 5000 x 13 meses = 65000
    assert roles[1].salario_anual_com_13 == 65000.0


def test_build_inputs_from_raw_catalog_and_evaluate():
    catalog = {
        "razao_social": "Frigorífico Boi Verde do Tocantins Ltda",
        "cnpj_ou_cpf": "12345678000199",
        "municipio": "Araguaína",
        "maquinas": [
            {"descricao": "Serra Fita Industrial", "qtd": 3, "valor_unitario": 15000.0},
            {"descricao": "Embaladora a Vácuo", "qtd": 1, "valor_unitario": 25000.0},
        ],
        "quadro_pessoal": [
            {"cargo": "Operador", "qtd": 5, "salario_unitario_mensal": 1800.0, "indireta": False},
        ],
        "obras_civis_total_rs": 200000.0,
        "moveis_utensilios_total_rs": 10000.0,
        "capacidade_instalada_anual_kg": 1500000.0,
        "preco_venda_principal_kg": 3.50,
        "preco_materia_prima_kg": 1.60,
    }
    inputs = build_inputs_from_raw_catalog(catalog)
    assert inputs.maquinas_equipamentos_total_rs == 70000.0  # 45000 + 25000
    assert inputs.municipio == "Araguaína"

    # Avaliação pelo DAG
    dag = FinancialViabilityDAG(inputs)
    res = dag.evaluate()
    assert res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] > 0
    assert res["usos_e_fontes"]["usos_total_rs"] > 0
