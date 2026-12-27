"""Tira metadados de foto JPEG sem recomprimir: a imagem fica igual, ponto a ponto.

Fica só o que serve para mostrar a cor certa: JFIF (sem miniatura), perfil de cor ICC
e o marcador Adobe. Saem EXIF (inclusive GPS e aparelho), XMP, IPTC, comentários, outros
blocos de aplicativo e o que vier depois do fim da imagem.

Orientação guardada no EXIF se perderia; nesse caso a função recusa o arquivo.
"""

from __future__ import annotations

from typing import Iterator

_SOI, _EOI, _SOS = 0xD8, 0xD9, 0xDA
_SEM_TAMANHO = {0x01, *range(0xD0, 0xD8)}


class FotoInvalida(ValueError):
    """Não é um JPEG completo, ou limpar mudaria o que se vê."""


def _blocos(dados: bytes) -> Iterator[tuple[int, bytes]]:
    """(marcador, conteúdo sem o tamanho). No SOS, o conteúdo inclui os pixels da varredura."""
    if dados[:2] != b"\xff\xd8":
        raise FotoInvalida("não é JPEG")
    i = 2
    while i + 1 < len(dados):
        if dados[i] != 0xFF:
            raise FotoInvalida("bloco fora do lugar")
        while i + 1 < len(dados) and dados[i + 1] == 0xFF:
            i += 1
        if i + 1 >= len(dados):
            break
        marca = dados[i + 1]
        i += 2
        if marca == _EOI:
            yield marca, b""
            return
        if marca in _SEM_TAMANHO:
            yield marca, b""
            continue
        tamanho = int.from_bytes(dados[i:i + 2], "big")
        fim = i + tamanho
        if tamanho < 2 or fim > len(dados):
            raise FotoInvalida("arquivo cortado")
        if marca == _SOS:
            # Dentro da varredura, FF só é marcador se não vier 00 nem reinício (D0 a D7).
            while True:
                fim = dados.find(b"\xff", fim)
                if fim < 0 or fim + 1 >= len(dados):
                    raise FotoInvalida("arquivo cortado")
                if dados[fim + 1] == 0 or 0xD0 <= dados[fim + 1] <= 0xD7:
                    fim += 2
                    continue
                break
        yield marca, dados[i + 2:fim]
        i = fim
    raise FotoInvalida("arquivo cortado")


def _descricao(marca: int, corpo: bytes) -> str:
    """Vazio quando o bloco pode ficar."""
    if marca == 0xFE:
        return "comentário"
    if not 0xE0 <= marca <= 0xEF:
        return ""
    if marca == 0xE0 and corpo.startswith(b"JFIF\0"):
        return "miniatura" if len(corpo) > 14 else ""
    if marca == 0xE2 and corpo.startswith(b"ICC_PROFILE\0"):
        return ""
    if marca == 0xEE and corpo.startswith(b"Adobe"):
        return ""
    if corpo.startswith(b"Exif\0"):
        return "EXIF"
    if b"ns.adobe.com/x" in corpo[:40]:
        return "XMP"
    return "IPTC" if marca == 0xED else f"bloco APP{marca - 0xE0}"


def _girada(exif: bytes) -> bool:
    """O EXIF manda girar ou espelhar a imagem?"""
    tiff = exif[6:]
    ordem = {b"II": "little", b"MM": "big"}.get(tiff[:2])
    if ordem is None:
        return False
    ifd = int.from_bytes(tiff[4:8], ordem)
    for n in range(int.from_bytes(tiff[ifd:ifd + 2], ordem)):
        campo = tiff[ifd + 2 + 12 * n:ifd + 14 + 12 * n]
        if int.from_bytes(campo[:2], ordem) == 0x0112:
            return int.from_bytes(campo[8:10], ordem) not in (0, 1)
    return False


def metadados(dados: bytes) -> list[str]:
    """O que há no arquivo além da imagem e da cor. Lista vazia = limpo."""
    achados = [n for n in (_descricao(m, c) for m, c in _blocos(dados)) if n]
    if not achados and limpar(dados) != dados:
        achados.append("sobra fora da imagem")
    return achados


def limpar(dados: bytes) -> bytes:
    saida = bytearray(b"\xff\xd8")
    for marca, corpo in _blocos(dados):
        nome = _descricao(marca, corpo)
        if nome == "EXIF" and _girada(corpo):
            raise FotoInvalida("a foto depende do EXIF para ficar em pé: gire e salve antes")
        if nome == "miniatura":
            corpo = corpo[:12] + b"\0\0"
        elif nome:
            continue
        saida += bytes((0xFF, marca))
        if marca == _SOS:
            cabecalho = 1 + 2 * corpo[0] + 3
            saida += (cabecalho + 2).to_bytes(2, "big") + corpo
        elif marca != _EOI and marca not in _SEM_TAMANHO:
            saida += (len(corpo) + 2).to_bytes(2, "big") + corpo
    return bytes(saida)
