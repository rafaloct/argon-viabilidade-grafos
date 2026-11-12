"""Guia prático de obtenção dos documentos do checklist de protocolo.

Camada de "como conseguir, preencher e despachar" sobre
``src/checklist_documental.py`` (que cobre *o quê* e *a base legal*).
Cada guia responde: onde emitir, custo, prazo, quem preenche e o link
oficial — mais o ``roteiro_despacho`` passo a passo por linha de crédito.

``origem`` de cada documento:
- ``plataforma``: gerado pela Desenvolve TO (Carta Consulta, Projeto
  Definitivo, workbook XLSX, e-FNO) — sem esforço do proponente;
- ``proponente``: precisa ser providenciado pelo usuário (certidões,
  licenças, matrículas, declarações em modelo do banco);
- ``contador_terceiro``: tipicamente emitido/validado por contador,
  projetista credenciado ou outro terceiro.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional


def _norm(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()


def _g(
    como_obter: str,
    canal: str,
    custo_estimado: str,
    prazo_estimado: str,
    quem_preenche: str,
    url: Optional[str] = None,
    origem: str = "proponente",
) -> Dict[str, Any]:
    return {
        "como_obter": como_obter,
        "canal": canal,
        "custo_estimado": custo_estimado,
        "prazo_estimado": prazo_estimado,
        "quem_preenche": quem_preenche,
        "url_oficial": url,
        "origem": origem,
    }


# ---------------------------------------------------------------------------
# Guias por palavra-chave do nome do documento (ordem = prioridade de match)
# ---------------------------------------------------------------------------

_RE = List[tuple]


_GUIDES: _RE = [
    # -- Documentos que a própria plataforma já gera --------------------------
    (r"carta.consulta|carta consulta", _g(
        "Já gerado pela plataforma ao avaliar o projeto — baixe em HTML ou PDF na aba Resultado. Vale como manifestação de interesse para o gestor.",
        "Plataforma Desenvolve TO (botão de download)", "gratuito", "na hora",
        "gerado automaticamente", origem="plataforma")),
    (r"projeto definitivo|projeto empresarial|projeto de viabilidade|project finance|planilha", _g(
        "O Projeto Definitivo (22 seções, capa formal e sumário) e o workbook XLSX são gerados pela plataforma a partir da avaliação — baixe na aba Resultado.",
        "Plataforma Desenvolve TO (botão de download)", "gratuito", "na hora",
        "gerado automaticamente", origem="plataforma")),
    (r"e-fno|efno|arquivo eletronico|spdoc|dossie eletronico", _g(
        "O arquivo e-FNO é exportado pela plataforma no layout do dossiê eletrônico. O envio final é feito no canal do gestor (SPDOC/BASA Ambiental ou agência).",
        "Plataforma Desenvolve TO + canal do gestor", "gratuito", "na hora",
        "gerado automaticamente; protocolo pelo proponente", origem="plataforma")),

    # -- Identificação / constituição ----------------------------------------
    (r"\brg\b|\bcnh\b|cpf do|identificacao dos socios|documento de identidade", _g(
        "Use RG/CNH e CPF legíveis de todos os sócios e representantes que assinarão. Segunda via do CPF sai no site da Receita; RG na SSP/DETRAN do estado.",
        "Documento pessoal (2ª via: Receita/SSP)", "gratuito (2ª via do RG pode ter taxa estadual)", "na hora (se em mãos)",
        "proponente", url="https://servicos.receita.fazenda.gov.br/servicos/cpf/consultasituacao/consultapublica.asp")),
    (r"contrato social|estatuto|ccmei|junta comercial|cnpj", _g(
        "Solicite a via consolidada registrada na Junta Comercial do Tocantins (JUCETINS) ou o CCMEI no Portal do Empreendedor (MEI). O cartão CNPJ sai no site da Receita.",
        "JUCETINS / Portal do Empreendedor / Receita", "gratuito a ~R$ 90 (via JUCETINS)", "1–3 dias úteis",
        "proponente ou contador", url="https://www.gov.br/empresas-e-negocios/pt-br/empreendedor")),
    (r"comprovante de endereco", _g(
        "Conta de água, luz ou telefone emitida nos últimos 90 dias, em nome da empresa ou dos sócios; contrato de locação com firma reconhecida também serve.",
        "Concessionária (Energisa/Saneatins/operadora)", "gratuito", "na hora",
        "proponente")),

    # -- Certidões (quase todas gratuitas e online) ---------------------------
    (r"cnd.*feder|certidao negativa de debitos federais|certidao conjunta|rfb.*pgfn|inss", _g(
        "Emita a certidão conjunta RFB/PGFN gratuitamente no portal e-CAC ou na página de certidões da Receita — informe o CNPJ e baixe o PDF na hora.",
        "Online — Receita Federal (e-CAC)", "gratuito", "na hora",
        "proponente ou contador", url="https://solucoes.receita.fazenda.gov.br/servicos/certidaointernet/pj/emitir")),
    (r"fgts|crf", _g(
        "Emita a Certidão de Regularidade do FGTS no site da Caixa (grátis, na hora). Empresa sem empregados apresenta declaração própria de inexigibilidade.",
        "Online — Caixa Econômica Federal", "gratuito", "na hora",
        "proponente ou contador", url="https://consulta-crf.caixa.gov.br/consultacrf/pages/consultaEmpregador.jsf")),
    (r"cndt|debitos trabalhistas", _g(
        "Emita gratuitamente no portal do Tribunal Superior do Trabalho (CNDT) — informe o CNPJ e baixe na hora.",
        "Online — TST", "gratuito", "na hora",
        "proponente ou contador", url="https://cndt-certidao.tst.jus.br/emitirCertidao.faces")),
    (r"certid.*estadual|cnd.*estadual|certid.*municipal|cnd.*municipal|cpend|debitos estaduais e municipais|debitos municipais", _g(
        "CND estadual no portal da SEFAZ-TO; certidão municipal na Prefeitura da sede e do local do empreendimento (algumas emitem online, outras por balcão/protocolo).",
        "Online SEFAZ-TO + Prefeitura", "gratuito a ~R$ 20 por certidão", "na hora a 3 dias úteis",
        "proponente ou contador", url="https://sefaz.to.gov.br")),
    (r"certidao.*civel|certidao.*criminal|protesto|tjsp|distribuidor", _g(
        "Emita nos cartórios distribuidores cíveis/criminais da comarca ou nos portais dos tribunais (TJ-TO para certidões estaduais; protesto no IEPTB/central de serviços eletrônicos).",
        "Cartório / portal do tribunal", "R$ 10–60 por certidão", "na hora a 2 dias úteis",
        "proponente ou contador")),
    (r"certidao de casamento|certidao de nascimento|estado civil", _g(
        "Segunda via no cartório de registro civil onde foi lavrado o ato; pedidos online em muitos cartórios (registrocivil.org.br).",
        "Cartório de Registro Civil", "R$ 30–80", "1–5 dias úteis",
        "proponente")),

    # -- Licenças e imóvel ----------------------------------------------------
    (r"alvara|licenca de funcionamento|licenca de localizacao", _g(
        "Solicite na Prefeitura do município do empreendimento (em Palmas, via portal do cidadão/SEPLAN; demais municípios, setor de tributos/alvarás). CNAE e endereço devem bater com a atividade do projeto.",
        "Prefeitura municipal", "R$ 50–400 conforme o município", "3–15 dias úteis",
        "proponente (com contador)")),
    (r"licenca ambiental|licenciamento ambiental|naturatins|conama", _g(
        "Requerimento na NATURATINS (órgão ambiental do TO) com ART do responsável técnico, memorial descritivo e CAR/CCIR do imóvel. Porte/localização definem LP/LI/LO.",
        "Naturatins (presencial ou sistema)", "taxa variável por porte", "15–90 dias conforme a licença",
        "projetista/engenheiro responsável", origem="contador_terceiro",
        url="https://naturatins.to.gov.br")),
    (r"matricula|escritura|car\b|ccir|certidao de inteiro teor|im[óo]vel", _g(
        "Certidão de inteiro teor no Cartório de Registro de Imóveis da comarca do imóvel; CAR no SICAR; CCIR no INCRA — necessários quando o imóvel entra como garantia.",
        "Cartório de Imóveis / SICAR / INCRA", "R$ 40–150 por documento", "2–10 dias úteis",
        "proponente", url="https://www.car.gov.br")),
    (r"vigilancia sanitaria|visa|sif\b|sim\b|registro.*ministerio da agricultura|mapa", _g(
        "Licença sanitária municipal/estadual na VISA competente; produtos de origem animal com venda interestadual exigem selo SIF (MAPA) — o SISBI-POA estadual atende comércio interno.",
        "VISA municipal/estadual · MAPA (SIF)", "taxa variável", "15–60 dias",
        "responsável técnico (veterinário/eng. de alimentos)", origem="contador_terceiro")),

    # -- Declarações em modelo do banco ---------------------------------------
    (r"declarac|termo de|anuencia|compromisso", _g(
        "Baixe o modelo oficial no portal de Orientações de Fomento do gestor (BASA mantém Declaração Sócio-Administrador, Declaração de Dispensa de CND, Carta de Anuência etc.). Preencha, assine e reconheça firma quando exigido.",
        "Portal do gestor (modelos prontos)", "gratuito", "na hora",
        "proponente (sócio-administrador)")),
    (r"quadro de endividamento|extratos bancarios|movimentacao financeira", _g(
        "Extratos dos últimos 6 meses pelo internet banking/app do banco onde a empresa movimenta. O Quadro de Endividamento usa o modelo BASA — liste financiamentos, empréstimos e parcelas vigentes.",
        "Internet banking + modelo do gestor", "gratuito", "na hora",
        "proponente (com contador)")),
    (r"demonstrac|balanco|dre\b|demonstrativo contabil|balancete|declaracao de faturamento", _g(
        "Balancete/DRE dos últimos exercícios emitidos e assinados pelo contador (com assinatura do responsável legal). Microempresa sem escrituração apresenta declaração de faturamento do contador.",
        "Contador da empresa", "incluído na contabilidade (ou ~R$ 300–800 avulso)", "2–7 dias úteis",
        "contador", origem="contador_terceiro")),
    (r"imposto de renda|dirpf|dctf|ecf|dipj|recibo.*declaracao", _g(
        "Última DIRPF dos sócios e ECF/DCTF da empresa com recibo de entrega — seu contador emite pelo programa da Receita.",
        "Contador / e-CAC Receita", "gratuito (se já entregue)", "na hora",
        "contador", origem="contador_terceiro")),

    # -- Orçamentos e projeto técnico -----------------------------------------
    (r"orcamento|cotacao|proposta de fornecedor|fornecedor", _g(
        "Peça 2–3 orçamentos formais por item de CAPEX (máquinas, obras, móveis) em papel timbrado ou e-mail do fornecedor, válidos por 30–60 dias. Alimente o itemizador da Trilha — a plataforma já os organiza no Projeto Definitivo.",
        "Fornecedores (e-mail/WhatsApp comercial)", "gratuito", "1–7 dias",
        "proponente")),
    (r"planta|memorial descritivo|projeto arquitetonico|art\b|rrt\b|layout", _g(
        "Planta baixa/layout do empreendimento e memorial descritivo assinados por engenheiro ou arquiteto, com ART/RRT — exigidos para obras civis e licenciamento.",
        "Engenheiro/arquiteto + CREA-TO", "R$ 1.000–5.000 conforme o escopo", "5–20 dias",
        "projetista credenciado", origem="contador_terceiro")),
    (r"laudo|avaliao|avaliacao de garantias|parecer de valor", _g(
        "Laudo de avaliação dos bens oferecidos em garantia, emitido por engenheiro de avaliações ou corretor credenciado (CNAI/CRECI); para imóvel rural, o BASA aceita o Relatório de Opinião de Valor.",
        "Avaliador credenciado", "R$ 800–3.000", "5–15 dias",
        "engenheiro de avaliações/corretor", origem="contador_terceiro")),
    (r"apolice|seguro", _g(
        "Cotações de seguro dos bens dados em garantia junto a corretora — exigidas na contratação (penhor/hipoteca/alienação exigem cobertura).",
        "Corretora de seguros", "gratuito na cotação", "1–5 dias",
        "proponente (corretora)")),
    (r"pesquisa de mercado|estudo de mercado|plano de negocio", _g(
        "A plataforma já cobre viabilidade técnica, territorial e financeira. Se a linha pedir plano de negócio formal, use o Projeto Definitivo gerado + anexos.",
        "Plataforma Desenvolve TO", "gratuito", "na hora",
        "gerado automaticamente", origem="plataforma")),
    (r"cooperativ|carteira de produtor|declaracao de aptidao|dap\b|pronaf", _g(
        "DAP/CAF emitida na emissora estadual (Emater-TO/Sindicato dos Trabalhadores Rurais) com documentos pessoais, CAR/CCIR e comprovante de atividade.",
        "Emater-TO / STR / sistema CAF", "gratuito", "1–5 dias",
        "proponente rural")),
]

_DEFAULT_GUIDE = _g(
    "Consulte o órgão emissor indicado e a fonte oficial da linha listada abaixo — requisitos pontuais variam por gestor.",
    "Órgão emissor / portal do gestor", "verificar junto ao emissor", "variável",
    "proponente",
)


def guia_para_documento(doc_nome: str, orgao_emissor: str = "") -> Dict[str, Any]:
    """Guia prático de obtenção para um documento do checklist.

    Casa por regex no nome do documento (prioridade de declaração); fallback
    genérico quando não há guia específico.
    """
    alvo = _norm(doc_nome)
    for pattern, guia in _GUIDES:
        if re.search(pattern, alvo):
            return dict(guia)
    return dict(_DEFAULT_GUIDE)


def slug_doc(doc_nome: str) -> str:
    """Chave estável do documento para rastreamento de status por projeto."""
    s = _norm(doc_nome)
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s[:80]


# ---------------------------------------------------------------------------
# Roteiro de despacho — o que fazer depois de reunir o dossiê
# ---------------------------------------------------------------------------

ROTEIRO_DESPACHO: Dict[str, Dict[str, Any]] = {
    "fno_basa": {
        "canal_protocolo": "SPDOC — Dossiê Eletrônico do Banco da Amazônia (via agência BASA ou BASA Ambiental para agro)",
        "url_canal": "https://www.bancoamazonia.com.br/linhas-de-fomento/orientacoes-fomento",
        "passos": [
            {"ordem": 1, "titulo": "Reunir bloqueantes de cadastro e projeto",
             "detalhe": "Sem esses documentos a proposta nem é registrada — complete todos os itens marcados como bloqueantes."},
            {"ordem": 2, "titulo": "Organizar o dossiê no padrão SPDOC",
             "detalhe": "Nomeie os arquivos conforme o checklist SPDOC do BASA (pastas codificadas). A Carta Consulta e o e-FNO exportados pela plataforma já seguem a estrutura."},
            {"ordem": 3, "titulo": "Protocolar junto à agência BASA",
             "detalhe": "Entregue o dossiê na agência do Banco da Amazônia que atende o município (projetos agro entram pelo BASA Ambiental). Guarde o número de protocolo."},
            {"ordem": 4, "titulo": "Acompanhar a análise e complementar",
             "detalhe": "O gerente pode pedir documentos das fases seguintes (garantias, licenciamento). Responda rápido para não expirar certidões."},
            {"ordem": 5, "titulo": "Formalizar garantias e contratar",
             "detalhe": "Após aprovação: registro de garantias, seguros exigidos e assinatura do contrato — só então o desembolso é liberado."},
        ],
    },
    "fco": {
        "canal_protocolo": "Banco do Brasil — agência ou canal digital de fomento (SUDECO/FCO Empresarial)",
        "url_canal": "https://www.gov.br/sudeco/pt-br/acesso-a-informacao/acoes-e-programas/fco/fco-empresarial",
        "passos": [
            {"ordem": 1, "titulo": "Reunir bloqueantes de cadastro e projeto",
             "detalhe": "Complete todos os bloqueantes antes de buscar o agente."},
            {"ordem": 2, "titulo": "Carta-consulta digital (se >= R$ 500 mil)",
             "detalhe": "Projetos maiores seguem o fluxo digital da SUDECO — a Carta Consulta gerada aqui serve de base da manifestação."},
            {"ordem": 3, "titulo": "Protocolar no Banco do Brasil",
             "detalhe": "Entregue o dossiê na agência BB que atende a região e anote o protocolo."},
            {"ordem": 4, "titulo": "Análise, garantias e contratação",
             "detalhe": "Complemente garantias/licenças sob demanda, formalize e acompanhe o desembolso."},
        ],
    },
    "fne": {
        "canal_protocolo": "Banco do Nordeste — agência BNB ou Crediamigo/Agroamigo",
        "url_canal": "https://www.bnb.gov.br",
        "passos": [
            {"ordem": 1, "titulo": "Reunir bloqueantes de cadastro e projeto", "detalhe": "Complete os bloqueantes."},
            {"ordem": 2, "titulo": "Protocolar na agência BNB", "detalhe": "Dossiê na agência que atende o município; propostas rurais seguem roteiro Agroamigo."},
            {"ordem": 3, "titulo": "Análise, garantias e contratação", "detalhe": "Complementos, garantias, contrato e desembolso."},
        ],
    },
    "bndes": {
        "canal_protocolo": "BNDES Online (operação direta) ou agente financeiro credenciado (indireta)",
        "url_canal": "https://www.bndes.gov.br",
        "passos": [
            {"ordem": 1, "titulo": "Reunir bloqueantes de cadastro e projeto", "detalhe": "Complete os bloqueantes da Circular SUP/ADIG."},
            {"ordem": 2, "titulo": "Escolher o canal da operação", "detalhe": "Indireta (banco credenciado repassa) é o caminho comum para PMEs; direta pede cadastro no BNDES Online."},
            {"ordem": 3, "titulo": "Protocolar o dossiê", "detalhe": "Submeta os documentos no canal escolhido e guarde o número da solicitação."},
            {"ordem": 4, "titulo": "Análise, garantias e contratação", "detalhe": "O agente/BNDES pede complementos; após aprovação, formalize garantias e contrate."},
        ],
    },
    "pronampe": {
        "canal_protocolo": "Instituição financeira participante (BB, Caixa, BASA, bancos privados) — garantia FGO",
        "url_canal": "https://www.gov.br/fazenda/pt-br/assuntos/pronampe",
        "passos": [
            {"ordem": 1, "titulo": "Reunir bloqueantes de cadastro e projeto", "detalhe": "Complete os bloqueantes (CNPJ ativo, regularidades, faturamento dentro do teto)."},
            {"ordem": 2, "titulo": "Autorizar compartilhamento de dados no e-CAC",
             "detalhe": "O Pronampe exige autorização da empresa para a Receita compartilhar dados fiscais com a instituição (Portaria RFB nº 52/2021) — feito online no e-CAC."},
            {"ordem": 3, "titulo": "Protocolar na instituição participante", "detalhe": "Escolha o banco onde a empresa já tem relacionamento — a análise é simplificada com a garantia FGO."},
            {"ordem": 4, "titulo": "Contratação e desembolso", "detalhe": "Sem fase de garantias reais pesadas — contrato assinado e desembolso direto."},
        ],
    },
    "finep_inovacred": {
        "canal_protocolo": "Agente repassador FINEP (bancos/BDs regionais) ou FINEP direto",
        "url_canal": "https://www.finep.gov.br",
        "passos": [
            {"ordem": 1, "titulo": "Reunir bloqueantes de cadastro e projeto", "detalhe": "Complete os bloqueantes do agente escolhido."},
            {"ordem": 2, "titulo": "Protocolar junto ao agente", "detalhe": "Dossiê + plano de inovação — destaque TRL, diferencial tecnológico e mercado."},
            {"ordem": 3, "titulo": "Análise e contratação", "detalhe": "Complementos técnicos, garantias conforme o agente e desembolso."},
        ],
    },
}


def roteiro_para_linha(chave_linha: str) -> Optional[Dict[str, Any]]:
    return ROTEIRO_DESPACHO.get(chave_linha)
