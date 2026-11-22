"""Módulo de Domínio e Engenharia de Dados FCO (Modelo Ponta a Ponta).

Implementa as 12 entidades relacionais decompostas a partir das 249 colunas
da planilha legada (anexo 3 planilhas para apoio de elaboracao a projetos empresariais.xls)
e a máquina de estados para submissão bancária com snapshots imutáveis.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import math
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
    HIPOTECA = "HIPOTECA"
    ALIENACAO_FIDUCIARIA = "ALIENACAO_FIDUCIARIA"
    PENHOR = "PENHOR"
    VEICULOS = "VEICULOS"
    IMOVEL_RURAL = "IMOVEL_RURAL"
    IMOVEL_URBANO = "IMOVEL_URBANO"


class GuaranteePhase(str, Enum):
    """Separação oficial BASA (Planilha Projeto Econômico aba Garant / Check_up #10-#11)."""

    PREEXISTENTE = "PREEXISTENTE"  # Imóveis/máquinas já detidos (entra na Garantia Inicial e Final)
    A_ADQUIRIR = "A_ADQUIRIR"      # Máquinas/equipamentos/veículos financiados (entra na Inicial e Final)
    PROGRESSIVA = "PROGRESSIVA"    # Obras civis/instalações a construir (EXCLUÍDA da Inicial; entra na Final)
    SUPLEMENTAR = "SUPLEMENTAR"    # Aval/fiança societária ou fundo garantidor (fidejussória/complementar)


class GuaranteeEvaluationType(str, Enum):
    """Escada oficial BASA de avaliação de imóveis em garantia (COFIV 2017 / ROV / ABNT NBR 14.653)."""

    DISPENSADO_NAO_IMOVEL = "DISPENSADO_NAO_IMOVEL"
    PENDENTE_AVALIACAO = "PENDENTE_AVALIACAO"
    ROV_ATE_500K = "ROV_ATE_500K"
    LAUDO_NBR_14653 = "LAUDO_NBR_14653"
    VALIDACAO_BASA_1M = "VALIDACAO_BASA_1M"


LIMIAR_ROV_MAX_RS = 500_000.0
LIMIAR_VALIDACAO_BASA_RS = 1_000_000.0
FATOR_ONUS_EM_SER_BASA = 1.30

_GUARANTEE_TYPES_IMOVEL = {
    GuaranteeType.TERRENO,
    GuaranteeType.CONSTRUCAO,
    GuaranteeType.HIPOTECA,
    GuaranteeType.IMOVEL_RURAL,
    GuaranteeType.IMOVEL_URBANO,
}


def infer_guarantee_phase(guarantee_type: GuaranteeType) -> GuaranteePhase:
    """Infere a fase oficial BASA quando ``fase_garantia`` não for informada explicitamente."""
    if guarantee_type == GuaranteeType.CONSTRUCAO:
        return GuaranteePhase.PROGRESSIVA
    if guarantee_type == GuaranteeType.AVAL:
        return GuaranteePhase.SUPLEMENTAR
    if guarantee_type in (
        GuaranteeType.MAQUINAS,
        GuaranteeType.VEICULOS,
        GuaranteeType.ALIENACAO_FIDUCIARIA,
        GuaranteeType.PENHOR,
    ):
        return GuaranteePhase.A_ADQUIRIR
    return GuaranteePhase.PREEXISTENTE


def classify_guarantee_evaluation(
    appraised_value: float,
    guarantee_type: GuaranteeType,
    imovel_rural: bool = True,
) -> GuaranteeEvaluationType:
    """Determina o instrumento técnico obrigatório de avaliação conforme a escada BASA:
    - Não-imóvel (máquinas novas, veículos, aval): DISPENSADO_NAO_IMOVEL;
    - Imóvel sem valor de avaliação válido (<= 0, NaN, inf ou não numérico): PENDENTE_AVALIACAO;
    - Imóvel rural <= R$ 500.000,00: ROV_ATE_500K (profissional com CREA);
    - Imóvel > R$ 500.000,00 e <= R$ 1.000.000,00 (ou urbano <= R$ 1M): LAUDO_NBR_14653;
    - Imóvel > R$ 1.000.000,00: VALIDACAO_BASA_1M (Laudo NBR 14.653 + validação técnica BASA).
    """
    if guarantee_type not in _GUARANTEE_TYPES_IMOVEL:
        return GuaranteeEvaluationType.DISPENSADO_NAO_IMOVEL
    try:
        valor = float(appraised_value)
    except (TypeError, ValueError):
        valor = float("nan")
    if not math.isfinite(valor) or valor <= 0.0:
        return GuaranteeEvaluationType.PENDENTE_AVALIACAO
    if valor > LIMIAR_VALIDACAO_BASA_RS:
        return GuaranteeEvaluationType.VALIDACAO_BASA_1M
    if valor > LIMIAR_ROV_MAX_RS:
        return GuaranteeEvaluationType.LAUDO_NBR_14653
    is_rural = False if guarantee_type == GuaranteeType.IMOVEL_URBANO else bool(imovel_rural)
    if is_rural:
        return GuaranteeEvaluationType.ROV_ATE_500K
    return GuaranteeEvaluationType.LAUDO_NBR_14653


class RoleType(str, Enum):
    MOD = "MOD"
    MOI = "MOI"
    PRO_LABORE = "PRO_LABORE"


# ------------------------------------------------------------------------------
# 12 Entidades Relacionais
# ------------------------------------------------------------------------------

class ShareCapitalModel(BaseModel):
    """Estrutura do Capital Social (Carta Consulta BASA Bloco 1 — GAP-06)."""

    autorizado_rs: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    subscrito_rs: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    integralizado_rs: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    tipo_participacao: Optional[str] = None  # QUOTAS | ACOES_ON | ACOES_PN
    quantidade_quotas_acoes: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    valor_unitario_rs: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)


class ProjectFCOModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    company_name: str = "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda."
    cnpj_cpf: str = "00000000000191"
    program_code: str = "FCO"  # FCO ou FNO
    city: str = "Palmas"
    state: str = "TO"
    horizon_years: int = Field(default=6, ge=0)
    tma_rate: float = Field(default=0.12, ge=0, allow_inf_nan=False)  # 12% a.a.
    status: ProjectStatus = ProjectStatus.DRAFT
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    # Campos societários e cadastrais complementares (GAP-06 — aditivos/opcionais)
    data_constituicao: Optional[str] = None
    telefone_contato: Optional[str] = None
    # Resultado contábil pode ser negativo (prejuízo / PL a descoberto); NaN/inf não.
    lucro_liquido_atual_rs: Optional[float] = Field(default=None, allow_inf_nan=False)
    patrimonio_liquido_atual_rs: Optional[float] = Field(default=None, allow_inf_nan=False)
    capital_social: Optional[ShareCapitalModel] = None
    codigo_agencia_conta: Optional[str] = None
    numero_conta_corrente: Optional[str] = None
    debito_automatico: Optional[bool] = None
    rating_externo: Optional[Dict[str, Any]] = None


class FixedAssetItemModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    category: FixedAssetCategory
    description: str
    qty: float = Field(default=1.0, ge=0, allow_inf_nan=False)
    unit: str = "UN"
    unit_price: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    quote_file_url: Optional[str] = None

    @property
    def total_price(self) -> float:
        return round(self.qty * self.unit_price, 2)


class FinancingRulesModel(BaseModel):
    project_id: str
    own_share_pct: float = Field(default=0.20, ge=0, allow_inf_nan=False)  # 20%
    fco_share_pct: float = Field(default=0.80, ge=0, allow_inf_nan=False)  # 80%
    wc_cap_pct: float = Field(default=0.30, ge=0, allow_inf_nan=False)     # 30% do fixo financiado
    project_fee_pct: float = Field(default=0.02, ge=0, allow_inf_nan=False) # 2%
    interest_annual: float = Field(default=0.08, ge=0, allow_inf_nan=False) # 8% a.a.
    grace_months_fix: int = Field(default=24, ge=0)
    amort_months_fix: int = Field(default=48, ge=0)


