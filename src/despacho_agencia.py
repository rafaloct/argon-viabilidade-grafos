"""Otimização e retransformação de processos trabalhistas, revisão de planos,
acúmulo de arquivos obrigatórios e preparação de despachos presenciais/digitais
para as agências competentes — fechando o ciclo proposto na Tabela Inicial
(Plano Estratégico 1993 ASPLAN → Diagnóstico 2026 → Tocantins 2045).

Este módulo transforma a jornada burocrática do cidadão, produtor rural,
empresário, prefeitura (Sala do Empreendedor) e núcleos acadêmicos
(Unitins/UFT/FAPTO) em um fluxo guiado de ponta a ponta:

1. **Revisão do Plano e Conformidade Trabalhista**: audita quadro de pessoal
   (MOD/MOI), encargos sociais, pró-labore, custo por emprego gerado vs.
   referência histórica da Tabela Inicial e as 5 certidões/obrigações
   trabalhistas críticas (CNDT/TST, CRF/FGTS, CND RFB/INSS, eSocial/Encargos
   e SST/Lista Suja MTE).
2. **Cofre de Acúmulo de Arquivos Obrigatórios**: classifica todos os
   documentos exigidos pelas linhas de fomento em (a) já acumulados no dossiê,
   (b) emissão digital imediata (com links oficiais diretos) e (c) coleta
   presencial/técnica (cartório, CREA/CAU, contador, prefeitura).
3. **Roteiro de Agências Competentes no Tocantins**: mapeia exatamente em
   quais balcões físicos/digitais a pessoa real deve comparecer (polo BASA
   mais próximo do município, Receita/SEFAZ-TO/JUCETINS, Naturatins,
   Emater-TO, Cartório de Registro de Imóveis), o que levar em mãos e qual
   protocolo exigir na saída.
4. **Fechamento do Ciclo da Tabela Inicial + Minuta de Despacho**: conecta o
   projeto ao vetor estratégico `viabilidade_graph.strategic_vectors` e emite
   a Minuta de Despacho Formal com canhoto destacável de protocolo presencial.
"""

from __future__ import annotations

import dataclasses
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src import checklist_documental
from src import rules_fno as _rules_fno
from src.legal import (
    LIMIAR_INADIMPLENCIA_MUNICIPIO_PRONAF_PCT as _LIMIAR_INADIMP_MUNICIPIO_PRONAF_PCT,
    LIMIAR_PRONAF_FAIXA1_RS as _LIMIAR_PRONAF_FAIXA1_RS,
    LIMIAR_PRONAF_FAIXA2_RS as _LIMIAR_PRONAF_FAIXA2_RS,
    PISO_COBERTURA_GARANTIA_CUSTEIO_HIPOTECA_PCT as _PISO_COBERTURA_CUSTEIO_HIPOTECA_PCT,
    PISO_COBERTURA_GARANTIA_FNO_PCT as _PISO_COBERTURA_GARANTIAS_FNO_PCT,
    PISO_COBERTURA_GARANTIA_OUTRAS_FONTES_PCT as _PISO_COBERTURA_OUTRAS_FONTES_PCT,
)
_FATOR_DEDUCAO_EM_SER_BASA = 1.30
_TETO_COBERTURA_FUNDO_GARANTIDOR_PCT = 80.0
_LIMIAR_ROV_MAX_RS = 500_000.0
_LIMIAR_VALIDACAO_BASA_RS = 1_000_000.0

# FILA-GARANT-01 / FILA-RULES-01: pisos de cobertura de garantias, faixas
# PRONAF, fator de dedução 1,3× em ser e escada ROV/NBR 14.653/BASA residem no
# ruleset versionado ``rules/fno/garantias_comprometimento_basa.json``. Os
# parâmetros são resolvidos via ``_rules_fno.parametro_num`` — ruleset
# indisponível ou regra fora de vigência → baseline ``legal.py`` (fail-open);
# hash/schema divergente → ``RulesIntegrityError`` (fail-closed). Os valores
# versionados espelham exatamente o baseline (Golden Master preservado).
_RULE_GARANTIA_PISOS = "fno.garantia_pisos_comprometimento_basa"

_TIPOS_GARANTIA_IMOVEL = {
    "TERRENO",
    "CONSTRUCAO",
    "HIPOTECA",
    "IMOVEL_RURAL",
    "IMOVEL_URBANO",
}
_TIPOS_GARANTIA_HIPOTECA = {
    "TERRENO",
    "HIPOTECA",
    "IMOVEL_RURAL",
    "IMOVEL_URBANO",
}
_RIGOR_AVALIACAO_IMOVEL = {
    "DISPENSADO_NAO_IMOVEL": 0,
    "ROV_ATE_500K": 1,
    "LAUDO_NBR_14653": 2,
    "VALIDACAO_BASA_1M": 3,
}

# Polos de agências do Banco da Amazônia (BASA) no Tocantins para atendimento
# presencial de FNO (Empresarial e Rural) — mapeados por proximidade regional.
_POLOS_BASA_TO: Dict[str, Dict[str, str]] = {
    "Palmas": {
        "agencia": "Agência BASA Palmas — Centro (ACSU-SE 10 / JK)",
        "municipio_polo": "Palmas/TO",
        "abrangencia": "Região Central, Jalapão e entorno da Capital",
        "setor_atendimento": "Gerência de Fomento Empresarial e Agropecuário (Protocolo SPDOC / e-FNO)",
    },
    "Araguaína": {
        "agencia": "Agência BASA Araguaína — Polo Norte",
        "municipio_polo": "Araguaína/TO",
        "abrangencia": "Região Norte, Médio Norte e Bico do Papagaio",
        "setor_atendimento": "Núcleo de Crédito de Fomento FNO / Atendimento PJ e Rural",
    },
    "Gurupi": {
        "agencia": "Agência BASA Gurupi — Polo Sul",
        "municipio_polo": "Gurupi/TO",
        "abrangencia": "Região Sul e Vale do Javaés/Formoso",
        "setor_atendimento": "Gerência de Relacionamento FNO / Comitê da Agência",
    },
    "Paraíso do Tocantins": {
        "agencia": "Agência BASA Paraíso do Tocantins — Vale do Araguaia",
        "municipio_polo": "Paraíso do Tocantins/TO",
        "abrangencia": "Vale do Araguaia e Centro-Oeste Tocantinense",
        "setor_atendimento": "Setor de Fomento e Crédito Rural/Empresarial",
    },
    "Porto Nacional": {
        "agencia": "Agência BASA Porto Nacional",
        "municipio_polo": "Porto Nacional/TO",
        "abrangencia": "Eixo Porto Nacional, Silvanópolis, Monte do Carmo e Ipueiras",
        "setor_atendimento": "Atendimento de Fomento FNO / Análise Documental",
    },
    "Colinas do Tocantins": {
        "agencia": "Agência BASA Colinas do Tocantins",
        "municipio_polo": "Colinas do Tocantins/TO",
        "abrangencia": "Corredor Ferrovia Norte-Sul / Médio Norte",
        "setor_atendimento": "Setor de Crédito de Fomento FNO",
    },
    "Dianópolis": {
        "agencia": "Agência BASA Dianópolis — Sudeste",
        "municipio_polo": "Dianópolis/TO",
        "abrangencia": "Região Sudeste e Serras Gerais",
        "setor_atendimento": "Atendimento FNO Empresarial e Rural",
    },
    "Guaraí": {
        "agencia": "Agência BASA Guaraí — Centro-Norte",
        "municipio_polo": "Guaraí/TO",
        "abrangencia": "Eixo BR-153 Centro-Norte (Pedro Afonso, Miranorte, Colméia)",
        "setor_atendimento": "Gerência de Fomento FNO",
    },
    "Tocantinópolis": {
        "agencia": "Agência BASA Tocantinópolis — Bico do Papagaio",
        "municipio_polo": "Tocantinópolis/TO",
        "abrangencia": "Extremo Norte / Bico do Papagaio (Augustinópolis, Araguatins)",
        "setor_atendimento": "Atendimento FNO PRONAF e Empresarial",
    },
}

# Links diretos para emissão digital imediata de certidões trabalhistas e fiscais
_LINKS_EMISSAO_IMEDIATA: List[tuple[str, str, str, str]] = [
    (
        "cndt",
        "Certidão Negativa de Débitos Trabalhistas (CNDT)",
        "https://cndt-certidao.tst.jus.br/",
        "Emissão online gratuita e imediata pelo CNPJ/CPF no portal do TST (validade: 180 dias).",
    ),
    (
        "fgts",
        "Certidão de Regularidade do FGTS (CRF)",
        "https://consulta-crf.caixa.gov.br/",
        "Emissão online gratuita pela Caixa Econômica Federal (validade: 30 dias).",
    ),
    (
        "federais",
        "Certidão Conjunta de Débitos Federais e Dívida Ativa (RFB/PGFN — inclui INSS)",
        "https://solucoes.receita.fazenda.gov.br/Servicos/certidaointernet/PJ/Emitir",
        "Emissão online gratuita pela Receita Federal / PGFN (validade: 180 dias).",
    ),
    (
        "estadua",
        "Certidão Negativa de Débitos Estaduais (SEFAZ-TO)",
        "https://www.sefaz.to.gov.br/",
        "Emissão eletrônica de CND/CPEND no portal da Secretaria da Fazenda do Tocantins.",
    ),
    (
        "junta",
        "Certidão Simplificada e Contrato Social Consolidado (JUCETINS)",
        "https://simplifica.to.gov.br/",
        "Portal Simplifica Tocantins / Junta Comercial do Estado do Tocantins (JUCETINS).",
    ),
    (
        "car",
        "Recibo e Demonstrativo do Cadastro Ambiental Rural (CAR / SICAR)",
        "https://www.car.gov.br/publico/imoveis/index",
        "Consulta e download do recibo oficial do imóvel rural no SICAR Federal.",
    ),
]


def _as_dict(inp: Any) -> Dict[str, Any]:
    if dataclasses.is_dataclass(inp) and not isinstance(inp, type):
        return dataclasses.asdict(inp)
    if isinstance(inp, dict):
        return dict(inp)
    return {}


def _fmt_brl(val: Any) -> str:
    try:
        v = float(val or 0.0)
    except (TypeError, ValueError):
        v = 0.0
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _resolver_polo_basa(municipio: str) -> Dict[str, str]:
    mun = (municipio or "Palmas").strip()
    if mun in _POLOS_BASA_TO:
        return _POLOS_BASA_TO[mun]
    low = mun.lower()
    for nome_polo, info in _POLOS_BASA_TO.items():
        if nome_polo.lower() in low or low in info["abrangencia"].lower():
            return info
    # Heurística regional por municípios conhecidos do TO
    if any(k in low for k in ("araguatins", "augustin", "xambio", "wanderl", "babacul")):
        return _POLOS_BASA_TO["Araguaína"]
    if any(k in low for k in ("formoso", "alvorada", "peixe", "duer", "figueir", "cariri")):
        return _POLOS_BASA_TO["Gurupi"]
    if any(k in low for k in ("lagoa da confus", "cristal", "pium", "divin", "barrol")):
        return _POLOS_BASA_TO["Paraíso do Tocantins"]
    if any(k in low for k in ("taguatinga", "arraias", "natividade", "almas", "aurora")):
        return _POLOS_BASA_TO["Dianópolis"]
    if any(k in low for k in ("pedro afonso", "miranorte", "miracema", "colmeia")):
        return _POLOS_BASA_TO["Guaraí"]
    return _POLOS_BASA_TO["Palmas"]


