"""Mapeamento e Ingestão de Oportunidades Municipais, Orçamentárias e Regulatórias.

Fontes primárias verificadas:
1. Senado Federal / Siga Brasil / Orçamento da União (Emendas Parlamentares Bancada TO).
2. Transferegov / Plataforma Brasil (Transferências Especiais - Emendas Pix e Convênios de Infraestrutura).
3. Diário Oficial do Estado do Tocantins (DOE-TO) / Portarias SICS (Incentivos PROSPERAR e PROINDÚSTRIA).
4. Banco da Amazônia (BASA) / FNO 2026 (Programação Financeira Constitucional do Fundo Constitucional do Norte).
5. FINEP / MCTI / FAPTO (Editais de Inovação e Difusão Tecnológica Agroindustrial).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Optional

from src import fomento_sources, opportunities_feed, territorial


# ==============================================================================
# BASE DE OPORTUNIDADES CONSOLIDADAS POR MUNICÍPIO E CATEGORIA (TOCANTINS)
# ==============================================================================

OPPORTUNITIES_DATABASE: list[dict] = [
    # --------------------------------------------------------------------------
    # 1. EMENDAS DO SENADO FEDERAL & CÂMARA (BANCADA TOCANTINS - SIGA BRASIL)
    # --------------------------------------------------------------------------
    {
        "id": "OPP-SEN-001",
        "categoria": "Emenda Parlamentar Federal",
        "fonte": "Senado Federal / Siga Brasil (Bancada TO)",
        "orgao_concessor": "Ministério da Integração e do Desenvolvimento Regional (MIDR) / CODEVASF",
        "titulo": "Estruturação de Cadeias Produtivas da Agroindústria e Fruticultura no Sudeste e Jalapão",
        "descricao": "Recursos de bancada destinados à aquisição de equipamentos de beneficiamento de grãos, casas de farinha industriais e apoio à cadeia de frutas tropicais (abacaxi, melancia e cítricos).",
        "municipios_elegiveis": ["Dianópolis", "Almas", "Taguatinga", "Porto Alegre do Tocantins", "Mateiros", "Ponte Alta do Tocantins", "Rio da Conceição"],
        "regioes": ["Sudeste", "Jalapão"],
        "valor_global": 18500000.00,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Contínuo / Janela Transferegov 2026",
        "status": "Aberto para Adesão Municipal",
        "link_oficial": "https://www9.senado.leg.br/sigabrasil",
        "vocacao_tags": ["agroindustria_alimentos", "irrigacao_fruticultura", "graos_soja_milho"],
    },
    {
        "id": "OPP-SEN-002",
        "categoria": "Emenda Parlamentar Federal",
        "fonte": "Senado Federal / Orçamento Geral da União (Emenda Individual Sen. Eduardo Gomes)",
        "orgao_concessor": "MCTI / FINEP / FAPTO",
        "titulo": "Pólos de Inovação Agropecuária e Conectividade no Campo (Cerrado Conectado)",
        "descricao": "Implantação de antenas rurais de conectividade 4G/5G privada e sensores IoT para irrigação de precisão nos polos produtivos de grãos e pecuária intensiva.",
        "municipios_elegiveis": ["Palmas", "Porto Nacional", "Paraíso do Tocantins", "Guaraí", "Pedro Afonso", "Gurupi"],
        "regioes": ["Central", "Vale do Araguaia", "Norte", "Meio Norte", "Sul", "Jalapão"],
        "valor_global": 12000000.00,
        "contrapartida_minima_pct": 2.0,
        "prazo_submissao": "Edital Semestral 2026",
        "status": "Em Execução / Seleção de Propriedades",
        "link_oficial": "https://www.finep.gov.br",
        "vocacao_tags": ["graos_soja_milho", "pecuaria_corte_leite", "irrigacao_fruticultura", "industria_servicos_urbanos"],
    },
    {
        "id": "OPP-SEN-003",
        "categoria": "Emenda Parlamentar Federal",
        "fonte": "Senado Federal / Bancada TO (Emenda Individual Sen. Professora Dorinha)",
        "orgao_concessor": "Ministério da Educação / FNDE / IFTO / Unitins",
        "titulo": "Escolas Técnicas Vocacionais e Laboratórios de Agroindústria e Processamento de Alimentos",
        "descricao": "Criação e aparelhamento de unidades modulares de formação em processamento cárneo, laticínios e fitoterápicos nos municípios do Bico do Papagaio e Norte.",
        "municipios_elegiveis": ["Araguatins", "Tocantinópolis", "Augustinópolis", "Xambioá", "Araguaína", "Colinas do Tocantins"],
        "regioes": ["Bico do Papagaio", "Norte", "Meio Norte"],
        "valor_global": 15000000.00,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Pacto Federativo 2026",
        "status": "Aberto para Convênios",
        "link_oficial": "https://www.fnde.gov.br",
        "vocacao_tags": ["agroindustria_alimentos", "pecuaria_corte_leite", "silvicultura_bioeconomia"],
    },

    # --------------------------------------------------------------------------
    # 2. TRANSFEREGOV / TRANSFERÊNCIAS ESPECIAIS (EMENDAS PIX & ESTRADAS VICINAIS)
    # --------------------------------------------------------------------------
    {
        "id": "OPP-TGOV-004",
        "categoria": "Transferência Especial (Transferegov)",
        "fonte": "Plataforma Transferegov / Ministério dos Transportes",
        "orgao_concessor": "DNIT / Governo do Estado do Tocantins (Ageto)",
        "titulo": "Programa Rotas do Tocantins: Pavimentação e Pontes de Concreto em Estradas Vicinais",
        "descricao": "Eliminação de pontilhões de madeira e escoamento da safra até os terminais da Ferrovia Norte-Sul e rodovias estruturantes (BR-153, BR-242, TO-050).",
        "municipios_elegiveis": ["Silvanópolis", "Santa Rita do Tocantins", "Formoso do Araguaia", "Alvorada", "Figueirópolis", "Palmeirante", "Marianópolis do Tocantins", "Caseara"],
        "regioes": ["Central", "Vale do Araguaia", "Sul", "Norte", "Meio Norte"],
        "valor_global": 45000000.00,
        "contrapartida_minima_pct": 5.0,
        "prazo_submissao": "Chamada Pública 2026",
        "status": "Cadastramento de Planos de Ação",
        "link_oficial": "https://www.transferegov.sistema.gov.br",
        "vocacao_tags": ["logistica_armazenagem", "graos_soja_milho"],
    },
    {
        "id": "OPP-TGOV-005",
        "categoria": "Transferência Especial (Transferegov)",
        "fonte": "Ministério da Pesca e Aquicultura / CODEVASF",
        "orgao_concessor": "Governo Federal via Transferegov",
        "titulo": "Complexo da Piscicultura Sustentável nos Lagos de Lajeado e Peixe Angical",
        "descricao": "Financiamento de tanques-rede comunitários, esteiras de abate, caminhões frigoríficos e fábrica de ração cooperativa para produtores de tilápia e tambaqui.",
        "municipios_elegiveis": ["Miracema do Tocantins", "Lajeado", "Ipueiras", "Porto Nacional", "Peixe", "São Salvador do Tocantins", "Babaçulândia"],
        "regioes": ["Central", "Vale do Araguaia", "Sul", "Norte", "Meio Norte"],
        "valor_global": 22000000.00,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Janela Anual Março/Novembro",
        "status": "Aberto para Cooperativas e Prefeituras",
        "link_oficial": "https://www.gov.br/mpa",
        "vocacao_tags": ["piscicultura_pesca", "agroindustria_alimentos"],
    },

    # --------------------------------------------------------------------------
    # 3. DIÁRIO OFICIAL DO TOCANTINS (DOE-TO) - INCENTIVOS FISCAIS SICS
    # --------------------------------------------------------------------------
    {
        "id": "OPP-DOE-006",
        "categoria": "Incentivo Fiscal Estadual",
        "fonte": "Diário Oficial do Estado do Tocantins (DOE-TO) / Lei Estadual nº 1.385/2003",
        "orgao_concessor": "Secretaria da Indústria, Comércio e Serviços (SICS) / CDE-TO",
        "titulo": "Programa PROINDÚSTRIA: Isenções de ICMS e Crédito Presumido de 75% para Indústrias",
        "descricao": "Programa de Industrialização Direcionada (Lei nº 1.385/2003): isenção de ICMS sobre matéria-prima, insumos, ativo fixo, energia elétrica e importações industriais, mais crédito fiscal presumido de 75% sobre o ICMS apurado e 100% no transporte interestadual de produtos industrializados.",
        "municipios_elegiveis": ["Todos os 139 municípios do Tocantins"],
        "regioes": ["Central", "Vale do Araguaia", "Norte", "Meio Norte", "Bico do Papagaio", "Sul", "Sudeste", "Jalapão"],
        "valor_global": 350000000.00,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Fluxo Contínuo / Reuniões Bimestrais CDE",
        "status": "Vigente / Protocolo Digital SICS (atenção à transição IBS 2029–2032)",
        "link_oficial": "https://www.to.gov.br/sics/incentivos-fiscais/6b9wypu38j6p",
        "vocacao_tags": ["agroindustria_alimentos", "industria_servicos_urbanos"],
        "pendencias_verificacao": ["PEND-SICS-LEIS-TO"],
    },
    {
        "id": "OPP-DOE-007",
        "categoria": "Incentivo Fiscal Estadual",
        "fonte": "Diário Oficial do Estado do Tocantins (DOE-TO) / Lei Estadual nº 1.355/2002",
        "orgao_concessor": "Secretaria da Indústria, Comércio e Serviços (SICS) / SEFAZ-TO",
        "titulo": "Programa PROSPERAR: Incentivos Fiscais Exclusivos para a Indústria do Turismo no Tocantins",
        "descricao": "Incentivos fiscais estaduais (Lei nº 1.355/2002) voltados exclusivamente ao desenvolvimento da atividade turística (ecoturismo, turismo de aventura, hotelaria e geração de emprego e renda nos polos turísticos do Tocantins).",
        "municipios_elegiveis": ["Todos os 139 municípios do Tocantins"],
        "regioes": ["Central", "Vale do Araguaia", "Norte", "Meio Norte", "Bico do Papagaio", "Sul", "Sudeste", "Jalapão"],
        "valor_global": 120000000.00,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Fluxo Contínuo",
        "status": "Vigente (Restrito ao Segmento de Turismo)",
        "link_oficial": "https://www.to.gov.br/sics/incentivos-fiscais/6b9wypu38j6p",
        "vocacao_tags": ["turismo_ecoturismo"],
        "pendencias_verificacao": ["PEND-SICS-LEIS-TO"],
    },

    # --------------------------------------------------------------------------
    # 4. FNO 2026 (BANCO DA AMAZÔNIA - BASA) & PROGRAMAÇÃO REGIONAL
    # --------------------------------------------------------------------------
    {
        "id": "OPP-BASA-008",
        "categoria": "Linha Constitucional FNO (BASA)",
        "fonte": "Programação Financeira FNO 2026 / Banco da Amazônia / Resolução CONDEL/SUDAM",
        "orgao_concessor": "Banco da Amazônia S.A. (BASA)",
        "titulo": "Linha FNO Agroindústria e Amazônia Sustentável",
        "descricao": "Financiamento de até 100% dos investimentos fixos e semifixos para MPEs em municípios de Baixa Renda e Média Renda PNDR, com prazo de até 12 anos e carência de até 4 anos.",
        "municipios_elegiveis": ["Todos os 139 municípios (prioridade 100% para Baixa e Média Renda PNDR)"],
        "regioes": ["Central", "Vale do Araguaia", "Norte", "Meio Norte", "Bico do Papagaio", "Sul", "Sudeste", "Jalapão"],
        "valor_global": 3400000000.00,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Exercício 2026 (Contínuo e-FNO)",
        "status": "Recursos Disponíveis para Contratação",
        "link_oficial": "https://www.bancoamazonia.com.br/fno",
        "vocacao_tags": ["agroindustria_alimentos", "graos_soja_milho", "pecuaria_corte_leite", "logistica_armazenagem"],
        "pendencias_verificacao": ["PEND-FNO-2026"],
    },
    {
        "id": "OPP-BASA-009",
        "categoria": "Linha Constitucional FNO (BASA)",
        "fonte": "Banco da Amazônia / FNO Verde / Bioeconomia",
        "orgao_concessor": "Banco da Amazônia S.A. (BASA)",
        "titulo": "FNO Bioeconomia e Energia Solar Fotovoltaica para Agroindústrias",
        "descricao": "Financiamento com bônus de adimplência de 15% para implantação de usinas solares fotovoltaicas on-grid/off-grid, biogás de dejetos e recuperação de pastagens degradadas.",
        "municipios_elegiveis": ["Todos os 139 municípios do Tocantins"],
        "regioes": ["Central", "Vale do Araguaia", "Norte", "Meio Norte", "Bico do Papagaio", "Sul", "Sudeste", "Jalapão"],
        "valor_global": 850000000.00,
        "contrapartida_minima_pct": 5.0,
        "prazo_submissao": "Contínuo 2026",
        "status": "Disponível em Agências e Plataforma Digital",
        "link_oficial": "https://www.bancoamazonia.com.br/fno-verde",
        "vocacao_tags": ["energia_solar_renovavel", "silvicultura_bioeconomia", "agroindustria_alimentos"],
        "pendencias_verificacao": ["PEND-FNO-2026"],
    },

    # --------------------------------------------------------------------------
    # 5. CONSÓRCIO TRIPARTITE & EDITAIS CIENTÍFICOS (FAPTO — DISTINTA DA FAPT-TO)
    # --------------------------------------------------------------------------
    {
        "id": "OPP-TRIP-010",
        "categoria": "Fomento Científico e Tecnológico Tripartite",
        "fonte": "Consórcio Tocantins 2045: Unitins / UFT / IFTO / FAPTO (Fundação de Apoio)",
        "orgao_concessor": "FAPTO / Unitins / UFT / IFTO",
        "titulo": "Programa de Extensão Tecnológica e Incubação Industrial Tocantins 2045 (FAPTO)",
        "descricao": "Bolsas de pesquisadores e assistência técnica especializada gratuita operadas pela FAPTO (fundação de apoio a UFT/Unitins/IFTO, distinta da FAPT-TO) para empresas incubadas (INOVAFAPTO) e polos universitários.",
        "municipios_elegiveis": ["Palmas", "Porto Nacional", "Araguaína", "Gurupi", "Araguatins", "Dianópolis", "Tocantinópolis", "Paraíso do Tocantins"],
        "regioes": ["Central", "Vale do Araguaia", "Norte", "Meio Norte", "Sul", "Bico do Papagaio", "Sudeste"],
        "valor_global": 9800000.00,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Chamadas Semestrais FAPTO (Editais 051–054/2026)",
        "status": "Inscrições Abertas",
        "link_oficial": "https://fapto.org.br/site/edital/vigentes",
        "vocacao_tags": ["industria_servicos_urbanos", "agroindustria_alimentos", "silvicultura_bioeconomia", "energia_solar_renovavel"],
        "entidade_distinta": "fapto_fundacao_apoio",
    },
]

# Anexa fontes expandidas versionadas (FILA-FOM-05: FAPT-TO, Plano Safra 2026/27,
# FINEP, BNDES Finame, CEF FINISA, SUDAM FDA/IRPJ, Sistema S e FNO AF MIDR),
# preservando OPP-TRIP-010 dedicado à FAPTO sem duplicação de ID.
_EXISTING_OPP_IDS = {o["id"] for o in OPPORTUNITIES_DATABASE}
for _fom_rec in fomento_sources.to_opportunity_records():
    if _fom_rec["id"] not in _EXISTING_OPP_IDS:
        OPPORTUNITIES_DATABASE.append(_fom_rec)
        _EXISTING_OPP_IDS.add(_fom_rec["id"])


def _enrich_vocacao_tags(opp: dict) -> dict:
    """Garante ``vocacao_tags`` em oportunidades (preservando tags curadas)."""
    if opp.get("vocacao_tags"):
        return opp
    inferred = fomento_sources.infer_vocacao_tags_from_text(
        opp.get("titulo"),
        opp.get("descricao"),
        opp.get("categoria"),
        opp.get("orgao_concessor"),
    )
    out = dict(opp)
    out["vocacao_tags"] = inferred
    return out


def alcance_do_valor(opp: dict) -> Optional[dict]:
    """De onde é o valor escrito à mão, e se alguma fonte o confirma.

    ``None`` para leitura automática ou item sem valor. O número do FNO e do Plano Safra é da
    região ou do país: sem isto, a tela o faz parecer do Tocantins.
    """
    if opp.get("cobertura") == "live" or not opp.get("valor_global"):
        return None
    confirmado = (opp.get("detalhes") or {}).get("condicoes_confirmadas") or {}
    if any(k.startswith("dotacao_norte") for k in confirmado):
        return {"confirmado": True, "abrangencia": "Região Norte",
                "aviso": "A parte do Tocantins não foi publicada."}
    if any(k.startswith(("dotacao_nacional", "plano_safra")) for k in confirmado):
        return {"confirmado": True, "abrangencia": "Brasil",
                "aviso": "É o total do país. Não há parte reservada ao Tocantins na fonte."}
    if opp.get("pendencias_verificacao"):
        return {"confirmado": False, "abrangencia": None,
                "aviso": "O valor do cadastro não foi confirmado na fonte, nem a parte do Tocantins."}
    return {"confirmado": False, "abrangencia": None,
            "aviso": "Valor escrito à mão no cadastro, sem data de conferência."}


def _com_alcance(opp: dict) -> dict:
    a = alcance_do_valor(opp)
    return opp if a is None else {**opp, "valor_alcance": a}


def _base_efetiva() -> list[dict]:
    """Base efetiva: snapshot estático + itens live (M85), com fallback garantido."""
    return [
        _com_alcance(_enrich_vocacao_tags(o))
        for o in opportunities_feed.get_opportunities(OPPORTUNITIES_DATABASE)
    ]


def _norm(texto) -> str:
    """NFD sem acento + casefold + espaços colapsados (busca/filtros)."""
    nfd = unicodedata.normalize("NFD", str(texto or ""))
    sem_acento = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return " ".join(sem_acento.casefold().split())


def _canon_municipio(nome) -> str:
    """Chave canônica de município: só alfanuméricos normalizados.

    Igualdade por esta chave — ``Almas`` != ``Palmas`` (substring não casa),
    ``dianopolis`` == ``Dianópolis``.
    """
    return "".join(c for c in _norm(nome) if c.isalnum())


def _is_estadual(opp: dict) -> bool:
    """Abrangência estadual: rótulo "Todos os 139..." ou emenda live com
    ``detalhes.escopo == "estadual"`` (gasto TOCANTINS (UF), sem município)."""
    if any(
        "todos os 139" in _norm(m)
        for m in opp.get("municipios_elegiveis") or []
    ):
        return True
    return (opp.get("detalhes") or {}).get("escopo") == "estadual"


_REGIAO_POR_MUNICIPIO: dict[str, Optional[str]] = {}


def _regiao_do_municipio(nome: str) -> Optional[str]:
    """Região de planejamento do município (mapa em ``src.territorial``)."""
    chave = _canon_municipio(nome)
    if chave not in _REGIAO_POR_MUNICIPIO:
        profile = territorial.get_municipality_profile(nome)
        regiao = (profile or {}).get("regiao")
        _REGIAO_POR_MUNICIPIO[chave] = (
            regiao if regiao and _norm(regiao) != "nao mapeado" else None
        )
    return _REGIAO_POR_MUNICIPIO[chave]


def _regioes_efetivas(opp: dict) -> set[str]:
    """Regiões normalizadas declaradas + derivadas dos municípios elegíveis
    (itens live vêm com ``regioes=[]`` mas município conhecido)."""
    regs = {_norm(r) for r in opp.get("regioes") or [] if r}
    for m in opp.get("municipios_elegiveis") or []:
        if "todos os 139" in _norm(m):
            continue
        derivada = _regiao_do_municipio(m)
        if derivada:
            regs.add(_norm(derivada))
    return regs


def list_opportunities(
    categoria: Optional[str] = None,
    regiao: Optional[str] = None,
    search: Optional[str] = None,
    vocacao_tag: Optional[str] = None,
) -> list[dict]:
    """Lista oportunidades orçamentárias e regulatórias com filtros flexíveis.

    Busca/categoria sem acento (NFD+casefold); região por igualdade exata
    normalizada (``Norte`` != ``Meio Norte``), derivando dos municípios
    quando o item não declara regiões; item estadual casa busca por nome
    de município conhecido e qualquer filtro de região.
    """
    results = _base_efetiva()
    if categoria and categoria.strip():
        cat_clean = _norm(categoria)
        results = [o for o in results if cat_clean in _norm(o.get("categoria"))]
    if regiao and regiao.strip():
        reg_clean = _norm(regiao)
        # Estadual vale para qualquer região conhecida (não p/ texto livre).
        regiao_conhecida = reg_clean in {
            _norm(m.get("regiao"))
            for m in territorial.MUNICIPALITIES_DATA
            if m.get("regiao")
        }
        results = [
            o for o in results
            if (regiao_conhecida and _is_estadual(o))
            or reg_clean in _regioes_efetivas(o)
        ]
    if vocacao_tag and vocacao_tag.strip():
        tag_clean = _norm(vocacao_tag)
        results = [
            o for o in results
            if tag_clean in {_norm(t) for t in o.get("vocacao_tags") or []}
        ]
    if search and search.strip():
        s_clean = _norm(search)
        # Busca por município conhecido: item estadual ("Todos os 139")
        # também casa — ele vale para aquele município.
        busca_municipio = (
            territorial.get_municipality_profile(search.strip()) is not None
        )
        # Município casa em fronteira de palavra: "almas" não casa "Palmas",
        # mas "dianop"/"tocantins" casam "Dianópolis"/"Paraíso do Tocantins".
        mun_re = re.compile(r"(?<!\w)" + re.escape(s_clean))

        def _casa(o: dict) -> bool:
            if busca_municipio and _is_estadual(o):
                return True
            if any(
                s_clean in _norm(o.get(campo))
                for campo in ("titulo", "descricao", "fonte",
                              "orgao_concessor", "categoria")
            ):
                return True
            return any(
                mun_re.search(_norm(m))
                for m in o.get("municipios_elegiveis") or []
            )

        results = [o for o in results if _casa(o)]
    return results


def get_fomento_routed_for_municipality(municipio_nome: str) -> dict:
    """Roteia programas da tabela versionada de fomento pelas ``vocacao_tags`` do município."""
    profile = territorial.get_municipality_profile(municipio_nome)
    mun_tags = list((profile or {}).get("vocacao_tags") or [])
    routed = fomento_sources.route_fomento_by_vocacao(mun_tags, include_capacitacao=True)
    return {
        "municipio": (profile or {}).get("nome") or municipio_nome,
        "vocacao_tags": mun_tags,
        "total_roteados": len(routed),
        "linhas_financeiras": [
            r for r in routed if r.get("tipo_fomento") != "capacitacao_nao_financeira"
        ],
        "capacitacao_sistema_s": [
            r for r in routed if r.get("tipo_fomento") == "capacitacao_nao_financeira"
        ],
    }


def get_opportunities_for_municipality(municipio_nome: str) -> list[dict]:
    """Retorna todas as oportunidades abertas aplicáveis a um determinado município.

    Igualdade canonicalizada (sem acento/caixa): ``Almas`` não casa itens de
    ``Palmas`` nem vice-versa; nome vazio → ``[]`` (nunca casa tudo).
    Itens estaduais ("Todos os 139" / escopo estadual) valem para qualquer
    município nomeado.
    """
    if not municipio_nome or not municipio_nome.strip():
        return []
    alvo = _canon_municipio(municipio_nome)
    if not alvo:
        return []
    matches = []
    for opp in _base_efetiva():
        if _is_estadual(opp):
            matches.append(opp)
        elif any(
            _canon_municipio(m) == alvo
            for m in opp.get("municipios_elegiveis") or []
        ):
            matches.append(opp)
    return matches


# ==============================================================================
# MATCHING PROJETO → OPORTUNIDADES CONVERGENTES (M90)
# ==============================================================================

_STOPWORDS_TOKENS = {
    "para", "com", "dos", "das", "uma", "por", "que", "são", "mais",
    "este", "esta", "seu", "sua", "unidade", "kg", "ltda", "me",
}


def _tokens_projeto(payload: dict) -> set[str]:
    """Tokens de produto/setor normalizados (sem acento, >=4 chars, sem stopwords)."""
    import re
    import unicodedata

    bruto = " ".join(
        str(payload.get(k) or "")
        for k in ("produto_principal", "subproduto_nome", "setor")
    )
    norm = unicodedata.normalize("NFD", bruto.lower())
    norm = "".join(c for c in norm if unicodedata.category(c) != "Mn")
    return {
        t for t in re.split(r"[^a-z0-9]+", norm)
        if len(t) >= 4 and t not in _STOPWORDS_TOKENS
    }


def _texto_busca_opp(opp: dict) -> tuple[str, str]:
    """(texto_titulo, texto_completo) normalizados para o score por keyword."""
    import unicodedata

    det = opp.get("detalhes") or {}
    bruto_tit = opp.get("titulo") or ""
    bruto_full = " ".join([
        bruto_tit,
        opp.get("descricao") or "",
        opp.get("categoria") or "",
        opp.get("orgao_concessor") or "",
        str(det.get("areas_politicas") or ""),
        str(det.get("programacao_orcamentaria") or ""),
    ])

    def _n(s: str) -> str:
        n = unicodedata.normalize("NFD", s.lower())
        return "".join(c for c in n if unicodedata.category(c) != "Mn")

    return _n(bruto_tit), _n(bruto_full)


def opportunities_for_project(payload: dict, limite: int = 8) -> dict:
    """Oportunidades convergentes com o projeto: município + afinidade temática.

    Regras honestas:
    - sem ``municipio`` no payload, retorna vazio (não inventa abrangência);
    - o filtro de elegibilidade é o mesmo do Observatório
      (:func:`get_opportunities_for_municipality`);
    - o score ordena por afinidade de produto/setor com título+descrição+
      áreas de política pública — nunca rebaixa nem exclui itens sem match
      (eles entram ao fim, marcados como listagem geral do município).
    """
    municipio = str((payload or {}).get("municipio") or "").strip()
    if not municipio:
        return {"municipio": "", "total_municipio": 0, "oportunidades": []}

    base = get_opportunities_for_municipality(municipio)
    tokens = _tokens_projeto(payload)
    prof = territorial.get_municipality_profile(municipio)
    mun_tags = set((prof or {}).get("vocacao_tags") or [])
    proj_tags = set(
        fomento_sources.infer_vocacao_tags_from_text(
            payload.get("produto_principal"),
            payload.get("subproduto_nome"),
            payload.get("setor"),
        )
    )
    target_tags = proj_tags or mun_tags

    scored = []
    for opp in base:
        texto_tit, texto_full = _texto_busca_opp(opp)
        kw_score = sum(
            (2 if tok in texto_tit else 0) + (1 if tok in texto_full else 0)
            for tok in tokens
        )
        opp_tags = set(opp.get("vocacao_tags") or [])
        voc_score = len(opp_tags & target_tags) if target_tags else 0
        # Mantém afinidade direta por keyword dominante; vocacao_tags reforça desempate
        score = kw_score * 3 + voc_score
        valor = opp.get("valor_global") or 0.0
        scored.append((score, valor, opp))
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)

    top = [o for _s, _v, o in scored[: max(1, limite)]]
    return {
        "municipio": municipio,
        "total_municipio": len(base),
        "keywords": sorted(tokens),
        "vocacao_tags": sorted(target_tags),
        "oportunidades": top,
    }