class FinancingSchedulePeriod(BaseModel):
    period_code: str  # M1..M12, Y2..Y6
    disbursement: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    amortization: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    interest: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    balance: float = Field(default=0.0, ge=0, allow_inf_nan=False)


class ProjectGuaranteeModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    guarantee_type: GuaranteeType
    description: str
    appraised_value: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    deed_file_url: Optional[str] = None
    # Campos estruturados oficiais BASA (GAP-03 / DIV-03 — aditivos/opcionais)
    fase_garantia: Optional[GuaranteePhase] = None
    titular_cpf_cnpj: Optional[str] = None
    id_subtipo_garantia_bacen: Optional[str] = None
    grau_garantia: int = Field(default=1, ge=0)
    responsabilidades_em_ser_basa_rs: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    imovel_rural: bool = True
    tipo_avaliacao: Optional[GuaranteeEvaluationType] = None
    matricula_registro: Optional[str] = None
    outorga_conjugal_obtida: Optional[bool] = None
    carta_anuencia_terceiros: Optional[bool] = None
    de_terceiros: bool = False

    @property
    def fase_efetiva(self) -> GuaranteePhase:
        return self.fase_garantia or infer_guarantee_phase(self.guarantee_type)

    @property
    def onus_comprometido_basa_rs(self) -> float:
        return round(max(0.0, float(self.responsabilidades_em_ser_basa_rs or 0.0)) * FATOR_ONUS_EM_SER_BASA, 2)

    @property
    def valor_disponivel_margem_rs(self) -> float:
        return round(max(0.0, float(self.appraised_value or 0.0) - self.onus_comprometido_basa_rs), 2)

    @property
    def tipo_avaliacao_exigida(self) -> GuaranteeEvaluationType:
        return classify_guarantee_evaluation(
            self.appraised_value,
            self.guarantee_type,
            imovel_rural=self.imovel_rural,
        )

    def to_structured_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "tipo": self.guarantee_type.value,
            "descricao": self.description,
            "fase_garantia": self.fase_efetiva.value,
            "valor_avaliado_rs": round(float(self.appraised_value or 0.0), 2),
            "responsabilidades_em_ser_basa_rs": round(float(self.responsabilidades_em_ser_basa_rs or 0.0), 2),
            "onus_comprometido_basa_rs": self.onus_comprometido_basa_rs,
            "valor_disponivel_margem_rs": self.valor_disponivel_margem_rs,
            "grau_garantia": int(self.grau_garantia or 1),
            "imovel_rural": False if self.guarantee_type == GuaranteeType.IMOVEL_URBANO else bool(self.imovel_rural),
            "tipo_avaliacao_apresentada": self.tipo_avaliacao.value if self.tipo_avaliacao else None,
            "tipo_avaliacao_exigida": self.tipo_avaliacao_exigida.value,
            "titular_cpf_cnpj": self.titular_cpf_cnpj,
            "id_subtipo_garantia_bacen": self.id_subtipo_garantia_bacen,
            "matricula_registro": self.matricula_registro,
            "outorga_conjugal_obtida": self.outorga_conjugal_obtida,
            "carta_anuencia_terceiros": self.carta_anuencia_terceiros,
            "de_terceiros": bool(self.de_terceiros),
        }


class ProductBOMModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    name: str = "Charque Bovina"
    installed_cap_kg: float = Field(default=2_000_000.0, ge=0, allow_inf_nan=False)
    sale_price: float = Field(default=2.20, ge=0, allow_inf_nan=False)
    is_byproduct: bool = False
    raw_mat_ratio: float = Field(default=1.54, ge=0, allow_inf_nan=False)  # kg Ponta de Agulha por kg charque
    sec_mat_ratio: float = Field(default=0.02, ge=0, allow_inf_nan=False)  # kg Sal Grosso por kg charque


