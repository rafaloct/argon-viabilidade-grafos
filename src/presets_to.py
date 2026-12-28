"""Biblioteca de casos-base do Tocantins (PRESETS_TO).

Casos parametrizados de micro/pequenos empreendimentos agroindustriais e
produtivos típicos do estado do Tocantins, alinhados às vocações do Plano
Estratégico 1993-2010 (eixo horizontal de agroindustrialização) e aos vetores
do Tocantins 2045. Cada preset carrega um dicionário ``inputs`` compatível com
``src.engine.MinimumViableProjectInputs``: basta mesclá-lo sobre os defaults
(ou enviá-lo a ``POST /projects/evaluate`` como ``{"inputs": preset["inputs"]}``)
para obter uma avaliação de viabilidade plausível.

Grounding: preços de venda e de matéria-prima foram referenciados em fontes
públicas reais (CEPEA, Scot Consultoria, Compras.gov.br/CATMAT,
SEFAZ-GO, Radar Solfácil/Greener, tabelas CEASA e lojas atacadistas do próprio
TO). Onde não há cotação específica para o TO, usa-se a referência
nacional/regional mais próxima — ver o campo ``observacao`` de cada caso.

CONAB: preço dela só aparece com documento, praça, mês e unidade. O preço ao
produtor no TO vem do arquivo oficial (``com_referencias``), nunca de valor fixo.

Unidades: embora o campo do motor se chame ``capacidade_instalada_anual_kg``,
cada preset declara a unidade física real no nome do produto (kg, litro,
unidade, milheiro, arroba ou kWp); a matemática do DAG é agnóstica à unidade.
"""

from __future__ import annotations

from typing import Any, Dict, List

from src import conab_referencias
from src.rtc_fonte import PRESET_NCM

BIBLIOTECA_VERSAO = "biblioteca_de_casos_base_v1"

_CURVA_PADRAO = [0.50, 0.60, 0.70, 0.80, 0.90, 0.90]
_CURVA_SUAVE = [0.40, 0.55, 0.70, 0.80, 0.85, 0.90]

# Parâmetros operacionais/tributários comuns aos casos novos (o caso charque
# preserva integralmente os defaults "golden" da planilha legada).
# Regime: Simples Nacional Anexo II — o enquadramento realista para a micro e
# pequena indústria (DAS unificado substitui ICMS+PIS/COFINS+IRPJ+CSLL); os
# casos de produção primária (tilápia, bovinocultura) e serviços (solar)
# sobrescrevem com 'legado' + alíquota ajustada — ver observacao de cada um.
_COMUM_NOVO: Dict[str, Any] = {
    "regime_tributario": "simples_anexo_ii",
    "encargos_sociais_pct": 0.60,
    "aliquota_icms_vendas": 0.20,  # alíquota interna padrão do TO (legado)
    "aliquota_pis_cofins_vendas": 0.0265,
    "pct_financiamento_fomento": 0.80,
    "pct_capital_giro_associado": 0.30,
    "taxa_juros_anual_pos_carencia": 0.10,  # FNO pós-carência ~10% a.a. (estimativa)
    "tma_desconto_anual": 0.12,
    "taxa_elaboracao_projeto_pct_fin": 0.02,
    "tarifa_energia_kwh": 0.85,  # tarifa média distribuidora TO, classe B industrial
    "aliquota_icms_energia": 0.30,
    "pct_vendas_a_prazo": 0.40,
    "prazo_medio_vendas_dias": 21.0,
    "prazo_estoque_mp_dias": 10.0,
    "prazo_estoque_ms_dias": 15.0,
    "prazo_estoque_pa_dias": 10.0,
    "prazo_caixa_minimo_dias": 7.0,
    "prazo_fornecedores_dias": 15.0,
    "curva_ocupacao_capacidade": _CURVA_SUAVE,
    "vetor_tocantins_2045_code": "TO2045_AGREGACAO_VALOR_REGIONAL",
}


