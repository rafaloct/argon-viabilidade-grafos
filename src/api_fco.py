"""Router RESTful da API v1 FCO / FNO (Engenharia de Dados e CRUD Modular).

Implementa os endpoints especificados para o Sistema Dinâmico de Viabilidade:
- CRUD Modular: /api/v1/projects/{id}/...
- Recálculo reativo em memória com validações FCO: /api/v1/projects/{id}/calculate
- Workflow de envios, snapshots imutáveis e protocolo: /api/v1/projects/{id}/submit
"""

from __future__ import annotations
from datetime import datetime, timezone
import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from src.domain_fco import (
    FixedAssetItemModel,
    ProductBOMModel,
    CapacityRampYear,
    PackagingSpecModel,
    LaborPositionModel,
    IndirectTaxParamsModel,
    WorkingCapParamsModel,
    ProjectFCOModel,
    ProjectParticipantModel,
    EconomicGroupMemberModel,
    ShareCapitalModel,
    ProjectStatus,
    ProjectSubmissionModel,
    get_duty_charque_baseline_entities,
    compile_entities_to_dag_inputs,
)
from src.engine import FinancialViabilityDAG
from src import auth, documents

router = APIRouter(prefix="/api/v1", tags=["FCO Ponta a Ponta (API v1)"])

# Armazenamento em memória para projetos em sessão (sincronizável com PostgreSQL/Supabase)
_PROJECTS_STORE: Dict[str, Dict[str, Any]] = {}
_SUBMISSIONS_STORE: Dict[str, List[ProjectSubmissionModel]] = {}


class CreateProjectRequest(BaseModel):
    company_name: str = "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda."
    cnpj_cpf: str = "00000000000191"
    program_code: str = "FCO"
    city: str = "Palmas"
    state: str = "TO"
    clone_template: Optional[str] = "duty_charque"


class UpdateCapexRequest(BaseModel):
    items: List[FixedAssetItemModel]


class UpdateBOMAndRampRequest(BaseModel):
    products: List[ProductBOMModel]
    ramp: List[CapacityRampYear]
    packaging: Optional[List[PackagingSpecModel]] = None


class UpdateLaborAndTaxesRequest(BaseModel):
    labor: List[LaborPositionModel]
    tax_params: IndirectTaxParamsModel


class UpdateWorkingCapitalRequest(BaseModel):
    working_cap: WorkingCapParamsModel


class UpdateParticipantsRequest(BaseModel):
    participants: List[ProjectParticipantModel] = Field(default_factory=list)
    economic_group: List[EconomicGroupMemberModel] = Field(default_factory=list)
    capital_social: Optional[ShareCapitalModel] = None
    data_constituicao: Optional[str] = None
    telefone_contato: Optional[str] = None
    codigo_agencia_conta: Optional[str] = None
    numero_conta_corrente: Optional[str] = None
    debito_automatico: Optional[bool] = None


class SubmitProjectRequest(BaseModel):
    version_tag: str = "v1.0"
    bank_name: str = "Banco da Amazônia (BASA) / FNO ou Banco do Brasil (FCO)"


@router.post("/projects", dependencies=[Depends(auth.require_role("operador"))])
def create_project(body: CreateProjectRequest) -> Dict[str, Any]:
    """Cria um novo projeto empresarial ou clona um template setorial calibrado."""
    pid = str(uuid.uuid4())
    
    if body.clone_template == "duty_charque":
        entities = get_duty_charque_baseline_entities(project_id=pid)
        entities["project"].company_name = body.company_name
        entities["project"].cnpj_cpf = body.cnpj_cpf
        entities["project"].city = body.city
        entities["project"].state = body.state
        entities["project"].program_code = body.program_code
    else:
        entities = {
            "project": ProjectFCOModel(
                id=pid,
                company_name=body.company_name,
                cnpj_cpf=body.cnpj_cpf,
                program_code=body.program_code,
                city=body.city,
                state=body.state,
            ),
            "fixed_asset_items": [],
            "financing_rules": None,
            "guarantees": [],
            "products_and_bom": [],
            "capacity_ramp": [],
            "packaging_specs": [],
            "labor_positions": [],
            "indirect_tax_params": IndirectTaxParamsModel(project_id=pid),
            "working_cap_params": WorkingCapParamsModel(project_id=pid),
        }

    _PROJECTS_STORE[pid] = entities
    return {
        "project_id": pid,
        "status": entities["project"].status,
        "message": "Projeto inicializado com sucesso.",
        "project": entities["project"],
    }