class CapacityRampYear(BaseModel):
    year_num: int = Field(ge=0)  # 1..6
    utilization_pct: float = Field(ge=0, allow_inf_nan=False)  # 0.50, 0.60, 0.70, 0.80, 0.90, 0.90
    produced_volume_kg: float = Field(default=0.0, ge=0, allow_inf_nan=False)


class PackagingSpecModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    pack_name: str
    share_prod_pct: float = Field(ge=0, allow_inf_nan=False)
    cap_kg: float = Field(ge=0, allow_inf_nan=False)
    unit_cost: float = Field(ge=0, allow_inf_nan=False)


class LaborPositionModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    role_type: RoleType
    title: str
    headcount: int = Field(default=1, ge=0)
    monthly_wage: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    months_year: int = Field(default=13, ge=0)
    charges_pct: float = Field(default=0.60, ge=0, allow_inf_nan=False)


class IndirectTaxParamsModel(BaseModel):
    project_id: str
    kwh_full_cap: float = Field(default=57_440.0, ge=0, allow_inf_nan=False)
    kwh_rate: float = Field(default=0.05236, ge=0, allow_inf_nan=False)
    icms_energy_pct: float = Field(default=0.33, ge=0, allow_inf_nan=False)
    icms_sales_pct: float = Field(default=0.17, ge=0, allow_inf_nan=False)
    pis_finsocial_pct: float = Field(default=0.0265, ge=0, allow_inf_nan=False)
    csll_eff_pct: float = Field(default=0.0909, ge=0, allow_inf_nan=False)
    irpj_base_pct: float = Field(default=0.25, ge=0, allow_inf_nan=False)
    irpj_excess_pct: float = Field(default=0.30, ge=0, allow_inf_nan=False)


class WorkingCapParamsModel(BaseModel):
    project_id: str
    min_cash_days: float = Field(default=5.0, ge=0, allow_inf_nan=False)
    receivables_days: float = Field(default=20.0, ge=0, allow_inf_nan=False)
    credit_sales_pct: float = Field(default=0.30, ge=0, allow_inf_nan=False)
    mp_stock_days: float = Field(default=15.0, ge=0, allow_inf_nan=False)
    ms_stock_days: float = Field(default=15.0, ge=0, allow_inf_nan=False)
    pa_stock_days: float = Field(default=15.0, ge=0, allow_inf_nan=False)
    suppliers_days: float = Field(default=10.0, ge=0, allow_inf_nan=False)
    discount_days: float = Field(default=5.0, ge=0, allow_inf_nan=False)
    tax_days: float = Field(default=15.0, ge=0, allow_inf_nan=False)


class ProjectSubmissionModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    version_tag: str = "v1.0"
    calculated_snapshot_jsonb: Dict[str, Any]
    carta_consulta_pdf_url: Optional[str] = None
    xlsx_export_url: Optional[str] = None
    bank_protocol: Optional[str] = None
    submitted_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ProjectDebtSCRModel(BaseModel):
    """Entidade de Endividamento Prévio SCR — 12 colunas oficiais BASA + governança (GAP-05)."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    scr_data_base: Optional[str] = None
    # 12 colunas oficiais (Quadro_de_endividamento_SCR.xlsx / conhecimento/05 §4)
    banco: str
    num_contrato: str = ""
    valor_contratado_rs: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    taxa_juros: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    finalidade: str = ""
    imovel_objeto: str = ""
    garantias_vinculadas: str = ""
    num_parcelas: int = Field(default=0, ge=0)
    valor_parcela_rs: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    data_prox_parcela: Optional[str] = None
    saldo_devedor_rs: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    data_vencimento_final: Optional[str] = None
    # Campos BASA / SCR (MOTOR-OFICIAL-BASA §5)
    basa_sn: bool = False
    vencido_rs: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    prejuizo_rs: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    periodicidade_parcela: str = "mensal"
    tipo_divida: str = "investimento"
    desconsiderar_analise: bool = False


class ProjectRestrictivesModel(BaseModel):
    """Restritivos na Data do Protocolo & Rating de Risco BASA AA..H (GAP-05)."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    scr_data_base: Optional[str] = None
    autorizacao_scr_assinada: Optional[bool] = None
    data_consulta: Optional[str] = None
    data_protocolo: Optional[str] = None
    serasa_ok: Optional[bool] = None
    cadin_ok: Optional[bool] = None
    ciob_ok: Optional[bool] = None
    scr_ok: Optional[bool] = None
    rating_risco_basa: Optional[str] = None
    tratamento_restricao: Optional[str] = None
    observacoes: Optional[str] = None


