"""Módulo de ingestão e parsing de planilhas de projetos empresariais (XLS, XLSX, CSV).

Projetado para ler e converter automaticamente planilhas completas de apoio à
elaboração de projetos (Banco da Amazônia, BNDES, consultorias) em instâncias
do schema `MinimumViableProjectInputs`.
"""

from __future__ import annotations
import csv
import os
from typing import Any, Dict, List, Optional

from src.engine import EquipmentItem, LaborRole, MinimumViableProjectInputs


def parse_csv_project(csv_path: str) -> MinimumViableProjectInputs:
    """Lê um arquivo CSV com pares chave-valor ou tabelas tabuladas."""
    if not os.path.isfile(csv_path):
        raise FileNotFoundError(f"Arquivo não encontrado: {csv_path}")

    raw_dict: Dict[str, Any] = {}
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f, delimiter=";")
        for row in reader:
            if len(row) >= 2 and row[0].strip() and not row[0].startswith("#"):
                key = row[0].strip()
                val = row[1].strip()
                try:
                    raw_dict[key] = float(val)
                except ValueError:
                    raw_dict[key] = val

    return MinimumViableProjectInputs(
        razao_social=str(raw_dict.get("razao_social", "Empresa Tocantinense")),
        cnpj_ou_cpf=str(raw_dict.get("cnpj_ou_cpf", "")),
        municipio=str(raw_dict.get("municipio", "Palmas")),
        capacidade_instalada_anual_kg=float(raw_dict.get("capacidade_instalada_anual_kg", 2000000.0)),
        preco_venda_principal_kg=float(raw_dict.get("preco_venda_principal_kg", 2.20)),
        preco_materia_prima_kg=float(raw_dict.get("preco_materia_prima_kg", 1.00)),
        maquinas_equipamentos_total_rs=float(raw_dict.get("maquinas_equipamentos_total_rs", 78623.50)),
        obras_civis_total_rs=float(raw_dict.get("obras_civis_total_rs", 134221.86)),
        moveis_utensilios_total_rs=float(raw_dict.get("moveis_utensilios_total_rs", 8064.00)),
    )


def extract_equipment_list(items_raw: List[Dict[str, Any]]) -> List[EquipmentItem]:
    """Converte lista de dicionários brutos em objetos EquipmentItem validados."""
    equipments = []
    for item in items_raw:
        desc = str(item.get("descricao") or item.get("nome") or "Equipamento Industrial")
        qtd = float(item.get("qtd") or item.get("quantidade") or 1.0)
        unit = float(item.get("valor_unitario") or item.get("preco") or 0.0)
        equipments.append(EquipmentItem(descricao=desc, qtd=qtd, valor_unitario=unit))
    return equipments


def extract_labor_roles(roles_raw: List[Dict[str, Any]]) -> List[LaborRole]:
    """Converte lista de cargos e salários em objetos LaborRole validados."""
    roles = []
    for r in roles_raw:
        cargo = str(r.get("cargo") or r.get("funcao") or "Operador de Produção")
        qtd = int(r.get("qtd") or r.get("quantidade") or 1)
        salario = float(r.get("salario_unitario_mensal") or r.get("salario") or 1500.0)
        indireta = bool(r.get("indireta", False))
        roles.append(LaborRole(cargo=cargo, qtd=qtd, salario_unitario_mensal=salario, indireta=indireta))
    return roles


def build_inputs_from_raw_catalog(catalog: Dict[str, Any]) -> MinimumViableProjectInputs:
    """
    Constrói a instância de MinimumViableProjectInputs consolidando máquinas,
    mão de obra e parâmetros orçamentários extraídos de planilhas complexas.
    """
    maquinas_list = extract_equipment_list(catalog.get("maquinas", []))
    maquinas_total = sum(m.total for m in maquinas_list) if maquinas_list else float(catalog.get("maquinas_total_rs", 78623.50))

    roles_list = extract_labor_roles(catalog.get("quadro_pessoal", []))
    folha_direta = sum(r.salario_anual_com_13 for r in roles_list if not r.indireta) if roles_list else float(catalog.get("folha_direta_anual_rs", 29900.0))
    folha_indireta = sum(r.salario_anual_com_13 for r in roles_list if r.indireta) if roles_list else float(catalog.get("folha_indireta_anual_rs", 3406.0))

    return MinimumViableProjectInputs(
        razao_social=str(catalog.get("razao_social", "Projeto FNO Tocantins")),
        cnpj_ou_cpf=str(catalog.get("cnpj_ou_cpf", "")),
        municipio=str(catalog.get("municipio", "Palmas")),
        uf=str(catalog.get("uf", "TO")),
        setor=str(catalog.get("setor", "INDUSTRIA")),
        capacidade_instalada_anual_kg=float(catalog.get("capacidade_instalada_anual_kg", 2000000.0)),
        preco_venda_principal_kg=float(catalog.get("preco_venda_principal_kg", 2.20)),
        preco_materia_prima_kg=float(catalog.get("preco_materia_prima_kg", 1.00)),
        maquinas_equipamentos_total_rs=maquinas_total,
        obras_civis_total_rs=float(catalog.get("obras_civis_total_rs", 134221.86)),
        moveis_utensilios_total_rs=float(catalog.get("moveis_utensilios_total_rs", 8064.00)),
        folha_direta_anual_rs=folha_direta,
        folha_indireta_anual_rs=folha_indireta,
    )
