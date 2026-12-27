"""Fotos oficiais sem metadados e com origem registrada. Imagens sintéticas, sem rede."""

import json
import re
import struct

import pytest

from scripts import preparar_foto_oficial as P
from src.foto_metadados import FotoInvalida, limpar, metadados


def bloco(marca: int, corpo: bytes) -> bytes:
    return bytes((0xFF, marca)) + struct.pack(">H", len(corpo) + 2) + corpo


def exif(orientacao: int = 1) -> bytes:
    ifd = struct.pack("<H", 1) + struct.pack("<HHIHH", 0x0112, 3, 1, orientacao, 0) + b"\0" * 4
    return bloco(0xE1, b"Exif\0\0II*\0\x08\0\0\0" + ifd + b"GPS-10.18,-48.33")


JFIF = bloco(0xE0, b"JFIF\0\x01\x01\x01\0H\0H\0\0")
ICC = bloco(0xE2, b"ICC_PROFILE\0\x01\x01cor")
QUADRO = bloco(0xDB, b"\0" * 65) + bloco(0xC0, b"\x08\0\x01\0\x01\x01\x01\x11\0") + bloco(0xC4, b"\0" * 17)
# A varredura tem FF 00 e reinício, que não são fim de bloco.
VARREDURA = bloco(0xDA, b"\x01\x01\0\0\x3f\0") + b"\x12\xff\x00\x34\xff\xd0\x56"
LIMPA = b"\xff\xd8" + JFIF + ICC + QUADRO + VARREDURA + b"\xff\xd9"


@pytest.mark.parametrize("nome,extra", [
    ("EXIF", exif()),
    ("XMP", bloco(0xE1, b"http://ns.adobe.com/xap/1.0/\0<x>autor</x>")),
    ("IPTC", bloco(0xED, b"Photoshop 3.0\x008BIM")),
    ("comentário", bloco(0xFE, b"nome de alguem")),
    ("bloco APP5", bloco(0xE5, b"camera 123")),
])
def test_tira_o_metadado_e_nao_toca_na_imagem(nome, extra):
    suja = LIMPA[:2] + JFIF + extra + ICC + QUADRO + VARREDURA + b"\xff\xd9"
    assert metadados(suja) == [nome]
    assert limpar(suja) == LIMPA
    assert metadados(LIMPA) == [] and limpar(LIMPA) == LIMPA


def test_tira_miniatura_e_o_que_vem_depois_do_fim():
    mini = bloco(0xE0, b"JFIF\0\x01\x01\x01\0H\0H\x01\x01abc")
    assert limpar(LIMPA.replace(JFIF, mini)) == LIMPA
    assert metadados(LIMPA + b"video escondido") == ["sobra fora da imagem"]
    assert limpar(LIMPA + b"video escondido") == LIMPA


def test_metadado_entre_varreduras_tambem_sai():
    dupla = LIMPA[:-2] + bloco(0xFE, b"segredo") + VARREDURA + b"\xff\xd9"
    assert b"segredo" not in limpar(dupla) and limpar(dupla).count(VARREDURA) == 2


def test_recusa_foto_girada_pelo_exif_e_arquivo_ruim():
    with pytest.raises(FotoInvalida, match="gire"):
        limpar(LIMPA[:2] + exif(6) + LIMPA[2:])
    for ruim in (b"", b"\x89PNG\r\n", LIMPA[:-2], LIMPA[:40], b"\xff\xd8\xff"):
        with pytest.raises(FotoInvalida):
            limpar(ruim)


REGISTRO = json.loads(P.REGISTRO.read_text(encoding="utf-8"))


def test_as_fotos_publicadas_estao_limpas_e_registradas():
    assert len(REGISTRO["fotos"]) == 14
    assert P.problemas(REGISTRO, P.PASTA) == []


def test_registro_e_app_dizem_o_mesmo():
    dart = (P.RAIZ / "apps/desenvolve_to_flutter/lib/analises/parlamentares.dart").read_text(encoding="utf-8")
    app = {(int(i), n, h) for n, i, h in re.findall(r"FotoOficial\(\s*'([^']+)',\s*(\d+),\s*'(\w{64})'", dart)}
    assert app == {(f["id"], f["nome"], f["sha256_publicado"]) for f in REGISTRO["fotos"]}
    assert REGISTRO["credito"] in dart and REGISTRO["credito"] in (P.RAIZ / "src/static_index.html").read_text("utf-8")


def test_incluir_limpa_registra_e_a_conferencia_acusa_troca(tmp_path):
    registro = {**REGISTRO, "fotos": []}
    foto = P.incluir(registro, tmp_path, LIMPA[:2] + exif() + LIMPA[2:], id_camara=1, nome="Pessoa Sintética",
                     data="2026-12-27")
    assert foto["metadados_retirados"] == ["EXIF"] and foto["sha256_original"] != foto["sha256_publicado"]
    assert P.problemas(registro, tmp_path) == []
    (tmp_path / "1.jpg").write_bytes(LIMPA[:2] + exif() + LIMPA[2:])
    (tmp_path / "2.jpg").write_bytes(LIMPA)
    assert P.problemas(registro, tmp_path) == [
        "2.jpg: arquivo sem registro", "1: arquivo diferente do registrado", "1: tem EXIF"]


def test_projeto_nao_tem_biblioteca_de_reconhecimento_facial():
    nomes = re.compile(r"face_recognition|deepface|insightface|mediapipe|google_ml_kit|firebase_ml|facenet", re.I)
    for arquivo in ("requirements.txt", "requirements-dev.txt", "apps/desenvolve_to_flutter/pubspec.yaml"):
        assert not nomes.search((P.RAIZ / arquivo).read_text(encoding="utf-8")), arquivo
