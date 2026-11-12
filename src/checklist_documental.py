"""
Checklist Documental para Protocolo por Linha de Crédito e Fomento (Brasil).

Consolida, por linha de financiamento — FNO (Banco da Amazônia), FCO (Banco do
Brasil), FNE (Banco do Nordeste), BNDES, Pronampe e FINEP Inovacred — a
documentação exigida no dossiê de protocolo e nas fases seguintes do processo
de crédito (cadastro, projeto, garantia, licenciamento e contratação).

Cada documento carrega ``base_legal`` com a citação verificável da exigência
(lei, decreto, resolução CMN/CONAMA, circular BNDES, cartilha SUDECO, checklist
BASA/BNB/FINEP ou manual do agente). Exigências usuais do mercado que não puderam
ser atadas a um diploma específico são marcadas honestamente como
``"requisito usual — confirmar com o gestor"``.

Fontes de referência pesquisadas:
- BASA — Orientações de Fomento / Checklist dossiê eletrônico (SPDOC) e BASA
  Ambiental: bancoamazonia.com.br/empresas/empresas-orientacoes-fomento
- BNDES — Circular SUP/ADIG nº 22/2013, Anexo II (Lista de Documentos do dossiê
  da operação): bndes.gov.br/sbn/BNDES_online
- SUDECO — Cartilha FCO e "Como Pleitear Financiamento" (inclui carta-consulta
  digital >= R$ 500 mil): gov.br/sudeco
- BNB — "Proposta de Crédito — roteiros e recomendações", documentação cadastral
  PJ e roteiro Seap: bnb.gov.br
- Pronampe — Lei nº 13.999/2020, cartilha Caixa e FAQ Receita Federal
  (compartilhamento e-CAC, Portaria RFB nº 52/2021)
- FINEP — Manual do Cliente e check-lists Inovacred dos agentes repassadores.
"""

from __future__ import annotations
from typing import Any, Dict, List, Optional

# Fases em que a ausência de um documento obrigatório impede o próprio
# registro/protocolo da proposta junto ao agente financeiro. Garantias,
# licenciamento e contratação bloqueiam etapas posteriores (análise,
# formalização e desembolso), não o protocolo.
FASES_QUE_BLOQUEIAM_PROTOCOLO = ("cadastro", "projeto")

_FASES_VALIDAS = ("cadastro", "projeto", "garantia", "licenciamento", "contratacao")


def _doc(
    doc: str,
    obrigatorio: bool,
    fase: str,
    detalhe: str,
    base_legal: str,
    orgao_emissor: str,
) -> Dict[str, Any]:
    assert fase in _FASES_VALIDAS, f"fase inválida: {fase}"
    return {
        "doc": doc,
        "obrigatorio": obrigatorio,
        "fase": fase,
        "detalhe": detalhe,
        "base_legal": base_legal,
        "orgao_emissor": orgao_emissor,
    }


