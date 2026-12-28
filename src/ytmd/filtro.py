"""Descarta texto que whisper inventa cuando no hay habla.

Es un filtro conservador: en YouTube «suscríbete» o «gracias por ver» suelen
decirse de verdad, así que solo se descarta lo que no puede ser habla del video.
"""

from __future__ import annotations

import re
import unicodedata

# Frases completas, ya normalizadas.
FRASES_INVENTADAS = {
    "subtitulos por la comunidad de amara org",
    "subtitulos realizados por la comunidad de amara org",
    "y que no se ha hecho el video",
    "www mooji org",
}

IDIOMAS_LATINOS = {"es", "en", "pt", "fr", "it", "de", "ca"}

OTRAS_ESCRITURAS = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\u0400-\u04ff]"
)

REPETICIONES_DE_BUCLE = 3


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos ni puntuación."""
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sin_acentos.lower()).split())


def filtrar_segmentos(
    textos: list[str], idioma: str
) -> tuple[list[int], list[tuple[str, str]]]:
    """Devuelve los índices que se conservan y lo descartado con su motivo."""
    claves = [normalizar(t) or t.strip() for t in textos]
    en_bucle: set[int] = set()
    inicio = 0
    for i in range(1, len(claves) + 1):
        if i == len(claves) or claves[i] != claves[inicio]:
            if i - inicio >= REPETICIONES_DE_BUCLE:
                en_bucle.update(range(inicio + 1, i))
            inicio = i

    conservados: list[int] = []
    descartados: list[tuple[str, str]] = []
    for i, texto in enumerate(textos):
        if claves[i] in FRASES_INVENTADAS:
            descartados.append(("inventado", texto.strip()))
        elif idioma in IDIOMAS_LATINOS and OTRAS_ESCRITURAS.search(texto):
            descartados.append(("otra escritura", texto.strip()))
        elif i in en_bucle:
            descartados.append(("repetición", texto.strip()))
        else:
            conservados.append(i)
    return conservados, descartados