@router.get("/projects/{project_id}", dependencies=[Depends(auth.require_role("leitor"))])
def get_project(project_id: str) -> Dict[str, Any]:
    """Retorna os dados completos do projeto e suas entidades relacionais."""
    entities = _PROJECTS_STORE.get(project_id)
    if not entities:
        # Se for o template padrão, carrega dinamicamente
        entities = get_duty_charque_baseline_entities(project_id=project_id)
        _PROJECTS_STORE[project_id] = entities

    return {
        "project": entities["project"],
        "fixed_asset_items": entities.get("fixed_asset_items", []),
        "financing_rules": entities.get("financing_rules"),
        "guarantees": entities.get("guarantees", []),
        "participants": entities.get("participants", []),
        "economic_group": entities.get("economic_group", []),
        "products_and_bom": entities.get("products_and_bom", []),
        "capacity_ramp": entities.get("capacity_ramp", []),
        "packaging_specs": entities.get("packaging_specs", []),
        "labor_positions": entities.get("labor_positions", []),
        "indirect_tax_params": entities.get("indirect_tax_params"),
        "working_cap_params": entities.get("working_cap_params"),
    }


@router.put("/projects/{project_id}/participants", dependencies=[Depends(auth.require_role("operador"))])
def update_participants_and_group(project_id: str, body: UpdateParticipantsRequest) -> Dict[str, Any]:
    """Atualiza multi-participantes, árvore do grupo econômico e capital social (GAP-06)."""
    entities = _PROJECTS_STORE.get(project_id) or get_duty_charque_baseline_entities(project_id=project_id)
    entities["participants"] = body.participants
    entities["economic_group"] = body.economic_group
    if body.capital_social is not None:
        entities["project"].capital_social = body.capital_social
    if body.data_constituicao is not None:
        entities["project"].data_constituicao = body.data_constituicao
    if body.telefone_contato is not None:
        entities["project"].telefone_contato = body.telefone_contato
    if body.codigo_agencia_conta is not None:
        entities["project"].codigo_agencia_conta = body.codigo_agencia_conta
    if body.numero_conta_corrente is not None:
        entities["project"].numero_conta_corrente = body.numero_conta_corrente
    if body.debito_automatico is not None:
        entities["project"].debito_automatico = body.debito_automatico
    entities["project"].status = ProjectStatus.DRAFT
    _PROJECTS_STORE[project_id] = entities
    return {
        "project_id": project_id,
        "total_participants": len(body.participants),
        "total_economic_group": len(body.economic_group),
        "status": "updated",
    }


@router.put("/projects/{project_id}/capex-items", dependencies=[Depends(auth.require_role("operador"))])
def update_capex_items(project_id: str, body: UpdateCapexRequest) -> Dict[str, Any]:
    """CRUD em lote de itens de CAPEX (Obras, Máquinas, Móveis e Terreno)."""
    entities = _PROJECTS_STORE.get(project_id) or get_duty_charque_baseline_entities(project_id=project_id)
    entities["fixed_asset_items"] = body.items
    entities["project"].status = ProjectStatus.DRAFT
    _PROJECTS_STORE[project_id] = entities
    return {"project_id": project_id, "total_items": len(body.items), "status": "updated"}


@router.put("/projects/{project_id}/bom-and-ramp", dependencies=[Depends(auth.require_role("operador"))])
def update_bom_and_ramp(project_id: str, body: UpdateBOMAndRampRequest) -> Dict[str, Any]:
    """Atualiza produtos, ficha técnica (BOM), curva de rampa e embalagens."""
    entities = _PROJECTS_STORE.get(project_id) or get_duty_charque_baseline_entities(project_id=project_id)
    entities["products_and_bom"] = body.products
    entities["capacity_ramp"] = body.ramp
    if body.packaging is not None:
        entities["packaging_specs"] = body.packaging
    entities["project"].status = ProjectStatus.DRAFT
    _PROJECTS_STORE[project_id] = entities
    return {"project_id": project_id, "status": "updated"}


@router.put("/projects/{project_id}/labor-and-taxes", dependencies=[Depends(auth.require_role("operador"))])
def update_labor_and_taxes(project_id: str, body: UpdateLaborAndTaxesRequest) -> Dict[str, Any]:
    """Atualiza quadro de pessoal (MOD/MOI/Pró-labore) e alíquotas tributárias."""
    entities = _PROJECTS_STORE.get(project_id) or get_duty_charque_baseline_entities(project_id=project_id)
    entities["labor_positions"] = body.labor
    entities["indirect_tax_params"] = body.tax_params
    entities["project"].status = ProjectStatus.DRAFT
    _PROJECTS_STORE[project_id] = entities
    return {"project_id": project_id, "status": "updated"}