CHECKLIST_DOCUMENTAL: Dict[str, Dict[str, Any]] = {
    # ----------------------------------------------------------------------
    # FNO — Banco da Amazônia (BASA) — supervisão SUDAM/MIDR
    # ----------------------------------------------------------------------
    "fno_basa": {
        "linha": "fno_basa",
        "nome": "FNO — Fundo Constitucional de Financiamento do Norte",
        "gestor": "Banco da Amazônia S.A. (BASA) — supervisão SUDAM/MIDR",
        "fontes_oficiais": [
            {"titulo": "Orientações de Fomento — Empresarial (não-rural)", "tipo": "portal + modelos",
             "url": "https://www.bancoamazonia.com.br/linhas-de-fomento/orientacoes-fomento",
             "contem": "FISA, Apêndice G — Formulário ASG, Declaração Sócio-Administrador, Declaração de Existência de Operações, Declaração de Dispensa de CND, Carta de Anuência, Declaração CVM, Quadro de Endividamento, Comprovação de Liberação de Parcela"},
            {"titulo": "Orientações de Fomento — Agronegócio", "tipo": "portal + modelos",
             "url": "https://www.bancoamazonia.com.br/rural/orientacao-formento",
             "contem": "Todos os modelos acima + Declaração de Coordenadas Geodésicas, Relatório de Opinião de Valor (imóvel rural) e Planilha AmazôniaRural V6 (integrada ao BASA Ambiental)"},
            {"titulo": "Checklist SPDOC — Dossiê Eletrônico", "tipo": "checklist oficial",
             "url": "https://www.bancoamazonia.com.br/component/edocman/projeto-fomento-nao-rural/cheklist-naorural",
             "contem": "Padronização das pastas do dossiê digital, codificação e nomes dos arquivos exigidos na proposta"},
            {"titulo": "BASA Ambiental", "tipo": "sistema",
             "url": "https://www.bancoamazonia.com.br/rural/orientacao-formento",
             "contem": "Sistema de gestão de risco socioambiental — via eletrônica obrigatória da proposta (acesso orientado pela agência)"},
        ],
        "documentos": [
            _doc(
                "RG ou CNH e CPF do(s) responsável(is)/sócio(s)",
                True, "cadastro",
                "Identificação dos sócios e representantes legais que assinarão a proposta e o contrato (cópia legível).",
                "Checklist do dossiê eletrônico BASA — Orientações de Fomento",
                "SSP/DETRAN-UF e Receita Federal",
            ),
            _doc(
                "Contrato social/estatuto consolidado registrado na Junta Comercial + cartão CNPJ",
                True, "cadastro",
                "Ato constitutivo e última alteração com registro; MEI apresenta o CCMEI.",
                "Lei nº 8.934/1994 (registro público de empresas mercantis); requisito usual — confirmar com o gestor",
                "Junta Comercial (JUCE) e Receita Federal",
            ),
            _doc(
                "Comprovante de endereço da empresa e dos sócios (máx. 90 dias)",
                True, "cadastro",
                "Conta de água/luz/telefone ou contrato de locação com firma reconhecida.",
                "requisito usual — confirmar com o gestor",
                "Concessionária de utilidade pública / Prefeitura",
            ),
            _doc(
                "Certidão Negativa de Débitos Federais (CND RFB + PGFN — inclui INSS)",
                True, "cadastro",
                "Certidão conjunta de débitos federais e dívida ativa, válida na data do protocolo.",
                "Lei nº 9.012/1995; IN RFB nº 2.063/2021 (certidão conjunta RFB/PGFN)",
                "Receita Federal / Procuradoria-Geral da Fazenda Nacional",
            ),
            _doc(
                "Certidão de Regularidade do FGTS (CRF)",
                True, "cadastro",
                "Exigida de empregadores; empresa sem empregados apresenta declaração própria.",
                "Lei nº 8.036/1990, art. 27 (condição para concessão de crédito por IF)",
                "Caixa Econômica Federal (FGTS)",
            ),
            _doc(
                "Certidão Negativa de Débitos Trabalhistas (CNDT)",
                True, "cadastro",
                "Emitida gratuitamente no portal do Tribunal Superior do Trabalho.",
                "Lei nº 12.440/2011",
                "Tribunal Superior do Trabalho (TST)",
            ),
            _doc(
                "Certidões negativas de débitos estaduais e municipais",
                True, "cadastro",
                "CND/CPEND da sede e do local do empreendimento.",
                "requisito usual — confirmar com o gestor",
                "SEFAZ-TO / Prefeitura municipal",
            ),
            _doc(
                "Declaração de não impedimento / Declaração do sócio-administrador (modelo BASA)",
                True, "cadastro",
                "Declara inexistência de impedimento legal do proponente e dos sócios; BASA disponibiliza o modelo 'Declaração Sócio-Administrador'.",
                "Lei nº 7.827/1989; modelo BASA — Orientações de Fomento",
                "Proponente (modelo do BASA)",
            ),
            _doc(
                "Alvará de licença de funcionamento e localização",
                True, "cadastro",
                "Alvará municipal compatível com a atividade do empreendimento.",
                "requisito usual — confirmar com o gestor",
                "Prefeitura municipal",
            ),
            _doc(
                "Quadro de endividamento e extratos bancários (últimos 6 meses)",
                True, "cadastro",
                "Relação de dívidas e movimentação financeira; BASA disponibiliza o modelo 'Quadro de Endividamento'.",
                "Modelo BASA — Orientações de Fomento; requisito usual — confirmar com o gestor",
                "Instituições financeiras / contador do proponente",
            ),
            _doc(
                "Plano de negócio / projeto técnico de viabilidade",
                True, "projeto",
                "Projeto de investimento com usos e fontes, DRE, fluxo de caixa e indicadores (esta plataforma gera o dossiê no roteiro do BASA).",
                "Lei nº 7.827/1989 e Programação Financeira do FNO (SUDAM/MIDR); roteiros e planilhas BASA",
                "Proponente / projetista credenciado",
            ),
            _doc(
                "Orçamentos dos bens e serviços — mínimo de 3 cotações por item",
                True, "projeto",
                "Cotações com mesmo escopo e data recente, para comprovação de preço de mercado dos itens financiáveis.",
                "requisito usual — confirmar com o gestor",
                "Fornecedores",
            ),
            _doc(
                "ART — Anotação de Responsabilidade Técnica (quando houver obra/instalação)",
                True, "projeto",
                "ART do responsável técnico pela elaboração do projeto e pela execução de obras e instalações.",
                "Lei nº 6.496/1977",
                "CREA / CAU",
            ),
            _doc(
                "FISA — Ficha de Informações Socioambientais / BASA Ambiental",
                True, "projeto",
                "Análise de risco socioambiental da operação, alimentada com dados do imóvel via SICAR no BASA Ambiental.",
                "Resolução CMN nº 4.327/2014 (Política de Responsabilidade Socioambiental — PRSA); Checklist BASA Ambiental",
                "Proponente / BASA Ambiental",
            ),
            _doc(
                "Licença ambiental prévia/de instalação (quando a atividade exigir licenciamento)",
                True, "licenciamento",
                "LP/LI do órgão ambiental para atividades potencialmente poluidoras; atividades de baixo impacto podem ser dispensadas.",
                "Lei nº 6.938/1981; Resolução CONAMA nº 237/1997",
                "Naturatins (órgão ambiental do TO) ou IBAMA",
            ),
            _doc(
                "CAR — Cadastro Ambiental Rural",
                False, "licenciamento",
                "Obrigatório apenas quando o empreendimento estiver em imóvel rural; insumo do BASA Ambiental (SICAR).",
                "Lei nº 12.651/2012, art. 29 (CAR obrigatório para imóveis rurais)",
                "SICAR / Serviço Florestal Brasileiro",
            ),
            _doc(
                "ITR/CCIR ou título de posse do imóvel rural",
                False, "cadastro",
                "Obrigatório para operação vinculada a imóvel rural: CCIR (INCRA) + ITR (Receita) ou título de posse regular.",
                "Lei nº 4.504/1964 (Estatuto da Terra — CCIR); Lei nº 9.393/1996 (ITR)",
                "INCRA / Receita Federal",
            ),
            _doc(
                "DAP/CAF — Cadastro da Agricultura Familiar",
                False, "cadastro",
                "Obrigatório apenas para beneficiários do Pronaf (agricultura familiar).",
                "Lei nº 11.326/2006; Decreto nº 8.232/2014 (CAF substituiu a DAP)",
                "MAPA / Emater-TO",
            ),
            _doc(
                "Matrícula atualizada e certidão de ônus do(s) imóvel(is) oferecido(s) em garantia",
                True, "garantia",
                "Matrícula com certidão de ônus reais e ações dos bens dados em hipoteca/alienação fiduciária.",
                "Lei nº 6.015/1973 (registros públicos); requisito usual — confirmar com o gestor",
                "Cartório de Registro de Imóveis",
            ),
            _doc(
                "Documentos dos avalistas (RG/CPF, comprovante de residência e renda, certidão de estado civil)",
                True, "garantia",
                "Sócios avalistas e cônjuges, conforme o regime de casamento (outorga conjugal quando aplicável).",
                "requisito usual — confirmar com o gestor",
                "Receita Federal / cartório de notas",
            ),
            _doc(
                "Dossiê eletrônico completo (protocolo digital + via física)",
                True, "contratacao",
                "A proposta só é protocolada com o dossiê eletrônico organizado pelo checklist BASA (formatos pdf/xls/dwg/tif etc.).",
                "BASA — Orientações de Fomento (dossiê eletrônico / checklist SPDOC)",
                "Proponente → BASA",
            ),
            _doc(
                "CNDs e CRF revalidadas na contratação e em cada liberação",
                True, "contratacao",
                "Certidões fiscais e FGTS devem estar válidas na data de contratação e de cada desembolso.",
                "requisito usual — confirmar com o gestor",
                "RFB/PGFN/Caixa Econômica Federal",
            ),
        ],
    },
    # ----------------------------------------------------------------------
    # FCO — Banco do Brasil / agentes credenciados — supervisão SUDECO/MIDR
    # ----------------------------------------------------------------------
    "fco": {
        "linha": "fco",
        "nome": "FCO — Fundo Constitucional de Financiamento do Centro-Oeste",
        "gestor": "Banco do Brasil S.A. e agentes credenciados — supervisão SUDECO/MIDR",
        "fontes_oficiais": [
            {"titulo": "FCO — página oficial SUDECO", "tipo": "portal",
             "url": "https://www.gov.br/sudeco/pt-br/assuntos/fundo-constitucional-de-financiamento-do-centro-oeste",
             "contem": "Programação do Fundo, instituições credenciadas, regras dos CDEs estaduais"},
            {"titulo": "Carta-Consulta Digital do FCO", "tipo": "formulário oficial",
             "url": "https://www.gov.br/sudeco/pt-br/assuntos/fundo-constitucional-de-financiamento-do-centro-oeste/carta-consulta-digital-do-fco",
             "contem": "Formulário digital obrigatório para operações ≥ R$ 500 mil, Linha CT&I e Condições Diferenciadas Pantanal/Cerrado"},
            {"titulo": "Serviço gov.br — Preencher Carta-Consulta", "tipo": "sistema",
             "url": "https://www.gov.br/pt-br/servicos/preencher-cartas-consulta-do-fundo-constitucional-de-financiamento-do-centro-oeste",
             "contem": "Preenchimento online e acompanhamento do trâmite junto à IF e ao CDE (requer conta gov.br)"},
            {"titulo": "Cartilha FCO 2026 (PDF)", "tipo": "cartilha",
             "url": "https://www.gov.br/sudeco/pt-br/assuntos/fundo-constitucional-de-financiamento-do-centro-oeste/publicacoes-e-informacoes-gerenciais/CartilhaFCO2026v424Mar2026compactada.pdf/@@display-file/file",
             "contem": "Regras de operação, documentação por setor (Rural/Empresarial) e condições diferenciadas"},
        ],
        "documentos": [
            _doc(
                "Conta corrente ativa no Banco do Brasil (ou agente credenciado FCO)",
                True, "cadastro",
                "Proponente correntista de uma das IFs credenciadas: BB, Bancoob, BRB, BRDE, Credicoamo, Cresol, Goiás Fomento, MT Fomento, Sicredi, Unicred-MT ou Caixa (MPO).",
                "SUDECO — Cartilha FCO e 'Como Pleitear Financiamento'; condições de contratação BB FCO Empresarial",
                "Banco do Brasil / agente credenciado",
            ),
            _doc(
                "Documentos de identidade e CPF dos sócios/representantes legais",
                True, "cadastro",
                "RG/CNH e CPF dos responsáveis que assinarão a proposta e o contrato.",
                "requisito usual — confirmar com o gestor",
                "SSP/DETRAN-UF e Receita Federal",
            ),
            _doc(
                "Contrato social/estatuto consolidado + cartão CNPJ",
                True, "cadastro",
                "Ato constitutivo com todas as alterações registradas na Junta Comercial.",
                "Lei nº 8.934/1994; requisito usual — confirmar com o gestor",
                "Junta Comercial / Receita Federal",
            ),
            _doc(
                "Comprovante de endereço + contrato de locação do imóvel do empreendimento (quando houver)",
                True, "cadastro",
                "A Cartilha FCO cita o 'contrato de locação do imóvel a ser utilizado no desenvolvimento da atividade produtiva'.",
                "SUDECO — Cartilha FCO",
                "Locador / cartório de notas",
            ),
            _doc(
                "Certidão Negativa de Débitos Federais junto ao INSS e à Receita Federal (CND RFB/PGFN)",
                True, "cadastro",
                "Certidão conjunta citada expressamente na Cartilha FCO entre os documentos da proposta.",
                "Lei nº 9.012/1995; IN RFB nº 2.063/2021; SUDECO — Cartilha FCO",
                "Receita Federal / PGFN",
            ),
            _doc(
                "Certidão de Regularidade do FGTS (CRF)",
                True, "cadastro",
                "Regularidade dos depósitos do FGTS dos empregados.",
                "Lei nº 8.036/1990, art. 27",
                "Caixa Econômica Federal (FGTS)",
            ),
            _doc(
                "Certidão Negativa de Débitos Trabalhistas (CNDT)",
                True, "cadastro",
                "Emitida no portal do TST.",
                "Lei nº 12.440/2011",
                "Tribunal Superior do Trabalho",
            ),
            _doc(
                "Certidões negativas estaduais e municipais",
                True, "cadastro",
                "Regularidade fiscal estadual e municipal da sede e do empreendimento.",
                "requisito usual — confirmar com o gestor",
                "SEFAZ estadual / Prefeitura",
            ),
            _doc(
                "Documentos contábeis: balanço, balancete e DRE dos últimos exercícios",
                True, "cadastro",
                "Demonstrações assinadas pelo contador para análise cadastral e limite de crédito.",
                "SUDECO — Cartilha FCO (documentação exigida pela instituição financeira)",
                "Contador registrado (CRC)",
            ),
            _doc(
                "CAR e CCIR (financiamento em imóvel rural)",
                False, "cadastro",
                "Obrigatório quando o financiamento envolver imóvel rural — citado expressamente na Cartilha FCO.",
                "SUDECO — Cartilha FCO; Lei nº 12.651/2012 (CAR); Lei nº 4.504/1964 (CCIR)",
                "SICAR / INCRA",
            ),
            _doc(
                "LCPR — Limite de Crédito do Produtor Rural (FCO Rural)",
                False, "cadastro",
                "Ficha de informações para cálculo do limite de crédito, exigida nas operações do setor rural.",
                "SUDECO — Cartilha FCO; Manual de Crédito Rural (BCB)",
                "Banco do Brasil",
            ),
            _doc(
                "Carta-consulta digital aprovada (financiamento ≥ R$ 500 mil ou linha de CT&I)",
                True, "projeto",
                "Preenchida no Sistema de Cartas-Consulta Digitais do FCO (portal gov.br), concomitante à proposta; vedada a segregação de propostas.",
                "SUDECO — 'Como Pleitear Financiamento' / Cartilha FCO",
                "SUDECO (gov.br)",
            ),
            _doc(
                "Projeto técnico de viabilidade (plano de negócio)",
                True, "projeto",
                "Aspectos técnicos, econômicos, financeiros, organizacionais, de mercado e ambientais, com indicadores de viabilidade — gerado por esta plataforma.",
                "SUDECO — Cartilha FCO (conteúdo do projeto técnico); Lei nº 7.827/1989",
                "Proponente / projetista",
            ),
            _doc(
                "Orçamentos dos itens — cotações de mercado (recomendado ≥ 3 fornecedores)",
                True, "projeto",
                "Programação do FCO ('Documentos da orçamentação'): orçamento completo, cotações de mercado, memorial descritivo e cronograma físico-financeiro.",
                "Programação do FCO (SUDECO) — item 'Documentos da orçamentação'; requisito usual — confirmar com o gestor",
                "Fornecedores",
            ),
            _doc(
                "Memorial descritivo e cronograma físico-financeiro do empreendimento",
                True, "projeto",
                "Descrição técnica das obras/equipamentos e o cronograma de desembolso físico-financeiro.",
                "Programação do FCO (SUDECO) — documentos da orçamentação",
                "Projetista / responsável técnico",
            ),
            _doc(
                "ART — Anotação de Responsabilidade Técnica (quando houver obra)",
                True, "projeto",
                "Responsabilidade técnica do profissional habilitado sobre projeto e execução.",
                "Lei nº 6.496/1977",
                "CREA / CAU",
            ),
            _doc(
                "Licença ambiental, alvarás e outorgas (quando exigidas)",
                True, "licenciamento",
                "A Cartilha FCO lista 'licença ambiental, alvarás e outorgas' entre os documentos exigíveis.",
                "SUDECO — Cartilha FCO; Resolução CONAMA nº 237/1997",
                "Órgão ambiental estadual (SEMA/OEMA) / Prefeitura / ANA-ANA",
            ),
            _doc(
                "Comprovante de vacinação do rebanho (FCO Rural)",
                False, "licenciamento",
                "Exigido em financiamentos pecuários conforme a Cartilha FCO.",
                "SUDECO — Cartilha FCO; requisito usual — confirmar com o gestor",
                "Agência estadual de defesa agropecuária (ADAGRO/ADAPEC)",
            ),
            _doc(
                "Certidões dos bens oferecidos em garantia + certidão de ônus do imóvel beneficiado",
                True, "garantia",
                "A Cartilha FCO cita 'certidão de ônus do imóvel beneficiado' e 'certidões dos bens a serem oferecidos em garantia'.",
                "SUDECO — Cartilha FCO; Lei nº 6.015/1973",
                "Cartório de Registro de Imóveis",
            ),
            _doc(
                "Documentos dos avalistas/fiadores e cônjuges",
                True, "garantia",
                "Identidade, CPF, renda e estado civil dos garantidores pessoais.",
                "requisito usual — confirmar com o gestor",
                "Receita Federal / cartório",
            ),
            _doc(
                "Proposta de financiamento assinada + CNDs válidas na contratação",
                True, "contratacao",
                "Documentação fiscal e cadastral atualizada na data da contratação e do desembolso.",
                "requisito usual — confirmar com o gestor",
                "Banco do Brasil / RFB / PGFN",
            ),
        ],
    },
    # ----------------------------------------------------------------------
    # FNE — Banco do Nordeste (BNB) — supervisão SUDENE/MIDR
    # ----------------------------------------------------------------------
    "fne": {
        "linha": "fne",
        "nome": "FNE — Fundo Constitucional de Financiamento do Nordeste",
        "gestor": "Banco do Nordeste do Brasil S.A. (BNB) — supervisão SUDENE/MIDR",
        "fontes_oficiais": [
            {"titulo": "Proposta de Crédito — portal BNB", "tipo": "portal",
             "url": "https://bnb.gov.br/proposta-de-credito",
             "contem": "Hub oficial de aplicativos, modelos de laudos, utilitários e informações complementares"},
            {"titulo": "Aplicativos para Elaboração de Propostas (Seap + planilhas)", "tipo": "sistema + templates",
             "url": "https://www.bnb.gov.br/proposta-de-credito/aplicativos-para-elaboracao-de-propostas",
             "contem": "Seap (Sistema de Elaboração e Análise de Projetos), planilhas simplificadas e Formulário Padrão de Propostas"},
            {"titulo": "Utilitários — orçamentos, comprovação financeira e checklists", "tipo": "templates",
             "url": "https://bnb.gov.br/proposta-de-credito/utilitarios-para-projetos-e-assistencia-tecnica",
             "contem": "Planilha Orçamentária Analítica de Construção Civil, Formulário de Comprovação Financeira, Checklist Externo Rural/Não-Rural, Declaração Consolidada PJ"},
            {"titulo": "Roteiros e Recomendações", "tipo": "cartilha",
             "url": "https://bnb.gov.br/proposta-de-credito/roteiros-e-recomendacoes",
             "contem": "Roteiro Seap, projeto-exemplo, caderno de recomendações técnicas e parâmetros técnicos"},
            {"titulo": "Financia BNB — Solicitação de Crédito online", "tipo": "sistema",
             "url": "https://bnb.gov.br/solicitacao-de-credito",
             "contem": "Pedido digital de crédito com envio eletrônico de documentação"},
        ],
        "documentos": [
            _doc(
                "RG/CNH e CPF dos sócios + comprovante de residência",
                True, "cadastro",
                "Identificação dos representantes legais e avalistas.",
                "requisito usual — confirmar com o gestor",
                "SSP/DETRAN e Receita Federal",
            ),
            _doc(
                "Documento constitutivo: contrato social + aditivos (ou estatuto) e cadeia societária",
                True, "cadastro",
                "Contrato social com todos os aditivos; se houver consolidação, aditivo consolidado e posteriores; documentos constitutivos de toda a cadeia de controle até o beneficiário final.",
                "BNB — Documentação cadastral de PJ (portal bnb.gov.br)",
                "Junta Comercial",
            ),
            _doc(
                "Comprovante de inscrição no CNPJ + DARF ou recibo da ECF (Registro 0010) ou DCTF",
                True, "cadastro",
                "Documento constitutivo exigido no cadastro BNB (Lucro Real — sociedades).",
                "BNB — Documentação cadastral de PJ (documento constitutivo)",
                "Receita Federal",
            ),
            _doc(
                "Certidão Negativa de Débitos Federais (RFB + PGFN) válida no protocolo",
                True, "cadastro",
                "Situação fiscal regular é requisito de elegibilidade do FNE.",
                "Lei nº 9.012/1995; IN RFB nº 2.063/2021",
                "Receita Federal / PGFN",
            ),
            _doc(
                "Certidão de Regularidade do FGTS (CRF)",
                True, "cadastro",
                "Regularidade do FGTS exigida na análise cadastral.",
                "Lei nº 8.036/1990, art. 27",
                "Caixa Econômica Federal (FGTS)",
            ),
            _doc(
                "Certidão Negativa de Débitos Trabalhistas (CNDT)",
                True, "cadastro",
                "Emitida no portal do TST.",
                "Lei nº 12.440/2011",
                "Tribunal Superior do Trabalho",
            ),
            _doc(
                "Relação de empregados (guia de recolhimento do FGTS/GFD ou declaração)",
                True, "cadastro",
                "Comprovação da quantidade de empregados via guia do FGTS Digital; empresa sem funcionários (ou MEI) apresenta declaração.",
                "BNB — Documentação cadastral de PJ (relação de empregados)",
                "Caixa Econômica Federal (FGTS Digital) / proponente",
            ),
            _doc(
                "Balanço Patrimonial e DRE do(s) último(s) exercício(s)",
                True, "cadastro",
                "Comprovação de faturamento exigida no cadastro BNB; publicados ou auditados conforme o porte.",
                "BNB — Documentação cadastral de PJ (faturamento)",
                "Contador registrado (CRC)",
            ),
            _doc(
                "Certidões negativas estaduais e municipais",
                True, "cadastro",
                "Regularidade fiscal das demais esferas.",
                "requisito usual — confirmar com o gestor",
                "SEFAZ estadual / Prefeitura",
            ),
            _doc(
                "CAR + CCIR ou título de posse (imóvel rural)",
                False, "cadastro",
                "Obrigatório apenas para empreendimento em imóvel rural.",
                "Lei nº 12.651/2012, art. 29; Lei nº 4.504/1964",
                "SICAR / INCRA",
            ),
            _doc(
                "Proposta de crédito via Portal do Cliente + checklist BNB / projeto via Seap",
                True, "projeto",
                "O BNB disponibiliza checklist próprio no Portal do Cliente e o roteiro de elaboração de projeto via Seap (Sistema de Elaboração e Análise de Projetos).",
                "BNB — 'Proposta de Crédito — roteiros e recomendações'; Roteiro para Elaboração de Projetos via Seap",
                "Banco do Nordeste",
            ),
            _doc(
                "Projeto técnico: memorial descritivo, orçamentos, plano de negócios, DRE e fluxo de caixa projetados",
                True, "projeto",
                "Projeto técnico-financeiro completo para análise de capacidade de pagamento — gerado por esta plataforma.",
                "BNB — roteiros de projeto; Lei nº 7.827/1989",
                "Projetista / contador",
            ),
            _doc(
                "Orçamentos dos itens financiados — mínimo de 3 cotações",
                True, "projeto",
                "Comprovação de preço de mercado dos bens e serviços do plano de aplicação.",
                "requisito usual — confirmar com o gestor",
                "Fornecedores",
            ),
            _doc(
                "ART — Anotação de Responsabilidade Técnica (obras/instalações)",
                True, "projeto",
                "Exigida quando houver construção, reforma ou instalação técnica.",
                "Lei nº 6.496/1977",
                "CREA / CAU",
            ),
            _doc(
                "Licenças ambientais, outorgas e autorizações (quando o projeto as exigir)",
                True, "licenciamento",
                "Licenças válidas para a atividade financiada.",
                "Resolução CONAMA nº 237/1997; Lei nº 6.938/1981",
                "Órgão ambiental estadual / ANA",
            ),
            _doc(
                "Matrículas atualizadas, avaliações e certidões dos bens em garantia + documentos dos avalistas",
                True, "garantia",
                "Registro regular e ausência de pendências dos bens oferecidos; identidade e renda dos avalistas.",
                "Lei nº 6.015/1973; requisito usual — confirmar com o gestor",
                "Cartório de Registro de Imóveis",
            ),
            _doc(
                "Declaração de não impedimento + CNDs válidas na contratação e na liberação",
                True, "contratacao",
                "Declarações e certidões dentro do prazo de validade na data da assinatura e de cada desembolso.",
                "requisito usual — confirmar com o gestor",
                "BNB / RFB / PGFN",
            ),
        ],
    },
    # ----------------------------------------------------------------------
    # BNDES — operações diretas ou via IF credenciada (Automático/Finame)
    # ----------------------------------------------------------------------
    "bndes": {
        "linha": "bndes",
        "nome": "BNDES — Automático / Finame (direto ou via agente credenciado)",
        "gestor": "BNDES ou instituição financeira credenciada",
        "fontes_oficiais": [
            {"titulo": "Fichas Cadastrais eletrônicas (FCE)", "tipo": "formulário oficial",
             "url": "https://web.bndes.gov.br/FichasCadastrais/FCE/",
             "contem": "Conjunto de fichas (empresa + diretores + acionistas até beneficiários finais) para análise cadastral e crédito — preenchimento eletrônico via Elaborador de Documentos"},
            {"titulo": "POL — Protocolo Online BNDES", "tipo": "sistema",
             "url": "https://web.bndes.gov.br/POL/",
             "contem": "Protocolo, reapresentação e acompanhamento de documentos e processos junto ao BNDES"},
            {"titulo": "BNDES Online — leiautes e documentos técnicos", "tipo": "portal",
             "url": "https://www.bndes.gov.br/sbn/BNDES_online",
             "contem": "Leiautes XML/XSD do dossiê digital, tabela de domínios, orçamento estruturado e guias para agentes credenciados"},
        ],
        "documentos": [
            _doc(
                "Atos constitutivos/modificativos registrados + documentos de poderes dos representantes legais",
                True, "cadastro",
                "Contrato social/estatuto e alterações devidamente publicados e registrados; procurações com poderes para contratar crédito.",
                "Circular SUP/ADIG nº 22/2013-BNDES, Anexo II (Lista de Documentos), item 1.1",
                "Junta Comercial / cartório",
            ),
            _doc(
                "Demonstrativo de constituição do capital social e composição acionária",
                True, "cadastro",
                "Quadro societário completo até o beneficiário final.",
                "Circular SUP/ADIG nº 22/2013-BNDES, Anexo II, item 1.2 (alterado pela Circular nº 34/2025)",
                "Empresa / contador",
            ),
            _doc(
                "CNPJ ativo + CNAE compatível com o projeto financiado",
                True, "cadastro",
                "Situação cadastral ativa e atividade econômica compatível com o objeto do crédito.",
                "requisito usual — confirmar com o gestor",
                "Receita Federal",
            ),
            _doc(
                "CND ou CPEND federal válida na contratação e na liberação dos recursos",
                True, "cadastro",
                "Certidão (positiva com efeitos de negativa) válida nas datas de contratação e de liberação.",
                "Circular SUP/ADIG nº 22/2013-BNDES, Anexo II, item 1.4; Lei nº 9.012/1995",
                "Receita Federal / PGFN",
            ),
            _doc(
                "Certidão de Regularidade do FGTS (CRF)",
                True, "cadastro",
                "Regularidade dos recolhimentos do FGTS.",
                "Lei nº 8.036/1990, art. 27",
                "Caixa Econômica Federal (FGTS)",
            ),
            _doc(
                "Certidão Negativa de Débitos Trabalhistas (CNDT)",
                True, "cadastro",
                "Emitida no portal do TST.",
                "Lei nº 12.440/2011",
                "Tribunal Superior do Trabalho",
            ),
            _doc(
                "Certidões negativas estaduais/municipais e negativa de falência/recuperação judicial",
                True, "cadastro",
                "Regularidade fiscal das demais esferas e inexistência de pedido de falência/recuperação.",
                "requisito usual — confirmar com o gestor",
                "SEFAZ / Prefeitura / Tribunal de Justiça",
            ),
            _doc(
                "Demonstrações contábeis (balanço, DRE) dos últimos 3 exercícios + balancete recente",
                True, "cadastro",
                "Demonstrações assinadas pelo contador para análise de capacidade de pagamento.",
                "requisito usual — confirmar com o gestor",
                "Contador registrado (CRC)",
            ),
            _doc(
                "Documentos pessoais dos sócios e procuradores (RG/CPF e comprovante de endereço)",
                True, "cadastro",
                "Identificação de sócios e dos outorgados com poderes de assinatura.",
                "requisito usual — confirmar com o gestor",
                "SSP / Receita Federal",
            ),
            _doc(
                "Plano/projeto de investimento com orçamentos dos bens e plano de aplicação",
                True, "projeto",
                "Orçamentos ou propostas de fornecedores para aquisição de bens e serviços; projeto conectado a capacidade, produtividade ou redução de custos.",
                "Normas BNDES — solicitação de apoio; requisito usual — confirmar com o gestor",
                "Projetista / fornecedores",
            ),
            _doc(
                "Credenciamento BNDES do bem/equipamento (linha Finame)",
                True, "projeto",
                "Máquinas e equipamentos devem ser novos, fabricados no Brasil e credenciados no BNDES.",
                "Produto BNDES Finame — credenciamento de bens e fornecedores",
                "BNDES / fabricante credenciado",
            ),
            _doc(
                "ART/memorial descritivo de obra (quando houver construção civil)",
                True, "projeto",
                "Responsabilidade técnica do projeto e da execução de obras.",
                "Lei nº 6.496/1977",
                "CREA / CAU",
            ),
            _doc(
                "Comprovação de regularidade ambiental do cliente",
                True, "licenciamento",
                "Regularidade perante os órgãos ambientais, exigida pela lista de documentos do dossiê BNDES.",
                "Circular SUP/ADIG nº 22/2013-BNDES, Anexo II, item 1.5",
                "Órgão ambiental competente (IBAMA/órgão estadual)",
            ),
            _doc(
                "Documentos dos bens em garantia (alienação fiduciária/hipoteca) + aval ou FGI/FAMPE",
                True, "garantia",
                "Alienação do bem financiado ou garantias complementares; FGI/FAMPE disponíveis para MPE.",
                "Lei nº 9.514/1997 (alienação fiduciária); normas do FGI — BNDES",
                "Cartório de Registro de Imóveis / BNDES",
            ),
            _doc(
                "Documentos dos avalistas/sócios garantidores",
                True, "garantia",
                "Identificação e comprovação patrimonial dos garantidores pessoais.",
                "requisito usual — confirmar com o gestor",
                "Receita Federal / cartório",
            ),
            _doc(
                "Cópia do instrumento contratual + comprovantes financeiros da liberação",
                True, "contratacao",
                "Peças contratuais e comprovantes dos repasses ao cliente, arquivados no dossiê da operação.",
                "Circular SUP/ADIG nº 22/2013-BNDES, Anexo II, itens 1.6 e 1.7",
                "Instituição financeira credenciada",
            ),
            _doc(
                "NFs/DANFEs das máquinas e equipamentos + documentos fiscais do investimento total (incluída a contrapartida)",
                True, "contratacao",
                "Documentos fiscais de todo o investimento — inclusive da parcela de recursos próprios — e comprovação física da parte realizada.",
                "Circular SUP/ADIG nº 22/2013-BNDES, Anexo II, itens 1.8 a 1.10",
                "Fornecedores / Receita Federal",
            ),
        ],
    },
    # ----------------------------------------------------------------------
    # Pronampe — instituição financeira participante — garantia FGO
    # ----------------------------------------------------------------------
    "pronampe": {
        "linha": "pronampe",
        "nome": "Pronampe — Programa Nacional de Apoio às Microempresas e EPPs",
        "gestor": "Instituição financeira participante — garantia FGO (Ministério da Fazenda)",
        "fontes_oficiais": [
            {"titulo": "Pronampe — Perguntas Frequentes (Receita Federal)", "tipo": "portal",
             "url": "https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/perguntas-frequentes/pronampe/pronampe",
             "contem": "Regras de contratação, dados fiscais compartilhados e funcionamento da garantia FGO"},
            {"titulo": "Compartilhamento de dados fiscais — e-CAC", "tipo": "sistema",
             "url": "https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/perguntas-frequentes/pronampe/pronampe/pronampe-2022/o-que-preciso-fazer-para",
             "contem": "Autorização obrigatória de compartilhamento (conta gov.br prata/ouro do responsável pelo CNPJ — Portaria RFB nº 52/2021)"},
            {"titulo": "Lei nº 13.999/2020 (texto integral)", "tipo": "legislação",
             "url": "https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2020/lei/l13999.htm",
             "contem": "Marco legal do programa — programa tornado permanente pela Lei nº 14.161/2021"},
        ],
        "documentos": [
            _doc(
                "Comprovante de inscrição no CNPJ + certificado de enquadramento MEI/ME/EPP",
                True, "cadastro",
                "Enquadramento em MEI (ROB ≤ R$ 81 mil), ME (≤ R$ 360 mil) ou EPP (≤ R$ 4,8 milhões): CCMEI ou contrato social.",
                "LC nº 123/2006 (critérios de porte); Lei nº 13.999/2020, art. 2º",
                "Junta Comercial / Receita Federal",
            ),
            _doc(
                "Autorização de compartilhamento dos dados fiscais (faturamento) via conta gov.br no e-CAC",
                True, "cadastro",
                "Autorizar 'Informações sobre o faturamento da empresa' para a instituição financeira; dados de PGDAS-D, DEFIS, PGMEI, DASN-SIMEI ou ECF.",
                "Lei nº 13.999/2020, art. 6º; Portaria RFB nº 52/2021; Comunicado Eletrônico Pronampe (RFB)",
                "Receita Federal (e-CAC / gov.br)",
            ),
            _doc(
                "Contrato social — última alteração consolidada",
                True, "cadastro",
                "Documento constitutivo atualizado exigido pela cartilha do programa.",
                "Cartilha Pronampe — Caixa Econômica Federal",
                "Junta Comercial",
            ),
            _doc(
                "RG, CPF e comprovante de residência dos sócios/representantes + Imposto de Renda PF",
                True, "cadastro",
                "Documentos pessoais dos sócios que assinarão o contrato e o aval.",
                "Cartilha Pronampe — Caixa Econômica Federal",
                "SSP / Receita Federal",
            ),
            _doc(
                "Declaração de faturamento dos últimos 12 meses assinada por contador e pelo responsável",
                True, "cadastro",
                "Faturamento comprovado por declaração contábil e pelos documentos fiscais do regime tributário.",
                "Cartilha Pronampe — Caixa Econômica Federal",
                "Contador registrado (CRC)",
            ),
            _doc(
                "Extratos bancários / comprovação de movimentação financeira",
                True, "cadastro",
                "Histórico financeiro recente para análise de crédito.",
                "requisito usual — confirmar com o gestor",
                "Instituições financeiras",
            ),
            _doc(
                "Dispensa de certidões (CND INSS, CRF FGTS, CNDT, quitação eleitoral, CADIN, ITR)",
                False, "cadastro",
                "Informativo: a lei dispensou a exigência dessas certidões nas operações do Pronampe — não precisam ser apresentadas.",
                "Lei nº 13.999/2020 (dispensa legal de certidões na contratação)",
                "RFB / Caixa / TST / TSE",
            ),
            _doc(
                "Plano de aplicação dos recursos (finalidade do crédito)",
                True, "projeto",
                "Destinação dos recursos a investimentos e/ou capital de giro da atividade; vedado pagamento de dívidas e distribuição de lucros.",
                "Lei nº 13.999/2020, art. 3º",
                "Proponente",
            ),
            _doc(
                "Garantia pessoal do proponente (100% do empréstimo + encargos; até 150% se < 1 ano)",
                True, "garantia",
                "Única garantia admissível na linha; o FGO cobre até 100% da operação para a instituição financeira (FAMPE pode complementar).",
                "Lei nº 13.999/2020, art. 4º",
                "Sócios/proponente",
            ),
            _doc(
                "Documentos dos avalistas/cônjuge (quando exigido pelo regime de casamento)",
                True, "garantia",
                "Identidade, residência e renda dos garantidores pessoais.",
                "requisito usual — confirmar com o gestor",
                "Receita Federal / cartório",
            ),
            _doc(
                "Declaração de manutenção do quadro de empregados (obrigação contratual)",
                True, "contratacao",
                "Manter ao menos o número de empregados desde a contratação até 60 dias após o recebimento da última parcela.",
                "Lei nº 13.999/2020, art. 2º, §3º",
                "Proponente",
            ),
            _doc(
                "Contrato de mútuo + registro da operação com cobertura do FGO",
                True, "contratacao",
                "Contratação com instituição financeira aderente ao programa, com garantia do FGO repassada ao banco.",
                "Lei nº 13.999/2020 (FGO); requisito usual — confirmar com o gestor",
                "Instituição financeira / Banco do Brasil (gestor FGO)",
            ),
        ],
    },
    # ----------------------------------------------------------------------
    # FINEP Inovacred — via agente financeiro repassador credenciado
    # ----------------------------------------------------------------------
    "finep_inovacred": {
        "linha": "finep_inovacred",
        "nome": "FINEP Inovacred — crédito para projetos inovadores",
        "gestor": "FINEP via agente financeiro repassador credenciado",
        "fontes_oficiais": [
            {"titulo": "Manual do Cliente — Financiamento Reembolsável (PDF)", "tipo": "manual",
             "url": "https://www.finep.gov.br/documents/d/guest/manualdocliente_financiamentoreembolsavel",
             "contem": "Manual oficial do sistema de apoio: cadastro PJ, formulário de projeto por abas, validação e envio"},
            {"titulo": "Formulários e Manuais — Área de Clientes", "tipo": "portal + modelos",
             "url": "https://legacy.finep.gov.br/area-para-clientes-externo/formularios-e-manuais",
             "contem": "Modelos de declarações (Anexos II–VIII): responsável técnico, posse da documentação, equivalência de endereço, dispensa de licença ambiental etc."},
        ],
        "documentos": [
            _doc(
                "Ficha cadastral PJ + proposta de financiamento (preenchidas e assinadas)",
                True, "cadastro",
                "Formulários do agente repassador assinados pelos responsáveis da empresa.",
                "Check-list Inovacred (agente repassador FINEP)",
                "Agente financeiro repassador",
            ),
            _doc(
                "Cartão CNPJ + Inscrição Estadual",
                True, "cadastro",
                "Cadastros fiscais federal e estadual ativos.",
                "Check-list Inovacred (agente repassador FINEP)",
                "Receita Federal / SEFAZ",
            ),
            _doc(
                "Contrato social + última alteração registrada na Junta Comercial + certidão simplificada",
                True, "cadastro",
                "Ato constitutivo consolidado e certidão simplificada atualizada.",
                "Check-list Inovacred; Lei nº 8.934/1994",
                "Junta Comercial",
            ),
            _doc(
                "Comprovante de localização PJ (máx. 90 dias) + alvará de funcionamento/localização",
                True, "cadastro",
                "Endereço fiscal válido e alvará municipal da atividade.",
                "Check-list Inovacred (agente repassador FINEP)",
                "Concessionária / Prefeitura",
            ),
            _doc(
                "Contrato de locação do imóvel (quando houver) com firma reconhecida",
                False, "cadastro",
                "Exigido apenas quando a empresa opera em imóvel locado.",
                "Check-list Inovacred (agente repassador FINEP)",
                "Locador / cartório de notas",
            ),
            _doc(
                "Demonstrativos financeiros — 2 últimos balanços e DRE assinados por contador e sócios",
                True, "cadastro",
                "Balanço patrimonial e DRE dos dois últimos exercícios.",
                "Check-list Inovacred (agente repassador FINEP)",
                "Contador registrado (CRC)",
            ),
            _doc(
                "Última declaração PGDAS e DEFIS (optantes pelo Simples Nacional)",
                False, "cadastro",
                "Obrigatório para empresas no Simples Nacional.",
                "Check-list Inovacred (agente repassador FINEP)",
                "Receita Federal",
            ),
            _doc(
                "Extratos bancários da conta PJ dos últimos 6 meses",
                True, "cadastro",
                "Movimentação financeira recente para análise de crédito.",
                "Check-list Inovacred (agente repassador FINEP)",
                "Instituições financeiras",
            ),
            _doc(
                "Certidões negativas: Receita Federal/INSS, FGTS, trabalhista, estadual e municipal",
                True, "cadastro",
                "Conjunto completo de certidões de regularidade fiscal e trabalhista.",
                "Check-list Inovacred; Lei nº 9.012/1995; Lei nº 8.036/1990; Lei nº 12.440/2011",
                "RFB/PGFN / Caixa / TST / SEFAZ / Prefeitura",
            ),
            _doc(
                "Consultas de idoneidade: CNAI, CEIS, CNEP e cadastro de trabalho análogo à escravo",
                True, "cadastro",
                "Ausência nos cadastros de empresas inidôneas/punidas, de improbidade administrativa e de trabalho escravo.",
                "Check-list Inovacred (agente repassador FINEP)",
                "CGU (CEIS/CNEP), Tribunais (CNAI) e MTE",
            ),
            _doc(
                "Fichas cadastrais e documentos pessoais dos sócios (CPF, RG, residência, renda e estado civil)",
                True, "cadastro",
                "Documentação completa dos sócios e cônjuges/companheiros.",
                "Check-list Inovacred (agente repassador FINEP)",
                "Receita Federal / cartório",
            ),
            _doc(
                "RAIS — Relação Anual de Informações Sociais (empregados dos 3 últimos exercícios)",
                True, "cadastro",
                "Número de empregados dos últimos 3 exercícios comprovado pela RAIS.",
                "Check-list FINEP — submissão de proposta",
                "Ministério do Trabalho e Emprego (MTE)",
            ),
            _doc(
                "Projeto do negócio/proposta técnica de inovação: histórico de inovação, enquadramento, descrição, ROI, quadro de usos e fontes, cronograma e relação de itens de despesa",
                True, "projeto",
                "Submissão de proposta Inovacred com o conteúdo técnico mínimo exigido; esta plataforma gera o quadro financeiro.",
                "Check-list FINEP — submissão de proposta; Lei nº 10.973/2004 (Marco Legal de Inovação) e Lei nº 13.243/2016",
                "Proponente",
            ),
            _doc(
                "ROB dos últimos 3 exercícios + expectativa de ROB e empregos com o fim do projeto",
                True, "projeto",
                "Histórico e projeção de receita e geração de emprego.",
                "Check-list FINEP — submissão de proposta",
                "Contador / proponente",
            ),
            _doc(
                "Declaração de Anuência Técnica da Integradora credenciada (linha Aquisição Inovadora)",
                False, "projeto",
                "Obrigatória apenas na modalidade Aquisição Inovadora, junto à identificação dos códigos de serviço da integradora.",
                "Check-list Inovacred — Aquisição Inovadora (FINEP)",
                "Integradora credenciada FINEP",
            ),
            _doc(
                "Informações sobre aspectos regulatórios e/ou licenciamento ambiental do projeto",
                True, "licenciamento",
                "Regularidade regulatória e ambiental da atividade inovadora financiada.",
                "Check-list FINEP — submissão de proposta; Resolução CONAMA nº 237/1997",
                "Órgão ambiental / agência reguladora competente",
            ),
            _doc(
                "Documentos dos avalistas (ficha cadastral, CPF/RG, residência, renda e 3 últimos contracheques)",
                True, "garantia",
                "Avalistas pessoas físicas com comprovação de renda e patrimônio.",
                "Check-list Inovacred (agente repassador FINEP)",
                "Sócios/avalistas",
            ),
            _doc(
                "Documentação de contratação no prazo de 45 dias após aprovação (Lista de Documentos FINEP)",
                True, "contratacao",
                "Após a aprovação de mérito, a documentação requerida deve ser enviada em até 45 dias para análise jurídica e de garantias antes da formalização do contrato.",
                "Manual do Cliente FINEP — Lista de Documentos para Contratação",
                "FINEP / agente repassador",
            ),
        ],
    },
}

