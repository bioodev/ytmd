"""De palabras con tiempo a un Markdown legible."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

from .modelos import Capitulo, InfoVideo, Palabra, Parrafo

_FIN_FRASE = (".", "?", "!", "…")


def slugificar(texto: str, maximo: int = 70) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")
    return texto[:maximo].rstrip("-") or "video"


def formatear_tiempo(segundos: float) -> str:
    total = int(segundos)
    horas, resto = divmod(total, 3600)
    minutos, seg = divmod(resto, 60)
    if horas:
        return f"{horas}:{minutos:02d}:{seg:02d}"
    return f"{minutos:02d}:{seg:02d}"


def agrupar(
    palabras: Iterable[Palabra],
    min_seg: float = 20,
    max_seg: float = 75,
    cortes: Iterable[float] | None = None,
) -> list[Parrafo]:
    """Junta palabras en párrafos cortando en fin de frase.

    Los tiempos de whisper.cpp son contiguos (no marcan silencios), así que el
    corte se apoya en la puntuación. Si un párrafo se pasa de `max_seg` sin
    puntuación, se corta donde toque para no dejar bloques enormes.

    `cortes` son los segundos donde empieza un capítulo: un párrafo nunca los
    cruza, para que luego cada uno caiga bajo su encabezado.
    """
    palabras = list(palabras)
    if not palabras:
        return []

    cortes = sorted(cortes or [])
    parrafos: list[Parrafo] = []
    actual: list[str] = []
    inicio = palabras[0].inicio

    def cerrar(inicio_parrafo: float) -> None:
        if actual:
            parrafos.append(Parrafo(inicio=inicio_parrafo, texto=" ".join(actual)))
            actual.clear()

    for i, palabra in enumerate(palabras):
        cruza_capitulo = any(inicio < corte <= palabra.inicio for corte in cortes)
        if cruza_capitulo:
            cerrar(inicio)
            inicio = palabra.inicio

        actual.append(palabra.texto)
        duracion = palabra.inicio - inicio
        fin_frase = palabra.texto.endswith(_FIN_FRASE)
        cortar = (fin_frase and duracion >= min_seg) or duracion >= max_seg
        if cortar or i == len(palabras) - 1:
            cerrar(inicio)
            if i + 1 < len(palabras):
                inicio = palabras[i + 1].inicio

    return parrafos


def agrupar_por_capitulos(
    parrafos: list[Parrafo], capitulos: list[Capitulo]
) -> list[tuple[Capitulo | None, list[Parrafo]]]:
    """Reparte los párrafos bajo el capítulo que les corresponde."""
    if not capitulos:
        return [(None, parrafos)]

    ordenados = sorted(capitulos, key=lambda c: c.inicio)
    bloques: list[tuple[Capitulo | None, list[Parrafo]]] = []
    if ordenados[0].inicio > 0:
        bloques.append((None, []))

    for capitulo in ordenados:
        bloques.append((capitulo, []))

    for parrafo in parrafos:
        destino = bloques[0]
        for bloque in bloques:
            if bloque[0] is not None and bloque[0].inicio <= parrafo.inicio:
                destino = bloque
        destino[1].append(parrafo)

    return [(capitulo, textos) for capitulo, textos in bloques if textos]


def _yaml(texto: str) -> str:
    return '"' + texto.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def construir_markdown(
    info: InfoVideo,
    parrafos: list[Parrafo],
    *,
    fuente: str,
    modelo: str,
    idioma: str,
    creado: str,
) -> str:
    url = info.url
    lineas = [
        "---",
        f"titulo: {_yaml(info.titulo)}",
        f"canal: {_yaml(info.canal)}",
        f"url: {_yaml(url)}",
        f"duracion: {_yaml(formatear_tiempo(info.duracion))}",
    ]
    if info.publicado:
        lineas.append(f"publicado: {info.publicado}")
    lineas += [
        f"idioma: {idioma}",
        f"fuente_texto: {fuente}",
        f"modelo: {modelo}",
        f"creado: {creado}",
        "tags: [transcripcion, youtube]",
        "---",
        "",
        f"# {info.titulo}",
        "",
        f"> {info.canal} · {formatear_tiempo(info.duracion)} · [{url}]({url})",
        "",
    ]

    for capitulo, textos in agrupar_por_capitulos(parrafos, info.capitulos):
        if capitulo is not None:
            lineas += [f"## {formatear_tiempo(capitulo.inicio)} {capitulo.titulo}", ""]
        elif info.capitulos:
            lineas += ["## Introducción", ""]
        for parrafo in textos:
            marca = formatear_tiempo(parrafo.inicio)
            separador = "&" if "?" in url else "?"
            enlace = f"{url}{separador}t={int(parrafo.inicio)}"
            lineas += [f"[{marca}]({enlace}) {parrafo.texto}", ""]

    return "\n".join(lineas).rstrip() + "\n"