def avaliar_conformidade_trabalhista_e_plano(
    inp: Any,
    kpis: Dict[str, Any],
    proc: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Audita o plano de negócios sob a ótica trabalhista, previdenciária e
    operacional, propondo revisões preventivas antes do protocolo na agência."""
    d = _as_dict(inp)
    quadro = d.get("quadro_pessoal") or []
    folha_mod = float(d.get("folha_direta_anual_rs") or 0.0)
    folha_moi = float(d.get("folha_indireta_anual_rs") or 0.0)
    pro_labore = float(d.get("pro_labore_anual_rs") or (float(d.get("pro_labore_mensal_total_rs") or 0.0) * 12.0))
    encargos_pct = float(d.get("encargos_sociais_pct") or 0.0)
    regime = str(d.get("regime_tributario") or "legado").lower()

    # Quantidade de postos formais diretos (MOD + MOI)
    if quadro:
        empregos_diretos = sum(int(item.get("quantidade") or 0) for item in quadro if isinstance(item, dict))
    else:
        # Estimativa honesta baseada no piso médio regional (~R$ 24.000/ano por posto)
        folha_base = folha_mod + folha_moi
        empregos_diretos = max(1, int(round(folha_base / 24000.0))) if folha_base > 0 else 1

    # Multiplicador da Tabela Inicial (Plano Estratégico do Tocantins 1993 ASPLAN, pág. 42/46):
    # a agroindustrialização e verticalização produtiva elevam em +70% a oferta de empregos.
    setor = str(d.get("setor") or "INDUSTRIA").upper()
    fator_indireto = 0.70 if setor in ("INDUSTRIA", "AGROPECUARIA") else 0.45
    empregos_indiretos_estimados = max(1, int(round(empregos_diretos * fator_indireto)))
    empregos_totais_ciclo = empregos_diretos + empregos_indiretos_estimados

    usos_total = float(
        ((kpis.get("usos_e_fontes") or {}).get("usos_total_rs"))
        or ((kpis.get("investimento_total_rs")) or 0.0)
    )
    investimento_por_emprego_rs = round(usos_total / max(1, empregos_diretos), 2)

    # Verifica status documental das certidões trabalhistas no projeto/processo
    proj_docs = ((proc or {}).get("projeto") or {}).get("documentacao_status") or {}
    anexos_proc = (proc or {}).get("anexos") or []
    anexos_doc_ids = {str(a.get("doc_id") or "").lower() for a in anexos_proc}

    def _status_obrigacao(keywords: tuple[str, ...]) -> str:
        for k, v in proj_docs.items():
            if any(kw in k.lower() for kw in keywords):
                st = (v or {}).get("status") if isinstance(v, dict) else str(v)
                if st in ("pronto", "dispensado"):
                    return "verificado"
        if any(any(kw in doc_id for kw in keywords) for doc_id in anexos_doc_ids):
            return "verificado"
        return "pendente_emissao"

    socio_decl = d.get("socioambiental") if isinstance(d.get("socioambiental"), dict) else {}
    sem_lista_suja = socio_decl.get("sem_trabalho_escravo") is True

    obrigacoes_trabalhistas = [
        {
            "codigo": "CNDT_TST",
            "titulo": "Certidão Negativa de Débitos Trabalhistas (CNDT)",
            "base_legal": "Lei nº 12.440/2011 (CLT, art. 642-A)",
            "orgao": "Tribunal Superior do Trabalho (TST)",
            "status": _status_obrigacao(("cndt", "trabalhist")),
            "url_emissao": "https://cndt-certidao.tst.jus.br/",
            "orientacao_pratica": "Emitir gratuitamente com o CNPJ do proponente e dos sócios PJ; qualquer execução trabalhista não garantida trava a contratação bancária.",
        },
        {
            "codigo": "CRF_FGTS",
            "titulo": "Certidão de Regularidade do FGTS (CRF)",
            "base_legal": "Lei nº 8.036/1990, art. 27 (obrigatória para crédito em IF oficial)",
            "orgao": "Caixa Econômica Federal",
            "status": _status_obrigacao(("fgts", "crf")),
            "url_emissao": "https://consulta-crf.caixa.gov.br/",
            "orientacao_pratica": "Conferir se a GFIP/DCTFWeb e o FGTS Digital estão em dia. Empresas sem empregados ativos devem apresentar declaração formal de inexistência de vínculo.",
        },
        {
            "codigo": "CND_RFB_INSS",
            "titulo": "Certidão Conjunta RFB/PGFN (Inclui Contribuições Sociais / INSS)",
            "base_legal": "Lei nº 9.012/1995; IN RFB nº 2.063/2021",
            "orgao": "Receita Federal do Brasil / PGFN",
            "status": _status_obrigacao(("federais", "rfb", "inss", "pgfn")),
            "url_emissao": "https://solucoes.receita.fazenda.gov.br/Servicos/certidaointernet/PJ/Emitir",
            "orientacao_pratica": "Comprova regularidade previdenciária patronal e retenções do eSocial/DCTFWeb.",
        },
        {
            "codigo": "QUADRO_PESSOAL_ENCARGOS",
            "titulo": "Dimensionamento da Folha (MOD/MOI), Encargos Sociais e Provisões (13º + Férias)",
            "base_legal": "CLT (Decreto-Lei nº 5.452/1943); Lei Complementar nº 123/2006",
            "orgao": "Contabilidade / eSocial",
            "status": "verificado" if (folha_mod + folha_moi > 0 and 0.20 <= encargos_pct <= 0.85) else "requer_revisao",
            "url_emissao": "https://www.gov.br/esocial/",
            "orientacao_pratica": (
                f"Folha anual projetada de {_fmt_brl(folha_mod + folha_moi)} "
                f"com alíquota de encargos de {encargos_pct * 100:.1f}% "
                f"({empregos_diretos} posto(s) direto(s))."
            ),
        },
        {
            "codigo": "SST_E_TRABALHO_DIGNO",
            "titulo": "Saúde e Segurança do Trabalho (PGR/PCMSO/NR-31) e Lista Suja MTE",
            "base_legal": "Resolução CMN nº 4.327/2014 (PRSA BASA Ambiental); Portaria MTE NR-01/NR-31",
            "orgao": "Ministério do Trabalho e Emprego (MTE)",
            "status": "verificado" if sem_lista_suja else "pendente_declaracao",
            "url_emissao": "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/inspecao-do-trabalho",
            "orientacao_pratica": "Impedimento absoluto de crédito constitucional em caso de inclusão no Cadastro de Empregadores do MTE (trabalho análogo ao escravo).",
        },
    ]

    pontos_revisao_plano: List[Dict[str, str]] = []
    if not quadro:
        pontos_revisao_plano.append({
            "eixo": "Quadro de Pessoal Nominal (MOD/MOI)",
            "diagnostico": "O projeto utiliza valores agregados de folha anual sem discriminar os cargos individuais em `quadro_pessoal`.",
            "acao_recomendada": "Detalhar cargos (ex.: Operador de Produção, Auxiliar, Administrativo), quantidade de vagas e salário base mensal no Passo 3 da Trilha antes do protocolo definitivo no BASA/SUDECO.",
            "impacto_agencia": "Evita diligência do analista bancário sobre memória de cálculo da mão de obra.",
        })
    if regime == "simples_nacional" and encargos_pct > 0.55:
        pontos_revisao_plano.append({
            "eixo": "Otimização Trabalhista / Previdenciária no Simples Nacional",
            "diagnostico": f"Encargos sociais informados em {encargos_pct * 100:.1f}%, patamar típico de Lucro Real/Presumido (com INSS Patronal 20% + RAT + Sistema S).",
            "acao_recomendada": "No Simples Nacional (Anexos I, II e III), a CPP (INSS Patronal) já integra o DAS; os encargos diretos sobre a folha (FGTS 8% + provisão de 13º e Férias + 1/3) situam-se em torno de 35% a 42%, aumentando a geração de caixa (CFADS/ICSD).",
            "impacto_agencia": "Melhora o índice de cobertura do serviço da dívida (ICSD) sem subestimar direitos trabalhistas.",
        })
    elif regime in ("lucro_presumido", "lucro_real") and encargos_pct < 0.45:
        pontos_revisao_plano.append({
            "eixo": "Alerta de Subdimensionamento de Encargos Patronais",
            "diagnostico": f"Regime {regime} com alíquota de encargos de apenas {encargos_pct * 100:.1f}%.",
            "acao_recomendada": "Revisar a alíquota para contemplar INSS Patronal (20%), RAT/FAP, Terceiros (Sistema S), FGTS (8%), 13º e Férias (~55% a 68%), evitando glosa técnica do comitê de crédito.",
            "impacto_agencia": "Prevenção de recusa por subestimativa de custos operacionais fixos/variáveis.",
        })
    if pro_labore <= 0:
        pontos_revisao_plano.append({
            "eixo": "Formalização de Pró-Labore Societário",
            "diagnostico": "Pró-labore anual zerado nas premissas do plano.",
            "acao_recomendada": "Registrar a retirada formal dos sócios-administradores (ao menos 1 salário mínimo mensal) para consistência com a GPS/DCTFWeb e análise de capacidade gerencial (5 Cs do Crédito).",
            "impacto_agencia": "Demonstra separação contábil entre caixa da empresa e sustento familiar dos sócios.",
        })
    if not pontos_revisao_plano:
        pontos_revisao_plano.append({
            "eixo": "Consistência Trabalhista e Operacional Verificada",
            "diagnostico": "Quadro de pessoal, encargos sociais e pró-labore estão parametrizados dentro das faixas técnicas aceitas pelos agentes financeiros.",
            "acao_recomendada": "Manter as certidões CNDT, CRF-FGTS e CND RFB/INSS atualizadas na pasta 01_CADASTRO do dossiê.",
            "impacto_agencia": "Apto para validação imediata na agência competente.",
        })

    sensibilidade_solvencia = simular_sensibilidade_solvencia_estresse(inp, kpis)
    if not sensibilidade_solvencia.get("resiliente_todos_choques", True):
        piso_sens = float(sensibilidade_solvencia.get("piso_dscr_politica") or 1.30)
        pontos_revisao_plano.append({
            "eixo": f"Alerta de Estresse de Solvência (ICSD < {piso_sens:.2f}x sob Choque)",
            "diagnostico": sensibilidade_solvencia.get("diagnostico_comite", ""),
            "acao_recomendada": f"Avaliar alongamento de carência/prazo ou reforço de capital de giro próprio para preservar ICSD >= {piso_sens:.2f}x mesmo sob queda de 10% na receita ou alta de 10% na matéria-prima.",
            "impacto_agencia": "Antecipa questionamento da análise de risco de crédito do BASA/BNDES.",
        })

    return {
        "empregos_diretos_formais": empregos_diretos,
        "empregos_indiretos_estimados_to1993": empregos_indiretos_estimados,
        "empregos_totais_no_ciclo": empregos_totais_ciclo,
        "folha_anual_total_rs": round(folha_mod + folha_moi + pro_labore, 2),
        "encargos_sociais_pct": round(encargos_pct * 100, 2),
        "investimento_por_emprego_direto_rs": investimento_por_emprego_rs,
        "obrigacoes_trabalhistas": obrigacoes_trabalhistas,
        "pontos_revisao_plano": pontos_revisao_plano,
        "simulacao_otimizacao_trabalhista": simular_otimizacao_trabalhista(inp, kpis),
        "sensibilidade_solvencia_estresse": sensibilidade_solvencia,
        "pronto_conformidade_trabalhista": all(
            o["status"] == "verificado" for o in obrigacoes_trabalhistas[:3]
        ),
    }


def simular_sensibilidade_solvencia_estresse(inp: Any, kpis: Dict[str, Any]) -> Dict[str, Any]:
    """Avalia a resiliência do ICSD-CFADS mínimo e da Folga de Caixa Tolerável
    de Bodmer sob choques adversos padronizados pelo comitê bancário:
      1) Queda de 10% no preço de venda (`receita_-10pct`);
      2) Alta de 10% no custo da matéria-prima (`mp_+10pct`).
    """
    from .engine import FinancialViabilityDAG, MinimumViableProjectInputs

    solv_base = kpis.get("solvencia_bancaria") or {}
    pol_base = solv_base.get("politica") or {}
    piso_politica = float(pol_base.get("piso_dscr") or pol_base.get("piso_dscr_aplicado") or 1.30)
    dscr_base = float(
        (solv_base.get("politica") or {}).get("dscr_minimo_observado")
        or solv_base.get("icsd_minimo_operacional")
        or 0.0
    )
    folga_base = round(max(0.0, (dscr_base - 1.0) / dscr_base) * 100.0, 2) if dscr_base > 1.0 else 0.0

    if isinstance(inp, MinimumViableProjectInputs):
        base_inp = dataclasses.replace(inp, itens_investimento=[], quadro_pessoal=[])
    else:
        d_raw = _as_dict(inp)
        campos_validos = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
        filtrados = {k: v for k, v in d_raw.items() if k in campos_validos and k not in ("itens_investimento", "quadro_pessoal")}
        try:
            base_inp = MinimumViableProjectInputs(**filtrados)
        except Exception:
            base_inp = MinimumViableProjectInputs()

    choques_spec = {
        "receita_-10pct": (
            "Queda de 10% no Preço de Venda (Receita -10%)",
            dataclasses.replace(base_inp, preco_venda_principal_kg=base_inp.preco_venda_principal_kg * 0.90),
        ),
        "mp_+10pct": (
            "Alta de 10% no Custo da Matéria-Prima (+10%)",
            dataclasses.replace(base_inp, preco_materia_prima_kg=base_inp.preco_materia_prima_kg * 1.10),
        ),
    }

    cenarios_out: Dict[str, Any] = {}
    resiliente_todos = True
    for chave, (rotulo, inp_choque) in choques_spec.items():
        try:
            res_c = FinancialViabilityDAG(inp_choque).evaluate(include_stress=False)
            solv_c = res_c.get("solvencia_bancaria") or {}
            ind_c = res_c.get("indicadores_viabilidade") or {}
            dscr_c = float(
                (solv_c.get("politica") or {}).get("dscr_minimo_observado")
                or solv_c.get("icsd_minimo_operacional")
                or 0.0
            )
            folga_c = round(max(0.0, (dscr_c - 1.0) / dscr_c) * 100.0, 2) if dscr_c > 1.0 else 0.0
            vpl_c = float(ind_c.get("vpl_liquido_12aa_rs") or 0.0)
            atende_piso = dscr_c >= piso_politica and vpl_c > 0
            if not atende_piso:
                resiliente_todos = False
            cenarios_out[chave] = {
                "rotulo": rotulo,
                "dscr_min": round(dscr_c, 2),
                "folga_bodmer_pct": folga_c,
                "vpl_liquido_rs": round(vpl_c, 2),
                "atende_piso_bancario": atende_piso,
            }
        except Exception:
            resiliente_todos = False
            cenarios_out[chave] = {
                "rotulo": rotulo,
                "dscr_min": 0.0,
                "folga_bodmer_pct": 0.0,
                "vpl_liquido_rs": 0.0,
                "atende_piso_bancario": False,
            }

    r10 = cenarios_out.get("receita_-10pct", {})
    mp10 = cenarios_out.get("mp_+10pct", {})
    diagnostico = (
        f"Base: DSCR mín. {dscr_base:.2f}x (Folga Bodmer {folga_base:.1f}%) | "
        f"Receita -10%: DSCR {r10.get('dscr_min', 0.0):.2f}x (Folga {r10.get('folga_bodmer_pct', 0.0):.1f}%) | "
        f"Matéria-Prima +10%: DSCR {mp10.get('dscr_min', 0.0):.2f}x (Folga {mp10.get('folga_bodmer_pct', 0.0):.1f}%)."
    )

    return {
        "piso_dscr_politica": round(piso_politica, 2),
        "base": {
            "dscr_min": round(dscr_base, 2),
            "folga_bodmer_pct": folga_base,
        },
        "cenarios": cenarios_out,
        "resiliente_todos_choques": resiliente_todos,
        "diagnostico_comite": diagnostico,
    }


def simular_otimizacao_trabalhista(inp: Any, kpis: Dict[str, Any]) -> Dict[str, Any]:
    """Calcula a memória analítica das provisões trabalhistas obrigatórias
    (FGTS 8%, Férias + 1/3 = 11,11%, 13º Salário = 8,33%, INSS/RAT/Terceiros)
    e simula a economia legal anual de caixa no enquadramento correto."""
    d = _as_dict(inp)
    folha_mod = float(d.get("folha_direta_anual_rs") or 0.0)
    folha_moi = float(d.get("folha_indireta_anual_rs") or 0.0)
    folha_base = folha_mod + folha_moi
    encargos_informados_pct = float(d.get("encargos_sociais_pct") or 0.0)
    regime = str(d.get("regime_tributario") or "legado").lower()

    # Decomposição técnica das provisões trabalhistas obrigatórias (CLT)
    provisao_fgts_pct = 0.08
    provisao_ferias_terco_pct = 1.0 / 9.0       # ~11,11%
    provisao_decimo_terceiro_pct = 1.0 / 12.0   # ~8,33%
    fgts_sobre_provisoes_pct = 0.08 * (provisao_ferias_terco_pct + provisao_decimo_terceiro_pct)  # ~1,56%
    piso_clt_direto_pct = (
        provisao_fgts_pct
        + provisao_ferias_terco_pct
        + provisao_decimo_terceiro_pct
        + fgts_sobre_provisoes_pct
    )  # ~29,00%

    if regime == "simples_nacional":
        inss_patronal_rat_terceiros_pct = 0.08  # reserva técnica de rescisão/benefícios (CPP já está no DAS)
        aliquota_tecnica_recomendada_pct = round(piso_clt_direto_pct + inss_patronal_rat_terceiros_pct, 4)  # ~37%
    else:
        inss_patronal_rat_terceiros_pct = 0.288  # INSS 20% + RAT 3% + Sistema S 5,8%
        aliquota_tecnica_recomendada_pct = round(piso_clt_direto_pct + inss_patronal_rat_terceiros_pct, 4)  # ~57,8%

    custo_encargos_atual_rs = round(folha_base * encargos_informados_pct, 2)
    custo_encargos_recomendado_rs = round(folha_base * aliquota_tecnica_recomendada_pct, 2)
    diferenca_anual_caixa_rs = round(custo_encargos_atual_rs - custo_encargos_recomendado_rs, 2)

    return {
        "regime_avaliado": regime,
        "folha_base_mod_moi_anual_rs": round(folha_base, 2),
        "decomposicao_provisoes_clt": {
            "fgts_mensal_pct": 8.0,
            "ferias_mais_um_terco_pct": 11.11,
            "decimo_terceiro_salario_pct": 8.33,
            "fgts_sobre_13_e_ferias_pct": 1.56,
            "inss_patronal_rat_terceiros_pct": round(inss_patronal_rat_terceiros_pct * 100, 2),
            "aliquota_tecnica_recomendada_pct": round(aliquota_tecnica_recomendada_pct * 100, 2),
        },
        "custo_encargos_declarado_anual_rs": custo_encargos_atual_rs,
        "custo_encargos_tecnico_recomendado_anual_rs": custo_encargos_recomendado_rs,
        "economia_ou_ajuste_anual_caixa_rs": diferenca_anual_caixa_rs,
        "checklist_prevencao_passivo_trabalhista": [
            "Envio mensal dos eventos periódicos S-1200 e S-1210 no eSocial + DCTFWeb até o dia 15",
            "Recolhimento unificado do FGTS Digital até o dia 20 de cada mês (gera CRF/Caixa automático)",
            "Elaboração e manutenção do PGR (Programa de Gerenciamento de Riscos) e PCMSO (NR-01 / NR-07 / NR-31)",
            "Recibo formal de entrega de EPIs (NR-06) e registro de treinamento operacional dos trabalhadores",
            "Conta de reserva mensal em capital de giro para provisão de 13º salário e férias + 1/3 (19,44% da folha)",
        ],
    }


def _coerce_mvps_inputs(inp: Any) -> Any:
    """Converte dict ou dataclass em MinimumViableProjectInputs para chamadas tipadas."""
    from .engine import MinimumViableProjectInputs

    if isinstance(inp, MinimumViableProjectInputs):
        return inp
    d_raw = _as_dict(inp)
    campos_validos = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
    filtrados = {
        k: v
        for k, v in d_raw.items()
        if k in campos_validos and k not in ("itens_investimento", "quadro_pessoal")
    }
    try:
        return MinimumViableProjectInputs(**filtrados)
    except Exception:
        return MinimumViableProjectInputs()


def avaliar_enquadramento_incentivos_estaduais_to(
    inp: Any,
    kpis: Dict[str, Any],
) -> Dict[str, Any]:
    """Integra `regional_policies.evaluate_regional_policy_benefits(inp, kpis)` ao
    pacote de Despacho de Agências, detalhando elegibilidade nas 7 leis estaduais
    de ICMS do Tocantins (SICS-TO — com PROSPERAR Lei nº 1.355/2002 restrito a
    Turismo e PROINDÚSTRIA Lei nº 1.385/2003 para Indústria), FINAM/SUDAM
    (Lei Federal nº 9.532/1997, guarda Lucro Real), tipologia PNDR, TARE-TO e
    alerta de transição ICMS → IBS (2029–2032)."""
    from src import regional_policies

    d = _as_dict(inp)
    uf = str(d.get("uf") or "TO").strip().upper()
    mvps_inp = _coerce_mvps_inputs(inp)

    reg = regional_policies.evaluate_regional_policy_benefits(mvps_inp, kpis)
    inc_to = reg.get("incentivos_estaduais_to") or {}
    finam = reg.get("incentivo_federal_finam_sudam") or regional_policies.evaluate_finam_sudam_incentive(mvps_inp)
    alerta_ibs = inc_to.get("alerta_transicao_ibs_2029_2032") or dict(regional_policies.ALERTA_TRANSICAO_IBS_2029_2032)

    leis_aplicaveis = list(inc_to.get("leis_aplicaveis") or [])
    programas = list(inc_to.get("programas_elegiveis") or [])

    elegivel_estadual = bool(inc_to.get("elegivel")) and uf == "TO"
    elegivel_proindustria = bool(inc_to.get("elegivel_proindustria")) and uf == "TO"
    elegivel_prosperar = bool(inc_to.get("elegivel_prosperar")) and uf == "TO"

    aliq_nominal_pct = float(inc_to.get("aliquota_icms_nominal_pct") or 17.0)
    aliq_prosperar_pct = inc_to.get("aliquota_efetiva_com_prosperar_pct")
    aliq_proindustria_pct = inc_to.get("aliquota_efetiva_com_proindustria_pct")
    aliq_efetiva_recomendada_pct = float(
        inc_to.get("aliquota_efetiva_recomendada_pct")
        if inc_to.get("aliquota_efetiva_recomendada_pct") is not None
        else aliq_nominal_pct
    )

    proj_anual = kpis.get("projecao_anual") or {}
    receitas_rob = proj_anual.get("rob_rs") or []
    if receitas_rob and isinstance(receitas_rob, list):
        receita_anual_base_rs = float(receitas_rob[0] or 0.0)
    else:
        receita_anual_base_rs = (
            float(getattr(mvps_inp, "capacidade_instalada_anual_kg", 0.0) or 0.0)
            * float(getattr(mvps_inp, "preco_venda_principal_kg", 0.0) or 0.0)
        )

    redutor_icms_pct = max(0.0, aliq_nominal_pct - aliq_efetiva_recomendada_pct) / 100.0
    economia_icms_anual_estimada_rs = (
        round(receita_anual_base_rs * redutor_icms_pct, 2) if elegivel_estadual else 0.0
    )

    if elegivel_estadual and inc_to.get("programa_principal") and inc_to.get("lei_principal"):
        programa_recomendado = f"{inc_to['programa_principal']} ({inc_to['lei_principal']})"
    else:
        programa_recomendado = "Nenhum incentivo estadual de ICMS aplicável ao setor/CNAE/UF"

    return {
        "municipio": reg.get("municipio") or d.get("municipio") or "Palmas",
        "uf": uf,
        "microrregiao": reg.get("microrregiao") or "Central",
        "tipologia_pndr": reg.get("tipologia_pndr") or "Média Renda",
        "vocacao_predominante": reg.get("vocacao_predominante") or "Agropecuária e Indústria",
        "elegivel_incentivo_estadual": elegivel_estadual,
        "elegivel_proindustria": elegivel_proindustria,
        "base_legal_proindustria": (
            "Lei Estadual nº 1.385/2003 (PROINDÚSTRIA — Isenções de ICMS sobre insumos/ativo fixo/energia/importação "
            "e crédito fiscal presumido de 75% sobre o ICMS apurado + 100% no transporte interestadual)"
        ),
        "elegivel_prosperar": elegivel_prosperar,
        "base_legal_prosperar": (
            "Lei Estadual nº 1.355/2002 (PROSPERAR — Programa Estadual de Incentivo à Indústria do Turismo; "
            "restrito exclusivamente a empreendimentos turísticos no Tocantins)"
        ),
        "instrumento_contratual": "TARE-TO — Termo de Acordo de Regime Especial (SICS-TO / CDE-TO / SEFAZ-TO)",
        "programa_recomendado": programa_recomendado,
        "programas_elegiveis": programas,
        "leis_aplicaveis": leis_aplicaveis,
        "aliquota_icms_nominal_pct": aliq_nominal_pct,
        "aliquota_efetiva_com_prosperar_pct": aliq_prosperar_pct,
        "aliquota_efetiva_com_proindustria_pct": aliq_proindustria_pct,
        "aliquota_efetiva_recomendada_pct": round(aliq_efetiva_recomendada_pct, 2),
        "economia_icms_anual_estimada_rs": economia_icms_anual_estimada_rs,
        "beneficio_estimado": inc_to.get("beneficio_estimado") or "",
        "incentivo_federal_finam_sudam": finam,
        "alerta_transicao_ibs_2029_2032": alerta_ibs,
        "diretrizes_fno_basa": reg.get("diretrizes_fno_basa") or {},
        "score_tocantins_2045": reg.get("score_tocantins_2045") or {},
        "parecer_socioeconomico_formal": reg.get("parecer_socioeconomico_formal") or "",
    }


def resolver_piso_garantia_por_linha(
    programa_fomento: str = "FNO",
    finalidade_operacao: str = "INVESTIMENTO",
    financiamento_base_rs: float = 0.0,
    garantias_hipoteca_liquidas_rs: float = 0.0,
    responsabilidades_em_ser_basa_rs: float = 0.0,
    modalidade_garantia_pronaf: str = "PADRAO",
    inadimplencia_municipio_pct: float = 0.0,
    on_date: Any = None,
    rules_dir: Any = None,
) -> Dict[str, Any]:
    """Determina os pisos normativos oficiais BASA de cobertura de garantias
    conforme linha/modalidade (MOTOR-OFICIAL-BASA.md §6.2; conhecimento/05 §2.1):

    - **FNO Geral** (`PRINCIP!D841:E841` / `FCR.xlsm::PRINCIP!DF24`): **130%**;
    - **FNO Custeio com Hipoteca** (`PRINCIP!E842`): **100%** quando a hipoteca
      cobre integralmente o financiamento (`hipoteca >= financiamento_base`),
      caso contrário **130%**;
    - **Outras Fontes Não-FNO** (`FCR.xlsm::PRINCIP!DF24`): **167%**;
    - **PRONAF** (`pronaf_vba.txt::M_CalculoGarantia.bas` L33306–L33385;
      `1-AmazoniaRural.xlsm::PRINCIP!D839`):
        - `<= R$ 30.000,00` (soma operação + em ser) ou dispensa: **0%**;
        - Alienação fiduciária (NP 423 item 2.17.2-c): **100%**;
        - `R$ 30.000,01` a `R$ 60.000,00`: **50%**;
        - `> R$ 60.000,00`: **65%** (ou **100%** se inadimplência municipal `>= 8%`).

    FILA-GARANT-01: os pisos/limiares são resolvidos no ruleset versionado
    ``fno.garantia_pisos_comprometimento_basa`` (vigente → valor da regra;
    indisponível/expirada → baseline ``legal.py``; adulterado → fail-closed).
    """
    prog = (programa_fomento or "FNO").strip().upper()
    fin_op = (finalidade_operacao or "INVESTIMENTO").strip().upper()
    mod_pronaf = (modalidade_garantia_pronaf or "PADRAO").strip().upper()
    v_base = max(0.0, float(financiamento_base_rs or 0.0))
    v_hip = max(0.0, float(garantias_hipoteca_liquidas_rs or 0.0))
    v_em_ser = max(0.0, float(responsabilidades_em_ser_basa_rs or 0.0))
    inad_pct = max(0.0, float(inadimplencia_municipio_pct or 0.0))

    _p = _rules_fno.parametro_num
    limiar_f1 = _p(_RULE_GARANTIA_PISOS, "parametros.pronaf_faixas.limiar_faixa1_rs",
                   _LIMIAR_PRONAF_FAIXA1_RS, on_date=on_date, rules_dir=rules_dir)
    limiar_f2 = _p(_RULE_GARANTIA_PISOS, "parametros.pronaf_faixas.limiar_faixa2_rs",
                   _LIMIAR_PRONAF_FAIXA2_RS, on_date=on_date, rules_dir=rules_dir)
    piso_f2 = _p(_RULE_GARANTIA_PISOS, "parametros.pronaf_faixas.piso_faixa2_pct",
                 50.0, on_date=on_date, rules_dir=rules_dir)
    piso_f3 = _p(_RULE_GARANTIA_PISOS, "parametros.pronaf_faixas.piso_faixa3_pct",
                 65.0, on_date=on_date, rules_dir=rules_dir)
    piso_100 = _p(_RULE_GARANTIA_PISOS, "parametros.pronaf_faixas.piso_alienacao_ou_inadimplencia_pct",
                  100.0, on_date=on_date, rules_dir=rules_dir)
    limiar_inad = _p(_RULE_GARANTIA_PISOS, "parametros.pronaf_faixas.limiar_inadimplencia_municipio_pct",
                     _LIMIAR_INADIMP_MUNICIPIO_PRONAF_PCT, on_date=on_date, rules_dir=rules_dir)
    piso_cust = _p(_RULE_GARANTIA_PISOS, "parametros.piso_cobertura_garantia.custeio_hipoteca_integral_pct",
                   _PISO_COBERTURA_CUSTEIO_HIPOTECA_PCT, on_date=on_date, rules_dir=rules_dir)
    piso_fno = _p(_RULE_GARANTIA_PISOS, "parametros.piso_cobertura_garantia.fno_geral_pct",
                  _PISO_COBERTURA_GARANTIAS_FNO_PCT, on_date=on_date, rules_dir=rules_dir)
    piso_outras = _p(_RULE_GARANTIA_PISOS, "parametros.piso_cobertura_garantia.outras_fontes_nao_fno_pct",
                     _PISO_COBERTURA_OUTRAS_FONTES_PCT, on_date=on_date, rules_dir=rules_dir)

    if "PRONAF" in prog:
        valor_total_pronaf = round(v_base + v_em_ser, 2)
        if mod_pronaf == "DISPENSADO":
            return {
                "piso_inicial_pct": 0.0,
                "piso_final_pct": 0.0,
                "regra_codigo": "PRONAF_DISPENSADO_0PCT",
                "modalidade_linha": "PRONAF",
                "valor_referencia_pronaf_rs": valor_total_pronaf,
                "base_normativa": "pronaf_vba.txt::M_CalculoGarantia.bas (ExigeGarant_FV=FALSE)",
                "descricao": "PRONAF com dispensa normativa de garantia real (0%).",
            }
        if valor_total_pronaf <= limiar_f1:
            return {
                "piso_inicial_pct": 0.0,
                "piso_final_pct": 0.0,
                "regra_codigo": "PRONAF_ATE_30K_0PCT",
                "modalidade_linha": "PRONAF",
                "valor_referencia_pronaf_rs": valor_total_pronaf,
                "base_normativa": "pronaf_vba.txt::M_CalculoGarantia.bas (<= R$ 30.000,00)",
                "descricao": (
                    f"PRONAF até {_fmt_brl(limiar_f1)} (operação + saldo em ser): "
                    "piso 0% (dispensa garantia real)."
                ),
            }
        if mod_pronaf == "ALIENACAO_FIDUCIARIA":
            return {
                "piso_inicial_pct": piso_100,
                "piso_final_pct": piso_100,
                "regra_codigo": "PRONAF_ALIENACAO_FIDUCIARIA_100PCT",
                "modalidade_linha": "PRONAF",
                "valor_referencia_pronaf_rs": valor_total_pronaf,
                "base_normativa": "NP 423 item 2.17.2-c / pronaf_vba.txt::M_CalculoGarantia.bas",
                "descricao": (
                    f"PRONAF com garantia por alienação fiduciária: piso normativo de {piso_100:.0f}%."
                ),
            }
        if valor_total_pronaf <= limiar_f2:
            return {
                "piso_inicial_pct": piso_f2,
                "piso_final_pct": piso_f2,
                "regra_codigo": "PRONAF_30K_A_60K_50PCT",
                "modalidade_linha": "PRONAF",
                "valor_referencia_pronaf_rs": valor_total_pronaf,
                "base_normativa": "pronaf_vba.txt::M_CalculoGarantia.bas (R$ 30.000,01 a R$ 60.000,00)",
                "descricao": (
                    f"PRONAF entre {_fmt_brl(limiar_f1)} e {_fmt_brl(limiar_f2)} "
                    f"(operação + saldo em ser): piso {piso_f2:.0f}%."
                ),
            }
        if inad_pct >= limiar_inad:
            return {
                "piso_inicial_pct": piso_100,
                "piso_final_pct": piso_100,
                "regra_codigo": "PRONAF_ACIMA_60K_INADIMP_8PCT_100PCT",
                "modalidade_linha": "PRONAF",
                "valor_referencia_pronaf_rs": valor_total_pronaf,
                "base_normativa": "1-AmazoniaRural.xlsm::PRINCIP!D839 (inadimplência municipal >= 8%)",
                "descricao": (
                    f"PRONAF acima de {_fmt_brl(limiar_f2)} em município com inadimplência "
                    f"{inad_pct:.1f}% (>= {limiar_inad:.0f}%): piso elevado de {piso_f3:.0f}% para {piso_100:.0f}%."
                ),
            }
        return {
            "piso_inicial_pct": piso_f3,
            "piso_final_pct": piso_f3,
            "regra_codigo": "PRONAF_ACIMA_60K_65PCT",
            "modalidade_linha": "PRONAF",
            "valor_referencia_pronaf_rs": valor_total_pronaf,
            "base_normativa": "pronaf_vba.txt::M_CalculoGarantia.bas (> R$ 60.000,00)",
            "descricao": (
                f"PRONAF acima de {_fmt_brl(limiar_f2)} (inadimplência municipal "
                f"< {limiar_inad:.0f}%): piso {piso_f3:.0f}%."
            ),
        }

    if "FNO" in prog or not prog:
        if fin_op == "CUSTEIO" and v_base > 0.0 and v_hip >= v_base:
            return {
                "piso_inicial_pct": piso_cust,
                "piso_final_pct": piso_cust,
                "regra_codigo": "FNO_CUSTEIO_HIPOTECA_100PCT",
                "modalidade_linha": "FNO_CUSTEIO",
                "base_normativa": "1-AmazoniaRural.xlsm::PRINCIP!E842 (Custeio FNO com hipoteca integral)",
                "descricao": (
                    f"Custeio FNO com hipoteca cobrindo integralmente o principal: "
                    f"piso reduzido para {piso_cust:.0f}%."
                ),
            }
        return {
            "piso_inicial_pct": piso_fno,
            "piso_final_pct": piso_fno,
            "regra_codigo": "FNO_GERAL_130PCT",
            "modalidade_linha": "FNO",
            "base_normativa": "1-AmazoniaRural.xlsm::PRINCIP!D841:E841 / FCR.xlsm::PRINCIP!DF24 / Check_up #10-#11",
            "descricao": (
                f"FNO (Empresarial/Rural): piso normativo de {piso_fno:.0f}% "
                "nas relações Inicial e Final."
            ),
        }

    return {
        "piso_inicial_pct": piso_outras,
        "piso_final_pct": piso_outras,
        "regra_codigo": "OUTRAS_FONTES_NAO_FNO_167PCT",
        "modalidade_linha": prog,
        "base_normativa": "FCR.xlsm::PRINCIP!DF24 (IF(Rec=1, DF23*1.3, DF23*1.67))",
        "descricao": (
            f"Outras fontes não-FNO ({prog}): piso normativo de {piso_outras:.0f}% "
            f"({f'{piso_outras / 100.0:.2f}'.replace('.', ',')}×) nas relações Inicial e Final."
        ),
    }


def classificar_avaliacao_garantia_imovel(
    valor_avaliado_rs: float,
    imovel_rural: bool = True,
    tipo_avaliacao_apresentada: Optional[str] = None,
    descricao: str = "",
    on_date: Any = None,
    rules_dir: Any = None,
) -> Dict[str, Any]:
    """Classifica o instrumento técnico de avaliação exigido pela escada oficial BASA
    (`conhecimento/04 §5` — ROV / Cartilha COFIV 2017 p. 26 / ABNT NBR 14.653):

    1. **Até R$ 500.000,00 (Imóvel Rural)**: aceita **ROV** (Relatório de Opinião de Valor
       assinado por profissional com CREA + 9 blocos + visto do comitê da agência);
    2. **Acima de R$ 500.000,00** (ou imóvel urbano): bloqueio explícito do ROV
       (`=IF(W55>500000,"Acima de R$ 500.000,00 a avaliação deve ser feita através de Laudo de Avaliação","")`)
       → obrigatório **Laudo de Avaliação ABNT NBR 14.653 + ART quitada**;
    3. **Acima de R$ 1.000.000,00**: Laudo NBR 14.653 + ART **+ validação obrigatória
       pelo corpo técnico-científico do BASA**.

    FILA-GARANT-01: limiares da escada resolvidos no ruleset versionado
    ``fno.garantia_pisos_comprometimento_basa`` (``escada_avaliacao_garantia``).
    """
    valor = round(max(0.0, float(valor_avaliado_rs or 0.0)), 2)
    apresentada_norm = (
        str(tipo_avaliacao_apresentada).strip().upper()
        if tipo_avaliacao_apresentada
        else None
    )

    _p = _rules_fno.parametro_num
    limiar_rov = _p(_RULE_GARANTIA_PISOS, "parametros.escada_avaliacao_garantia.rov_teto_rs",
                    _LIMIAR_ROV_MAX_RS, on_date=on_date, rules_dir=rules_dir)
    limiar_laudo = _p(_RULE_GARANTIA_PISOS, "parametros.escada_avaliacao_garantia.laudo_nbr_14653_acima_rs",
                      limiar_rov, on_date=on_date, rules_dir=rules_dir)
    limiar_basa = _p(_RULE_GARANTIA_PISOS, "parametros.escada_avaliacao_garantia.validacao_basa_acima_rs",
                     _LIMIAR_VALIDACAO_BASA_RS, on_date=on_date, rules_dir=rules_dir)

    if valor <= 0.0:
        return {
            "descricao": descricao or "Imóvel",
            "valor_avaliado_rs": 0.0,
            "imovel_rural": bool(imovel_rural),
            "tipo_avaliacao_exigida": "DISPENSADO_NAO_IMOVEL",
            "tipo_avaliacao_apresentada": apresentada_norm,
            "exige_laudo_nbr_14653": False,
            "exige_validacao_tecnica_basa": False,
            "bloqueio_rov": False,
            "conforme": True,
            "instrumento_resumo": "Sem imóvel avaliado (valor R$ 0,00).",
            "trava_mensagem": None,
        }

    if valor > limiar_basa:
        exigida = "VALIDACAO_BASA_1M"
        exige_laudo = True
        exige_validacao = True
        bloqueio_rov = True
        resumo = (
            "Laudo de Avaliação ABNT NBR 14.653 + ART quitada + "
            f"Validação obrigatória pelo corpo técnico-científico do BASA (imóvel > {_fmt_brl(limiar_basa)})."
        )
    elif valor > limiar_laudo:
        exigida = "LAUDO_NBR_14653"
        exige_laudo = True
        exige_validacao = False
        bloqueio_rov = True
        resumo = (
            "Laudo de Avaliação ABNT NBR 14.653 + ART quitada "
            f"(imóvel > {_fmt_brl(limiar_laudo)} — ROV bloqueado pela trava W55 > 500000)."
        )
    elif imovel_rural:
        exigida = "ROV_ATE_500K"
        exige_laudo = False
        exige_validacao = False
        bloqueio_rov = False
        resumo = (
            "Relatório de Opinião de Valor (ROV) com CREA + 9 blocos + visto do comitê da agência "
            f"(imóvel rural <= {_fmt_brl(limiar_rov)}; Laudo NBR 14.653 também aceito)."
        )
    else:
        exigida = "LAUDO_NBR_14653"
        exige_laudo = True
        exige_validacao = False
        bloqueio_rov = True
        resumo = (
            "Laudo de Avaliação ABNT NBR 14.653 + ART quitada "
            f"(imóvel urbano — ROV oficial aplica-se apenas a imóvel rural até {_fmt_brl(limiar_rov)})."
        )

    conforme = True
    trava_mensagem: Optional[str] = None
    if apresentada_norm is not None:
        rigor_ap = _RIGOR_AVALIACAO_IMOVEL.get(apresentada_norm, 0)
        rigor_ex = _RIGOR_AVALIACAO_IMOVEL.get(exigida, 0)
        if rigor_ap < rigor_ex:
            conforme = False
            if exigida == "VALIDACAO_BASA_1M":
                trava_mensagem = (
                    f"{descricao or 'Imóvel'} ({_fmt_brl(valor)} > {_fmt_brl(limiar_basa)}): "
                    f"instrumento apresentado ({apresentada_norm}) insuficiente — exige Laudo ABNT NBR 14.653 + ART "
                    "validado pelo corpo técnico-científico do BASA."
                )
            elif exigida == "LAUDO_NBR_14653":
                trava_mensagem = (
                    f"{descricao or 'Imóvel'} ({_fmt_brl(valor)}): "
                    f"instrumento apresentado ({apresentada_norm}) bloqueado — exige Laudo de Avaliação ABNT NBR 14.653 + ART quitada."
                )

    return {
        "descricao": descricao or "Imóvel",
        "valor_avaliado_rs": valor,
        "imovel_rural": bool(imovel_rural),
        "tipo_avaliacao_exigida": exigida,
        "tipo_avaliacao_apresentada": apresentada_norm,
        "exige_laudo_nbr_14653": exige_laudo,
        "exige_validacao_tecnica_basa": exige_validacao,
        "bloqueio_rov": bloqueio_rov,
        "conforme": conforme,
        "instrumento_resumo": resumo,
        "trava_mensagem": trava_mensagem,
    }


def _normalizar_fase_garantia(tipo: str, fase_raw: Optional[str]) -> str:
    if fase_raw:
        f = str(fase_raw).strip().upper()
        if f in ("PREEXISTENTE", "A_ADQUIRIR", "PROGRESSIVA", "SUPLEMENTAR"):
            return f
    t = (tipo or "").strip().upper()
    if t == "CONSTRUCAO":
        return "PROGRESSIVA"
    if t == "AVAL":
        return "SUPLEMENTAR"
    if t in ("MAQUINAS", "VEICULOS", "ALIENACAO_FIDUCIARIA", "PENHOR"):
        return "A_ADQUIRIR"
    return "PREEXISTENTE"


def avaliar_cobertura_garantias_bancarias(
    inp: Any,
    kpis: Dict[str, Any],
    on_date: Any = None,
    rules_dir: Any = None,
) -> Dict[str, Any]:
    """Calcula deterministicamente a cobertura estruturada de garantias bancárias
    conforme os normativos oficiais BASA (`conhecimento/04 §5`, `05 §2.1`,
    `MOTOR-OFICIAL-BASA.md §6.2` — GAP-03 / DIV-03):

    1. Separação estrita em **Preexistentes**, **A Adquirir** (máquinas/equip./veículos),
       **Progressivas** (obras civis/instalações a construir — excluídas da Garantia Inicial)
       e **Suplementares** (aval societário / fidejussória);
    2. Dedução obrigatória de **`1,3 × Responsabilidades em Ser no BASA`** para apurar
       a margem livre de garantias (aba `Garant`);
    3. Pisos normativos por linha: **130%** FNO geral, **100%** FNO Custeio com hipoteca
       integral, **167%** outras fontes não-FNO e **0% / 50% / 65% / 100%** no PRONAF;
    4. Escada oficial de avaliação de imóveis: **ROV ≤ R$ 500k** (rural),
       **Laudo ABNT NBR 14.653 > R$ 500k** e **Validação Técnica BASA > R$ 1M**;
    5. Dimensionamento complementar de Fundo Garantidor (FGI BNDES / FAMPE / FGO até 80%),
       preservando integralmente todas as chaves legadas para retrocompatibilidade.

    FILA-GARANT-01: pisos, fator de dedução e limiares da escada são resolvidos
    no ruleset versionado ``fno.garantia_pisos_comprometimento_basa`` —
    indisponível/expirado → baseline ``legal.py``; adulterado → fail-closed.
    """
    d = _as_dict(inp)
    usos = kpis.get("usos_e_fontes") or {}
    res_inv = kpis.get("resumo_investimento") or {}
    enq = kpis.get("enquadramento_e_financiadores") or {}
    proj_anual = kpis.get("projecao_anual") or {}

    # FILA-GARANT-01: fator de dedução 1,3× em ser e limiares da escada de
    # avaliação resolvidos no ruleset versionado (baseline legal em fallback).
    _p = _rules_fno.parametro_num
    fator_em_ser = _p(
        _RULE_GARANTIA_PISOS,
        "parametros.deducao_garantias_responsabilidades_em_ser_fator",
        _FATOR_DEDUCAO_EM_SER_BASA, on_date=on_date, rules_dir=rules_dir,
    )
    limiar_rov_rs = _p(
        _RULE_GARANTIA_PISOS, "parametros.escada_avaliacao_garantia.rov_teto_rs",
        _LIMIAR_ROV_MAX_RS, on_date=on_date, rules_dir=rules_dir,
    )
    limiar_basa_rs = _p(
        _RULE_GARANTIA_PISOS, "parametros.escada_avaliacao_garantia.validacao_basa_acima_rs",
        _LIMIAR_VALIDACAO_BASA_RS, on_date=on_date, rules_dir=rules_dir,
    )

    itens_inv = d.get("itens_investimento") or []
    totais_itens: Dict[str, float] = {}
    if isinstance(itens_inv, list) and itens_inv:
        mapa_cat = {
            "terreno": "terreno_realizado_rs",
            "obras_civis": "obras_civis_total_rs",
            "instalacoes": "instalacoes_total_rs",
            "maquinas_equipamentos": "maquinas_equipamentos_total_rs",
            "veiculo": "veiculo_total_rs",
            "moveis_utensilios": "moveis_utensilios_total_rs",
        }
        for it in itens_inv:
            if not isinstance(it, dict):
                continue
            campo = mapa_cat.get(str(it.get("categoria") or "").strip().lower())
            if campo:
                qtd = float(it.get("quantidade") or 0.0)
                v_unit = float(it.get("valor_unitario") or 0.0)
                totais_itens[campo] = totais_itens.get(campo, 0.0) + (qtd * v_unit)

    def _val_capex(campo: str) -> float:
        if campo in totais_itens:
            return float(totais_itens[campo])
        return float(d.get(campo) or 0.0)

    terreno_rs = round(_val_capex("terreno_realizado_rs"), 2)
    obras_civis_rs = round(_val_capex("obras_civis_total_rs"), 2)
    instalacoes_rs = round(_val_capex("instalacoes_total_rs"), 2)
    maquinas_equipamentos_rs = round(_val_capex("maquinas_equipamentos_total_rs"), 2)
    veiculos_rs = round(_val_capex("veiculo_total_rs"), 2)
    moveis_utensilios_rs = round(_val_capex("moveis_utensilios_total_rs"), 2)

    imovel_terreno_obras_rs = round(terreno_rs + obras_civis_rs + instalacoes_rs, 2)
    alienacao_maquinas_veiculos_rs = round(maquinas_equipamentos_rs + veiculos_rs, 2)

    # ------------------------------------------------------------------
    # 1. Consolidação estruturada: modo explícito vs. derivado do CAPEX
    # ------------------------------------------------------------------
    raw_estruturadas = d.get("garantias_estruturadas") or []
    itens_normalizados: List[Dict[str, Any]] = []
    imoveis_avaliados: List[Dict[str, Any]] = []
    travas_avaliacao: List[str] = []
    alertas_formalizacao: List[str] = []

    preexistentes_brutas_rs = 0.0
    a_adquirir_rs = 0.0
    progressivas_rs = 0.0
    suplementares_rs = 0.0
    hipoteca_bruta_rs = 0.0
    resp_em_ser_itens_rs = 0.0

    origem_garantias = "capex_derivado"
    if isinstance(raw_estruturadas, list) and len(raw_estruturadas) > 0:
        origem_garantias = "garantias_estruturadas"
        for raw_item in raw_estruturadas:
            if hasattr(raw_item, "to_structured_dict"):
                it = raw_item.to_structured_dict()
            elif isinstance(raw_item, dict):
                it = dict(raw_item)
            else:
                continue

            tipo = str(it.get("tipo") or it.get("guarantee_type") or "TERRENO").strip().upper()
            if hasattr(it.get("guarantee_type"), "value"):
                tipo = str(it["guarantee_type"].value).upper()
            fase_raw = it.get("fase_garantia")
            if hasattr(fase_raw, "value"):
                fase_raw = fase_raw.value
            fase = _normalizar_fase_garantia(tipo, fase_raw)
            descricao = str(it.get("descricao") or it.get("description") or f"Garantia ({tipo})")
            valor = round(
                max(
                    0.0,
                    float(
                        it.get("valor_avaliado_rs")
                        if it.get("valor_avaliado_rs") is not None
                        else (it.get("appraised_value") or 0.0)
                    ),
                ),
                2,
            )
            em_ser_item = round(max(0.0, float(it.get("responsabilidades_em_ser_basa_rs") or 0.0)), 2)
            onus_item = round(em_ser_item * fator_em_ser, 2)
            margem_livre_item = round(max(0.0, valor - onus_item), 2)
            imovel_rural = False if tipo == "IMOVEL_URBANO" else bool(it.get("imovel_rural", True))
            apresentada = it.get("tipo_avaliacao_apresentada") or it.get("tipo_avaliacao")
            if hasattr(apresentada, "value"):
                apresentada = apresentada.value

            av_info: Optional[Dict[str, Any]] = None
            if tipo in _TIPOS_GARANTIA_IMOVEL and valor > 0.0:
                av_info = classificar_avaliacao_garantia_imovel(
                    valor_avaliado_rs=valor,
                    imovel_rural=imovel_rural,
                    tipo_avaliacao_apresentada=apresentada,
                    descricao=descricao,
                    on_date=on_date,
                    rules_dir=rules_dir,
                )
                imoveis_avaliados.append(av_info)
                if av_info.get("trava_mensagem"):
                    travas_avaliacao.append(av_info["trava_mensagem"])

            if it.get("de_terceiros") and it.get("carta_anuencia_terceiros") is False:
                alertas_formalizacao.append(
                    f"Garantia de terceiros '{descricao}' sem Carta de Anuência (Anexo 12 BASA)."
                )
            if it.get("outorga_conjugal_obtida") is False:
                alertas_formalizacao.append(
                    f"Garantia '{descricao}' pendente de outorga conjugal obrigatória."
                )

            resp_em_ser_itens_rs = round(resp_em_ser_itens_rs + em_ser_item, 2)
            if fase == "PREEXISTENTE":
                preexistentes_brutas_rs = round(preexistentes_brutas_rs + valor, 2)
            elif fase == "A_ADQUIRIR":
                a_adquirir_rs = round(a_adquirir_rs + valor, 2)
            elif fase == "PROGRESSIVA":
                progressivas_rs = round(progressivas_rs + valor, 2)
            elif fase == "SUPLEMENTAR":
                suplementares_rs = round(suplementares_rs + valor, 2)

            if tipo in _TIPOS_GARANTIA_HIPOTECA and fase in ("PREEXISTENTE", "A_ADQUIRIR"):
                hipoteca_bruta_rs = round(hipoteca_bruta_rs + valor, 2)

            itens_normalizados.append(
                {
                    "descricao": descricao,
                    "tipo": tipo,
                    "fase_garantia": fase,
                    "valor_avaliado_rs": valor,
                    "responsabilidades_em_ser_basa_rs": em_ser_item,
                    "onus_comprometido_130pct_rs": onus_item,
                    "valor_disponivel_margem_rs": margem_livre_item,
                    "grau_garantia": int(it.get("grau_garantia") or 1),
                    "imovel_rural": imovel_rural,
                    "tipo_avaliacao_exigida": (
                        av_info["tipo_avaliacao_exigida"] if av_info else "DISPENSADO_NAO_IMOVEL"
                    ),
                    "tipo_avaliacao_apresentada": av_info["tipo_avaliacao_apresentada"] if av_info else None,
                    "avaliacao_conforme": av_info["conforme"] if av_info else True,
                    "matricula_registro": it.get("matricula_registro"),
                    "titular_cpf_cnpj": it.get("titular_cpf_cnpj"),
                    "de_terceiros": bool(it.get("de_terceiros")),
                    "outorga_conjugal_obtida": it.get("outorga_conjugal_obtida"),
                    "carta_anuencia_terceiros": it.get("carta_anuencia_terceiros"),
                }
            )
    else:
        preexistentes_brutas_rs = terreno_rs
        a_adquirir_rs = alienacao_maquinas_veiculos_rs
        progressivas_rs = round(obras_civis_rs + instalacoes_rs, 2)
        suplementares_rs = 0.0
        hipoteca_bruta_rs = terreno_rs

        imovel_rural_default = bool(d.get("imovel_rural", True))
        if imovel_terreno_obras_rs > 0.0:
            av_imovel = classificar_avaliacao_garantia_imovel(
                valor_avaliado_rs=imovel_terreno_obras_rs,
                imovel_rural=imovel_rural_default,
                descricao="Imóvel do Projeto (Terreno + Obras Civis / Instalações)",
                on_date=on_date,
                rules_dir=rules_dir,
            )
            imoveis_avaliados.append(av_imovel)
            if av_imovel.get("trava_mensagem"):
                travas_avaliacao.append(av_imovel["trava_mensagem"])

    # GAP-06: cross-check de outorga conjugal para avalistas/garantidores/anuentes
    # e Carta de Anuência (Anexo 12) quando `participantes[]` estiver presente.
    raw_participantes = d.get("participantes") or []
    if raw_participantes:
        from src import participantes_societario as _ps

        est_soc = _ps.avaliar_estrutura_societaria(d, kpis)
        for out_it in (est_soc.get("outorga_conjugal") or {}).get("itens") or []:
            st_out = out_it.get("status")
            if st_out == "BLOQUEADO_SEM_OUTORGA":
                alertas_formalizacao.append(
                    f"{out_it.get('papel')} '{out_it.get('nome')}' sem outorga conjugal obrigatória."
                )
            elif st_out in ("PENDENTE_ASSINATURA", "PENDENTE_CONJUGE_E_OUTORGA"):
                alertas_formalizacao.append(
                    f"{out_it.get('papel')} '{out_it.get('nome')}' pendente de outorga conjugal."
                )
        for an_it in (est_soc.get("carta_anuencia") or {}).get("itens") or []:
            if an_it.get("origem") == "participante" and an_it.get("carta_anuencia_assinada") is False:
                alertas_formalizacao.append(
                    f"Imóvel de terceiros ({an_it.get('nome')}) sem Carta de Anuência (Anexo 12 BASA)."
                )

    # ------------------------------------------------------------------
    # 2. Dedução 1,3× Responsabilidades em Ser no BASA (aba Garant)
    # ------------------------------------------------------------------
    resp_em_ser_global_rs = round(max(0.0, float(d.get("responsabilidades_em_ser_basa_rs") or 0.0)), 2)
    responsabilidades_em_ser_total_rs = round(max(resp_em_ser_global_rs, resp_em_ser_itens_rs), 2)
    onus_previo_comprometido_130pct_rs = round(
        responsabilidades_em_ser_total_rs * fator_em_ser, 2
    )

    garantia_inicial_bruta_rs = round(preexistentes_brutas_rs + a_adquirir_rs, 2)
    garantia_final_bruta_rs = round(garantia_inicial_bruta_rs + progressivas_rs, 2)

    preexistentes_liquidas_rs = round(
        max(0.0, preexistentes_brutas_rs - onus_previo_comprometido_130pct_rs), 2
    )
    garantia_inicial_liquida_rs = round(
        max(0.0, garantia_inicial_bruta_rs - onus_previo_comprometido_130pct_rs), 2
    )
    garantia_final_liquida_rs = round(
        max(0.0, garantia_final_bruta_rs - onus_previo_comprometido_130pct_rs), 2
    )
    hipoteca_liquida_rs = round(
        max(0.0, hipoteca_bruta_rs - onus_previo_comprometido_130pct_rs), 2
    )

    # ------------------------------------------------------------------
    # 3. Base de financiamento e pisos normativos por linha/modalidade
    # ------------------------------------------------------------------
    financiamento_rs = round(
        float(
            usos.get("financiamento_fomento_rs")
            if usos.get("financiamento_fomento_rs") is not None
            else (res_inv.get("financiamento_fomento_rs") or 0.0)
        ),
        2,
    )
    seguro_prestamista_rs = round(max(0.0, float(d.get("seguro_prestamista_rs") or 0.0)), 2)
    seguro_outros_rs = round(max(0.0, float(d.get("seguro_outros_rs") or 0.0)), 2)
    financiamento_base_rs = round(
        max(0.0, financiamento_rs - seguro_prestamista_rs - seguro_outros_rs), 2
    )

    piso_por_linha = resolver_piso_garantia_por_linha(
        programa_fomento=str(d.get("programa_fomento") or "FNO"),
        finalidade_operacao=str(d.get("finalidade_operacao") or "INVESTIMENTO"),
        financiamento_base_rs=financiamento_base_rs,
        garantias_hipoteca_liquidas_rs=hipoteca_liquida_rs,
        responsabilidades_em_ser_basa_rs=responsabilidades_em_ser_total_rs,
        modalidade_garantia_pronaf=str(d.get("modalidade_garantia_pronaf") or "PADRAO"),
        inadimplencia_municipio_pct=float(d.get("inadimplencia_municipio_pct") or 0.0),
        on_date=on_date,
        rules_dir=rules_dir,
    )
    piso_inicial_pct = float(piso_por_linha["piso_inicial_pct"])
    piso_final_pct = float(piso_por_linha["piso_final_pct"])

    garantia_minima_inicial_rs = round(financiamento_base_rs * (piso_inicial_pct / 100.0), 2)
    garantia_minima_final_rs = round(financiamento_base_rs * (piso_final_pct / 100.0), 2)

    if financiamento_base_rs > 0.0:
        indice_inicial_pct = round((garantia_inicial_liquida_rs / financiamento_base_rs) * 100.0, 2)
        indice_inicial_x = round(garantia_inicial_liquida_rs / financiamento_base_rs, 2)
        atende_inicial = (piso_inicial_pct <= 0.0) or (indice_inicial_pct >= piso_inicial_pct)

        indice_final_pct = round((garantia_final_liquida_rs / financiamento_base_rs) * 100.0, 2)
        indice_final_x = round(garantia_final_liquida_rs / financiamento_base_rs, 2)
        atende_final = (piso_final_pct <= 0.0) or (indice_final_pct >= piso_final_pct)
    else:
        indice_inicial_pct = 0.0
        indice_inicial_x = 0.0
        atende_inicial = True
        indice_final_pct = 0.0
        indice_final_x = 0.0
        atende_final = True

    hiato_inicial_rs = round(max(0.0, garantia_minima_inicial_rs - garantia_inicial_liquida_rs), 2)
    excedente_inicial_rs = round(max(0.0, garantia_inicial_liquida_rs - garantia_minima_inicial_rs), 2)
    hiato_final_rs = round(max(0.0, garantia_minima_final_rs - garantia_final_liquida_rs), 2)
    excedente_final_rs = round(max(0.0, garantia_final_liquida_rs - garantia_minima_final_rs), 2)

    veredito_inicial = (
        "Dispensado"
        if (financiamento_base_rs <= 0.0 or piso_inicial_pct <= 0.0)
        else ("OK" if atende_inicial else "Ver Normativo")
    )
    veredito_final = (
        "Dispensado"
        if (financiamento_base_rs <= 0.0 or piso_final_pct <= 0.0)
        else ("OK" if atende_final else "Insuficiente")
    )

    exposicao_total_basa_rs = round(financiamento_base_rs + responsabilidades_em_ser_total_rs, 2)
    indice_global_exposicao_pct = (
        round((garantia_final_bruta_rs / exposicao_total_basa_rs) * 100.0, 2)
        if exposicao_total_basa_rs > 0.0
        else 0.0
    )

    # ------------------------------------------------------------------
    # 4. Consolidação da escada ROV / Laudo NBR 14.653 / Validação BASA
    # ------------------------------------------------------------------
    maior_valor_imovel_rs = max(
        (float(im["valor_avaliado_rs"]) for im in imoveis_avaliados),
        default=0.0,
    )
    if imoveis_avaliados:
        exigencia_maxima = max(
            (im["tipo_avaliacao_exigida"] for im in imoveis_avaliados),
            key=lambda code: _RIGOR_AVALIACAO_IMOVEL.get(code, 0),
        )
    else:
        exigencia_maxima = "NAO_APLICAVEL"

    exige_laudo_nbr = any(bool(im.get("exige_laudo_nbr_14653")) for im in imoveis_avaliados)
    exige_validacao_basa = any(bool(im.get("exige_validacao_tecnica_basa")) for im in imoveis_avaliados)
    bloqueio_rov_acima_500k = any(
        float(im.get("valor_avaliado_rs") or 0.0) > limiar_rov_rs for im in imoveis_avaliados
    )
    avaliacao_conforme_todos = all(bool(im.get("conforme", True)) for im in imoveis_avaliados)

    avaliacao_imoveis_escada = {
        "limiar_rov_max_rs": limiar_rov_rs,
        "limiar_validacao_basa_rs": limiar_basa_rs,
        "maior_valor_imovel_rs": round(maior_valor_imovel_rs, 2),
        "exigencia_maxima": exigencia_maxima,
        "exige_laudo_nbr_14653": exige_laudo_nbr,
        "exige_validacao_tecnica_basa": exige_validacao_basa,
        "bloqueio_rov_acima_500k": bloqueio_rov_acima_500k,
        "avaliacao_conforme_todos": avaliacao_conforme_todos,
        "dispensado_na_carta_consulta": True,
        "itens_avaliados": imoveis_avaliados,
        "travas_avaliacao": travas_avaliacao,
        "base_normativa": (
            "Cartilha COFIV 2017 (p. 26), ROV Imóvel Rural Externo (trava W55 > R$ 500.000,00) "
            "e ABNT NBR 14.653"
        ),
    }

    # ------------------------------------------------------------------
    # 5. Campos retrocompatíveis + Fundo Garantidor complementar
    # ------------------------------------------------------------------
    garantias_reais_totais_rs = garantia_final_liquida_rs
    piso_normativo_pct = piso_final_pct
    garantia_minima_exigida_130pct_rs = garantia_minima_final_rs
    indice_cobertura_garantias_pct = indice_final_pct
    indice_cobertura_garantias_x = indice_final_x
    atende_piso_130pct = atende_final
    hiato_garantia_real_rs = hiato_final_rs
    excedente_garantia_real_rs = excedente_final_rs
    exige_aval_fundo_garantidor = bool(financiamento_base_rs > 0.0 and not atende_final)

    rob_serie = proj_anual.get("rob_rs") or []
    rob_ano1 = float(rob_serie[0]) if rob_serie else 0.0
    mpe_elegivel = rob_ano1 <= 4_800_000.0

    teto_fundo_garantidor_pct = _TETO_COBERTURA_FUNDO_GARANTIDOR_PCT
    teto_aval_fundo_garantidor_rs = round(
        financiamento_base_rs * (teto_fundo_garantidor_pct / 100.0), 2
    )
    aval_complementar_recomendado_rs = (
        round(min(hiato_garantia_real_rs, teto_aval_fundo_garantidor_rs), 2)
        if exige_aval_fundo_garantidor
        else 0.0
    )
    garantias_combinadas_rs = round(
        garantias_reais_totais_rs + aval_complementar_recomendado_rs, 2
    )
    indice_cobertura_combinada_pct = (
        round((garantias_combinadas_rs / financiamento_base_rs) * 100.0, 2)
        if financiamento_base_rs > 0.0
        else 0.0
    )

    fundos_garantidores_opcoes: List[Dict[str, Any]] = [
        {
            "codigo": "FGI_BNDES",
            "nome": "FGI BNDES (Fundo Garantidor para Investimentos — BNDES/Agentes)",
            "cobertura_maxima_pct": 80.0,
            "teto_cobertura_estimado_rs": teto_aval_fundo_garantidor_rs,
            "elegivel_porte": True,
            "base_legal": "Lei nº 12.087/2009 e Normas Operacionais FGI/BNDES",
            "aplicacao_recomendada": (
                "Aval complementar sobre a parcela de capital de giro associado e "
                "equipamentos até 80% do valor financiado."
            ),
        },
        {
            "codigo": "FAMPE_SEBRAE",
            "nome": "FAMPE Sebrae (Fundo de Aval às Micro e Pequenas Empresas)",
            "cobertura_maxima_pct": 80.0,
            "teto_cobertura_estimado_rs": teto_aval_fundo_garantidor_rs if mpe_elegivel else 0.0,
            "elegivel_porte": mpe_elegivel,
            "base_legal": "Convênio Sebrae / Instituições Financeiras Credenciadas (LC 123/2006)",
            "aplicacao_recomendada": (
                "Garantia complementar de até 80% para MEI, Microempresas (ME) e EPPs "
                "(ROB <= R$ 4,8 milhões)."
            ),
        },
        {
            "codigo": "FGO_PRONAMPE",
            "nome": "FGO Pronampe (Fundo Garantidor de Operações — Lei nº 13.999/2020)",
            "cobertura_maxima_pct": 80.0,
            "teto_cobertura_estimado_rs": teto_aval_fundo_garantidor_rs if mpe_elegivel else 0.0,
            "elegivel_porte": mpe_elegivel,
            "base_legal": "Lei nº 13.999/2020 e Lei nº 12.087/2009 (BB / BASA / Agentes)",
            "aplicacao_recomendada": (
                "Cobertura de garantia para operações enquadradas em MPE (ME e EPP) "
                "dispensando hipoteca adicional de bens particulares dos sócios."
            ),
        },
    ]

    fundos_elegiveis_nomes = [
        f["nome"] for f in fundos_garantidores_opcoes if f["elegivel_porte"]
    ]
    fundo_preferencial = (
        "FAMPE Sebrae / FGO Pronampe / FGI BNDES (até 80%)"
        if mpe_elegivel
        else "FGI BNDES (até 80%)"
    )

    _fator_em_ser_txt = f"{fator_em_ser:.2f}".replace(".", ",").rstrip("0").rstrip(",")
    nota_em_ser = (
        f" Após dedução de {_fator_em_ser_txt}× responsabilidades em ser no BASA "
        f"({_fmt_brl(responsabilidades_em_ser_total_rs)} × {_fator_em_ser_txt} = {_fmt_brl(onus_previo_comprometido_130pct_rs)})."
        if responsabilidades_em_ser_total_rs > 0.0
        else ""
    )

    if financiamento_base_rs <= 0.0:
        status_cobertura = "DISPENSADO_SEM_FINANCIAMENTO"
        status_cobertura_detalhado = "DISPENSADO_SEM_FINANCIAMENTO"
        parecer_comite = (
            "Empreendimento estruturado com 100% de recursos próprios (financiamento R$ 0,00); "
            "não há exigência de constituição de garantias reais ou aval bancário."
        )
    elif piso_final_pct <= 0.0:
        status_cobertura = "SUFICIENTE_GARANTIA_REAL_130PCT"
        status_cobertura_detalhado = "DISPENSADO_PISO_ZERO"
        parecer_comite = (
            f"Operação enquadrada em {piso_por_linha['descricao']} "
            f"(piso normativo 0% sobre {_fmt_brl(financiamento_base_rs)}).{nota_em_ser}"
        )
    elif atende_final:
        status_cobertura = "SUFICIENTE_GARANTIA_REAL_130PCT"
        status_cobertura_detalhado = (
            "SUFICIENTE_INICIAL_E_FINAL" if atende_inicial else "FINAL_OK_INICIAL_VER_NORMATIVO"
        )
        obs_ini = (
            f" Garantia Inicial (sem obras a construir) em {indice_inicial_pct:.2f}% "
            f"({_fmt_brl(garantia_inicial_liquida_rs)}) — {veredito_inicial}."
        )
        parecer_comite = (
            f"Cobertura Final por garantias reais físicas de {indice_cobertura_garantias_pct:.2f}% "
            f"({_fmt_brl(garantias_reais_totais_rs)} frente ao financiamento de {_fmt_brl(financiamento_base_rs)}), "
            f"superando o piso normativo de {piso_normativo_pct:.0f}% ({piso_por_linha['modalidade_linha']}) em "
            f"{_fmt_brl(excedente_garantia_real_rs)}.{obs_ini}{nota_em_ser}"
        )
    else:
        status_cobertura = "EXIGE_AVAL_COMPLEMENTAR_FUNDO_GARANTIDOR"
        status_cobertura_detalhado = "INSUFICIENTE_EXIGE_COMPLEMENTO"
        parecer_comite = (
            f"Garantia Inicial líquida (sem obras a construir) de {_fmt_brl(garantia_inicial_liquida_rs)} "
            f"({indice_inicial_pct:.2f}% — {veredito_inicial}) e Garantia Final líquida (com progressivas) de "
            f"{_fmt_brl(garantias_reais_totais_rs)} ({indice_cobertura_garantias_pct:.2f}% — {veredito_final}) "
            f"frente ao financiamento de {_fmt_brl(financiamento_base_rs)}, abaixo do piso normativo de "
            f"{piso_normativo_pct:.0f}% ({_fmt_brl(garantia_minima_exigida_130pct_rs)}, hiato de "
            f"{_fmt_brl(hiato_garantia_real_rs)}).{nota_em_ser} Recomenda-se enquadrar aval complementar via "
            f"{fundo_preferencial} no montante mínimo de {_fmt_brl(aval_complementar_recomendado_rs)} "
            f"(teto disponível de {_fmt_brl(teto_aval_fundo_garantidor_rs)}), elevando a cobertura combinada para "
            f"{indice_cobertura_combinada_pct:.2f}%."
        )

    garantias_declaradas = list(
        d.get("garantias_oferecidas")
        or ["Aval dos sócios", "Alienação fiduciária dos bens financiados"]
    )

    return {
        "origem_dados": origem_garantias,
        "financiamento_pleiteado_rs": financiamento_rs,
        "financiamento_pleiteado_fmt": _fmt_brl(financiamento_rs),
        "financiamento_base_calculo_rs": financiamento_base_rs,
        "seguro_prestamista_deduzido_rs": seguro_prestamista_rs,
        "seguro_outros_deduzido_rs": seguro_outros_rs,
        "piso_normativo_fno_basa_pct": piso_normativo_pct,
        "piso_por_linha": piso_por_linha,
        "garantia_minima_exigida_130pct_rs": garantia_minima_exigida_130pct_rs,
        "garantia_minima_exigida_130pct_fmt": _fmt_brl(garantia_minima_exigida_130pct_rs),
        "garantias_por_fase": {
            "preexistentes_brutas_rs": preexistentes_brutas_rs,
            "onus_previo_em_ser_130pct_rs": onus_previo_comprometido_130pct_rs,
            "preexistentes_liquidas_rs": preexistentes_liquidas_rs,
            "a_adquirir_rs": a_adquirir_rs,
            "progressivas_rs": progressivas_rs,
            "suplementares_rs": suplementares_rs,
            "hipoteca_bruta_rs": hipoteca_bruta_rs,
            "hipoteca_liquida_rs": hipoteca_liquida_rs,
        },
        "responsabilidades_em_ser_basa": {
            "saldo_devedor_em_ser_rs": responsabilidades_em_ser_total_rs,
            "fator_deducao_basa": fator_em_ser,
            "garantias_comprometidas_130pct_rs": onus_previo_comprometido_130pct_rs,
            "garantias_comprometidas_130pct_fmt": _fmt_brl(onus_previo_comprometido_130pct_rs),
            "exposicao_total_basa_rs": exposicao_total_basa_rs,
            "indice_cobertura_global_exposicao_pct": indice_global_exposicao_pct,
        },
        "cobertura_inicial": {
            "valor_bruto_rs": garantia_inicial_bruta_rs,
            "valor_liquido_rs": garantia_inicial_liquida_rs,
            "valor_liquido_fmt": _fmt_brl(garantia_inicial_liquida_rs),
            "piso_pct": piso_inicial_pct,
            "exigido_rs": garantia_minima_inicial_rs,
            "exigido_fmt": _fmt_brl(garantia_minima_inicial_rs),
            "indice_pct": indice_inicial_pct,
            "indice_x": indice_inicial_x,
            "atende_piso": atende_inicial,
            "hiato_rs": hiato_inicial_rs,
            "excedente_rs": excedente_inicial_rs,
            "veredito_checkup": veredito_inicial,
            "exclui_obras_progressivas": True,
        },
        "cobertura_final": {
            "valor_bruto_rs": garantia_final_bruta_rs,
            "valor_liquido_rs": garantia_final_liquida_rs,
            "valor_liquido_fmt": _fmt_brl(garantia_final_liquida_rs),
            "piso_pct": piso_final_pct,
            "exigido_rs": garantia_minima_final_rs,
            "exigido_fmt": _fmt_brl(garantia_minima_final_rs),
            "indice_pct": indice_final_pct,
            "indice_x": indice_final_x,
            "atende_piso": atende_final,
            "hiato_rs": hiato_final_rs,
            "excedente_rs": excedente_final_rs,
            "veredito_checkup": veredito_final,
            "inclui_obras_progressivas": True,
        },
        "avaliacao_imoveis_escada": avaliacao_imoveis_escada,
        "itens_estruturados": itens_normalizados,
        "alertas_formalizacao": alertas_formalizacao,
        "composicao_garantias_reais": {
            "terreno_realizado_rs": terreno_rs,
            "obras_civis_rs": obras_civis_rs,
            "instalacoes_rs": instalacoes_rs,
            "imovel_terreno_obras_total_rs": imovel_terreno_obras_rs,
            "imovel_terreno_obras_total_fmt": _fmt_brl(imovel_terreno_obras_rs),
            "maquinas_equipamentos_rs": maquinas_equipamentos_rs,
            "veiculos_rs": veiculos_rs,
            "alienacao_maquinas_equipamentos_total_rs": alienacao_maquinas_veiculos_rs,
            "alienacao_maquinas_equipamentos_total_fmt": _fmt_brl(alienacao_maquinas_veiculos_rs),
            "moveis_utensilios_informativo_rs": moveis_utensilios_rs,
        },
        "garantias_reais_totais_rs": garantias_reais_totais_rs,
        "garantias_reais_totais_fmt": _fmt_brl(garantias_reais_totais_rs),
        "indice_cobertura_garantias_pct": indice_cobertura_garantias_pct,
        "indice_cobertura_garantias_x": indice_cobertura_garantias_x,
        "atende_piso_130pct": atende_piso_130pct,
        "hiato_garantia_real_rs": hiato_garantia_real_rs,
        "hiato_garantia_real_fmt": _fmt_brl(hiato_garantia_real_rs),
        "excedente_garantia_real_rs": excedente_garantia_real_rs,
        "exige_aval_fundo_garantidor": exige_aval_fundo_garantidor,
        "fundo_garantidor_complementar": {
            "exigido": exige_aval_fundo_garantidor,
            "cobertura_maxima_normativa_pct": teto_fundo_garantidor_pct,
            "teto_aval_fundo_garantidor_rs": teto_aval_fundo_garantidor_rs,
            "teto_aval_fundo_garantidor_fmt": _fmt_brl(teto_aval_fundo_garantidor_rs),
            "aval_complementar_recomendado_rs": aval_complementar_recomendado_rs,
            "aval_complementar_recomendado_fmt": _fmt_brl(aval_complementar_recomendado_rs),
            "garantias_combinadas_real_mais_fundo_rs": garantias_combinadas_rs,
            "garantias_combinadas_real_mais_fundo_fmt": _fmt_brl(garantias_combinadas_rs),
            "indice_cobertura_combinada_pct": indice_cobertura_combinada_pct,
            "fundo_preferencial_sugerido": fundo_preferencial,
            "fundos_elegiveis_nomes": fundos_elegiveis_nomes,
            "opcoes_fundos_garantidores": fundos_garantidores_opcoes,
        },
        "garantias_declaradas_proponente": garantias_declaradas,
        "porte_referencia": enq.get("enquadramento_societario_tributario") or "EPP",
        "status_cobertura": status_cobertura,
        "status_cobertura_detalhado": status_cobertura_detalhado,
        "parecer_comite_garantias": parecer_comite,
    }


def avaliar_ciclo_financeiro_capital_giro(
    inp: Any,
    kpis: Dict[str, Any],
) -> Dict[str, Any]:
    """Memória Analítica de Capital de Giro e Ciclo Financeiro (Modelo Fleuriet):
    compara NCG no Ano 1 (ramp-up) vs. maturidade (último ano), calcula o ciclo
    financeiro líquido em dias (PMRE + PMRV - PMPC), cobertura em dias de
    faturamento e adequação do capital de giro associado (FNO/BASA)."""
    d = _as_dict(inp)
    proj = kpis.get("projecao_anual") or {}
    cg = kpis.get("capital_giro_detalhado") or {}

    ncg_serie = proj.get("necessidade_giro_rs") or []
    rob_serie = proj.get("rob_rs") or []
    ncg_ano1 = float(ncg_serie[0]) if ncg_serie else 0.0
    ncg_maturidade = float(ncg_serie[-1]) if ncg_serie else ncg_ano1
    rob_ano1 = float(rob_serie[0]) if rob_serie else 0.0
    rob_maturidade = float(rob_serie[-1]) if rob_serie else rob_ano1

    caixa_min_ano1 = float((cg.get("caixa_minimo_rs") or [0.0])[0] or 0.0)
    giro_assoc_ano1 = float((cg.get("fco_capital_giro_associado_rs") or [0.0])[0] or 0.0)
    cap_giro_proprio_ano1 = float((cg.get("capital_giro_proprio_rs") or [0.0])[0] or 0.0)
    cred_fornec_ano1 = float((cg.get("credito_fornecedores_rs") or [0.0])[0] or 0.0)
    desc_dup_ano1 = float((cg.get("desconto_duplicatas_rs") or [0.0])[0] or 0.0)

    pmre_dias = (
        float(d.get("prazo_estoque_mp_dias") or 0.0)
        + float(d.get("prazo_estoque_ms_dias") or 0.0)
        + float(d.get("prazo_estoque_pa_dias") or 0.0)
    )
    pmrv_dias = float(d.get("prazo_medio_vendas_dias") or 0.0)
    pmpc_dias = float(d.get("prazo_fornecedores_dias") or 0.0)
    ciclo_operacional_dias = round(pmre_dias + pmrv_dias, 1)
    ciclo_financeiro_dias = round(ciclo_operacional_dias - pmpc_dias, 1)

    dias_faturamento_cobertos_ano1 = (
        round((ncg_ano1 / (rob_ano1 / 360.0)), 1) if rob_ano1 > 0 else 0.0
    )
    cobertura_giro_assoc_pct = (
        round((giro_assoc_ano1 / ncg_ano1) * 100.0, 2) if ncg_ano1 > 0 else 0.0
    )
    expansao_ncg_rampup_maturidade_rs = round(max(0.0, ncg_maturidade - ncg_ano1), 2)
    descasamento_rampup = ciclo_financeiro_dias > 30.0 or cap_giro_proprio_ano1 > giro_assoc_ano1

    recomendacoes: List[str] = []
    if descasamento_rampup:
        recomendacoes.append(
            f"Ciclo financeiro de {ciclo_financeiro_dias:.1f} dias exige reserva própria de "
            f"{_fmt_brl(cap_giro_proprio_ano1)} no Ano 1 além do giro associado ({_fmt_brl(giro_assoc_ano1)})."
        )
    if expansao_ncg_rampup_maturidade_rs > 0:
        recomendacoes.append(
            f"Prever retenção gradual de lucros de {_fmt_brl(expansao_ncg_rampup_maturidade_rs)} "
            f"entre o Ano 1 e a maturidade para suportar o crescimento da NCG sem pressionar o caixa."
        )
    if not recomendacoes:
        recomendacoes.append(
            "Ciclo financeiro equilibrado (PMPC compensa estoques e recebíveis); giro associado cobre a operação inicial."
        )

    return {
        "modelo": "Fleuriet (IOG / NCG vs. Fontes Cíclicas)",
        "ncg_ano1_rs": round(ncg_ano1, 2),
        "ncg_ano1_fmt": _fmt_brl(ncg_ano1),
        "ncg_maturidade_rs": round(ncg_maturidade, 2),
        "ncg_maturidade_fmt": _fmt_brl(ncg_maturidade),
        "expansao_ncg_rampup_maturidade_rs": expansao_ncg_rampup_maturidade_rs,
        "caixa_minimo_ano1_rs": round(caixa_min_ano1, 2),
        "financiamento_giro_associado_rs": round(giro_assoc_ano1, 2),
        "financiamento_giro_associado_fmt": _fmt_brl(giro_assoc_ano1),
        "capital_giro_proprio_ano1_rs": round(cap_giro_proprio_ano1, 2),
        "credito_fornecedores_ano1_rs": round(cred_fornec_ano1, 2),
        "desconto_duplicatas_ano1_rs": round(desc_dup_ano1, 2),
        "cobertura_giro_associado_pct": cobertura_giro_assoc_pct,
        "dias_faturamento_cobertos_ano1": dias_faturamento_cobertos_ano1,
        "ciclo_operacional_dias": ciclo_operacional_dias,
        "ciclo_financeiro_dias": ciclo_financeiro_dias,
        "descasamento_caixa_rampup": descasamento_rampup,
        "recomendacoes_comite": recomendacoes,
    }


def auditar_prazos_carencia_e_payback(
    inp: Any,
    kpis: Dict[str, Any],
) -> Dict[str, Any]:
    """Audita a aderência temporal entre a carência do financiamento FNO,
    o ramp-up da capacidade instalada (marco >= 70%), o prazo total de
    amortização e o Payback Descontado, gerando recomendações para a Carta
    Consulta FNO/BASA."""
    d = _as_dict(inp)
    cronograma_divida = kpis.get("cronograma_divida") or []
    ind = kpis.get("indicadores_viabilidade") or {}

    if d.get("carencia_meses") is not None:
        carencia_meses = max(0.0, float(d["carencia_meses"]))
        carencia_anos = round(carencia_meses / 12.0, 2)
        origem_carencia = "informada_meses"
    elif d.get("carencia_anos") is not None:
        carencia_anos = max(0.0, float(d["carencia_anos"]))
        carencia_meses = round(carencia_anos * 12.0, 1)
        origem_carencia = "informada_anos"
    else:
        anos_carencia_inf = 0
        for item in cronograma_divida:
            if float(item.get("amortizacao_principal_rs") or 0.0) <= 0.01:
                anos_carencia_inf += 1
            else:
                break
        if anos_carencia_inf == 0 and not cronograma_divida:
            anos_carencia_inf = 1
        carencia_anos = float(anos_carencia_inf)
        carencia_meses = round(carencia_anos * 12.0, 1)
        origem_carencia = "inferida_cronograma_divida"

    if d.get("prazo_amortizacao_meses") is not None:
        amortizacao_meses = max(0.0, float(d["prazo_amortizacao_meses"]))
    elif d.get("prazo_amortizacao_anos") is not None:
        amortizacao_meses = max(0.0, float(d["prazo_amortizacao_anos"]) * 12.0)
    elif cronograma_divida:
        anos_amort = sum(
            1
            for item in cronograma_divida
            if float(item.get("amortizacao_principal_rs") or 0.0) > 0.01
        )
        amortizacao_meses = float(anos_amort * 12)
    else:
        amortizacao_meses = 60.0

    amortizacao_anos = round(amortizacao_meses / 12.0, 2)
    prazo_total_meses = round(carencia_meses + amortizacao_meses, 1)
    prazo_total_anos = round(prazo_total_meses / 12.0, 2)

    curva_bruta = [float(x) for x in (d.get("curva_ocupacao_capacidade") or [])]
    fator_norm = 100.0 if curva_bruta and max(curva_bruta) > 1.5 else 1.0
    curva_norm = [round(x / fator_norm, 4) for x in curva_bruta]

    ano_atinge_70pct: Optional[int] = None
    ocupacao_no_marco_70pct: Optional[float] = None
    for idx, occ in enumerate(curva_norm):
        if occ >= 0.70:
            ano_atinge_70pct = idx + 1
            ocupacao_no_marco_70pct = round(occ * 100.0, 1)
            break

    atinge_70pct_no_horizonte = ano_atinge_70pct is not None
    meses_ate_70pct = (
        float(ano_atinge_70pct * 12) if ano_atinge_70pct is not None else None
    )
    ocupacao_ano_fim_carencia_pct: Optional[float] = None
    if curva_norm:
        idx_pos_carencia = min(len(curva_norm) - 1, max(0, int(round(carencia_anos))))
        ocupacao_ano_fim_carencia_pct = round(curva_norm[idx_pos_carencia] * 100.0, 1)

    if meses_ate_70pct is not None:
        carencia_cobre_rampup_70pct = carencia_meses >= meses_ate_70pct
        hiato_carencia_rampup_meses = round(max(0.0, meses_ate_70pct - carencia_meses), 1)
    else:
        carencia_cobre_rampup_70pct = False
        hiato_carencia_rampup_meses = None

    # AUD-MET-13: payback_descontado_anos=None => investimento não recuperado
    # no horizonte (payback_status="nao_recupera") — não tratar como 0,0 anos.
    _pb_raw = ind.get("payback_descontado_anos")
    payback_descontado_anos: Optional[float] = (
        round(float(_pb_raw), 2) if isinstance(_pb_raw, (int, float)) else None
    )
    _pbm_raw = ind.get("payback_descontado_meses")
    payback_descontado_meses: Optional[float] = (
        round(float(_pbm_raw), 1)
        if isinstance(_pbm_raw, (int, float))
        else (round(payback_descontado_anos * 12.0, 1) if payback_descontado_anos is not None else None)
    )
    payback_dentro_prazo_financiamento = (
        payback_descontado_anos is not None
        and prazo_total_anos > 0.0
        and payback_descontado_anos <= prazo_total_anos
    )
    folga_quitacao_anos: Optional[float] = (
        round(prazo_total_anos - payback_descontado_anos, 2)
        if payback_descontado_anos is not None else None
    )
    folga_quitacao_meses: Optional[float] = (
        round(prazo_total_meses - payback_descontado_meses, 1)
        if payback_descontado_meses is not None else None
    )
    razao_payback_prazo_pct: Optional[float] = (
        round((payback_descontado_anos / prazo_total_anos) * 100.0, 2)
        if payback_descontado_anos is not None and prazo_total_anos > 0.0
        else None
    )

    recomendacoes: List[str] = []
    if not atinge_70pct_no_horizonte:
        recomendacoes.append(
            "A curva de ocupação não atinge 70% da capacidade instalada no horizonte projetado; "
            "revisar plano comercial/escala antes do protocolo da Carta Consulta FNO/BASA."
        )
    elif not carencia_cobre_rampup_70pct:
        recomendacoes.append(
            f"A carência de {carencia_meses:.0f} meses ({carencia_anos:.1f} ano(s)) encerra antes "
            f"de o empreendimento atingir 70% de ocupação (Ano {ano_atinge_70pct} / "
            f"{meses_ate_70pct:.0f} meses; hiato de {hiato_carencia_rampup_meses:.0f} meses). "
            "Pleitear na Carta Consulta FNO/BASA ampliação da carência para 24 a 36 meses ou "
            "amortização escalonada durante o ramp-up."
        )
    else:
        recomendacoes.append(
            f"Carência de {carencia_meses:.0f} meses cobre integralmente a maturação até >= 70% "
            f"de ocupação (Ano {ano_atinge_70pct}), preservando o caixa na partida operacional."
        )

    if payback_descontado_anos is None:
        recomendacoes.append(
            "Payback descontado não alcançado no horizonte projetado — o investimento não se paga "
            "com os fluxos descontados. Revisar premissas de receita/CAPEX antes do protocolo; "
            "prazo de financiamento não é o fator limitante."
        )
    elif not payback_dentro_prazo_financiamento:
        recomendacoes.append(
            f"Payback descontado ({payback_descontado_anos:.2f} anos / {payback_descontado_meses:.1f} meses) "
            f"supera o prazo total do financiamento ({prazo_total_anos:.2f} anos / {prazo_total_meses:.0f} meses; "
            f"déficit de {abs(folga_quitacao_anos):.2f} anos). Solicitar enquadramento em prazo FNO mais "
            "longo (até 10–12 anos para investimento fixo industrial) ou reforçar aporte próprio."
        )
    elif folga_quitacao_anos < 1.0:
        recomendacoes.append(
            f"Payback descontado ({payback_descontado_anos:.2f} anos) ocorre dentro do prazo total "
            f"({prazo_total_anos:.2f} anos), mas com folga estreita de {folga_quitacao_anos:.2f} ano(s) "
            f"({folga_quitacao_meses:.1f} meses). Recomenda-se pleitear prazo total >= {payback_descontado_anos + 1.5:.1f} anos "
            "na Carta Consulta FNO para absorver eventuais atrasos de ramp-up."
        )
    else:
        recomendacoes.append(
            f"Payback descontado ({payback_descontado_anos:.2f} anos / {payback_descontado_meses:.1f} meses) "
            f"compatível com o prazo total ({prazo_total_anos:.2f} anos / {prazo_total_meses:.0f} meses), "
            f"assegurando folga temporal de quitação de {folga_quitacao_anos:.2f} anos ({folga_quitacao_meses:.1f} meses)."
        )

    if not payback_dentro_prazo_financiamento or not atinge_70pct_no_horizonte:
        status_auditoria = "ALERTA_DESCASAMENTO_TEMPORAL"
    elif not carencia_cobre_rampup_70pct or folga_quitacao_anos < 1.0:
        status_auditoria = "ATENCAO_CARENCIA_CURTA_OU_FOLGA_ESTREITA"
    else:
        status_auditoria = "PRAZOS_EQUILIBRADOS_FNO"

    return {
        "origem_carencia": origem_carencia,
        "carencia_meses": carencia_meses,
        "carencia_anos": carencia_anos,
        "prazo_amortizacao_meses": amortizacao_meses,
        "prazo_amortizacao_anos": amortizacao_anos,
        "prazo_total_financiamento_meses": prazo_total_meses,
        "prazo_total_financiamento_anos": prazo_total_anos,
        "atinge_70pct_no_horizonte": atinge_70pct_no_horizonte,
        "ano_atinge_70pct": ano_atinge_70pct,
        "meses_ate_70pct": meses_ate_70pct,
        "ocupacao_no_marco_70pct": ocupacao_no_marco_70pct,
        "ocupacao_ano_pos_carencia_pct": ocupacao_ano_fim_carencia_pct,
        "carencia_cobre_rampup_70pct": carencia_cobre_rampup_70pct,
        "hiato_carencia_rampup_meses": hiato_carencia_rampup_meses,
        "payback_descontado_anos": payback_descontado_anos,
        "payback_descontado_meses": payback_descontado_meses,
        "payback_dentro_prazo_financiamento": payback_dentro_prazo_financiamento,
        "folga_quitacao_anos": folga_quitacao_anos,
        "folga_quitacao_meses": folga_quitacao_meses,
        "razao_payback_prazo_pct": razao_payback_prazo_pct,
        "status_auditoria_prazos": status_auditoria,
        "recomendacoes_carta_consulta": recomendacoes,
    }


def gerar_despachos_por_entidade(pacote: Dict[str, Any]) -> List[Dict[str, str]]:
    """Gera as 4 minutas formais de despacho/requerimento preparadas para as
    pessoas reais levarem às entidades competentes (incluindo o Termo Tripartite
    Unitins/UFT/FAPTO/SICS de vinculação à Tabela Inicial)."""
    proj = pacote["resumo_projeto"]
    trab = pacote["revisao_plano_e_processos_trabalhistas"]
    cofre = pacote["cofre_acumulo_arquivos_obrigatorios"]
    ciclo = pacote["fechamento_ciclo_tabela_inicial"]
    agencias = pacote["roteiro_agencias_competentes"]
    inc_est = pacote.get("enquadramento_incentivos_estaduais_to") or {}
    data_str = pacote["gerado_em"][:10]
    ref = pacote.get("numero_processo") or pacote.get("project_id") or "PRE-PROTOCOLO"

    ag_banco = agencias[-1]["entidade_competente"] if agencias else proj["fundo_competente"]

    if inc_est.get("elegivel_incentivo_estadual"):
        leis_aplic = inc_est.get("leis_aplicaveis") or []
        progs_str = ", ".join(inc_est.get("programas_elegiveis") or [])
        leis_detalhe = "; ".join(
            f"{item['programa']} — {item['lei']}" for item in leis_aplic
        ) or inc_est.get("programa_recomendado", "")
        alerta_ibs_msg = (inc_est.get("alerta_transicao_ibs_2029_2032") or {}).get("mensagem", "")
        finam_info = inc_est.get("incentivo_federal_finam_sudam") or {}
        trecho_finam = (
            " 5) Pleito federal FINAM/SUDAM (Lei Federal nº 9.532/1997 — Lucro Real: destinação de 18% do IR e "
            "redução de 75% do IRPJ; anexar Relatório ADA/SUDAM e regularidade CVM/UGEFIN).\n\n"
            if finam_info.get("elegivel")
            else "\n"
        )
        bloco_incentivo_estadual = (
            "4) Protocolo de Carta Consulta de Enquadramento Fiscal Estadual junto à SICS-TO / CDE-TO e celebração de "
            f"TARE-TO (Termo de Acordo de Regime Especial) na SEFAZ-TO para fruição de {progs_str} "
            f"({leis_detalhe}; Tipologia PNDR: {inc_est.get('tipologia_pndr')}; Alíquota ICMS nominal de "
            f"{inc_est.get('aliquota_icms_nominal_pct', 17.0):.1f}% para carga efetiva estimada de "
            f"{inc_est.get('aliquota_efetiva_recomendada_pct', 4.25):.2f}% — benefício estimado: "
            f"{inc_est.get('beneficio_estimado')}). "
            f"Ressalva Reforma Tributária: {alerta_ibs_msg}\n"
            f"{trecho_finam}"
        )
        destinatario_01 = (
            f"Sala do Empreendedor / Prefeitura Municipal de {proj['municipio']}-{proj['uf']} · "
            "JUCETINS · SICS-TO / SEFAZ-TO"
        )
        finalidade_01 = (
            "Requerimento Unificado de Regularidade Cadastral, Alvará, Certidões Fiscais/Trabalhistas "
            f"e Enquadramento Fiscal Estadual {progs_str} / TARE-TO (Pasta 01_CADASTRO)"
        )
    else:
        finam_info = inc_est.get("incentivo_federal_finam_sudam") or {}
        bloco_incentivo_estadual = (
            "4) Pleito federal FINAM/SUDAM (Lei Federal nº 9.532/1997 — Lucro Real: destinação de 18% do IR e "
            "redução de 75% do IRPJ; anexar Relatório ADA/SUDAM e regularidade CVM/UGEFIN).\n\n"
            if finam_info.get("elegivel")
            else "\n"
        )
        destinatario_01 = (
            f"Sala do Empreendedor / Prefeitura Municipal de {proj['municipio']}-{proj['uf']} · JUCETINS · SEFAZ-TO"
        )
        finalidade_01 = (
            "Requerimento Unificado de Regularidade Cadastral, Alvará e Certidões Fiscais/Trabalhistas (Pasta 01_CADASTRO)"
        )

    return [
        {
            "id": "DESPACHO_01_MUNICIPAL_FISCAL_TRABALHISTA",
            "destinatario": destinatario_01,
            "finalidade": finalidade_01,
            "minuta_texto": (
                f"REQUERIMENTO DE REGULARIZAÇÃO CADASTRAL E CERTIDÕES (REF. {ref})\n"
                f"Ao Balcão da Sala do Empreendedor / Prefeitura de {proj['municipio']}-{proj['uf']} e Agências JUCETINS / SICS-TO / SEFAZ-TO.\n\n"
                f"O proponente {proj['razao_social']} (CNPJ/CPF {proj['cnpj_ou_cpf']}), em fase de instrução de dossiê de financiamento "
                f"produtivo junto ao {proj['fundo_competente']} para o projeto de {proj['produto_principal']} (Investimento: {proj['usos_total_fmt']}; "
                f"Geração de {trab['empregos_diretos_formais']} empregos diretos formais), requer a emissão/validação prioritária de:\n"
                "1) Alvará de Localização e Funcionamento / Certidão de Uso e Ocupação do Solo;\n"
                "2) Certidão Negativa de Débitos Municipais e Estaduais (SEFAZ-TO);\n"
                "3) Conferência de Certidão Simplificada JUCETINS e validação das certidões trabalhistas federais (CNDT/TST, CRF-FGTS e CND RFB/INSS);\n"
                f"{bloco_incentivo_estadual}"
                f"{proj['municipio']}/{proj['uf']}, {data_str} — Assinatura do Proponente: _______________________________"
            ),
        },
        {
            "id": "DESPACHO_02_AMBIENTAL_E_ENGENHARIA",
            "destinatario": f"Naturatins (Regional {proj['municipio']}) · CREA-TO / CAU-TO · Emater-TO",
            "finalidade": "Requerimento de Licenciamento/Dispensa Ambiental, Validação de CAR e ART (Pasta 04_LICENCIAMENTO)",
            "minuta_texto": (
                f"REQUERIMENTO DE ENQUADRAMENTO AMBIENTAL E TÉCNICO (REF. {ref})\n"
                f"Ao Instituto Natureza do Tocantins (Naturatins), CREA-TO e Emater-TO.\n\n"
                f"O empreendimento {proj['razao_social']} (CNPJ/CPF {proj['cnpj_ou_cpf']}), situado em {proj['municipio']}/{proj['uf']}, "
                f"apresenta em anexo o Pré-Check Socioambiental BASA Ambiental (Resolução CMN nº 4.327/2014) e o memorial de investimentos "
                f"de {proj['produto_principal']}, requerendo a emissão de Licença Ambiental (LP/LI ou Declaração de Dispensa de Licenciamento), "
                "homologação do Recibo do CAR/SICAR (quando aplicável) e registro da Anotação de Responsabilidade Técnica (ART).\n\n"
                f"{proj['municipio']}/{proj['uf']}, {data_str} — Assinatura do Proponente / Resp. Técnico: _______________________________"
            ),
        },
        {
            "id": "DESPACHO_03_TRIPARTITE_TOCANTINS_2045",
            "destinatario": "Consórcio Tripartite Tocantins 2045 (Governo SICS + Unitins + UFT + FAPTO)",
            "finalidade": "Termo de Chancelamento Técnico-Extensionista e Vinculação à Tabela Inicial (1993 ASPLAN → 2026 → 2045)",
            "minuta_texto": (
                f"TERMO DE CHANCELAMENTO TÉCNICO-EXTENSIONISTA — TOCANTINS 2045 (REF. {ref})\n"
                "À Coordenação do Projeto Tocantins 2045 (SICS / Unitins / UFT / FAPTO).\n\n"
                f"Atesta-se para fins de instrução bancária e priorização de fomento regional que o projeto de {proj['produto_principal']} "
                f"do proponente {proj['razao_social']} em {proj['municipio']}/{proj['uf']} foi submetido à modelagem determinística no Grafo DAG "
                f"da Plataforma Desenvolve TO, apresentando fechamento contábil exato (Usos ≡ Fontes = {proj['usos_total_fmt']}), "
                f"VPL de {proj['vpl_fmt']}, TIR de {proj['tir_fmt']} e ICSD mínimo de {proj['icsd_min']:.2f}x.\n"
                f"- Vetor Estratégico da Tabela Inicial: {ciclo['vetor_tabela_inicial']['code']} ({ciclo['vetor_tabela_inicial']['title']})\n"
                f"- Linhagem Fundacional 1993: {ciclo['linhagem_historica_1993']['title']}\n"
                f"- Impacto Social e Trabalhista: {trab['empregos_diretos_formais']} empregos diretos + {trab['empregos_indiretos_estimados_to1993']} indiretos estimados.\n\n"
                f"{proj['municipio']}/{proj['uf']}, {data_str}\n"
                "Assinatura do Extensionista / Pesquisador (Unitins/UFT/FAPTO): _______________________________\n"
                "Assinatura do Proponente: _______________________________"
            ),
        },
        {
            "id": "DESPACHO_04_AGENCIA_FINANCEIRA_PROTOCOLO",
            "destinatario": ag_banco,
            "finalidade": "Ofício de Protocolo Oficial do Dossiê Eletrônico (SPDOC / e-FNO) e Abertura de Comitê de Crédito",
            "minuta_texto": (
                f"OFÍCIO DE PROTOCOLO DE CARTA CONSULTA E DOSSIÊ ELETRÔNICO (REF. {ref})\n"
                f"À {ag_banco}.\n\n"
                f"O proponente {proj['razao_social']} (CNPJ/CPF {proj['cnpj_ou_cpf']}) encaminha para protocolo formal e análise de crédito "
                f"o Dossiê Eletrônico estruturado nas pastas 00_REVISAO_BANCARIA a 05_CONTRATACAO ({cofre['total_ja_acumulados']}/"
                f"{cofre['total_documentos_mapeados']} documentos acumulados — {cofre['indice_acumulo_pct']}%), pleiteando financiamento de "
                f"{proj['financiamento_fmt']} sobre o investimento total de {proj['usos_total_fmt']} na linha {proj['fundo_competente']}.\n\n"
                f"{proj['municipio']}/{proj['uf']}, {data_str} — Protocolo Recebido por (Carimbo/Matrícula): _______________________________"
            ),
        },
    ]


def acumular_arquivos_obrigatorios(
    inp: Any,
    kpis: Dict[str, Any],
    proc: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Consolida o Cofre de Acúmulo de Arquivos Obrigatórios por fase e canal
    de obtenção (já acumulado no dossiê, emissão online imediata ou coleta
    presencial/técnica)."""
    d = _as_dict(inp)
    enquadramento = kpis.get("enquadramento_e_financiadores") or {}
    aplicado = checklist_documental.aplicar_checklist(d, enquadramento)

    proj_docs = ((proc or {}).get("projeto") or {}).get("documentacao_status") or {}
    anexos_proc = (proc or {}).get("anexos") or []
    anexos_por_doc: Dict[str, Dict[str, Any]] = {}
    avisos_renovacao_certidoes: List[Dict[str, Any]] = []
    for a in anexos_proc:
        if a.get("doc_id"):
            anexos_por_doc[str(a["doc_id"])] = a
        an_info = a.get("analise") or {}
        for av in an_info.get("avisos_renovacao") or []:
            avisos_renovacao_certidoes.append({
                "nome_arquivo": a.get("nome_arquivo"),
                "doc_id": a.get("doc_id"),
                "dias_ate_vencimento": an_info.get("dias_ate_vencimento"),
                "aviso": av,
            })

    ja_acumulados: List[Dict[str, Any]] = [
        {
            "doc_id": "plataforma:parecer_pre_protocolo",
            "documento": "Parecer de Revisão Bancária Pré-Protocolo (00_REVISAO_BANCARIA)",
            "fase": "projeto",
            "origem": "gerado_automaticamente_plataforma",
            "bloqueia_protocolo": False,
        },
        {
            "doc_id": "plataforma:projeto_definitivo_pdf_xlsx",
            "documento": "Projeto Técnico de Viabilidade Definitivo (PDF 25 seções + Planilha XLSX 16 abas + Payload e-FNO)",
            "fase": "projeto",
            "origem": "gerado_automaticamente_plataforma",
            "bloqueia_protocolo": True,
        },
        {
            "doc_id": "plataforma:pre_check_socioambiental",
            "documento": "Pré-Check Socioambiental BASA Ambiental (04_LICENCIAMENTO)",
            "fase": "licenciamento",
            "origem": "gerado_automaticamente_plataforma",
            "bloqueia_protocolo": False,
        },
    ]
    emissao_imediata_digital: List[Dict[str, Any]] = []
    coleta_presencial_ou_tecnica: List[Dict[str, Any]] = []

    from src.socioambiental import _norm_doc_key

    seen_doc_ids = {
        str(x.get("doc_id") or "").strip().lower()
        for x in ja_acumulados
        if x.get("doc_id")
    }
    seen_docs = {
        _norm_doc_key(x.get("documento") or "")
        for x in ja_acumulados
        if x.get("documento")
    }
    for bloco in aplicado.get("checklist") or []:
        for doc in bloco.get("documentos") or []:
            doc_id = str(doc.get("doc_id") or "").strip()
            nome_doc = str(doc.get("doc") or doc_id).strip()
            id_key = doc_id.lower()
            name_key = _norm_doc_key(nome_doc)
            if not doc_id or id_key in seen_doc_ids or (name_key and name_key in seen_docs):
                continue
            seen_doc_ids.add(id_key)
            if name_key:
                seen_docs.add(name_key)

            guia = doc.get("guia") or {}
            reg = proj_docs.get(doc_id) or {}
            status_reg = reg.get("status") if isinstance(reg, dict) else None
            anexo_real = anexos_por_doc.get(doc_id)

            if guia.get("origem") == "plataforma" or status_reg in ("pronto", "dispensado") or anexo_real:
                ja_acumulados.append({
                    "doc_id": doc_id,
                    "documento": nome_doc,
                    "fase": doc.get("fase") or "cadastro",
                    "origem": (
                        f"anexo_verificado ({anexo_real.get('nome_arquivo')})"
                        if anexo_real
                        else ("gerado_automaticamente_plataforma" if guia.get("origem") == "plataforma" else "status_confirmado")
                    ),
                    "bloqueia_protocolo": bool(doc.get("bloqueia_protocolo")),
                })
                continue

            low = nome_doc.lower()
            matched_link = None
            for kw, titulo_portal, url, instrucao in _LINKS_EMISSAO_IMEDIATA:
                if kw in low:
                    matched_link = (titulo_portal, url, instrucao)
                    break

            if matched_link:
                emissao_imediata_digital.append({
                    "doc_id": doc_id,
                    "documento": nome_doc,
                    "fase": doc.get("fase") or "cadastro",
                    "orgao_emissor": doc.get("orgao_emissor") or matched_link[0],
                    "url_emissao_direta": matched_link[1],
                    "como_obter_agora": matched_link[2],
                    "bloqueia_protocolo": bool(doc.get("bloqueia_protocolo")),
                })
            else:
                coleta_presencial_ou_tecnica.append({
                    "doc_id": doc_id,
                    "documento": nome_doc,
                    "fase": doc.get("fase") or "cadastro",
                    "orgao_emissor": doc.get("orgao_emissor") or "Proponente / Balcão Competente",
                    "base_legal": doc.get("base_legal") or "",
                    "detalhe_preparo": doc.get("detalhe") or "",
                    "bloqueia_protocolo": bool(doc.get("bloqueia_protocolo")),
                })

    total_itens = len(ja_acumulados) + len(emissao_imediata_digital) + len(coleta_presencial_ou_tecnica)
    indice_pct = round((len(ja_acumulados) / max(1, total_itens)) * 100.0, 1)
    bloqueantes_restantes = sum(
        1 for x in (emissao_imediata_digital + coleta_presencial_ou_tecnica) if x.get("bloqueia_protocolo")
    )

    return {
        "total_documentos_mapeados": total_itens,
        "total_ja_acumulados": len(ja_acumulados),
        "total_emissao_imediata_digital": len(emissao_imediata_digital),
        "total_coleta_presencial_ou_tecnica": len(coleta_presencial_ou_tecnica),
        "bloqueantes_protocolo_restantes": bloqueantes_restantes,
        "indice_acumulo_pct": indice_pct,
        "ja_acumulados": ja_acumulados,
        "emissao_imediata_digital": emissao_imediata_digital,
        "coleta_presencial_ou_tecnica": coleta_presencial_ou_tecnica,
        "avisos_renovacao_certidoes": avisos_renovacao_certidoes,
    }


