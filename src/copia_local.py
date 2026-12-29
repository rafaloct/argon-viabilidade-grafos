"""Cópia local de uma fonte pública: desligada por padrão, coletada em segundo plano.

A tela só lê a cópia e nunca espera pela fonte. Coleta que falha mantém a cópia
anterior e segura nova tentativa por algumas horas.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import time
from datetime import datetime
from typing import Callable, Optional

import httpx

logger = logging.getLogger(__name__)

COPIAS: list["CopiaLocal"] = []   # toda fonte com cópia entra aqui sozinha


class CopiaLocal:
    def __init__(self, *, nome: str, var_ativa: str, var_caminho: str, arquivo: str,
                 validade_s: int, espera_s: int, versao: int, coletar: Callable[[], dict]) -> None:
        self.nome, self.var_ativa, self.var_caminho, self.arquivo = nome, var_ativa, var_caminho, arquivo
        self.validade_s, self.espera_s, self.versao, self._coletar = validade_s, espera_s, versao, coletar
        self._trava = threading.Lock()
        self.coletando = False
        self.falhou_em: Optional[float] = None
        self.motivo = ""
        COPIAS.append(self)

    def ativa(self) -> bool:
        return os.environ.get(self.var_ativa, "").strip().lower() in {"1", "true", "yes", "on"}

    def caminho(self) -> str:
        return os.environ.get(self.var_caminho, "").strip() or os.path.join(tempfile.gettempdir(), self.arquivo)

    def ler(self) -> Optional[dict]:
        try:
            with open(self.caminho(), encoding="utf-8") as f:
                guardado = json.load(f)
            return guardado if guardado.get("versao") == self.versao else None
        except (OSError, ValueError, AttributeError):
            return None

    def gravar(self, dados: dict) -> None:
        destino = self.caminho()
        provisorio = f"{destino}.{os.getpid()}.novo"
        with open(provisorio, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False)
        os.replace(provisorio, destino)

    @staticmethod
    def idade_s(dados: dict) -> float:
        return time.time() - datetime.fromisoformat(dados["coletado_em"]).timestamp()

    def atualizar(self) -> bool:
        try:
            self.gravar(self._coletar())
            self.falhou_em, self.motivo = None, ""
            return True
        except (httpx.HTTPError, ValueError, KeyError, TypeError, OSError) as exc:
            self.falhou_em = time.time()
            motivo = (f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError)
                      else type(exc).__name__)
            self.motivo = motivo
            logger.warning("%s: coleta falhou (%s)", self.nome, motivo)
            return False
        finally:
            self.coletando = False

    def disparar(self) -> None:
        with self._trava:
            espera = self.falhou_em is not None and time.time() - self.falhou_em < self.espera_s
            if self.coletando or espera:
                return
            self.coletando = True
        threading.Thread(target=self.atualizar, daemon=True).start()

    def consultar(self) -> tuple[Optional[dict], bool, str]:
        """(cópia, vencida, situação). Vencida pede nova coleta em segundo plano."""
        dados = self.ler()
        vencida = dados is None or self.idade_s(dados) > self.validade_s
        if vencida:
            self.disparar()
        return dados, vencida, "pronta" if dados else "buscando" if self.coletando else "indisponivel"
