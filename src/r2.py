"""Cliente mínimo do R2 (API S3, assinatura SigV4) para o bucket de arquivos gerados.

Só GET, PUT e listagem de um bucket. Sem dependência nova: ``httpx`` e a biblioteca padrão.
As credenciais vêm do ambiente e nunca aparecem em mensagem de erro.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx

_VARIAVEIS = ("ARQUIVOS_R2_ENDPOINT", "ARQUIVOS_R2_BUCKET", "ARQUIVOS_R2_ACCESS_KEY_ID", "ARQUIVOS_R2_SECRET_ACCESS_KEY")


class FalhaR2(Exception):
    """Falha de gravação ou leitura. ``codigo`` é o HTTP, ou 0 sem resposta."""

    def __init__(self, codigo: int, chave: str):
        super().__init__(f"R2 respondeu {codigo or 'nada'} em {chave}")
        self.codigo = codigo


class R2:
    def __init__(self, endpoint: str, bucket: str, acesso: str, segredo: str, cliente: Optional[httpx.Client] = None):
        self.endpoint, self.bucket = endpoint.rstrip("/"), bucket
        self._acesso, self._segredo = acesso, segredo
        self._cliente = cliente or httpx.Client(timeout=20)

    def _pede(self, metodo: str, chave: str, corpo: bytes = b"", cabecalhos: Optional[Dict[str, str]] = None,
              consulta: Optional[Dict[str, str]] = None) -> httpx.Response:
        agora = datetime.now(timezone.utc)
        data, dia = agora.strftime("%Y%m%dT%H%M%SZ"), agora.strftime("%Y%m%d")
        caminho = "/" + quote(f"{self.bucket}/{chave}" if chave else self.bucket, safe="/-_.~")
        busca = "&".join(f"{quote(k, safe='-_.~')}={quote(v, safe='-_.~')}" for k, v in sorted((consulta or {}).items()))
        soma = hashlib.sha256(corpo).hexdigest()
        cab = {k.lower(): " ".join(str(v).split()) for k, v in (cabecalhos or {}).items()}
        cab.update({"host": self.endpoint.split("://", 1)[1], "x-amz-content-sha256": soma, "x-amz-date": data})
        nomes = ";".join(sorted(cab))
        pedido = "\n".join([metodo, caminho, busca, *(f"{k}:{cab[k]}" for k in sorted(cab)), "", nomes, soma])
        escopo = f"{dia}/auto/s3/aws4_request"
        texto = "\n".join(["AWS4-HMAC-SHA256", data, escopo, hashlib.sha256(pedido.encode()).hexdigest()])
        chave_dia = f"AWS4{self._segredo}".encode()
        for parte in (dia, "auto", "s3", "aws4_request"):
            chave_dia = hmac.new(chave_dia, parte.encode(), hashlib.sha256).digest()
        assinatura = hmac.new(chave_dia, texto.encode(), hashlib.sha256).hexdigest()
        # Resposta comprimida traz ETag fraca (W/"..."), que o If-Match recusa sempre.
        cab["accept-encoding"] = "identity"
        cab["authorization"] = (f"AWS4-HMAC-SHA256 Credential={self._acesso}/{escopo}, SignedHeaders={nomes}, "
                                f"Signature={assinatura}")
        try:
            return self._cliente.request(metodo, self.endpoint + caminho + (f"?{busca}" if busca else ""),
                                         content=corpo or None, headers=cab)
        except httpx.HTTPError:
            raise FalhaR2(0, chave) from None  # o erro original repete o pedido assinado

    def grava(self, chave: str, corpo: bytes, tipo: str, metadados: Optional[Dict[str, str]] = None,
              se_etag: Optional[str] = None) -> str:
        """Grava e devolve o ETag. ``se_etag`` só troca se ninguém mudou (412 se mudou)."""
        cab = {"Content-Type": tipo, **{f"x-amz-meta-{k.replace('_', '-')}": quote(str(v), safe=" -_.:,;/|()")
                                        for k, v in (metadados or {}).items()}}
        if se_etag:
            cab["If-Match"] = se_etag
        r = self._pede("PUT", chave, corpo, cab)
        if r.status_code != 200:
            raise FalhaR2(r.status_code, chave)
        return r.headers.get("etag", "")

    def le(self, chave: str) -> Tuple[bytes, str, Dict[str, str]]:
        r = self._pede("GET", chave)
        if r.status_code != 200:
            raise FalhaR2(r.status_code, chave)
        return r.content, r.headers.get("etag", ""), {
            k[11:].replace("-", "_"): v for k, v in r.headers.items() if k.startswith("x-amz-meta-")}

    def lista(self, prefixo: str) -> List[Tuple[str, int]]:
        saida: List[Tuple[str, int]] = []
        continua = ""
        while True:
            r = self._pede("GET", "", consulta={"list-type": "2", "prefix": prefixo,
                                                 **({"continuation-token": continua} if continua else {})})
            if r.status_code != 200:
                raise FalhaR2(r.status_code, prefixo)
            for bloco in re.findall(r"<Contents>(.*?)</Contents>", r.text, re.S):
                saida.append((re.search(r"<Key>(.*?)</Key>", bloco)[1], int(re.search(r"<Size>(\d+)</Size>", bloco)[1])))
            proximo = re.search(r"<NextContinuationToken>(.*?)</NextContinuationToken>", r.text)
            if not proximo:
                return saida
            continua = proximo[1]


def do_ambiente() -> Optional[R2]:
    """O bucket configurado, ou ``None`` quando falta alguma variável."""
    v = [os.environ.get(n, "").strip() for n in _VARIAVEIS]
    return R2(*v) if all(v) else None