def _roteiro_agencias_competentes(
    inp: Any,
    kpis: Dict[str, Any],
    cofre: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Monta o roteiro passo a passo das agências competentes onde as pessoas
    reais (proponente, consultor, agente municipal ou núcleo acadêmico) devem
    comparecer para finalizar o ciclo."""
    d = _as_dict(inp)
    municipio = str(d.get("municipio") or "Palmas").strip()
    uf = str(d.get("uf") or "TO").strip().upper()
    polo_basa = _resolver_polo_basa(municipio)
    enquadramento = kpis.get("enquadramento_e_financiadores") or {}
    fundo = str(enquadramento.get("fundo_constitucional_competente") or "FNO (Banco da Amazônia)")

    agencias: List[Dict[str, Any]] = [
        {
            "ordem": 1,
            "tipo": "BALCAO_DIGITAL_E_SALA_EMPREENDEDOR",
            "entidade_competente": f"Sala do Empreendedor / Prefeitura Municipal de {municipio}-{uf} + JUCETINS + Receita/SEFAZ/TST",
            "onde_ir": f"Atendimento Presencial na Prefeitura de {municipio} ou Balcão Único Digital (Simplifica TO / e-CAC / TST / Caixa)",
            "quem_procurar": "Agente de Desenvolvimento Municipal / Contador Responsável",
            "demanda_a_resolver": "Consolidar Certidões Trabalhistas e Fiscais (CNDT, CRF-FGTS, CND RFB/INSS, CND SEFAZ-TO, Certidão Municipal e Alvará de Localização)",
            "arquivos_para_levar": [
                "Cartão CNPJ e Contrato Social consolidado registrado na JUCETINS",
                "Documento de identificação (RG/CNH e CPF) dos sócios-administradores",
                "Comprovante de endereço atualizado do empreendimento (máx. 90 dias)",
            ],
            "comprovante_saida": "Pacote da pasta 01_CADASTRO 100% emitido e válido por no mínimo 30 dias.",
        },
        {
            "ordem": 2,
            "tipo": "ORGAO_AMBIENTAL_E_TECNICO",
            "entidade_competente": "Naturatins (Instituto Natureza do Tocantins) + CREA-TO / CAU-TO + Emater-TO",
            "onde_ir": f"Unidade Regional do Naturatins / Inspetoria do CREA-TO que atende {municipio}-{uf}",
            "quem_procurar": "Analista de Licenciamento Ambiental / Engenheiro Responsável Técnico",
            "demanda_a_resolver": "Emitir Licença Ambiental (LP/LI ou Declaração de Dispensa), Recibo do CAR/SICAR (se rural), ART de obra/instalação e 3 cotações formais dos fornecedores de CAPEX",
            "arquivos_para_levar": [
                "Pré-Check Socioambiental gerado pela plataforma (pasta 04_LICENCIAMENTO/Pre_Check_Socioambiental.md)",
                "Memorial descritivo das obras civis e cotações de máquinas/equipamentos",
                "Coordenadas geodésicas ou matrícula/CCIR do imóvel",
            ],
            "comprovante_saida": "Licença/Dispensa Ambiental + ART recolhida + FISA BASA Ambiental preenchida.",
        },
        {
            "ordem": 3,
            "tipo": "CARTORIO_REGISTRO_IMOVEIS",
            "entidade_competente": f"Cartório de Registro de Imóveis e Tabelionato de Notas da Comarca de {municipio}-{uf}",
            "onde_ir": f"Serventia Extrajudicial de Registro de Imóveis da Comarca de {municipio}",
            "quem_procurar": "Oficial de Registro / Escrevente de Certidões",
            "demanda_a_resolver": "Emitir Matrícula Atualizada e Certidão de Ônus Reais e Ações Reipersecutórias dos bens dados em garantia (máx. 30 dias)",
            "arquivos_para_levar": [
                "Número da matrícula do imóvel urbano/rural ou escritura pública",
                "Dados dos sócios avalistas e cônjuges (certidão de estado civil para outorga uxória)",
            ],
            "comprovante_saida": "Certidão de Inteiro Teor e Ônus Reais anexada na pasta 03_GARANTIA.",
        },
        {
            "ordem": 4,
            "tipo": "AGENCIA_FINANCEIRA_PROTOCOLO_FINAL",
            "entidade_competente": polo_basa["agencia"] if uf == "TO" else f"Agência Operadora — {fundo}",
            "onde_ir": f"{polo_basa['municipio_polo']} ({polo_basa['abrangencia']})",
            "quem_procurar": polo_basa["setor_atendimento"],
            "demanda_a_resolver": "Protocolo Oficial da Carta Consulta e do Dossiê Eletrônico Completo (SPDOC / e-FNO) para abertura da análise técnica e comitê de crédito",
            "arquivos_para_levar": [
                "Minuta de Despacho Formal impressa em 2 vias (para carimbo de protocolo no canhoto)",
                "Pen drive / arquivo `Dossie_Eletronico.zip` com as pastas 00_REVISAO_BANCARIA a 05_CONTRATACAO",
                "Projeto Definitivo de Viabilidade assinado + Planilha Bancária XLSX + Payload e-FNO",
            ],
            "comprovante_saida": "Número oficial de Protocolo SPDOC / e-FNO registrado em `POST /processos/{id}/despachar` na plataforma.",
        },
    ]
    return agencias


def _fechamento_ciclo_tabela_inicial(
    inp: Any,
    kpis: Dict[str, Any],
    trabalhista: Dict[str, Any],
    cofre: Dict[str, Any],
    proc: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Conecta o projeto e o despacho presencial de volta à Tabela Inicial
    (`viabilidade_graph.strategic_vectors`: 1993 ASPLAN → 2026 FNO → Tocantins 2045)."""
    from src import territorial

    d = _as_dict(inp)
    code = str(d.get("vetor_tocantins_2045_code") or "TOCANTINS_2045")
    vetores = {v["code"]: v for v in territorial.FALLBACK_VECTORS}
    vetor_atual = vetores.get(code) or vetores.get("TOCANTINS_2045") or territorial.FALLBACK_VECTORS[-1]
    vetor_1993 = vetores.get("PET_1993_2010") or territorial.FALLBACK_VECTORS[0]

    ind_viab = kpis.get("indicadores_viabilidade") or {}
    vpl = float(ind_viab.get("vpl_liquido_12aa_rs") or 0.0)
    icsd = float(
        ((kpis.get("solvencia_bancaria") or {}).get("politica") or {}).get("dscr_minimo_observado")
        or (kpis.get("solvencia_bancaria") or {}).get("icsd_minimo_operacional")
        or 0.0
    )
    pol_etapa2 = (kpis.get("solvencia_bancaria") or {}).get("politica") or {}
    piso_etapa2 = float(pol_etapa2.get("piso_dscr") or pol_etapa2.get("piso_dscr_aplicado") or 1.30)
    status_proc = (proc or {}).get("status") or "em_preparacao"

    etapas = [
        {
            "etapa": 1,
            "nome": "Diagnóstico Territorial e Vocação (Tabela Inicial 1993 → 2045)",
            "referencia_tabela_inicial": f"{vetor_atual['code']} — {vetor_atual['title']} ({vetor_atual['horizon']})",
            "linhagem_1993": vetor_1993["title"] if vetor_1993 else "Plano Estratégico do Tocantins 1993–2010 (ASPLAN)",
            "concluida": True,
        },
        {
            "etapa": 2,
            "nome": "Engenharia Financeira Determinística no Grafo DAG (Usos ≡ Fontes)",
            "referencia_tabela_inicial": f"VPL {_fmt_brl(vpl)} | ICSD Mínimo {icsd:.2f}x (piso política {piso_etapa2:.2f}x)",
            "concluida": vpl > 0 and icsd >= piso_etapa2,
        },
        {
            "etapa": 3,
            "nome": "Revisão do Plano e Otimização dos Processos Trabalhistas",
            "referencia_tabela_inicial": (
                f"{trabalhista['empregos_diretos_formais']} empregos diretos + "
                f"{trabalhista['empregos_indiretos_estimados_to1993']} indiretos (+70% matriz ASPLAN 1993)"
            ),
            "concluida": True,
        },
        {
            "etapa": 4,
            "nome": "Acúmulo de Arquivos Obrigatórios no Cofre do Dossiê",
            "referencia_tabela_inicial": (
                f"{cofre['total_ja_acumulados']}/{cofre['total_documentos_mapeados']} "
                f"arquivos acumulados ({cofre['indice_acumulo_pct']}%)"
            ),
            "concluida": cofre["bloqueantes_protocolo_restantes"] == 0,
        },
        {
            "etapa": 5,
            "nome": "Despacho Preparado e Protocolo nas Agências Competentes",
            "referencia_tabela_inicial": f"Status operacional: {status_proc}",
            "concluida": status_proc in ("despachado", "concluido"),
        },
    ]

    return {
        "vetor_tabela_inicial": vetor_atual,
        "linhagem_historica_1993": vetor_1993,
        "etapas_ciclo": etapas,
        "etapas_concluidas": sum(1 for e in etapas if e["concluida"]),
        "total_etapas": len(etapas),
        "proxima_etapa_humana": (
            "Emitir certidões digitais pendentes (CNDT/CRF-FGTS/RFB) e comparecer à agência competente com a Minuta de Despacho"
            if status_proc not in ("despachado", "concluido")
            else "Acompanhar análise técnica e liberação das parcelas junto ao agente financeiro"
        ),
    }


def calcular_score_prontidao_protocolo(
    kpis: Dict[str, Any],
    trabalhista: Dict[str, Any],
    cofre: Dict[str, Any],
) -> Dict[str, Any]:
    """Calcula o Score de Prontidão para Protocolo Bancário (0 a 100 pontos),
    decomposto em 4 pilares auditáveis pelos 5 Cs do Crédito:
      1) Fechamento Contábil e Viabilidade DAG (`Usos == Fontes` e `VPL > 0`): 25 pts
      2) Solvência e Cobertura da Dívida (`ICSD-CFADS >= piso da política` + Folga Bodmer): 25 pts
      3) Conformidade Trabalhista e Previdenciária (Quadro + CNDT/FGTS/RFB): 25 pts
      4) Acúmulo de Arquivos Obrigatórios no Cofre Documental: 25 pts
    """
    usos = kpis.get("usos_e_fontes") or {}
    ind = kpis.get("indicadores_viabilidade") or {}
    solv = kpis.get("solvencia_bancaria") or {}

    usos_tot = float(usos.get("usos_total_rs") or 0.0)
    fontes_tot = float(usos.get("fontes_total_rs") or usos_tot)
    vpl = float(ind.get("vpl_liquido_12aa_rs") or 0.0)
    fechamento_ok = usos_tot > 0 and abs(usos_tot - fontes_tot) < 0.05

    pts_contabil = (15.0 if fechamento_ok else 0.0) + (10.0 if vpl > 0 else 0.0)

    icsd_min = float(
        (solv.get("politica") or {}).get("dscr_minimo_observado")
        or solv.get("icsd_minimo_operacional")
        or 0.0
    )
    pol_score = solv.get("politica") or {}
    piso_dscr = float(pol_score.get("piso_dscr") or pol_score.get("piso_dscr_aplicado") or 1.30)
    if icsd_min >= piso_dscr:
        pts_solvencia = 25.0
    elif icsd_min >= 1.0:
        pts_solvencia = 12.5
    else:
        pts_solvencia = 0.0

    obs = trabalhista.get("obrigacoes_trabalhistas") or []
    verificadas = sum(1 for o in obs[:3] if o.get("status") == "verificado")
    pts_trabalhista = 10.0 + (verificadas / 3.0) * 15.0  # 10 pts pela modelagem CLT/encargos + 5 pts por certidão federal

    indice_acumulo = float(cofre.get("indice_acumulo_pct") or 0.0)
    pts_cofre = round(min(25.0, (indice_acumulo / 100.0) * 25.0), 2)

    score_total = round(pts_contabil + pts_solvencia + pts_trabalhista + pts_cofre, 1)
    if score_total >= 85.0:
        faixa = "PRONTO_PARA_PROTOCOLO_IMEDIATO"
    elif score_total >= 60.0:
        faixa = "APTO_COM_EMISSAO_DIGITAL_DE_CERTIDOES"
    else:
        faixa = "EM_PREPARACAO_DOCUMENTAL_OU_ESTRUTURAL"

    return {
        "score_0_100": score_total,
        "faixa_prontidao": faixa,
        "pilares": {
            "fechamento_contabil_e_vpl_25": round(pts_contabil, 1),
            "solvencia_dscr_bodmer_25": round(pts_solvencia, 1),
            "conformidade_trabalhista_25": round(pts_trabalhista, 1),
            "cofre_arquivos_obrigatorios_25": round(pts_cofre, 1),
        },
    }


def render_minuta_despacho_agencia_md(pacote: Dict[str, Any]) -> str:
    """Renderiza a Minuta de Despacho Formal + Guia de Comparecimento às
    Agências Competentes + Canhoto de Protocolo Presencial em Markdown/A4."""
    proj = pacote["resumo_projeto"]
    trab = pacote["revisao_plano_e_processos_trabalhistas"]
    cofre = pacote["cofre_acumulo_arquivos_obrigatorios"]
    agencias = pacote["roteiro_agencias_competentes"]
    ciclo = pacote["fechamento_ciclo_tabela_inicial"]
    agencia_principal = agencias[-1] if agencias else {}

    linhas = [
        "# DESPACHO EXECUTIVO DE ENCAMINHAMENTO À AGÊNCIA COMPETENTE",
        f"**Plataforma Desenvolve TO — Planejamento Estratégico Tocantins 2045**",
        "",
        f"- **Data de Emissão**: {pacote['gerado_em'][:10]}",
        f"- **Processo / Referência**: `{pacote.get('numero_processo') or pacote.get('project_id') or 'PRE-PROTOCOLO'}`",
        f"- **Ao(À)**: **{agencia_principal.get('entidade_competente', 'Agência de Fomento Competente')}**",
        f"- **Setor / Destinatário**: {agencia_principal.get('quem_procurar', 'Gerência de Fomento e Crédito')}",
        f"- **Município de Jurisdição**: {proj['municipio']}/{proj['uf']}",
        "",
        "---",
        "",
        "## 1. IDENTIFICAÇÃO DO PROPONENTE E ENQUADRAMENTO NA TABELA INICIAL (1993 → 2026 → 2045)",
        "",
        f"Encaminhamos para protocolo, recepção documental e abertura de análise técnica e creditícia o dossiê completo do empreendimento **{proj['razao_social']}** (CNPJ/CPF: `{proj['cnpj_ou_cpf']}`), voltado à produção/operação de **{proj['produto_principal']}** no município de **{proj['municipio']}/{proj['uf']}**.",
        "",
        f"- **Vetor da Tabela Inicial (`strategic_vectors`)**: `{ciclo['vetor_tabela_inicial']['code']}` — {ciclo['vetor_tabela_inicial']['title']}",
        f"- **Fundo Constitucional / Linha Competente**: {proj['fundo_competente']}",
        f"- **Investimento Total (Usos ≡ Fontes)**: {proj['usos_total_fmt']} (Financiamento pleiteado: {proj['financiamento_fmt']})",
        f"- **Indicadores Auditados no Grafo DAG**: VPL {proj['vpl_fmt']} | TIR {proj['tir_fmt']} | ICSD Mínimo {proj['icsd_min']:.2f}x (Folga de Caixa Tolerável Bodmer: {proj.get('folga_caixa_toleravel_bodmer_pct', 0.0):.2f}%)",
        "",
        "## 2. REVISÃO DO PLANO E CONFORMIDADE TRABALHISTA / PREVIDENCIÁRIA",
        "",
        f"- **Geração de Empregos Diretos Formais**: **{trab['empregos_diretos_formais']} posto(s)** (+ **{trab['empregos_indiretos_estimados_to1993']} indiretos estimados** pela matriz de encadeamento ASPLAN 1993)",
        f"- **Folha Anual Consolidada (MOD + MOI + Pró-Labore)**: {_fmt_brl(trab['folha_anual_total_rs'])} (Encargos sociais: {trab['encargos_sociais_pct']:.1f}%)",
        f"- **Investimento por Emprego Direto Gerado**: {_fmt_brl(trab['investimento_por_emprego_direto_rs'])}",
        "",
        "### 2.1 Quadro de Obrigações Trabalhistas e Certidões Obrigatórias",
        "",
        "| Código | Obrigação / Certidão | Órgão | Status | Emissão Rápida |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for ob in trab["obrigacoes_trabalhistas"]:
        linhas.append(
            f"| `{ob['codigo']}` | {ob['titulo']} ({ob['base_legal']}) | {ob['orgao']} | **{ob['status'].upper()}** | {ob['url_emissao']} |"
        )

    linhas += [
        "",
        "### 2.2 Parecer de Revisão Preventiva do Plano de Negócios",
        "",
    ]
    for pt in trab["pontos_revisao_plano"]:
        linhas.append(f"- **{pt['eixo']}**: {pt['diagnostico']} → *Ação*: {pt['acao_recomendada']}")

    sens = trab.get("sensibilidade_solvencia_estresse") or {}
    if sens.get("diagnostico_comite"):
        linhas += [
            "",
            "### 2.3 Sensibilidade de Solvência sob Estresse (DSCR-CFADS e Folga de Bodmer)",
            "",
            f"- **Diagnóstico de Resiliência**: {sens['diagnostico_comite']}",
        ]

    gar = pacote.get("cobertura_garantias_bancarias") or {}
    if gar:
        comp_gar = gar.get("composicao_garantias_reais") or {}
        fg = gar.get("fundo_garantidor_complementar") or {}
        fases = gar.get("garantias_por_fase") or {}
        cob_ini = gar.get("cobertura_inicial") or {}
        cob_fin = gar.get("cobertura_final") or {}
        em_ser = gar.get("responsabilidades_em_ser_basa") or {}
        piso_linha = gar.get("piso_por_linha") or {}
        escada = gar.get("avaliacao_imoveis_escada") or {}
        linhas += [
            "",
            f"### 2.4 Cobertura de Garantias Reais Estruturadas (Inicial vs. Final — Piso {gar['piso_normativo_fno_basa_pct']:.0f}% {piso_linha.get('modalidade_linha', 'FNO')})",
            "",
            f"- **Separação Oficial por Fase**: Preexistentes {_fmt_brl(fases.get('preexistentes_brutas_rs', 0.0))} "
            f"(− Ônus 1,3× em ser BASA: {_fmt_brl(em_ser.get('garantias_comprometidas_130pct_rs', 0.0))} = "
            f"Líquidas {_fmt_brl(fases.get('preexistentes_liquidas_rs', 0.0))}) | "
            f"A Adquirir (Máq./Equip./Veíc.): {_fmt_brl(fases.get('a_adquirir_rs', 0.0))} | "
            f"Progressivas (Obras a Construir): {_fmt_brl(fases.get('progressivas_rs', 0.0))}",
            f"- **Garantia Inicial (exclui obras a construir)**: {cob_ini.get('valor_liquido_fmt', 'R$ 0,00')} "
            f"(**{cob_ini.get('indice_pct', 0.0):.2f}%** vs. piso {cob_ini.get('piso_pct', gar['piso_normativo_fno_basa_pct']):.0f}% → **{cob_ini.get('veredito_checkup', '—')}**)",
            f"- **Garantia Final / Reais Totais (inclui progressivas)**: {gar['garantias_reais_totais_fmt']} "
            f"(Imóvel/Terreno/Obras Civis: {comp_gar.get('imovel_terreno_obras_total_fmt', 'R$ 0,00')} + "
            f"Alienação Fiduciária de Máquinas/Equipamentos: {comp_gar.get('alienacao_maquinas_equipamentos_total_fmt', 'R$ 0,00')})",
            f"- **Índice de Cobertura por Garantias Reais**: **{gar['indice_cobertura_garantias_pct']:.2f}%** "
            f"frente ao financiamento de {gar['financiamento_pleiteado_fmt']} "
            f"(Piso normativo {piso_linha.get('modalidade_linha', 'FNO/BASA')}: {gar['piso_normativo_fno_basa_pct']:.0f}% = {gar['garantia_minima_exigida_130pct_fmt']} → **{cob_fin.get('veredito_checkup', '—')}**)",
            f"- **Escada de Avaliação de Imóveis (ROV / ABNT NBR 14.653 / BASA)**: Exigência máxima **{escada.get('exigencia_maxima', 'NAO_APLICAVEL')}** "
            f"(Maior imóvel: {_fmt_brl(escada.get('maior_valor_imovel_rs', 0.0))} · ROV até R$ 500k rural | Laudo NBR 14.653 > R$ 500k | Validação técnica BASA > R$ 1M)",
            f"- **Aval Complementar de Fundo Garantidor (`FGO Pronampe` / `FGI BNDES` / `FAMPE Sebrae` até 80%)**: "
            f"**{'EXIGIDO' if gar['exige_aval_fundo_garantidor'] else 'DISPENSADO (COBERTURA REAL ATENDE PISO)'}** "
            f"— Complemento sugerido: {fg.get('aval_complementar_recomendado_fmt', 'R$ 0,00')} "
            f"(Cobertura combinada: {fg.get('indice_cobertura_combinada_pct', 0.0):.2f}%)",
            f"- **Parecer de Garantias**: {gar['parecer_comite_garantias']}",
        ]

    inc_est = pacote.get("enquadramento_incentivos_estaduais_to") or {}
    finam_est = inc_est.get("incentivo_federal_finam_sudam") or {}
    if inc_est.get("elegivel_incentivo_estadual") or finam_est.get("elegivel"):
        alerta_ibs = inc_est.get("alerta_transicao_ibs_2029_2032") or {}
        linhas += [
            "",
            "### 2.5 Enquadramento Fiscal Estadual (SICS-TO / TARE-TO) e Incentivo Federal FINAM/SUDAM",
            "",
        ]
        if inc_est.get("elegivel_incentivo_estadual"):
            linhas += [
                f"- **Programa Recomendado**: {inc_est.get('programa_recomendado')} (Tipologia PNDR: {inc_est.get('tipologia_pndr')})",
                f"- **Redução Tributária Estimada**: ICMS nominal de {inc_est.get('aliquota_icms_nominal_pct', 17.0):.1f}% para carga efetiva de {inc_est.get('aliquota_efetiva_recomendada_pct', 4.25):.2f}% ({_fmt_brl(inc_est.get('economia_icms_anual_estimada_rs', 0.0))}/ano no Ano 1)",
            ]
            if alerta_ibs.get("mensagem"):
                linhas.append(f"- **Alerta Transição ICMS → IBS (2029–2032)**: {alerta_ibs['mensagem']}")
        if finam_est:
            linhas.append(
                f"- **FINAM / SUDAM (Lei nº 9.532/1997)**: "
                f"{'ELEGÍVEL (Lucro Real: 18% IR FINAM + redução de 75% IRPJ)' if finam_est.get('elegivel') else finam_est.get('motivo_enquadramento', 'Inelegível fora do Lucro Real')}"
            )

    cg_fleuriet = pacote.get("ciclo_financeiro_capital_giro") or {}
    if cg_fleuriet:
        linhas += [
            "",
            "### 2.6 Memória Analítica de Capital de Giro e Ciclo Financeiro (Modelo Fleuriet)",
            "",
            f"- **NCG Ano 1 → Maturidade**: {cg_fleuriet.get('ncg_ano1_fmt')} → {cg_fleuriet.get('ncg_maturidade_fmt')} (Cobertura de {cg_fleuriet.get('dias_faturamento_cobertos_ano1', 0.0):.1f} dias de faturamento no Ano 1)",
            f"- **Ciclo Operacional / Financeiro**: {cg_fleuriet.get('ciclo_operacional_dias', 0.0):.1f} dias / **{cg_fleuriet.get('ciclo_financeiro_dias', 0.0):.1f} dias** (Giro associado FNO: {cg_fleuriet.get('financiamento_giro_associado_fmt')})",
        ]

    aud_prazos = pacote.get("auditoria_prazos_carencia_payback") or {}
    if aud_prazos:
        marco_70_txt = (
            f"Ano {aud_prazos['ano_atinge_70pct']} ({aud_prazos['meses_ate_70pct']:.0f} meses, "
            f"{aud_prazos['ocupacao_no_marco_70pct']:.1f}%)"
            if aud_prazos.get("atinge_70pct_no_horizonte")
            else "Não atinge 70% no horizonte"
        )
        _pb_anos_aud = aud_prazos.get("payback_descontado_anos")
        _pb_meses_aud = aud_prazos.get("payback_descontado_meses")
        payback_audit_txt = (
            f"**{_pb_anos_aud:.2f} anos** ({_pb_meses_aud:.1f} meses)"
            if isinstance(_pb_anos_aud, (int, float)) and isinstance(_pb_meses_aud, (int, float))
            else "**não alcançado no horizonte**"
        )
        _folga_anos = aud_prazos.get("folga_quitacao_anos")
        _folga_meses = aud_prazos.get("folga_quitacao_meses")
        folga_audit_txt = (
            f"**{_folga_anos:.2f} anos** ({_folga_meses:.1f} meses)"
            if isinstance(_folga_anos, (int, float)) and isinstance(_folga_meses, (int, float))
            else "**não se aplica**"
        )
        linhas += [
            "",
            "### 2.7 Auditoria de Carência, Amortização FNO e Payback Descontado vs. Ramp-Up",
            "",
            f"- **Carência vs. Ramp-Up (>= 70%)**: Carência de **{aud_prazos.get('carencia_meses', 0.0):.0f} meses** "
            f"({aud_prazos.get('carencia_anos', 0.0):.1f} ano(s)) frente ao marco de 70% em **{marco_70_txt}** "
            f"— Cobre ramp-up: **{'SIM' if aud_prazos.get('carencia_cobre_rampup_70pct') else 'NÃO (requer atenção na Carta Consulta)'}**",
            f"- **Payback Descontado vs. Prazo Total**: {payback_audit_txt} "
            f"contra prazo total de "
            f"**{aud_prazos.get('prazo_total_financiamento_anos', 0.0):.2f} anos** "
            f"({aud_prazos.get('prazo_total_financiamento_meses', 0.0):.0f} meses) — Folga de quitação: "
            f"{folga_audit_txt} "
            f"[Status: `{aud_prazos.get('status_auditoria_prazos')}`]",
        ]
        for rec in aud_prazos.get("recomendacoes_carta_consulta") or []:
            linhas.append(f"  - *Recomendação FNO/BASA*: {rec}")

    linhas += [
        "",
        "## 3. INVENTÁRIO DE ACÚMULO DE ARQUIVOS OBRIGATÓRIOS NO DOSSIÊ",
        "",
        f"Progresso de acúmulo documental: **{cofre['total_ja_acumulados']}/{cofre['total_documentos_mapeados']} documentos acumulados ({cofre['indice_acumulo_pct']}%)**.",
        "",
        "### 3.1 Arquivos Já Acumulados no Dossiê Eletrônico",
        "",
    ]
    for doc in cofre["ja_acumulados"]:
        linhas.append(f"- [x] **[{doc['fase'].upper()}]** {doc['documento']} *(Origem: {doc['origem']})*")

    if cofre["emissao_imediata_digital"]:
        linhas += [
            "",
            "### 3.2 Certidões de Emissão Digital Imediata (Emitir Antes de Sair para a Agência)",
            "",
        ]
        for doc in cofre["emissao_imediata_digital"]:
            bloq = " **[BLOQUEIA PROTOCOLO]**" if doc["bloqueia_protocolo"] else ""
            linhas.append(
                f"- [ ] **[{doc['fase'].upper()}]** {doc['documento']}{bloq} — Emitir em: {doc['url_emissao_direta']}"
            )

    if cofre["coleta_presencial_ou_tecnica"]:
        linhas += [
            "",
            "### 3.3 Documentos de Coleta Presencial / Assinatura Técnica",
            "",
        ]
        for doc in cofre["coleta_presencial_ou_tecnica"]:
            bloq = " **[BLOQUEIA PROTOCOLO]**" if doc["bloqueia_protocolo"] else ""
            linhas.append(
                f"- [ ] **[{doc['fase'].upper()}]** {doc['documento']}{bloq} *(Emissor: {doc['orgao_emissor']})*"
            )

    linhas += [
        "",
        "## 4. ROTEIRO DE COMPASSOS E AGÊNCIAS COMPETENTES PARA O PORTADOR (PESSOA REAL)",
        "",
    ]
    for ag in agencias:
        linhas += [
            f"### Passo {ag['ordem']} — {ag['entidade_competente']}",
            f"- **Onde comparecer**: {ag['onde_ir']}",
            f"- **Quem procurar**: {ag['quem_procurar']}",
            f"- **O que resolver**: {ag['demanda_a_resolver']}",
            f"- **O que levar em mãos**: {'; '.join(ag['arquivos_para_levar'])}",
            f"- **O que trazer de volta**: {ag['comprovante_saida']}",
            "",
        ]

    linhas += [
        "---",
        "",
        "## 5. MINUTAS ESPECÍFICAS POR ENTIDADE ENVOLVIDA (PREFEITURA, AMBIENTAL, TRIPARTITE TO-2045 E BANCO)",
        "",
    ]
    for dp in pacote.get("despachos_por_entidade") or []:
        linhas += [
            f"### {dp['id']} — {dp['destinatario']}",
            f"**Finalidade**: {dp['finalidade']}",
            "",
            "```text",
            dp["minuta_texto"],
            "```",
            "",
        ]

    linhas += [
        "---",
        "",
        "## 6. REQUERIMENTO DE PROTOCOLO E CANHOTO DE RECEBIMENTO NA AGÊNCIA",
        "",
        "Pelo presente instrumento, o proponente abaixo identificado requer a recepção formal da Carta Consulta e do Dossiê Eletrônico de Viabilidade Técnico-Econômico-Financeira para enquadramento e análise junto a esta agência competente.",
        "",
        "Local e Data: ____________________________, ____ de __________________ de 2026.",
        "",
        "Assinatura do Proponente / Representante Legal: _________________________________________",
        "",
        "---",
        "### ✂️ CANHOTO DE PROTOCOLO PRESENCIAL (DESTACAR / CARIMBAR NA AGÊNCIA COMPETENTE)",
        "| Campo de Controle | Preenchimento pela Agência / Entidade Competente |",
        "| :--- | :--- |",
        f"| **Proponente / CNPJ-CPF** | {proj['razao_social']} (`{proj['cnpj_ou_cpf']}`) |",
        f"| **Agência Recebedora** | {agencia_principal.get('entidade_competente', '____________________________________')} |",
        "| **Nº do Protocolo (SPDOC / e-FNO / SEI)** | `____________________________________________________` |",
        "| **Nome e Matrícula do Atendente** | `____________________________________________________` |",
        "| **Data, Hora e Carimbo de Recepção** | `____/____/2026 às ____:____h` |",
        "",
    ]
    return "\n".join(linhas)


def render_resumo_whatsapp_portador(pacote: Dict[str, Any]) -> str:
    """Gera o resumo compacto e mobile-ready (WhatsApp) para o portador real
    (produtor rural, industrial, extensionista Unitins/UFT ou agente da Sala do
    Empreendedor) levar no celular ao comparecer nas agências competentes."""
    proj = pacote["resumo_projeto"]
    trab = pacote["revisao_plano_e_processos_trabalhistas"]
    cofre = pacote["cofre_acumulo_arquivos_obrigatorios"]
    agencias = pacote["roteiro_agencias_competentes"]
    ciclo = pacote["fechamento_ciclo_tabela_inicial"]
    ref = pacote.get("numero_processo") or pacote.get("project_id") or "PRE-PROTOCOLO"

    linhas: List[str] = [
        f"📲 *ROTEIRO DO PORTADOR — DESENVOLVE TO (REF. {ref})*",
        f"🏢 *{proj['razao_social']}* ({proj['municipio']}/{proj['uf']})",
        f"🎯 *Projeto:* {proj['produto_principal']} · {proj['fundo_competente']}",
        (
            f"💰 *Investimento (Usos ≡ Fontes):* {proj['usos_total_fmt']} "
            f"(Financiamento: {proj['financiamento_fmt']}) · "
            f"VPL: {proj['vpl_fmt']} · TIR: {proj['tir_fmt']} · "
            f"DSCR mín.: {proj['icsd_min']:.2f}x (Folga Bodmer: {proj['folga_caixa_toleravel_bodmer_pct']:.1f}%)"
        ),
        (
            f"👷 *Empregos e Conformidade Trabalhista:* "
            f"{trab['empregos_diretos_formais']} diretos + "
            f"{trab['empregos_indiretos_estimados_to1993']} indiretos (Matriz 1993) · "
            f"Status: *{'REGULAR' if trab.get('pronto_conformidade_trabalhista') else 'PENDENTE CERTIDÕES'}*"
        ),
        (
            f"📁 *Cofre Documental:* {cofre['total_ja_acumulados']}/"
            f"{cofre['total_documentos_mapeados']} arquivos acumulados ({cofre['indice_acumulo_pct']}%)"
        ),
    ]

    avisos_renov = trab.get("avisos_renovacao_certidoes") or []
    if avisos_renov:
        linhas.append("")
        linhas.append("⚠️ *ALERTA DE RENOVAÇÃO DE CERTIDÕES (<= 15 DIAS):*")
        for av in avisos_renov:
            linhas.append(
                f"• *{av['codigo']}*: vence em {av['dias_ate_vencimento']} dia(s) ({av['validade_ate']}) — reemitir: {av['url_emissao']}"
            )

    if cofre.get("emissao_imediata_digital"):
        linhas.append("")
        linhas.append("🌐 *1. EMITIR NO CELULAR/COMPUTADOR ANTES DE SAIR:*")
        for doc in cofre["emissao_imediata_digital"][:6]:
            linhas.append(f"• {doc['documento']} → {doc['url_emissao_direta']}")

    linhas.append("")
    linhas.append("🏛️ *2. PASSO A PASSO NAS AGÊNCIAS COMPETENTES:*")
    for ag in agencias:
        linhas.append(
            f"*{ag['ordem']}. {ag['entidade_competente']}*\n"
            f"   📍 *Onde:* {ag['onde_ir']}\n"
            f"   👤 *Procurar:* {ag['quem_procurar']}\n"
            f"   📋 *Levar:* {'; '.join(ag['arquivos_para_levar'][:3])}\n"
            f"   ✅ *Trazer:* {ag['comprovante_saida']}"
        )

    linhas.append("")
    linhas.append(
        f"🔄 *Ciclo Tabela Inicial (1993 → 2026 → 2045):* "
        f"{ciclo['etapas_concluidas']}/{ciclo['total_etapas']} etapas concluídas · "
        f"Próximo passo: _{ciclo['proxima_etapa_humana']}_"
    )
    return "\n".join(linhas)


def build_agency_dispatch_package(
    kpis: Dict[str, Any],
    inp: Any,
    proc: Optional[Dict[str, Any]] = None,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Constrói o pacote completo de Revisão Trabalhista/Plano + Acúmulo de
    Arquivos Obrigatórios + Roteiro de Agências Competentes + Fechamento do
    Ciclo da Tabela Inicial + Minuta de Despacho pronta para impressão."""
    d = _as_dict(inp)
    usos = kpis.get("usos_e_fontes") or {}
    ind = kpis.get("indicadores_viabilidade") or {}
    enq = kpis.get("enquadramento_e_financiadores") or {}
    solv = kpis.get("solvencia_bancaria") or {}

    icsd_min = float(
        (solv.get("politica") or {}).get("dscr_minimo_observado")
        or solv.get("icsd_minimo_operacional")
        or 0.0
    )
    folga_bodmer_pct = (
        round(max(0.0, (icsd_min - 1.0) / icsd_min) * 100.0, 2)
        if icsd_min > 1.0
        else 0.0
    )

    resumo_projeto = {
        "razao_social": d.get("razao_social") or "Empreendimento Proponente",
        "cnpj_ou_cpf": d.get("cnpj_ou_cpf") or "Não informado",
        "municipio": d.get("municipio") or "Palmas",
        "uf": d.get("uf") or "TO",
        "produto_principal": d.get("produto_principal") or "Produção Agroindustrial",
        "setor": d.get("setor") or "INDUSTRIA",
        "fundo_competente": enq.get("fundo_constitucional_competente") or "FNO — Banco da Amazônia (BASA)",
        "usos_total_rs": float(usos.get("usos_total_rs") or 0.0),
        "usos_total_fmt": _fmt_brl(usos.get("usos_total_rs") or 0.0),
        "financiamento_rs": float(usos.get("financiamento_fomento_rs") or 0.0),
        "financiamento_fmt": _fmt_brl(usos.get("financiamento_fomento_rs") or 0.0),
        "vpl_rs": float(ind.get("vpl_liquido_12aa_rs") or 0.0),
        "vpl_fmt": _fmt_brl(ind.get("vpl_liquido_12aa_rs") or 0.0),
        "tir_pct": (
            float(ind["tir_interna_6_anos_pct"])
            if isinstance(ind.get("tir_interna_6_anos_pct"), (int, float))
            else None
        ),
        "tir_fmt": (
            f"{float(ind['tir_interna_6_anos_pct']):.2f}% a.a."
            if isinstance(ind.get("tir_interna_6_anos_pct"), (int, float))
            else "indefinida/ambígua (decisão pelo VPL)"
        ),
        "icsd_min": icsd_min,
        "folga_caixa_toleravel_bodmer_pct": folga_bodmer_pct,
    }

    trabalhista = avaliar_conformidade_trabalhista_e_plano(inp, kpis, proc=proc)
    cofre = acumular_arquivos_obrigatorios(inp, kpis, proc=proc)
    agencias = _roteiro_agencias_competentes(inp, kpis, cofre)
    ciclo = _fechamento_ciclo_tabela_inicial(inp, kpis, trabalhista, cofre, proc=proc)
    prontidao_score = calcular_score_prontidao_protocolo(kpis, trabalhista, cofre)
    cobertura_garantias = avaliar_cobertura_garantias_bancarias(inp, kpis)
    incentivos_estaduais = avaliar_enquadramento_incentivos_estaduais_to(inp, kpis)
    ciclo_giro = avaliar_ciclo_financeiro_capital_giro(inp, kpis)
    auditoria_prazos = auditar_prazos_carencia_e_payback(inp, kpis)
    resumo_projeto["score_prontidao_protocolo_0_100"] = prontidao_score["score_0_100"]
    resumo_projeto["faixa_prontidao_protocolo"] = prontidao_score["faixa_prontidao"]
    resumo_projeto["indice_cobertura_garantias_pct"] = cobertura_garantias["indice_cobertura_garantias_pct"]
    resumo_projeto["exige_aval_fundo_garantidor"] = cobertura_garantias["exige_aval_fundo_garantidor"]

    pacote: Dict[str, Any] = {
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "project_id": project_id or (proc or {}).get("project_id"),
        "processo_id": (proc or {}).get("id"),
        "numero_processo": (proc or {}).get("numero"),
        "resumo_projeto": resumo_projeto,
        "score_prontidao_protocolo": prontidao_score,
        "cobertura_garantias_bancarias": cobertura_garantias,
        "enquadramento_incentivos_estaduais_to": incentivos_estaduais,
        "ciclo_financeiro_capital_giro": ciclo_giro,
        "auditoria_prazos_carencia_payback": auditoria_prazos,
        "revisao_plano_e_processos_trabalhistas": trabalhista,
        "cofre_acumulo_arquivos_obrigatorios": cofre,
        "roteiro_agencias_competentes": agencias,
        "fechamento_ciclo_tabela_inicial": ciclo,
    }
    pacote["despachos_por_entidade"] = gerar_despachos_por_entidade(pacote)
    pacote["minuta_despacho_agencia_md"] = render_minuta_despacho_agencia_md(pacote)
    pacote["resumo_whatsapp_portador"] = render_resumo_whatsapp_portador(pacote)
    return pacote
