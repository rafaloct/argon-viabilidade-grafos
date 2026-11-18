"""UXF-10 — o identificador interno do modelo de IA não vaza para a UI.

O memorial técnico da Etapa 4 (rodapé ``motor openrouter:nvidia/...``) e os
demais painéis exibiam o identificador interno do provedor/modelo ao produtor
e nos documentos bancários — impressão de protótipo. Todo ponto que renderiza
``engine`` na tela passa pelo rótulo neutro ``_rotuloMotorIA`` ("assistente de
análise" quando há LLM, "redação automática" no caminho determinístico); os
rodapés dos documentos (HTML/PDF) usam a mesma linguagem neutra.
"""

import re
from pathlib import Path

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


def _html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


def test_helper_rotulo_neutro_presente():
    html = _html()
    assert "function _rotuloMotorIA" in html
    assert "assistente de análise" in html
    assert "redação automática" in html


def test_static_index_sem_engine_cru_na_tela():
    """Nenhum template da UI pode interpolar a string crua de ``engine``."""
    html = _html()
    vazamentos = [
        r"engine\.replace\('openrouter",   # badge '🧠 IA real (<modelo>)'
        r"motor \$\{data\.engine",         # rodapé do memorial técnico (Etapa 4)
        r"\$\{an\.engine",                 # alerta da análise de anexo
        r"Bedrock Frontier",               # fallback de infra no header E2E
    ]
    for padrao in vazamentos:
        assert not re.search(padrao, html), (
            f"static_index voltou a expor identificador interno: {padrao}"
        )


def test_static_index_usa_rotulo_nos_pontos_de_exibicao():
    """Os 4 pontos que mostram o motor ao usuário usam o rótulo neutro."""
    html = _html()
    assert "_rotuloMotorIA(data.engine)" in html          # memorial Etapa 4
    assert "_rotuloMotorIA(engine)" in html               # badge do voice-extract
    assert "_rotuloMotorIA(md.narrative_reasoning)" in html  # header ciclo E2E
    assert "_rotuloMotorIA(an.engine)" in html            # alerta anexo