# Aliases (substring, maiúsculas) → chave de CHECKLIST_DOCUMENTAL.
# A ordem importa: termos mais específicos primeiro.
_LINHA_ALIASES = (
    ("PRONAMPE", "pronampe"),
    ("INOVACRED", "finep_inovacred"),
    ("FINEP", "finep_inovacred"),
    ("BNDES", "bndes"),
    ("FINAME", "bndes"),
    ("FNO", "fno_basa"),
    ("FCO", "fco"),
    ("FNE", "fne"),
)


def _resolver_chave(nome: Optional[str]) -> Optional[str]:
    """Resolve um nome de linha/programa para a chave do checklist."""
    if not nome:
        return None
    up = str(nome).upper()
    for token, chave in _LINHA_ALIASES:
        if token in up:
            return chave
    return None


def _nomes_linhas_enquadramento(enquadramento_linhas: Any) -> List[str]:
    """Extrai os nomes de linhas do resultado de ``legal.match_financing_lines``.

    Aceita: (a) o dict completo do enquadramento (lê ``linhas_elegiveis`` e
    ``fundo_constitucional_competente``); (b) uma lista de dicts de linhas;
    (c) uma lista de strings.
    """
    nomes: List[str] = []
    if isinstance(enquadramento_linhas, dict):
        fundo = enquadramento_linhas.get("fundo_constitucional_competente")
        if fundo:
            nomes.append(str(fundo))
        itens = enquadramento_linhas.get("linhas_elegiveis") or []
    elif isinstance(enquadramento_linhas, (list, tuple)):
        itens = list(enquadramento_linhas)
    else:
        itens = []
    for it in itens:
        if isinstance(it, dict):
            nome = it.get("linha") or it.get("nome") or ""
        else:
            nome = str(it)
        if nome:
            nomes.append(str(nome))
    return nomes


