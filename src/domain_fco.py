"""Módulo de Domínio e Engenharia de Dados FCO (Modelo Ponta a Ponta).

Implementa as 12 entidades relacionais decompostas a partir das 249 colunas
da planilha legada (anexo 3 planilhas para apoio de elaboracao a projetos empresariais.xls)
e a máquina de estados para submissão bancária com snapshots imutáveis.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import uuid
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from src.engine import MinimumViableProjectInputs, FinancialViabilityDAG


class ProjectStatus(str, Enum):
    DRAFT = "DRAFT"
    VALIDATED = "VALIDATED"
    CARTA_CONSULTA_READY = "CARTA_CONSULTA_READY"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"


class FixedAssetCategory(str, Enum):
    REALIZADO = "REALIZADO"
    MAQ_EQUIP = "MAQ_EQUIP"
    MOVEIS = "MOVEIS"
    OBRAS_CIVIS = "OBRAS_CIVIS"


class GuaranteeType(str, Enum):
    AVAL = "AVAL"
    TERRENO = "TERRENO"
    CONSTRUCAO = "CONSTRUCAO"
    MAQUINAS = "MAQUINAS"


class RoleType(str, Enum):
    MOD = "MOD"
    MOI = "MOI"
    PRO_LABORE = "PRO_LABORE"


# ------------------------------------------------------------------------------
# 12 Entidades Relacionais
# ------------------------------------------------------------------------------

class ProjectFCOModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    company_name: str = "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda."
    cnpj_cpf: str = "00000000000191"
    program_code: str = "FCO"  # FCO ou FNO
    city: str = "Palmas"
    state: str = "TO"
    horizon_years: int = 6
    tma_rate: float = 0.12  # 12% a.a.
    status: ProjectStatus = ProjectStatus.DRAFT
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class FixedAssetItemModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    category: FixedAssetCategory
    description: str
    qty: float = 1.0
    unit: str = "UN"
    unit_price: float = 0.0
    quote_file_url: Optional[str] = None

    @property
    def total_price(self) -> float:
        return round(self.qty * self.unit_price, 2)


class FinancingRulesModel(BaseModel):
    project_id: str
    own_share_pct: float = 0.20  # 20%
    fco_share_pct: float = 0.80  # 80%
    wc_cap_pct: float = 0.30     # 30% do fixo financiado
    project_fee_pct: float = 0.02 # 2%
    interest_annual: float = 0.08 # 8% a.a.
    grace_months_fix: int = 24
    amort_months_fix: int = 48


class FinancingSchedulePeriod(BaseModel):
    period_code: str  # M1..M12, Y2..Y6
    disbursement: float = 0.0
    amortization: float = 0.0
    interest: float = 0.0
    balance: float = 0.0


class ProjectGuaranteeModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    guarantee_type: GuaranteeType
    description: str
    appraised_value: float = 0.0
    deed_file_url: Optional[str] = None


class ProductBOMModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    name: str = "Charque Bovina"
    installed_cap_kg: float = 2_000_000.0
    sale_price: float = 2.20
    is_byproduct: bool = False
    raw_mat_ratio: float = 1.54  # kg Ponta de Agulha por kg charque
    sec_mat_ratio: float = 0.02  # kg Sal Grosso por kg charque


class CapacityRampYear(BaseModel):
    year_num: int  # 1..6
    utilization_pct: float  # 0.50, 0.60, 0.70, 0.80, 0.90, 0.90
    produced_volume_kg: float = 0.0


class PackagingSpecModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    pack_name: str
    share_prod_pct: float
    cap_kg: float
    unit_cost: float


class LaborPositionModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    role_type: RoleType
    title: str
    headcount: int = 1
    monthly_wage: float = 0.0
    months_year: int = 13
    charges_pct: float = 0.60


class IndirectTaxParamsModel(BaseModel):
    project_id: str
    kwh_full_cap: float = 57_440.0
    kwh_rate: float = 0.05236
    icms_energy_pct: float = 0.33
    icms_sales_pct: float = 0.17
    pis_finsocial_pct: float = 0.0265
    csll_eff_pct: float = 0.0909
    irpj_base_pct: float = 0.25
    irpj_excess_pct: float = 0.30


class WorkingCapParamsModel(BaseModel):
    project_id: str
    min_cash_days: float = 5.0
    receivables_days: float = 20.0
    credit_sales_pct: float = 0.30
    mp_stock_days: float = 15.0
    ms_stock_days: float = 15.0
    pa_stock_days: float = 15.0
    suppliers_days: float = 10.0
    discount_days: float = 5.0
    tax_days: float = 15.0


class ProjectSubmissionModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    version_tag: str = "v1.0"
    calculated_snapshot_jsonb: Dict[str, Any]
    carta_consulta_pdf_url: Optional[str] = None
    xlsx_export_url: Optional[str] = None
    bank_protocol: Optional[str] = None
    submitted_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# ------------------------------------------------------------------------------
# Construtor de Template Baseline (Caso Duty Charque Ltda.)
# ------------------------------------------------------------------------------

def get_duty_charque_baseline_entities(project_id: Optional[str] = None) -> Dict[str, Any]:
    """Retorna o conjunto completo das 12 entidades pré-configuradas para o caso Duty Charque."""
    pid = project_id or str(uuid.uuid4())
    
    project = ProjectFCOModel(id=pid)
    
    capex_items = [
        FixedAssetItemModel(project_id=pid, category=FixedAssetCategory.REALIZADO, description="Terreno 10.000 m²", qty=1, unit="UN", unit_price=18000.0),
        FixedAssetItemModel(project_id=pid, category=FixedAssetCategory.OBRAS_CIVIS, description="Construção Civil (Galpão Frigorífico 580 m²)", qty=580, unit="m²", unit_price=231.417),
        FixedAssetItemModel(project_id=pid, category=FixedAssetCategory.MAQ_EQUIP, description="Tambler Industrial", qty=1, unit="UN", unit_price=16000.0),
        FixedAssetItemModel(project_id=pid, category=FixedAssetCategory.MAQ_EQUIP, description="Prensa Hidráulica 1", qty=1, unit="UN", unit_price=14800.0),
        FixedAssetItemModel(project_id=pid, category=FixedAssetCategory.MAQ_EQUIP, description="Prensa Hidráulica 2", qty=1, unit="UN", unit_price=10000.0),
        FixedAssetItemModel(project_id=pid, category=FixedAssetCategory.MAQ_EQUIP, description="Selovac Industrial 1", qty=1, unit="UN", unit_price=8000.0),
        FixedAssetItemModel(project_id=pid, category=FixedAssetCategory.MAQ_EQUIP, description="Selovac Industrial 2", qty=1, unit="UN", unit_price=5900.0),
        FixedAssetItemModel(project_id=pid, category=FixedAssetCategory.MAQ_EQUIP, description="Demais Máquinas e Equipamentos Auxiliares", qty=1, unit="LOTE", unit_price=23923.50),
        FixedAssetItemModel(project_id=pid, category=FixedAssetCategory.MOVEIS, description="Mobiliário e Equipamentos de Escritório", qty=1, unit="LOTE", unit_price=8064.0),
    ]

    financing = FinancingRulesModel(project_id=pid)
    guarantees = [
        ProjectGuaranteeModel(project_id=pid, guarantee_type=GuaranteeType.TERRENO, description="Hipoteca de 1º Grau do Terreno Industrial (Palmas/TO)", appraised_value=50000.0),
        ProjectGuaranteeModel(project_id=pid, guarantee_type=GuaranteeType.CONSTRUCAO, description="Construção Civil e Benfeitorias Futuras", appraised_value=134221.86),
        ProjectGuaranteeModel(project_id=pid, guarantee_type=GuaranteeType.MAQUINAS, description="Alienação Fiduciária das Máquinas Adquiridas", appraised_value=78623.50),
        ProjectGuaranteeModel(project_id=pid, guarantee_type=GuaranteeType.AVAL, description="Aval dos Sócios Proprietários", appraised_value=250000.0),
    ]

    bom = [
        ProductBOMModel(project_id=pid, name="Charque Bovina Ponta de Agulha", installed_cap_kg=2000000.0, sale_price=2.20, is_byproduct=False, raw_mat_ratio=1.54, sec_mat_ratio=0.02),
        ProductBOMModel(project_id=pid, name="Subproduto Ossos Industrial", installed_cap_kg=1080000.0, sale_price=0.05, is_byproduct=True, raw_mat_ratio=0.54, sec_mat_ratio=0.0),
    ]

    ramp = [
        CapacityRampYear(year_num=1, utilization_pct=0.50, produced_volume_kg=1000000.0),
        CapacityRampYear(year_num=2, utilization_pct=0.60, produced_volume_kg=1200000.0),
        CapacityRampYear(year_num=3, utilization_pct=0.70, produced_volume_kg=1400000.0),
        CapacityRampYear(year_num=4, utilization_pct=0.80, produced_volume_kg=1600000.0),
        CapacityRampYear(year_num=5, utilization_pct=0.90, produced_volume_kg=1800000.0),
        CapacityRampYear(year_num=6, utilization_pct=0.90, produced_volume_kg=1800000.0),
    ]

    packaging = [
        PackagingSpecModel(project_id=pid, pack_name="Saco Vácuo 30kg", share_prod_pct=0.70, cap_kg=30.0, unit_cost=0.98),
        PackagingSpecModel(project_id=pid, pack_name="Saco 1kg", share_prod_pct=0.30, cap_kg=1.0, unit_cost=0.12),
        PackagingSpecModel(project_id=pid, pack_name="Caixa Papelão 30kg", share_prod_pct=1.00, cap_kg=30.0, unit_cost=1.50),
    ]

    labor = [
        LaborPositionModel(project_id=pid, role_type=RoleType.MOD, title="Auxiliar de Produção Frigorífica", headcount=10, monthly_wage=170.0, months_year=13, charges_pct=0.60),
        LaborPositionModel(project_id=pid, role_type=RoleType.MOD, title="Gerente Operacional de Produção", headcount=1, monthly_wage=600.0, months_year=13, charges_pct=0.60),
        LaborPositionModel(project_id=pid, role_type=RoleType.MOI, title="Guarda / Vigilante", headcount=1, monthly_wage=150.0, months_year=13, charges_pct=0.60),
        LaborPositionModel(project_id=pid, role_type=RoleType.MOI, title="Copeira / Serviços Gerais", headcount=1, monthly_wage=112.0, months_year=13, charges_pct=0.60),
        LaborPositionModel(project_id=pid, role_type=RoleType.PRO_LABORE, title="Diretor Administrativo / Sócio", headcount=3, monthly_wage=800.0, months_year=12, charges_pct=0.0),
    ]

    tax_params = IndirectTaxParamsModel(project_id=pid)
    working_cap = WorkingCapParamsModel(project_id=pid)

    return {
        "project": project,
        "fixed_asset_items": capex_items,
        "financing_rules": financing,
        "guarantees": guarantees,
        "products_and_bom": bom,
        "capacity_ramp": ramp,
        "packaging_specs": packaging,
        "labor_positions": labor,
        "indirect_tax_params": tax_params,
        "working_cap_params": working_cap,
    }


def compile_entities_to_dag_inputs(entities: Dict[str, Any], legacy_mode: bool = False) -> MinimumViableProjectInputs:
    """Converte o estado relacional das 12 entidades para os parâmetros do FinancialViabilityDAG."""
    project: ProjectFCOModel = entities.get("project") or ProjectFCOModel()
    capex_list: List[FixedAssetItemModel] = entities.get("fixed_asset_items") or []
    bom_list: List[ProductBOMModel] = entities.get("products_and_bom") or []
    ramp_list: List[CapacityRampYear] = entities.get("capacity_ramp") or []
    tax: IndirectTaxParamsModel = entities.get("indirect_tax_params") or IndirectTaxParamsModel(project_id=project.id)
    wc: WorkingCapParamsModel = entities.get("working_cap_params") or WorkingCapParamsModel(project_id=project.id)
    fin: FinancingRulesModel = entities.get("financing_rules") or FinancingRulesModel(project_id=project.id)

    # Consolidação de CAPEX
    obras = sum(it.qty * it.unit_price for it in capex_list if it.category == FixedAssetCategory.OBRAS_CIVIS)
    maquinas = sum(it.qty * it.unit_price for it in capex_list if it.category == FixedAssetCategory.MAQ_EQUIP)
    moveis = sum(it.qty * it.unit_price for it in capex_list if it.category == FixedAssetCategory.MOVEIS)
    terreno = sum(it.qty * it.unit_price for it in capex_list if it.category == FixedAssetCategory.REALIZADO)

    # Curva de capacidade
    curva = [r.utilization_pct for r in sorted(ramp_list, key=lambda x: x.year_num)] if ramp_list else [0.5, 0.6, 0.7, 0.8, 0.9, 0.9]

    # Preço e produto principal
    prod_principal = next((p for p in bom_list if not p.is_byproduct), None)
    cap_instalada = prod_principal.installed_cap_kg if prod_principal else 2_000_000.0
    preco_venda = prod_principal.sale_price if prod_principal else 2.20
    coef_mp = prod_principal.raw_mat_ratio if prod_principal else 1.54
    coef_ms = prod_principal.sec_mat_ratio if prod_principal else 0.02

    return MinimumViableProjectInputs(
        razao_social=project.company_name,
        cnpj_ou_cpf=project.cnpj_cpf,
        municipio=project.city,
        uf=project.state,
        capacidade_instalada_anual_kg=cap_instalada,
        preco_venda_principal_kg=preco_venda,
        coef_materia_prima_por_kg=coef_mp,
        coef_mat_secundario_por_kg=coef_ms,
        obras_civis_total_rs=obras,
        maquinas_equipamentos_total_rs=maquinas,
        moveis_utensilios_total_rs=moveis,
        terreno_realizado_rs=terreno,
        curva_ocupacao_capacidade=curva,
        prazo_caixa_minimo_dias=wc.min_cash_days,
        prazo_medio_vendas_dias=wc.receivables_days,
        prazo_estoque_mp_dias=wc.mp_stock_days,
        prazo_estoque_ms_dias=wc.ms_stock_days,
        prazo_estoque_pa_dias=wc.pa_stock_days,
        prazo_fornecedores_dias=wc.suppliers_days,
        taxa_juros_anual_pos_carencia=fin.interest_annual,
        tma_desconto_anual=project.tma_rate,
        corrigir_bugs_planilha_legada=not legacy_mode,
    )