class ParticipantRole(str, Enum):
    """Papéis oficiais de multi-participantes BASA (Frm_Participantes.frm / GAP-06)."""

    TITULAR = "TITULAR"
    SOCIO_ADMINISTRADOR = "SOCIO_ADMINISTRADOR"
    SOCIO = "SOCIO"
    CONJUGE = "CONJUGE"
    AVALISTA = "AVALISTA"
    COEMITENTE = "COEMITENTE"
    GARANTIDOR = "GARANTIDOR"
    PROPRIETARIO_IMOVEL = "PROPRIETARIO_IMOVEL"
    ASSISTENCIA_TECNICA = "ASSISTENCIA_TECNICA"
    CONDOMINO = "CONDOMINO"


class MaritalStatus(str, Enum):
    SOLTEIRO = "SOLTEIRO"
    CASADO = "CASADO"
    UNIAO_ESTAVEL = "UNIAO_ESTAVEL"
    DIVORCIADO = "DIVORCIADO"
    SEPARADO = "SEPARADO"
    VIUVO = "VIUVO"


class PropertyRegime(str, Enum):
    COMUNHAO_PARCIAL = "COMUNHAO_PARCIAL"
    COMUNHAO_UNIVERSAL = "COMUNHAO_UNIVERSAL"
    SEPARACAO_TOTAL = "SEPARACAO_TOTAL"
    PARTICIPACAO_FINAL_AQUESTOS = "PARTICIPACAO_FINAL_AQUESTOS"
    NAO_INFORMADO = "NAO_INFORMADO"