def resolver_linhas_do_projeto(
    inputs_dict: Optional[Dict[str, Any]] = None,
    enquadramento_linhas: Any = None,
) -> List[str]:
    """Resolve as chaves de checklist aplicáveis ao projeto.

    Fontes consultadas, em ordem: ``programa_fomento``/``linha_credito``/
    ``linhas_credito`` do payload de inputs, depois o resultado do
    enquadramento (``linhas_elegiveis`` de ``match_financing_lines``).
    """
    candidatos: List[str] = []
    inputs_dict = inputs_dict or {}
    programa = inputs_dict.get("programa_fomento")
    if programa:
        candidatos.append(str(programa))
    linha_input = inputs_dict.get("linha_credito") or inputs_dict.get("linhas_credito")
    if isinstance(linha_input, (list, tuple)):
        candidatos.extend(str(x) for x in linha_input)
    elif linha_input:
        candidatos.append(str(linha_input))
    candidatos.extend(_nomes_linhas_enquadramento(enquadramento_linhas))

    resolvidas: List[str] = []
    for nome in candidatos:
        chave = _resolver_chave(nome)
        if chave and chave not in resolvidas:
            resolvidas.append(chave)
    return resolvidas


def _bloco_checklist(chave: str) -> Dict[str, Any]:
    """Bloco da linha com cada documento anotado com ``bloqueia_protocolo``
    e ``guia`` prático de obtenção (como conseguir, custo, prazo, quem
    preenche — ``src/documentos_guia.py``)."""
    from src import documentos_guia

    base = CHECKLIST_DOCUMENTAL[chave]
    documentos: List[Dict[str, Any]] = []
    for d in base["documentos"]:
        bloqueia = bool(d["obrigatorio"]) and d["fase"] in FASES_QUE_BLOQUEIAM_PROTOCOLO
        guia = documentos_guia.guia_para_documento(d["doc"], d.get("orgao_emissor") or "")
        documentos.append({
            **d,
            "bloqueia_protocolo": bloqueia,
            "doc_id": f"{chave}:{documentos_guia.slug_doc(d['doc'])}",
            "guia": guia,
        })
    return {
        "linha": base["linha"],
        "nome": base["nome"],
        "gestor": base["gestor"],
        "fontes_oficiais": base.get("fontes_oficiais", []),
        "roteiro_despacho": documentos_guia.roteiro_para_linha(chave),
        "total_documentos": len(documentos),
        "documentos": documentos,
        "documentos_bloqueantes_protocolo": [
            d["doc"] for d in documentos if d["bloqueia_protocolo"]
        ],
    }