def _quadro(mod: List[Dict[str, Any]], moi: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Monta o quadro de pessoal no formato MVPS (MOD direta / MOI indireta)."""
    return [
        {"tipo": "MOD", **p} for p in mod
    ] + [
        {"tipo": "MOI", **p} for p in moi
    ]


PRESETS_TO: List[Dict[str, Any]] = [
    # ------------------------------------------------------------------
    # 1. CHARQUE BOVINO — reprodução 1:1 do caso "golden" da planilha anexo 3
    #    (Duty Charque, Palmas/TO). Não alterar: é a linha de base certificada
    #    dos testes de regressão do motor.
    # ------------------------------------------------------------------
    {
        "id": "charque_bovino",
        "nome": "Indústria de Charque Bovino",
        "produto_principal": "Charque (kg)",
        "subproduto_nome": "Ossos (kg)",
        "vocacao": "Verticalização pecuária — beneficiamento de carne bovina",
        "municipios_tipicos": ["Palmas", "Araguaína", "Paraíso do Tocantins"],
        "setor": "agroindustria",
        "inputs": {
            "razao_social": "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda.",
            "municipio": "Palmas",
            "uf": "TO",
            "setor": "INDUSTRIA",
            "produto_principal": "Charque (kg)",
            "capacidade_instalada_anual_kg": 2_000_000.0,
            "preco_venda_principal_kg": 2.20,
            "subproduto_nome": "Ossos (kg)",
            "preco_venda_subproduto_kg": 0.05,
            "curva_ocupacao_capacidade": _CURVA_PADRAO,
            "coef_materia_prima_por_kg": 1.54,
            "preco_materia_prima_kg": 1.00,
            "coef_mat_secundario_por_kg": 0.02,
            "preco_mat_secundario_kg": 0.12,
            "consumo_energia_cap_plena_kwh": 57_440.0,
            "tarifa_energia_kwh": 0.05236,
            "aliquota_icms_energia": 0.33,
            "terreno_realizado_rs": 18_000.0,
            "obras_civis_m2": 580.0,
            "obras_civis_total_rs": 134_221.86,
            "maquinas_equipamentos_total_rs": 78_623.50,
            "moveis_utensilios_total_rs": 8_064.00,
            "taxa_elaboracao_projeto_pct_fin": 0.02,
            "folha_direta_anual_rs": 29_900.0,
            "folha_indireta_anual_rs": 3_406.0,
            "encargos_sociais_pct": 0.60,
            "pro_labore_mensal_total_rs": 2_400.0,
            "aliquota_icms_vendas": 0.17,
            "aliquota_pis_cofins_vendas": 0.0265,
            "pct_financiamento_fomento": 0.80,
            "pct_capital_giro_associado": 0.30,
            "taxa_juros_anual_pos_carencia": 0.08,
            "tma_desconto_anual": 0.12,
            "pct_vendas_a_prazo": 0.30,
            "prazo_medio_vendas_dias": 20.0,
            "prazo_estoque_mp_dias": 15.0,
            "prazo_estoque_ms_dias": 15.0,
            "prazo_estoque_pa_dias": 15.0,
            "prazo_caixa_minimo_dias": 5.0,
            "prazo_fornecedores_dias": 10.0,
        },
        "descricao": "Fábrica de charque (carne seca/salgada) — caso auditado da planilha anexo 3, linha de base do motor.",
        "observacao": "Reproduz exatamente o estudo de caso 'Duty Charque' da planilha legada (preços históricos do documento, não cotações atuais). É a referência de regressão: não atualizar os valores.",
        "precos_refs": ["boi_gordo_arroba_to", "charque_kg", "piso_frigorifico_to", "construcao_m2_sinapi_to"],
        "fontes": [
            {
                "titulo": "Anexo 3 — Planilhas para apoio de elaboração a projetos empresariais (estudo de caso Duty Charque, Palmas/TO)",
                "orgao": "manual planilha anexo 3",
                "url": "anexo 3 planilhas para apoio de elaboração a projetos empresariais (1).pdf",
            },
            {
                "titulo": "Arroba do boi gordo R$ 300-310 no Tocantins (12/11/2025) — Scot Consultoria",
                "orgao": "Scot Consultoria",
                "url": "https://diariotocantinense.com.br/2025/11/13/alta-boi-gordo-tocantins-novembro-2025/",
            },
        ],
    },
    # ------------------------------------------------------------------
    # 2. QUEIJO COALHO
    # ------------------------------------------------------------------
    {
        "id": "queijo_coalho",
        "nome": "Queijo Coalho Artesanal",
        "produto_principal": "Queijo coalho (kg)",
        "subproduto_nome": "Soro de leite (kg)",
        "vocacao": "Agroindústria de laticínios",
        "municipios_tipicos": ["Araguaína", "Guaraí", "Wanderlândia"],
        "setor": "agroindustria",
        "inputs": {
            **_COMUM_NOVO,
            "razao_social": "Laticínio Boa Farta Queijos Artesanais Ltda.",
            "municipio": "Araguaína",
            "uf": "TO",
            "setor": "INDUSTRIA",
            "produto_principal": "Queijo coalho (kg)",
            "capacidade_instalada_anual_kg": 120_000.0,
            "preco_venda_principal_kg": 32.00,
            "subproduto_nome": "Soro de leite (kg)",
            "preco_venda_subproduto_kg": 0.15,
            "coef_materia_prima_por_kg": 7.0,  # ~7 L de leite por kg de queijo
            "preco_materia_prima_kg": 2.10,    # leite: premissa do modelo, por litro
            "coef_mat_secundario_por_kg": 0.05,  # sal, coalho e embalagem a vácuo
            "preco_mat_secundario_kg": 15.0,
            "consumo_energia_cap_plena_kwh": 60_000.0,
            "terreno_realizado_rs": 20_000.0,
            "obras_civis_m2": 200.0,
            "obras_civis_total_rs": 260_000.0,
            "maquinas_equipamentos_total_rs": 180_000.0,
            "moveis_utensilios_total_rs": 12_000.0,
            "pro_labore_mensal_total_rs": 3_000.0,
            "quadro_pessoal": _quadro(
                mod=[
                    {"funcao": "Mestre queijeiro", "quantidade": 1, "salario_mensal": 2_800.0},
                    {"funcao": "Operador de produção", "quantidade": 5, "salario_mensal": 1_900.0},
                ],
                moi=[
                    {"funcao": "Auxiliar administrativo/qualidade", "quantidade": 2, "salario_mensal": 2_400.0},
                ],
            ),
            "prazo_estoque_mp_dias": 3.0,   # leite in natura: entrada diária
            "prazo_estoque_pa_dias": 7.0,
        },
        "descricao": "Mini laticínio de queijo coalho em peça de 500g vendido a feiras, supermercados e assados regionais.",
        "observacao": "Preço de venda ex-fábrica abaixo da mediana nacional de atacado (R$ 38,69/kg — Compras.gov.br) por se tratar de canal regional. Regime: Simples Anexo II (micro/pequena indústria) — enquadramento típico de mini laticínios artesanais.",
        "precos_refs": ["leite_litro_to", "queijo_coalho_kg", "piso_laticinio_br", "miniusina_laticinio_capex"],
        "fontes": [
            {
                "titulo": "Queijo coalho de vaca (CATMAT 447072) — mediana de licitações R$ 38,69/kg",
                "orgao": "Compras.gov.br / CATMAT",
                "url": "https://ailicita.com/catalogo/M/447072",
            },
            {
                "titulo": "Preço do leite, R$ 2,10 por litro: premissa do modelo, sem fonte oficial ligada",
                "orgao": "",
                "url": "",
                "conab": {"grupo": "leite", "codigo_ibge": "1702109", "premissa": "O modelo usa R$ 2,10 por litro"},
            },
            {
                "titulo": "Queijo coalho artesanal kg — atacarejo Nordeste R$ 34,55-36,65",
                "orgao": "CEASA-PE / Deskontão Atacado",
                "url": "https://www.deskontao.com.br/queijo-coalho-artesanal-santa-luzia-kg-28501-1007",
            },
        ],
    },
    # ------------------------------------------------------------------
    # 3. POLPA DE FRUTAS
    # ------------------------------------------------------------------
    {
        "id": "polpa_frutas",
        "nome": "Polpa de Frutas Congeladas",
        "produto_principal": "Polpa de fruta congelada (kg)",
        "subproduto_nome": "Resíduo de fruta p/ ração (kg)",
        "vocacao": "Agroindústria de fruticultura — polpas e congelados",
        "municipios_tipicos": ["Palmas", "Paraíso do Tocantins", "Porto Nacional"],
        "setor": "agroindustria",
        "inputs": {
            **_COMUM_NOVO,
            "razao_social": "Polpas Frutos do Cerrado Ltda.",
            "municipio": "Paraíso do Tocantins",
            "uf": "TO",
            "setor": "INDUSTRIA",
            "produto_principal": "Polpa de fruta congelada (kg)",
            "capacidade_instalada_anual_kg": 360_000.0,  # ~30 t/mês
            "preco_venda_principal_kg": 11.00,
            "subproduto_nome": "Resíduo de fruta p/ ração (kg)",
            "preco_venda_subproduto_kg": 0.10,
            "coef_materia_prima_por_kg": 1.60,  # ~62% de rendimento de polpa
            "preco_materia_prima_kg": 2.80,     # mix fruta in natura a campo
            "coef_mat_secundario_por_kg": 0.03,  # embalagem 100g/barra 1kg
            "preco_mat_secundario_kg": 12.0,
            "consumo_energia_cap_plena_kwh": 180_000.0,  # câmaras frias + freezers
            "terreno_realizado_rs": 25_000.0,
            "obras_civis_m2": 280.0,
            "obras_civis_total_rs": 340_000.0,
            "maquinas_equipamentos_total_rs": 280_000.0,
            "moveis_utensilios_total_rs": 15_000.0,
            "pro_labore_mensal_total_rs": 3_600.0,
            "quadro_pessoal": _quadro(
                mod=[
                    {"funcao": "Supervisor de produção", "quantidade": 1, "salario_mensal": 3_000.0},
                    {"funcao": "Operador de despolpadeira/embalagem", "quantidade": 7, "salario_mensal": 1_900.0},
                ],
                moi=[
                    {"funcao": "Administrativo/expedição", "quantidade": 2, "salario_mensal": 2_800.0},
                ],
            ),
            "prazo_estoque_mp_dias": 5.0,   # fruta perecível
            "prazo_estoque_pa_dias": 20.0,  # estoque congelado gira mais lento
        },
        "descricao": "Usina de polpas (caju, goiaba, acerola, cupuaçu, bacuri) em porções de 100g e barras de 1kg para o varejo regional.",
        "observacao": "Mix de venda ponderado: referências de atacado nacional variam de R$ 7/kg (goiaba, caju) a R$ 20+/kg (maracujá, cupuaçu, bacuri); adotado R$ 11,00/kg assumindo participação de polpas premium do Cerrado (cupuaçu, bacuri, cajá). Não há cotação TO sistematizada — usada referência nacional de atacado. Regime: Simples Anexo II (micro/pequena indústria).",
        "precos_refs": ["manga_kg_produtor", "maracuja_azedo_kg", "acerola_kg_produtor", "polpa_acerola_kg_to", "polpa_fruta_mix_kg"],
        "fontes": [
            {
                "titulo": "Tabela de polpas de fruta — atacado R$ 7,00-20,40/kg (caju, goiaba, acerola, cupuaçu)",
                "orgao": "Natural Brasil (tabela de preços atacado)",
                "url": "https://naturalbrasil.com.br/tabela/",
            },
            {
                "titulo": "Tabela de produtos e preços PAA/CEASA-RJ — frutas in natura R$/kg",
                "orgao": "CEASA",
                "url": "https://www.rj.gov.br/ceasa/sites/default/files/arquivos_paginas/7%20ANEXO%20VII%20Produtos%20e%20Pre%C3%A7os.pdf",
            },
        ],
    },
    # ------------------------------------------------------------------
    # 4. FARINHA DE MANDIOCA
    # ------------------------------------------------------------------
    {
        "id": "farinha_mandioca",
        "nome": "Casa de Farinha de Mandioca",
        "produto_principal": "Farinha de mandioca (kg)",
        "subproduto_nome": "Farelo e casca p/ ração (kg)",
        "vocacao": "Agroindústria de mandiocultura — casa de farinha",
        "municipios_tipicos": ["Xambioá", "Araguaína", "Babaçulândia", "Wanderlândia"],
        "setor": "agroindustria",
        "inputs": {
            **_COMUM_NOVO,
            "razao_social": "Casa de Farinha Norte do Tocantins Ltda.",
            "municipio": "Xambioá",
            "uf": "TO",
            "setor": "INDUSTRIA",
            "produto_principal": "Farinha de mandioca (kg)",
            "capacidade_instalada_anual_kg": 600_000.0,  # ~50 t/mês
            "preco_venda_principal_kg": 5.00,
            "subproduto_nome": "Farelo e casca p/ ração (kg)",
            "preco_venda_subproduto_kg": 0.15,
            "coef_materia_prima_por_kg": 3.30,  # ~30% de rendimento raiz→farinha
            "preco_materia_prima_kg": 0.70,     # raiz ~R$ 700/t (out/2025: BA R$ 530, PA R$ 916)
            "coef_mat_secundario_por_kg": 0.02,  # sacos de 1kg/5kg
            "preco_mat_secundario_kg": 4.0,
            "consumo_energia_cap_plena_kwh": 36_000.0,
            "terreno_realizado_rs": 20_000.0,
            "obras_civis_m2": 250.0,
            "obras_civis_total_rs": 250_000.0,
            "maquinas_equipamentos_total_rs": 180_000.0,
            "moveis_utensilios_total_rs": 10_000.0,
            "pro_labore_mensal_total_rs": 3_000.0,
            "quadro_pessoal": _quadro(
                mod=[
                    {"funcao": "Mestre farinheiro/forneiro", "quantidade": 2, "salario_mensal": 2_200.0},
                    {"funcao": "Operador de raspadeira/prensa/peneira", "quantidade": 6, "salario_mensal": 1_800.0},
                ],
                moi=[
                    {"funcao": "Administrativo/compras", "quantidade": 1, "salario_mensal": 2_500.0},
                ],
            ),
            "prazo_estoque_mp_dias": 4.0,   # raiz estraga em 2-3 dias após colheita
            "prazo_estoque_pa_dias": 25.0,  # farinha seca estoca bem
        },
        "descricao": "Casa de farinha de médio porte no norte do TO, vendendo sacas de 1kg e 5kg a mercados e distribuidores.",
        "observacao": "Saca de 50kg ao produtor (CONAB out/2025): BA R$ 168, PA R$ 346, SP/PR ~R$ 124 — adotado R$ 5,00/kg (~R$ 250/saca) entre as referências BA e PA; o norte do TO comercializa farinha de mesa na órbita de preços do Pará/Maranhão. Preço da raiz, R$ 0,70/kg, é premissa entre BA (R$ 530,32/t) e PA (R$ 915,70/t), out/2025; a CONAB não cota o TO. Regime: Simples Anexo II.",
        "precos_refs": ["mandioca_raiz_kg", "farinha_mandioca_saca_50kg"],
        "fontes": [
            {
                "titulo": "Mandioca, análise mensal de out/2025, preço ao produtor: farinha BA R$ 167,97 e PA R$ 345,83 por saca de 50 kg; raiz BA R$ 530,32 e PA R$ 915,70 por tonelada. Sem cotação do TO",
                "orgao": "CONAB",
                "url": "https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/analises-do-mercado-agropecuario-e-extrativista/analises-de-mercado/analise-mensal/mandioca/mandioca-analise-mensal-2025/mandioca_analise_mensal_outubro_2025-1.pdf",
            },
        ],
    },
    # ------------------------------------------------------------------
    # 5. MEL DE ABELHAS
    # ------------------------------------------------------------------
    {
        "id": "mel_abelhas",
        "nome": "Casa de Mel — Beneficiamento e Envase",
        "produto_principal": "Mel de abelha envasado (kg)",
        "subproduto_nome": "Cera de abelha (kg)",
        "vocacao": "Agroindústria apícola — beneficiamento de mel",
        "municipios_tipicos": ["Palmas", "Lajeado", "Ponte Alta do Tocantins"],
        "setor": "agroindustria",
        "inputs": {
            **_COMUM_NOVO,
            "razao_social": "Mel do Cerrado Tocantinense Beneficiamento Ltda.",
            "municipio": "Lajeado",
            "uf": "TO",
            "setor": "INDUSTRIA",
            "produto_principal": "Mel de abelha envasado (kg)",
            "capacidade_instalada_anual_kg": 60_000.0,  # ~5 t/mês
            "preco_venda_principal_kg": 36.00,
            "subproduto_nome": "Cera de abelha (kg)",
            "preco_venda_subproduto_kg": 30.0,
            "coef_materia_prima_por_kg": 1.02,  # mel bruto a granel de apicultores
            "preco_materia_prima_kg": 14.0,     # mel a granel ~R$ 13-16/kg (preço exportador)
            "coef_mat_secundario_por_kg": 0.05,  # pote de vidro + tampa + rótulo
            "preco_mat_secundario_kg": 48.0,
            "consumo_energia_cap_plena_kwh": 24_000.0,
            "terreno_realizado_rs": 15_000.0,
            "obras_civis_m2": 150.0,
            "obras_civis_total_rs": 180_000.0,
            "maquinas_equipamentos_total_rs": 140_000.0,
            "moveis_utensilios_total_rs": 10_000.0,
            "pro_labore_mensal_total_rs": 2_800.0,
            "quadro_pessoal": _quadro(
                mod=[
                    {"funcao": "Operador de beneficiamento/envase", "quantidade": 4, "salario_mensal": 2_000.0},
                ],
                moi=[
                    {"funcao": "Administrativo/laboratório", "quantidade": 1, "salario_mensal": 2_600.0},
                ],
            ),
            "pct_vendas_a_prazo": 0.50,
            "prazo_estoque_mp_dias": 20.0,  # mel a granel estoca bem
            "prazo_estoque_pa_dias": 25.0,
        },
        "descricao": "Beneficiadora que compra mel bruto de apicultores associados, filtra, padroniza e envase para o varejo regional.",
        "observacao": "Mel a granel ~R$ 8,55-16/kg (preço de mercado e piso de exportação); mel envasado no varejo R$ 35-60/kg — adotado ex-fábrica R$ 36/kg. Não há cotação TO sistematizada; usadas uma notícia sobre o PGPAF e o caderno BNB/ETENE. Regime: Simples Anexo II.",
        "precos_refs": ["mel_bruto_kg", "mel_envasado_kg"],
        "fontes": [
            {
                "titulo": "Notícia sobre o PGPAF, jan/2025: mel com garantia de R$ 15,84/kg e mercado a R$ 8,55/kg. Não conferido na origem",
                "orgao": "Correio do Povo",
                "url": "https://www.correiodopovo.com.br/not%C3%ADcias/rural/mel-cebola-e-trigo-recebem-b%C3%B4nus-do-programa-de-garantia-de-pre%C3%A7os-para-a-agricultura-familiar-1.1568661",
            },
            {
                "titulo": "Mel natural — Caderno Setorial ETENE v.10 n.385 (abr/2025): produção, mercado e preços no Nordeste",
                "orgao": "Banco do Nordeste / ETENE",
                "url": "https://bnb.gov.br/revista/cse/article/view/3176",
            },
        ],
    },
    # ------------------------------------------------------------------
    # 6. PISCICULTURA — TILÁPIA
    # ------------------------------------------------------------------
    {
        "id": "piscicultura_tilapia",
        "nome": "Piscicultura de Tilápia",
        "produto_principal": "Tilápia viva/no gelo (kg)",
        "subproduto_nome": "Sem subproduto relevante",
        "vocacao": "Aquicultura — criação de tilápia em viveiros escavados",
        "municipios_tipicos": ["Palmas", "Lajeado", "Araguatins", "Caseara"],
        "setor": "agroindustria",
        "inputs": {
            **_COMUM_NOVO,
            "razao_social": "Piscicultura Rio Formoso Ltda.",
            "municipio": "Lajeado",
            "uf": "TO",
            "setor": "AGROPECUARIA",
            "produto_principal": "Tilápia viva/no gelo (kg)",
            "capacidade_instalada_anual_kg": 300_000.0,  # ~300 t/ano (~5 ha de lâmina)
            "preco_venda_principal_kg": 12.50,
            "subproduto_nome": "Sem subproduto relevante",
            "preco_venda_subproduto_kg": 0.0,
            "coef_materia_prima_por_kg": 1.50,  # conversão alimentar ~1,5 kg ração/kg peixe
            "preco_materia_prima_kg": 3.80,     # ração peletizada p/ tilápia a granel
            "coef_mat_secundario_por_kg": 0.03,  # alevinos, cal, profilaxia
            "preco_mat_secundario_kg": 20.0,
            "consumo_energia_cap_plena_kwh": 160_000.0,  # aeradores + recalque
            "terreno_realizado_rs": 40_000.0,
            "obras_civis_m2": 0.0,
            "obras_civis_total_rs": 400_000.0,  # escavação e impermeabilização de viveiros
            "maquinas_equipamentos_total_rs": 180_000.0,  # aeradores, bomba, redes, baias
            "moveis_utensilios_total_rs": 12_000.0,
            "pro_labore_mensal_total_rs": 3_000.0,
            "regime_tributario": "legado",
            "aliquota_icms_vendas": 0.0,  # peixe vivo in natura: saída isenta/diferida
            "quadro_pessoal": _quadro(
                mod=[
                    {"funcao": "Técnico em aquicultura", "quantidade": 1, "salario_mensal": 3_200.0},
                    {"funcao": "Tratador/operário de viveiro", "quantidade": 4, "salario_mensal": 1_900.0},
                ],
                moi=[
                    {"funcao": "Administrativo/vendas", "quantidade": 1, "salario_mensal": 2_800.0},
                ],
            ),
            "prazo_estoque_mp_dias": 20.0,  # ração ensacada
            "prazo_estoque_pa_dias": 2.0,   # peixe vivo vendido em pesque-pague/atravessador
            "prazo_fornecedores_dias": 20.0,
        },
        "descricao": "Criação de tilápia em viveiros escavados (~5 ha de lâmina d'água, 300 t/ano) vendida viva a atravessadores, pesque-pagues e feiras regionais.",
        "observacao": "Preço da tilápia viva CEPEA: R$ 8-10/kg no atacado das praças produtoras (dez/2025: Grandes Lagos R$ 9,23, N. do Paraná R$ 10,10). Adotado R$ 12,50/kg — mix majoritariamente de venda direta a pesque-pague/feira no interior do TO (varejo local R$ 12-16/kg); cenário de atacado puro exige preço ~R$ 12+ para equilíbrio nesta escala. Sem série TO sistematizada; referência CEPEA nacional. Regime legado com ICMS zero: saída de peixe vivo in natura é isenta/diferida — confirmar enquadramento na SEFAZ-TO.",
        "precos_refs": ["racao_tilapia_kg", "tilapia_viva_kg"],
        "fontes": [
            {
                "titulo": "Preço da tilápia CEPEA — cotações semanais por região produtora (dez/2025: R$ 8,79-10,10/kg)",
                "orgao": "CEPEA/ESALQ",
                "url": "https://api.peixebr.com.br/category/tilapia-preco/",
            },
            {
                "titulo": "Boletim Piscicultura ed. 14 (out/2025) — preços, custos e mercado de tilápia",
                "orgao": "Sistema Famasul / CEPEA",
                "url": "https://portal.sistemafamasul.com.br/sites/default/files/boletimcasapdf/BOLETIM_PISCICULTURA_ED14_OUTUBRO25.pdf",
            },
        ],
    },
    # ------------------------------------------------------------------
    # 7. CERÂMICA / OLARIA — TIJOLO
    # ------------------------------------------------------------------
    {
        "id": "ceramica_tijolo",
        "nome": "Olaria de Tijolo Cerâmico",
        "produto_principal": "Tijolo furado (milheiro)",
        "subproduto_nome": "Cacos p/ enchimento",
        "vocacao": "Indústria cerâmica — materiais de construção",
        "municipios_tipicos": ["Palmas", "Porto Nacional", "Miracema do Tocantins"],
        "setor": "agroindustria",
        "inputs": {
            **_COMUM_NOVO,
            "razao_social": "Cerâmica Vale do Tocantins Ltda.",
            "municipio": "Porto Nacional",
            "uf": "TO",
            "setor": "INDUSTRIA",
            "produto_principal": "Tijolo furado (milheiro)",
            "capacidade_instalada_anual_kg": 6_000.0,  # 6.000 milheiros/ano (~500/mês)
            "preco_venda_principal_kg": 550.0,  # R$ por milheiro
            "subproduto_nome": "Cacos p/ enchimento",
            "preco_venda_subproduto_kg": 0.0,
            "coef_materia_prima_por_kg": 1.0,   # unidade-milheiro: argila + lenha/cavaco
            "preco_materia_prima_kg": 180.0,    # R$/milheiro (argila própria + combustível)
            "coef_mat_secundario_por_kg": 0.02,
            "preco_mat_secundario_kg": 150.0,   # arames, filmes, insumos de forno
            "consumo_energia_cap_plena_kwh": 30_000.0,  # queima a lenha; energia p/ extrusora
            "terreno_realizado_rs": 40_000.0,   # inclui jazida de argila
            "obras_civis_m2": 800.0,
            "obras_civis_total_rs": 350_000.0,  # galpão + fornos
            "maquinas_equipamentos_total_rs": 220_000.0,  # extrusora, misturador, laminador
            "moveis_utensilios_total_rs": 15_000.0,
            "pro_labore_mensal_total_rs": 3_600.0,
            "quadro_pessoal": _quadro(
                mod=[
                    {"funcao": "Forneiro/mestre de queima", "quantidade": 2, "salario_mensal": 2_400.0},
                    {"funcao": "Operador de extrusora/carregador", "quantidade": 8, "salario_mensal": 1_800.0},
                ],
                moi=[
                    {"funcao": "Administrativo/vendas", "quantidade": 2, "salario_mensal": 2_500.0},
                ],
            ),
            "pct_vendas_a_prazo": 0.60,   # construção civil compra a prazo
            "prazo_medio_vendas_dias": 30.0,
            "prazo_estoque_mp_dias": 30.0,
            "prazo_estoque_pa_dias": 15.0,
            "prazo_fornecedores_dias": 20.0,
        },
        "descricao": "Olaria de porte médio produzindo tijolo furado (baiano) e tijolo comum para a construção civil regional.",
        "observacao": "Referência: pauta de ICMS da SEFAZ-GO (jun/2025) — tijolo comum R$ 495/milheiro na indústria e tijolo furado até R$ 980; média nacional R$ 450-650/milheiro. Adotado R$ 550/milheiro ex-forno para o mix TO. Não há cotação TO sistematizada.",
        "precos_refs": ["argila_combustivel_milheiro", "tijolo_furado_milheiro", "pedreiro_mensal_sinapi_to", "servente_mensal_sinapi_to"],
        "fontes": [
            {
                "titulo": "IN nº 076/2025-SIF — pauta de mercadorias grupo TIJOLO: comum R$ 495/mil (ind.), furado R$ 530-980/mil",
                "orgao": "SEFAZ-GO",
                "url": "https://appasp.economia.go.gov.br/legislacao/arquivos/SUPERINTENDENCIA/SIF/IN/IN_076_2025.htm",
            },
            {
                "titulo": "Milheiro de tijolo cerâmico R$ 450-650 no Brasil (Nordeste ~R$ 420)",
                "orgao": "referência de mercado nacional",
                "url": "https://rsai.com.br/milheiro-tijolo-preco-real-arquitetura-valor-obra/",
            },
        ],
    },
    # ------------------------------------------------------------------
    # 8. CAPIM DOURADO — ARTESANATO
    # ------------------------------------------------------------------
    {
        "id": "capim_dourado_artesanato",
        "nome": "Ateliê de Artesanato em Capim Dourado",
        "produto_principal": "Peça artesanal de capim dourado (un)",
        "subproduto_nome": "Aparas/rebarbas",
        "vocacao": "Bioeconomia do Cerrado — artesanato do Jalapão",
        "municipios_tipicos": ["Ponte Alta do Tocantins", "Mateiros", "São Félix do Tocantins"],
        "setor": "agroindustria",
        "inputs": {
            **_COMUM_NOVO,
            "razao_social": "Associação Arte e Ouro do Jalapão",
            "municipio": "Ponte Alta do Tocantins",
            "uf": "TO",
            "setor": "INDUSTRIA",
            "produto_principal": "Peça artesanal de capim dourado (un)",
            "capacidade_instalada_anual_kg": 24_000.0,  # ~2.000 peças/mês no mix
            "preco_venda_principal_kg": 55.0,  # preço médio ponderado ex-ateliê
            "subproduto_nome": "Aparas/rebarbas",
            "preco_venda_subproduto_kg": 0.0,
            "coef_materia_prima_por_kg": 1.0,   # por peça: capim + fio + verniz
            "preco_materia_prima_kg": 8.0,      # capim certificado ~R$ 5-8/peça
            "coef_mat_secundario_por_kg": 0.02,  # embalagem e etiqueta
            "preco_mat_secundario_kg": 25.0,
            "consumo_energia_cap_plena_kwh": 6_000.0,
            "terreno_realizado_rs": 12_000.0,
            "obras_civis_m2": 120.0,
            "obras_civis_total_rs": 140_000.0,
            "maquinas_equipamentos_total_rs": 45_000.0,
            "moveis_utensilios_total_rs": 18_000.0,
            "pro_labore_mensal_total_rs": 2_400.0,
            "quadro_pessoal": _quadro(
                mod=[
                    {"funcao": "Artesão(ã) produtor", "quantidade": 8, "salario_mensal": 1_800.0},
                ],
                moi=[
                    {"funcao": "Coordenador comercial", "quantidade": 1, "salario_mensal": 2_800.0},
                    {"funcao": "Auxiliar administrativo", "quantidade": 1, "salario_mensal": 2_000.0},
                ],
            ),
            "pct_vendas_a_prazo": 0.30,   # e-commerce + consignação em lojas
            "prazo_medio_vendas_dias": 25.0,
            "prazo_estoque_mp_dias": 45.0,  # capim colhido na safra (set-nov)
            "prazo_estoque_pa_dias": 30.0,
            "prazo_fornecedores_dias": 20.0,
        },
        "descricao": "Ateliê/associação que transforma capim dourado certificado em biojoias, sousplats e utilidades para turismo e e-commerce.",
        "observacao": "Mix de peças do varejo online tocantinense (R$ 25-295); adotado preço médio ex-ateliê R$ 55/peça (~70% do varejo). Extrativismo regulado: capim dourado colhido apenas na safra (set-nov) sob manejo — por isso o estoque de MP de 45 dias. Regime: Simples Anexo II.",
        "precos_refs": ["capim_dourado_tranca_peca", "capim_dourado_peca_varejo_to"],
        "fontes": [
            {
                "titulo": "Loja Capim Dourado Jalapão — biojoias e utilidades R$ 25-295 (Ponte Alta/TO)",
                "orgao": "Capim Dourado Jalapão",
                "url": "https://capimdouradojalapao.com/loja/",
            },
            {
                "titulo": "Fábrica Capim Dourado (Jalapão-TO) — sousplats e porta-copos R$ 48-155/un no varejo",
                "orgao": "Fábrica Capim Dourado",
                "url": "https://www.fabricacapimdourado.com.br/sousplats",
            },
        ],
    },
    # ------------------------------------------------------------------
    # 9. BOVINOCULTURA DE CORTE — ENGORDA
    # ------------------------------------------------------------------
    {
        "id": "bovinocultura_corte",
        "nome": "Recria e Engorda de Bovinos de Corte",
        "produto_principal": "Boi gordo (arroba)",
        "subproduto_nome": "Esterco",
        "vocacao": "Pecuária de corte — recria/engorda a pasto com suplementação",
        "municipios_tipicos": ["Araguaína", "Dianópolis", "Formoso do Araguaia"],
        "setor": "agroindustria",
        "inputs": {
            **_COMUM_NOVO,
            "razao_social": "Fazenda Santa Rita Agropecuária Ltda.",
            "municipio": "Dianópolis",
            "uf": "TO",
            "setor": "AGROPECUARIA",
            "produto_principal": "Boi gordo (arroba)",
            "capacidade_instalada_anual_kg": 8_000.0,  # ~8.000 @/ano (~530 cabeças em ciclo)
            "preco_venda_principal_kg": 310.0,  # R$/@ — Scot TO nov/2025
            "subproduto_nome": "Esterco",
            "preco_venda_subproduto_kg": 0.0,
            "coef_materia_prima_por_kg": 1.0,   # custo variável por @ produzida
            "preco_materia_prima_kg": 175.0,    # reposição amortizada + suplemento/insumos ~R$ 175/@
            "coef_mat_secundario_por_kg": 0.02,  # sal mineral, vacinas, vermífugo
            "preco_mat_secundario_kg": 120.0,
            "consumo_energia_cap_plena_kwh": 12_000.0,
            "terreno_realizado_rs": 0.0,        # pastagem arrendada
            "obras_civis_m2": 300.0,
            "obras_civis_total_rs": 120_000.0,  # curral, brete, balança, cochos
            "instalacoes_total_rs": 150_000.0,  # reforma de pastagem e cercas
            "maquinas_equipamentos_total_rs": 80_000.0,  # trator usado, embarcadouro
            "moveis_utensilios_total_rs": 8_000.0,
            "pro_labore_mensal_total_rs": 3_000.0,
            "regime_tributario": "legado",
            "aliquota_icms_vendas": 0.0,  # boi vivo in natura: saída isenta/diferida
            "quadro_pessoal": _quadro(
                mod=[
                    {"funcao": "Capataz/peão", "quantidade": 3, "salario_mensal": 2_000.0},
                ],
                moi=[
                    {"funcao": "Administrativo", "quantidade": 1, "salario_mensal": 2_500.0},
                ],
            ),
            "pct_vendas_a_prazo": 0.20,   # frigorífico paga à vista/curto prazo
            "prazo_medio_vendas_dias": 15.0,
            "prazo_estoque_mp_dias": 30.0,   # suplemento e sal mineral
            "prazo_estoque_pa_dias": 0.0,    # boi vendido vivo na pista
            "prazo_fornecedores_dias": 20.0,
        },
        "descricao": "Recria/engorda de ~530 cabeças/ano a pasto com suplementação mineral, vendendo ~8.000 @/ano a frigoríficos regionais.",
        "observacao": "Arroba do boi gordo TO (Scot Consultoria): R$ 300-310/@ em nov/2025, R$ 285-295/@ em jun/2025 — adotada média R$ 310/@. Custo variável de ~R$ 175/@ produzida (reposição amortizada + suplementação) estimado a partir do mercado de animais magros da mesma série; não é cotação oficial. Escala de ~500+ cabeças/ano é o ponto de equilíbrio típico da atividade; lotes menores tendem a margem negativa. Regime legado com ICMS zero — saída de bovino vivo in natura é isenta/diferida.",
        "precos_refs": ["boi_gordo_arroba_to", "vaca_gorda_arroba_to", "bezerro_desmama_cabeca_to", "boi_magro_cabeca_to"],
        "fontes": [
            {
                "titulo": "Alta do boi gordo no Tocantins — média estadual R$ 308/@ bruto (12/11/2025)",
                "orgao": "Scot Consultoria",
                "url": "https://diariotocantinense.com.br/2025/11/13/alta-boi-gordo-tocantins-novembro-2025/",
            },
            {
                "titulo": "Arroba do boi gordo R$ 285-295 no Tocantins (30/06/2025) — mercado físico por região",
                "orgao": "Scot Consultoria",
                "url": "https://portalcanaa.com.br/economia/mercado/arroba-do-boi-gordo-chega-a-r-29500-no-tocantins-nesta-segunda-feira-30-de-junho-de-2025/",
            },
        ],
    },
    # ------------------------------------------------------------------
    # 10. ENERGIA SOLAR RURAL — INTEGRADOR FOTOVOLTAICO
    # ------------------------------------------------------------------
    {
        "id": "energia_solar_rural",
        "nome": "Integradora de Energia Solar Rural",
        "produto_principal": "Sistema fotovoltaico instalado (Wp)",
        "subproduto_nome": "Serviços de O&M",
        "vocacao": "Transição energética — GD fotovoltaica para o campo",
        "municipios_tipicos": ["Palmas", "Gurupi", "Araguaína"],
        "setor": "servicos",
        "inputs": {
            **_COMUM_NOVO,
            "razao_social": "Sol do Tocantins Energia Ltda.",
            "municipio": "Gurupi",
            "uf": "TO",
            "setor": "SERVICOS",
            "produto_principal": "Sistema fotovoltaico instalado (Wp)",
            "capacidade_instalada_anual_kg": 800_000.0,  # em Wp, como o preço: ~800 kWp/ano (~65 kWp/mês)
            "preco_venda_principal_kg": 3.80,  # R$/Wp instalado, chave na mão (rural interior)
            "subproduto_nome": "Serviços de O&M",
            "preco_venda_subproduto_kg": 0.0,
            "coef_materia_prima_por_kg": 1.0,   # kit completo por Wp vendido
            "preco_materia_prima_kg": 1.60,     # módulos+inversor+estrutura+BOS ~R$ 1,55-1,80/Wp
            "coef_mat_secundario_por_kg": 0.05,  # cabos, conectores, proteções
            "preco_mat_secundario_kg": 2.0,
            "consumo_energia_cap_plena_kwh": 20_000.0,
            "terreno_realizado_rs": 0.0,        # escritório/depósito alugado
            "obras_civis_m2": 150.0,
            "obras_civis_total_rs": 180_000.0,
            "veiculo_total_rs": 90_000.0,       # caminhonete para instalações
            "maquinas_equipamentos_total_rs": 60_000.0,  # ferramentas, andaimes, EPIs
            "moveis_utensilios_total_rs": 25_000.0,
            "pro_labore_mensal_total_rs": 4_000.0,
            "regime_tributario": "legado",
            "aliquota_icms_vendas": 0.05,  # proxy de ISS+tributos de serviço (não há ICMS em instalação)
            "quadro_pessoal": _quadro(
                mod=[
                    {"funcao": "Eletricista instalador", "quantidade": 5, "salario_mensal": 2_600.0},
                ],
                moi=[
                    {"funcao": "Projetista/homologação", "quantidade": 1, "salario_mensal": 3_500.0},
                    {"funcao": "Administrativo/comercial", "quantidade": 1, "salario_mensal": 2_800.0},
                ],
            ),
            "pct_vendas_a_prazo": 0.50,   # parte à vista, parte financiada (FNE Sol/BDM)
            "prazo_medio_vendas_dias": 30.0,
            "prazo_estoque_mp_dias": 15.0,   # kits sob encomenda
            "prazo_estoque_pa_dias": 0.0,
            "prazo_fornecedores_dias": 25.0,
            "vetor_tocantins_2045_code": "TO2045_SUSTENTABILIDADE_TRANSICAO",
        },
        "descricao": "Integradora que projeta e instala sistemas fotovoltaicos on/off-grid para produtores rurais (irrigação, residências, agroindústrias).",
        "observacao": "Preço médio de GD no Brasil 3T/2025: R$ 2,49/Wp nacional, Norte R$ 2,61/Wp (Radar Solfácil); sistemas rurais/pequenos chegam a R$ 2,80-4,50/Wp e residenciais até R$ 3,62/Wp (Greener). Adotado R$ 3,80/Wp chave na mão para sistemas rurais de pequeno porte no interior do TO (logística e pouca concorrência local). Custo do kit estimado em ~45-55% do preço final. Tributação aproximada a ISS (5%): instalação é serviço, não circulação de mercadoria.",
        "precos_refs": ["kit_fotovoltaico_wp", "sistema_fv_rural_wp"],
        "fontes": [
            {
                "titulo": "Radar Solfácil 3T/2025 — preço médio nacional R$ 2,49/Wp; Norte R$ 2,61/Wp",
                "orgao": "Solfácil (via Revista Fotovolt)",
                "url": "https://www.arandanet.com.br/revista/fotovolt/noticia/11927-Preco-medio-da-energia-solar-sobe-1--no-3%C2%BA-trimestre.html",
            },
            {
                "titulo": "Estudo Estratégico GD Greener (1S/2025) — sistemas rurais/comerciais R$ 2,02-3,35/Wp",
                "orgao": "Greener / pv magazine Brasil",
                "url": "https://www.pv-magazine-brasil.com/2025/09/30/com-queda-de-precos-sistemas-residenciais-ampliam-representatividade-em-gd-diz-greener/",
            },
            {
                "titulo": "Estimativa 2025: sistemas fotovoltaicos rurais R$ 2,80-4,50/Wp instalados",
                "orgao": "referência de mercado nacional",
                "url": "https://wiezaenergia.com.br/preco-de-placas-solares-para-irrigacao-no-agronegocio-brasileiro/",
            },
        ],
    },
]

# Curadoria TRIB-3 (fatia F4 do plano RTC — mapa preset → NCM): cada caso-base
# declara o NCM do produto principal, ancorando a classificação tributária à
# tabela oficial do Fisco (ver src/rtc_fonte.PRESET_NCM — fonte única).
for _p in PRESETS_TO:
    _ncm_ref = PRESET_NCM.get(_p["id"])
    if _ncm_ref:
        _p["inputs"]["ncm_produto"] = _ncm_ref["ncm"]
        _p["ncm_observacao"] = _ncm_ref["observacao"]

# Curadoria FILA-QMC-01 (sanidade CNAE×NCM/faixas setoriais — tabela
# versionada CNAE 2.0/2.3 + PIA/PAC IBGE): cada caso-base ganha o CNAE de
# referência da atividade e o veredito de concordância CNAE×NCM em metadado
# (fora de ``inputs`` — ``cnae_principal`` é nó-raiz do usuário e ativaria
# camadas opt-in como o ICMS-ST).
from src import cnae_ncm_sanidade as _cnae_sanidade
for _p in PRESETS_TO:
    _cnae_ref = _cnae_sanidade.PRESET_CNAE.get(_p["id"])
    if _cnae_ref:
        _p["cnae_referencia"] = _cnae_ref
        _p["sanidade_cnae_ncm"] = _cnae_sanidade.resumo_preset(_p["id"])

_PRESET_KEYWORDS = (
    ("queijo_coalho", ("queijo", "laticin", "leite", "requij", "mussarela")),
    ("polpa_frutas", ("polpa", "fruta", "acai", "caju", "manga", "maracuja", "suco")),
    ("farinha_mandioca", ("farinha", "mandioca", "polvilho", "tapioca", "fecula")),
    ("mel_abelhas", ("mel", "abelha", "apicult", "propolis")),
    ("piscicultura_tilapia", ("tilapia", "tambaqui", "peixe", "piscicult", "pintado")),
    ("ceramica_tijolo", ("tijolo", "ceramica", "telha", "olaria")),
    ("capim_dourado_artesanato", ("capim dourado", "artesanato", "jalapao", "biojoia", "buriti")),
    ("bovinocultura_corte", ("boi gordo", "bovino", "bezerro", "gado de corte", "arroba")),
    ("energia_solar_rural", ("solar", "fotovolta", "kwp", "painel solar", "usina solar")),
    ("charque_bovino", ("charque", "carne seca", "carne de sol", "jerked beef")),
)


def com_referencias() -> List[Dict[str, Any]]:
    """Modelos com a fonte da CONAB resolvida pelo arquivo oficial do momento.

    Sem dado oficial (desligado ou ainda não baixado), fica o aviso de premissa.
    Nenhum valor de cálculo do modelo muda aqui.
    """
    saida = []
    for preset in PRESETS_TO:
        fontes = []
        for fonte in preset["fontes"]:
            pedido = fonte.get("conab")
            citada = conab_referencias.citar(pedido["codigo_ibge"], pedido["grupo"]) if pedido else None
            if citada:
                citada["titulo"] += f". {pedido['premissa']}"
            fontes.append(citada or {k: v for k, v in fonte.items() if k != "conab"})
        saida.append({**preset, "fontes": fontes})
    return saida


def match_and_scale_preset_to_inputs(
    partial_inputs: Dict[str, Any],
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Encontra o caso-base do Tocantins (`PRESETS_TO`) mais próximo do produto
    informado e dimensiona proporcionalmente CAPEX e mão de obra quando o
    usuário forneceu apenas dados parciais (ex.: relato por voz).

    Regras de integridade:
    - Jamais sobrescreve qualquer campo já informado explicitamente em ``partial_inputs``;
    - Só escala CAPEX/folha quando o usuário informou ``capacidade_instalada_anual_kg``
      (ou ``preco_venda_principal_kg``) e NÃO informou CAPEX nem quadro de pessoal;
    - Retorna ``(merged_inputs, preset_meta)`` com rastreabilidade completa.
    """
    out = dict(partial_inputs or {})
    prod_txt = str(out.get("produto_principal") or "").lower().strip()
    if not prod_txt:
        return out, {"matched": False, "preset_id": None}

    matched_preset = None
    for pid, kws in _PRESET_KEYWORDS:
        if any(kw in prod_txt for kw in kws):
            matched_preset = next((p for p in PRESETS_TO if p["id"] == pid), None)
            break
    if matched_preset is None:
        return out, {"matched": False, "preset_id": None}

    p_inp = dict(matched_preset.get("inputs") or {})
    cap_user = float(out.get("capacidade_instalada_anual_kg") or 0.0)
    cap_preset = float(p_inp.get("capacidade_instalada_anual_kg") or 1.0)
    preco_user = float(out.get("preco_venda_principal_kg") or p_inp.get("preco_venda_principal_kg") or 1.0)
    preco_preset = float(p_inp.get("preco_venda_principal_kg") or 1.0)

    # Fator de escala proporcional à Receita Bruta implícita (capacidade × preço),
    # limitado a [0.02, 3.00] para suportar desde microprodutores artesanais até plantas médias.
    if cap_user > 0 and cap_preset > 0:
        rob_ratio = (cap_user * preco_user) / max(1.0, cap_preset * preco_preset)
        scale_factor = max(0.02, min(3.00, rob_ratio))
    else:
        scale_factor = 1.0

    # 1. Coeficientes técnicos e parâmetros operacionais do setor (sem sobrescrever usuário)
    for k_tech in (
        "regime_tributario",
        "ncm_produto",
        "coef_materia_prima_por_kg",
        "preco_materia_prima_kg",
        "coef_mat_secundario_por_kg",
        "preco_mat_secundario_kg",
        "subproduto_nome",
        "preco_venda_subproduto_kg",
        "curva_ocupacao_capacidade",
        "pct_financiamento_fomento",
        "pct_capital_giro_associado",
        "prazo_estoque_mp_dias",
        "prazo_estoque_pa_dias",
    ):
        if k_tech not in out and k_tech in p_inp:
            out[k_tech] = p_inp[k_tech]

    if "consumo_energia_cap_plena_kwh" not in out and "consumo_energia_cap_plena_kwh" in p_inp:
        out["consumo_energia_cap_plena_kwh"] = round(float(p_inp["consumo_energia_cap_plena_kwh"]) * scale_factor, 2)
    if "obras_civis_m2" not in out and "obras_civis_m2" in p_inp:
        out["obras_civis_m2"] = round(float(p_inp["obras_civis_m2"]) * scale_factor, 2)

    # 2. CAPEX e Folha escalados quando o usuário não forneceu CAPEX nem folha explícitos
    user_gave_capex = any(
        k in out for k in ("obras_civis_total_rs", "maquinas_equipamentos_total_rs", "itens_investimento")
    )
    if not user_gave_capex:
        for k_cap in (
            "terreno_realizado_rs",
            "obras_civis_total_rs",
            "maquinas_equipamentos_total_rs",
            "moveis_utensilios_total_rs",
            "veiculo_total_rs",
        ):
            if k_cap in p_inp:
                out[k_cap] = round(float(p_inp[k_cap] or 0.0) * scale_factor, 2)

    user_gave_labor = any(
        k in out for k in ("folha_direta_anual_rs", "folha_indireta_anual_rs", "quadro_pessoal")
    )
    if not user_gave_labor:
        if "folha_direta_anual_rs" in p_inp or "folha_indireta_anual_rs" in p_inp:
            out["folha_direta_anual_rs"] = round(float(p_inp.get("folha_direta_anual_rs") or 0.0) * scale_factor, 2)
            out["folha_indireta_anual_rs"] = round(float(p_inp.get("folha_indireta_anual_rs") or 0.0) * scale_factor, 2)
        elif "quadro_pessoal" in p_inp and isinstance(p_inp["quadro_pessoal"], list):
            mod_sum = sum(
                float(r.get("quantidade", 0)) * float(r.get("salario_mensal", 0)) * 12.0
                for r in p_inp["quadro_pessoal"] if r.get("tipo") == "MOD"
            )
            moi_sum = sum(
                float(r.get("quantidade", 0)) * float(r.get("salario_mensal", 0)) * 12.0
                for r in p_inp["quadro_pessoal"] if r.get("tipo") == "MOI"
            )
            out["folha_direta_anual_rs"] = round(mod_sum * scale_factor, 2)
            out["folha_indireta_anual_rs"] = round(moi_sum * scale_factor, 2)
        if "pro_labore_mensal_total_rs" not in out:
            pl_mensal = float(p_inp.get("pro_labore_mensal_total_rs") or 2400.0)
            out["pro_labore_mensal_total_rs"] = round(pl_mensal * scale_factor, 2)

    return out, {
        "matched": True,
        "preset_id": matched_preset["id"],
        "preset_nome": matched_preset["nome"],
        "scale_factor": round(scale_factor, 4),
    }