class ProjectParticipantModel(BaseModel):
    """Entidade multi-participante BASA (titular, sócios, cônjuge, avalistas, anuentes — GAP-06)."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    cpf_cnpj: str = ""
    nome: str
    tipo_pessoa: str = "PF"  # PF | PJ
    papel: ParticipantRole = ParticipantRole.SOCIO
    cargo_funcao: Optional[str] = None
    telefone: Optional[str] = None
    email: Optional[str] = None
    participacao_pct: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    participacao_rs: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    estado_civil: Optional[MaritalStatus] = None
    regime_bens: Optional[PropertyRegime] = None
    conjuge_nome: Optional[str] = None
    conjuge_cpf: Optional[str] = None
    conjuge_de_cpf_cnpj: Optional[str] = None
    outorga_conjugal_obtida: Optional[bool] = None
    carta_anuencia_assinada: Optional[bool] = None
    imovel_terceiros: bool = False
    registro_cartorio_ok: Optional[bool] = None
    nao_servidor_federal: Optional[bool] = None
    endividamento_autorizado: Optional[bool] = None
    codigo_agencia_conta: Optional[str] = None
    numero_conta_corrente: Optional[str] = None
    debito_automatico: Optional[bool] = None
    numero_dap_caf: Optional[str] = None
    codigo_tipo_beneficiario_sicor: Optional[int] = Field(default=None, ge=0)
    id_pessoa_basa: Optional[int] = Field(default=None, ge=0)
    codigo_tipo_participacao_controper: Optional[int] = Field(default=None, ge=0)
    imoveis: List[Dict[str, Any]] = Field(default_factory=list)


class EconomicGroupMemberModel(BaseModel):
    """Empresa integrante da Árvore Societária do Grupo Econômico (GAP-06 / Bloco 3)."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    cnpj: str = ""
    razao_social: str
    pct_participacao: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    ingerencia: bool = False
    rob_anual_rs: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    vinculo_societario: Optional[str] = None
    participantes_vinculados: List[str] = Field(default_factory=list)

    @property
    def qualificada_grupo(self) -> bool:
        return (float(self.pct_participacao or 0.0) >= 10.0) or bool(self.ingerencia)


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
        ProjectGuaranteeModel(
            project_id=pid,
            guarantee_type=GuaranteeType.TERRENO,
            description="Hipoteca de 1º Grau do Terreno Industrial (Palmas/TO)",
            appraised_value=50000.0,
            fase_garantia=GuaranteePhase.PREEXISTENTE,
            grau_garantia=1,
            imovel_rural=False,
        ),
        ProjectGuaranteeModel(
            project_id=pid,
            guarantee_type=GuaranteeType.CONSTRUCAO,
            description="Construção Civil e Benfeitorias Futuras",
            appraised_value=134221.86,
            fase_garantia=GuaranteePhase.PROGRESSIVA,
            grau_garantia=1,
            imovel_rural=False,
        ),
        ProjectGuaranteeModel(
            project_id=pid,
            guarantee_type=GuaranteeType.MAQUINAS,
            description="Alienação Fiduciária das Máquinas Adquiridas",
            appraised_value=78623.50,
            fase_garantia=GuaranteePhase.A_ADQUIRIR,
            grau_garantia=1,
            imovel_rural=False,
        ),
        ProjectGuaranteeModel(
            project_id=pid,
            guarantee_type=GuaranteeType.AVAL,
            description="Aval dos Sócios Proprietários",
            appraised_value=250000.0,
            fase_garantia=GuaranteePhase.SUPLEMENTAR,
        ),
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

    guarantees_list: List[ProjectGuaranteeModel] = entities.get("guarantees") or []
    garantias_estruturadas = [
        g.to_structured_dict() if isinstance(g, ProjectGuaranteeModel) else dict(g)
        for g in guarantees_list
    ]

    participants_list: List[Any] = entities.get("participants") or []
    participantes_dicts = [
        p.model_dump() if isinstance(p, ProjectParticipantModel) else dict(p)
        for p in participants_list
    ]
    econ_group_list: List[Any] = entities.get("economic_group") or []
    grupo_economico_dicts = [
        e.model_dump() if isinstance(e, EconomicGroupMemberModel) else dict(e)
        for e in econ_group_list
    ]
    cap_social_dict = (
        project.capital_social.model_dump()
        if isinstance(project.capital_social, ShareCapitalModel)
        else (dict(project.capital_social) if isinstance(project.capital_social, dict) else {})
    )
    dados_bancarios_dict: Dict[str, Any] = {}
    if project.codigo_agencia_conta:
        dados_bancarios_dict["codigo_agencia_conta"] = project.codigo_agencia_conta
    if project.numero_conta_corrente:
        dados_bancarios_dict["numero_conta_corrente"] = project.numero_conta_corrente
    if project.debito_automatico is not None:
        dados_bancarios_dict["debito_automatico"] = project.debito_automatico

    return MinimumViableProjectInputs(
        razao_social=project.company_name,
        cnpj_ou_cpf=project.cnpj_cpf,
        municipio=project.city,
        uf=project.state,
        programa_fomento=project.program_code or "FNO",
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
        garantias_estruturadas=garantias_estruturadas,
        participantes=participantes_dicts,
        grupo_economico=grupo_economico_dicts,
        capital_social=cap_social_dict,
        data_constituicao=project.data_constituicao,
        telefone_contato=project.telefone_contato,
        lucro_liquido_atual_rs=project.lucro_liquido_atual_rs,
        patrimonio_liquido_atual_rs=project.patrimonio_liquido_atual_rs,
        dados_bancarios=dados_bancarios_dict,
        rating_externo=dict(project.rating_externo or {}),
        corrigir_bugs_planilha_legada=not legacy_mode,
    )