def checklist_linha(chave: str) -> Dict[str, Any]:
    """Retorna o checklist de uma linha específica (ex.: ``'fno_basa'``)."""
    if chave not in CHECKLIST_DOCUMENTAL:
        raise KeyError(f"Linha de crédito desconhecida: {chave}")
    return _bloco_checklist(chave)


def aplicar_checklist(
    inputs_dict: Optional[Dict[str, Any]] = None,
    enquadramento_linhas: Any = None,
) -> Dict[str, Any]:
    """Aplica o checklist documental às linhas de crédito do projeto.

    ``inputs_dict``: payload MVPS (usa ``programa_fomento`` e afins).
    ``enquadramento_linhas``: resultado de ``legal.match_financing_lines``
    (dict completo), lista de dicts ``linhas_elegiveis`` ou lista de nomes.

    Retorna os documentos exigidos por linha elegível, flagando
    ``bloqueia_protocolo`` nos itens obrigatórios das fases de cadastro e
    projeto — cuja ausência impede o registro da proposta junto ao gestor.
    """
    linhas = resolver_linhas_do_projeto(inputs_dict, enquadramento_linhas)
    blocos = [_bloco_checklist(chave) for chave in linhas]
    return {
        "linhas_resolvidas": linhas,
        "fases_que_bloqueiam_protocolo": list(FASES_QUE_BLOQUEIAM_PROTOCOLO),
        "checklist": blocos,
        "total_documentos": sum(b["total_documentos"] for b in blocos),
        "total_bloqueantes_protocolo": sum(
            len(b["documentos_bloqueantes_protocolo"]) for b in blocos
        ),
    }