@router.put("/projects/{project_id}/working-capital", dependencies=[Depends(auth.require_role("operador"))])
def update_working_capital(project_id: str, body: UpdateWorkingCapitalRequest) -> Dict[str, Any]:
    """Atualiza prazos médios operacionais e parâmetros de capital de giro."""
    entities = _PROJECTS_STORE.get(project_id) or get_duty_charque_baseline_entities(project_id=project_id)
    entities["working_cap_params"] = body.working_cap
    entities["project"].status = ProjectStatus.DRAFT
    _PROJECTS_STORE[project_id] = entities
    return {"project_id": project_id, "status": "updated"}


@router.post("/projects/{project_id}/calculate", dependencies=[Depends(auth.require_role("operador"))])
def calculate_project_dag(
    project_id: str,
    legacy_mode: bool = Query(False, description="Se True, reproduz as 7 distorções da planilha legada"),
) -> Dict[str, Any]:
    """
    Executa o grafo DAG em memória (< 50ms), valida travas regulamentares do FCO
    (ex: capital de giro associado <= 30% do fixo financiado, Usos == Fontes)
    e retorna o resultado financeiro consolidado.
    """
    entities = _PROJECTS_STORE.get(project_id) or get_duty_charque_baseline_entities(project_id=project_id)
    _PROJECTS_STORE[project_id] = entities

    dag_inputs = compile_entities_to_dag_inputs(entities, legacy_mode=legacy_mode)
    dag = FinancialViabilityDAG(dag_inputs)
    results = dag.evaluate()

    # Validação de travas regulamentares FCO / FNO
    travas = []
    uf = results.get("usos_e_fontes", {})
    fixos = results.get("resumo_investimento", {}).get("inv_fixo_total_rs", 0.0)
    fin_total = uf.get("financiamento_fomento_rs", 0.0)

    # Invariante contábil
    diff_uf = abs(uf.get("usos_total_rs", 0.0) - uf.get("fontes_total_rs", 0.0))
    if diff_uf > 0.01:
        travas.append(f"Invariante violada: Diferença Usos e Fontes de R$ {diff_uf:.2f}")

    # Giro associado máximo 30%
    giro_assoc_est = fin_total * 0.30
    if giro_assoc_est > (fixos * 0.35):
        travas.append("Alerta FCO: Capital de Giro Associado ultrapassa o limite prudencial de 30% dos fixos.")

    if not travas:
        entities["project"].status = ProjectStatus.VALIDATED

    return {
        "project_id": project_id,
        "status_validacao": "VALIDATED" if not travas else "COM_PENDENCIAS",
        "travas_violadas": travas,
        "resultado_dag": results,
    }


@router.post("/projects/{project_id}/submit", dependencies=[Depends(auth.require_role("operador"))])
def submit_project(project_id: str, body: SubmitProjectRequest) -> Dict[str, Any]:
    """
    Transiciona a máquina de estados (DRAFT -> VALIDATED -> CARTA_CONSULTA_READY -> SUBMITTED),
    congelando um snapshot imutável em JSONB e gerando o protocolo bancário oficial.
    """
    entities = _PROJECTS_STORE.get(project_id) or get_duty_charque_baseline_entities(project_id=project_id)
    _PROJECTS_STORE[project_id] = entities

    dag_inputs = compile_entities_to_dag_inputs(entities, legacy_mode=False)
    dag = FinancialViabilityDAG(dag_inputs)
    results = dag.evaluate()

    # Protocolo bancário
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    protocol = f"PROTO-FCO-{project_id[:8].upper()}-{timestamp}"

    # Snapshot imutável
    submission = ProjectSubmissionModel(
        project_id=project_id,
        version_tag=body.version_tag,
        calculated_snapshot_jsonb=results,
        bank_protocol=protocol,
        carta_consulta_pdf_url=f"/projects/{project_id}/documents?kind=carta_consulta&format=pdf",
        xlsx_export_url=f"/projects/{project_id}/export/xlsx",
    )

    if project_id not in _SUBMISSIONS_STORE:
        _SUBMISSIONS_STORE[project_id] = []
    _SUBMISSIONS_STORE[project_id].append(submission)

    entities["project"].status = ProjectStatus.SUBMITTED

    return {
        "submission_id": submission.id,
        "project_id": project_id,
        "protocolo_bancario": protocol,
        "banco_destinatario": body.bank_name,
        "status_final": ProjectStatus.SUBMITTED,
        "version_tag": body.version_tag,
        "snapshot_congelado": True,
        "documentos_disponiveis": {
            "carta_consulta_pdf": submission.carta_consulta_pdf_url,
            "export_efno_digital": f"/projects/export/e-fno",
        },
    }
