"""Regime tributário do projeto: a pessoa escolhe, e todo documento diz qual foi.

Só nomeia e avisa: não muda nenhum valor. As frases são as mesmas nas duas telas
(``tests/test_regime.py`` confere).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

PEDE = "Escolha o regime tributário para calcular."

NOMES = {
    "simples_anexo_ii": "Simples Nacional, Anexo II (indústria)",
    "lucro_presumido": "Lucro Presumido",
    "lucro_real": "Lucro Real",
    "legado": "Convenção da planilha de origem",
}

# Para quem costuma servir. Sem recomendar: quem decide é a pessoa, com o contador.
PARA_QUEM = {
    "simples_anexo_ii": "Costuma servir à empresa que vende até R$ 4,8 milhões por ano. É um imposto só, sobre a venda.",
    "lucro_presumido": "Costuma servir à empresa que vende até R$ 78 milhões por ano e tem margem alta. "
                       "O imposto é sobre a venda, mesmo no prejuízo.",
    "lucro_real": "Costuma servir a quem tem margem baixa ou anos de prejuízo. O imposto é sobre o lucro. "
                  "Acima de R$ 78 milhões por ano, é obrigatório.",
    "legado": "Não é um regime da lei. Serve só para conferir com a planilha antiga.",
}

# Lei nº 9.249/1995, arts. 15 e 20: sobre a receita, 8% (IRPJ) e 12% (CSLL) em comércio e
# indústria; 32% nos serviços em geral.
_BASE_GERAL, _BASE_SERVICO = (0.08, 0.12), (0.32, 0.32)


def bases_do_presumido(setor: Any) -> Tuple[float, float]:
    """Parte da receita que a lei presume ser lucro: (IRPJ, CSLL)."""
    return _BASE_SERVICO if str(setor or "").strip().upper() == "SERVICOS" else _BASE_GERAL


_COMO = {
    "simples_anexo_ii": "um imposto único sobre a receita, no lugar de IRPJ, CSLL, ICMS e PIS/COFINS",
    "lucro_real": "IRPJ de 15%, mais 10% acima de R$ 240 mil por ano, e CSLL de 9%, sobre o lucro",
    "legado": "não é um regime da lei; CSLL de 9,09% e IRPJ de 25%, ou de 30% quando o lucro do ano passa de R$ 180 mil",
}


def _milhoes(v: float) -> str:
    return f"R$ {v / 1e6:.1f} milhões".replace(".", ",")


def codigo(inp: Any) -> str:
    c = str(getattr(inp, "regime_tributario", "") or "legado")
    return c if c in NOMES else "legado"


def informado(inputs: Optional[Dict[str, Any]]) -> bool:
    return isinstance(inputs, dict) and str(inputs.get("regime_tributario") or "") in NOMES


def bloco(inp: Any, inputs: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Vai junto do resultado, e fica guardado com o projeto salvo."""
    c = codigo(inp)
    return {"codigo": c, "nome": NOMES[c], "escolhido": informado(inputs)}


def declaracao(result: Dict[str, Any], inp: Any) -> str:
    """Linha dos documentos. Projeto salvo antes da escolha obrigatória diz que ninguém escolheu."""
    r = result.get("regime_tributario") or {}
    nome = NOMES[codigo(inp)]
    if r.get("escolhido", getattr(inp, "_regime_escolhido", False)):
        return nome
    return f"{nome} (padrão antigo do sistema; o regime não foi escolhido)" if codigo(inp) == "legado" else nome


def notas(result: Dict[str, Any], inp: Any) -> List[str]:
    c, setor = codigo(inp), str(getattr(inp, "setor", "") or "").upper()
    receita = max([float(v or 0) for v in (result.get("projecao_anual") or {}).get("rob_rs") or []] or [0.0])
    como = _COMO.get(c) or ("IRPJ e CSLL sobre 32% da receita, a base dos serviços em geral (Lei nº 9.249/1995)"
                            if setor == "SERVICOS" else
                            "IRPJ sobre 8% e CSLL sobre 12% da receita, as bases de comércio e indústria (Lei nº 9.249/1995)")
    saida = [f"Regime tributário: {declaracao(result, inp)}. No cálculo: {como}."]
    if c == "simples_anexo_ii":
        anexo = {"SERVICOS": "Serviço usa o Anexo III, IV ou V", "COMERCIO": "Comércio usa o Anexo I"}.get(setor)
        if anexo:
            saida.append(f"O cálculo só tem o Anexo II do Simples, o da indústria. {anexo}: "
                         "o imposto do seu caso pode ser outro.")
        if receita > 4.8e6:
            saida.append(f"A receita chega a {_milhoes(receita)} por ano, acima do limite de R$ 4,8 milhões do Simples "
                         "[confirmar com o contador].")
    if c == "lucro_presumido":
        if setor == "SERVICOS":
            saida.append("Alguns serviços têm base menor, como transporte e obra com material próprio: confirme a do seu "
                         "com o contador.")
        if setor == "INOVACAO_CTI":
            saida.append("Se a empresa vende serviço, como software ou pesquisa, escolha o setor Serviços: a base do "
                         "Presumido passa a 32%.")
        if receita > 78e6:
            saida.append(f"A receita chega a {_milhoes(receita)} por ano, acima do limite de R$ 78 milhões do "
                         "Presumido [confirmar com o contador].")
        if receita > 5e6:
            saida.append("Desde 2026, a base do Presumido sobe 10% na parte da receita acima de R$ 5 milhões por ano. "
                         "O cálculo ainda não aplica esse aumento [confirmar com o contador].")
    return saida
