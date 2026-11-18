"""Lastro oficial da Reforma Tributária do Consumo (TRIB-3 / fatia F4 do
plano RTC — docs/vault/26_PLANO_RTC.md).

Em 13/11/2026 a Receita Federal publicou, sob licença MIT, o código-fonte
das calculadoras oficiais de CBS/IBS/IS (Portaria Cotec nº 342/2026, DOU
Seção 1, Edição Extra B). O art. 2º, §1º, registra os códigos de
verificação das versões iniciais — SHA-512 dos pacotes e SHA-1 dos commits
Git — que dão lastro documental ao memorial técnico enviado ao banco
(credibilidade na análise BASA): a plataforma não inventa os parâmetros
tributários, referencia o motor de cálculo oficial do Fisco.

Este módulo é a fonte única de verdade desses dados no código:
``build_rtc_fonte`` produz o bloco ``rtc_fonte`` embutido em
``reforma_tributaria_consumo`` (bloco CONSULTIVO — não toca deduções, DRE
ou fluxo de caixa; Golden Master preservado).

Nota do art. 6º da Portaria: a publicação não confere efeito vinculante ou
normativo ao código — a fonte normativa continua sendo a LC nº 214/2025 e
regulamentos; os repositórios são a implementação de referência. Por isso
o lastro é documental: pin de commit + hashes transcritos do DOU, nunca
fetch em runtime (a conferência binária do zip/commit é a fatia F1).
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional

PORTARIA_COTEC = {
    "numero": "342/2026",
    "titulo": "Portaria Cotec nº 342/2026",
    "orgao": "Receita Federal do Brasil — Cotec (Coordenação-Geral de Tecnologia e Segurança da Informação)",
    "publicacao_dou": "Diário Oficial da União de 13/11/2026, Seção 1, Edição Extra B",
    "objeto": (
        "Publicação do código-fonte das calculadoras oficiais da Reforma "
        "Tributária do Consumo (CBS, IBS e Imposto Seletivo) sob licença MIT, "
        "com os códigos de verificação das versões iniciais (art. 2º, §1º)."
    ),
    "disclaimer_art6": (
        "Art. 6º: a publicação do código não implica garantia de manutenção "
        "evolutiva nem efeito vinculante ou normativo — a fonte normativa "
        "permanece a LC nº 214/2025 e regulamentos. Os repositórios são a "
        "implementação de referência do Fisco."
    ),
}

# Componentes publicados pela Portaria, com os códigos de verificação
# transcritos do DOU (SHA-512 do pacote zip + SHA-1 do commit Git).
RTC_COMPONENTES = [
    {
        "nome": "Calculadora RTC — Regime Regular",
        "repositorio": "ReceitaFederal/calculadora-rtc-regime-regular",
        "url": "https://github.com/ReceitaFederal/calculadora-rtc-regime-regular",
        "versao": "1.6.1",
        "pacote_zip": "calculadora-rtc-regime-regular-1.6.1.zip",
        "sha512_zip": (
            "bdd0c8501b59718cca5c52778fc7607aa262b746dff6815eef9b4d2271b86d9e45"
            "feb04e8add7efcda1fd3f3d3dbf4201023f67fce73c470c29e757be4f32143"
        ),
        "sha1_commit": "150cccbe414d4a5edea703e4f7a424af5aa222c7",
        "licenca": "MIT",
        "papel_na_plataforma": (
            "Referência oficial das tabelas de classificação tributária "
            "(CST/cClassTrib), NCM/NBS e alíquotas de referência por "
            "UF/município (/dados-abertos/aliquota-*) — base do port de "
            "tabelas versionadas (fatia F1) e do modo sidecar por gatilho (F5)."
        ),
        "em_escopo": True,
    },
    {
        "nome": "Calculadora RTC — Simples Nacional",
        "repositorio": "ReceitaFederal/calculadora-rtc-simples-nacional",
        "url": "https://github.com/ReceitaFederal/calculadora-rtc-simples-nacional",
        "versao": "0.0.6",
        "pacote_zip": "calculadora-rtc-simples-nacional-0.0.6.zip",
        "sha512_zip": (
            "6fba4ee5419482e20015e6051d47a3df2b1e28de2a09cb5ced700e640534a6870"
            "84d991245a1b3c0a9b892cded0b6cdfc984b006654015f6068b324d8cc10489"
        ),
        "sha1_commit": "c5b0f01c8351c3f0d0795cc617b29d233e9f98df",
        "licenca": "MIT",
        "papel_na_plataforma": (
            "Referência do tratamento IBS/CBS em operações do Simples Nacional. "
            "Não computa a alíquota efetiva do DAS (responsabilidade do PGDAS-D / "
            "Receita Integra — Release 16); o DAS efetivo da plataforma segue a "
            "tabela RBT12 do Anexo II da LC 123/2006."
        ),
        "em_escopo": True,
    },
    {
        "nome": "Gerador de DANFSe (documento auxiliar NFS-e)",
        "repositorio": "ReceitaFederal/calculadora-rtc-gerador-danfse",
        "url": "https://github.com/ReceitaFederal/calculadora-rtc-gerador-danfse",
        "versao": "1.0.0",
        "pacote_zip": "calculadora-rtc-gerador-danfse-1.0.0.zip",
        "sha512_zip": (
            "2f0874d9b057b347d0196c97f18f0ee0251dc44630ba7aaa71578430be60ceec08"
            "fa476d11ed1ad8911a17857c1d3537e78dc5166507bdc1d87be6c8aa9abdfb"
        ),
        "sha1_commit": "8d79e6b2f7fad6375340afcb51c85ed370c64a14",
        "licenca": "MIT",
        "papel_na_plataforma": (
            "Fora de escopo (fiscal/faturamento, não viabilidade) — citado por "
            "completude, pois integra o art. 1º da Portaria."
        ),
        "em_escopo": False,
    },
]

# Mapa de curadoria preset → NCM (fatia F4 do plano RTC). O NCM ancora a
# classificação tributária do produto principal à tabela oficial do Fisco —
# substitui a inferência por palavras-chave quando informado. Observações
# registram variantes defensáveis da classificação.
PRESET_NCM: Dict[str, Dict[str, str]] = {
    "charque_bovino": {
        "ncm": "0210.20.00",
        "observacao": "Carne bovina salgada/seca/defumada (charque). Anexo I da LC 214/2025, item 19 (NCM 02.01–02.10): cesta básica — alíquota zero IBS/CBS.",
    },
    "queijo_coalho": {
        "ncm": "0406.10.90",
        "observacao": "Queijos frescos não curados, outros — classificação usual do queijo coalho; alternativa: 0406.90.00 (outros queijos).",
    },
    "polpa_frutas": {
        "ncm": "0811.90.00",
        "observacao": "Frutas congeladas, outras — polpas de fruta congeladas a granel.",
    },
    "farinha_mandioca": {
        "ncm": "1106.20.00",
        "observacao": "Farinha de mandioca (das raízes/tubérculos da posição 07.14).",
    },
    "mel_abelhas": {
        "ncm": "0409.00.00",
        "observacao": "Mel natural de abelha — beneficiamento/envase não desenquadra da posição.",
    },
    "piscicultura_tilapia": {
        "ncm": "0302.71.00",
        "observacao": "Tilápias (Oreochromis spp.) inteiras, frescas ou refrigeradas ('no gelo'). Vivo para consumo: 0301.99.00.",
    },
    "ceramica_tijolo": {
        "ncm": "6904.10.00",
        "observacao": "Tijolos de construção de cerâmica (furado/baiano e comum).",
    },
    "capim_dourado_artesanato": {
        "ncm": "4602.19.00",
        "observacao": "Trabalhos de cestaria de matérias vegetais — biojoias e utilidades de capim dourado trançado.",
    },
    "bovinocultura_corte": {
        "ncm": "0102.29.90",
        "observacao": "Bovinos vivos, outros (não reprodutores de raça pura) — boi gordo vendido na pista.",
    },
    "energia_solar_rural": {
        "ncm": "8541.43.00",
        "observacao": "Módulos/painéis fotovoltaicos montados (kit). A instalação é serviço — NBS/ISS, fora do NCM.",
    },
}


def normalizar_ncm(ncm: Optional[str]) -> Dict[str, Any]:
    """Normaliza um código NCM informado: extrai os dígitos, valida o
    comprimento oficial (8 dígitos) e devolve a forma pontuada
    ``NNNN.NN.NN`` usada nos documentos fiscais."""
    if not ncm or not str(ncm).strip():
        return {"informado": None, "normalizado": None, "valido": False}
    bruto = str(ncm).strip()
    digitos = re.sub(r"\D", "", bruto)
    if len(digitos) == 8:
        return {
            "informado": bruto,
            "normalizado": f"{digitos[:4]}.{digitos[4:6]}.{digitos[6:]}",
            "valido": True,
        }
    return {"informado": bruto, "normalizado": None, "valido": False}


def build_rtc_fonte(ncm_produto: Optional[str] = None) -> Dict[str, Any]:
    """Bloco ``rtc_fonte`` do ``reforma_tributaria_consumo``: lastro oficial
    (portaria + repositórios + códigos de verificação) e o NCM do produto,
    quando informado (override ``ncm_produto`` ou mesclado de um caso-base)."""
    ncm = normalizar_ncm(ncm_produto)
    if ncm["valido"]:
        ncm_obs = "NCM do produto principal informado — ancorar a classificação tributária (CST/cClassTrib) na tabela oficial do Fisco."
        ncm_nota = None
    elif ncm_produto:
        ncm_obs = "NCM informado fora do formato oficial de 8 dígitos — conferir na tabela TIPI/NCM antes do protocolo."
        ncm_nota = "formato_invalido"
    else:
        ncm_obs = (
            "NCM não informado — a classificação do produto segue a descrição "
            "(heurística da plataforma). Para lastro máximo na análise, informe "
            "``ncm_produto`` (8 dígitos) ou use um caso-base TO com NCM curado."
        )
        ncm_nota = "nao_informado"
    return {
        "portaria": PORTARIA_COTEC,
        "componentes": RTC_COMPONENTES,
        "verificacao": (
            "Códigos de verificação transcritos do art. 2º, §1º, da Portaria "
            "Cotec nº 342/2026 (DOU 13/11/2026). A conferência binária do "
            "pacote (SHA-512) e do commit (SHA-1) contra o repositório pinado "
            "é executada pela fatia F1 do plano RTC — nunca por fetch em "
            "runtime (art. 6º: código de referência, sem garantia de manutenção)."
        ),
        "papel_no_documento": (
            "Credibilidade bancária: as referências tributárias deste memorial "
            "citam a calculadora oficial da Receita Federal (motor de "
            "referência do Fisco para CBS/IBS/IS) com os hashes públicos de "
            "verificação — o analista confere a fonte pelo DOU."
        ),
        "ncm_produto": ncm["normalizado"] or ncm["informado"],
        "ncm_produto_valido": ncm["valido"],
        "ncm_produto_observacao": ncm_obs,
        "ncm_produto_nota": ncm_nota,
    }
