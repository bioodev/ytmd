"""Descarga de metadatos, audio y subtítulos con yt-dlp."""

from __future__ import annotations

import html
import re
from pathlib import Path

from yt_dlp import YoutubeDL

from .modelos import Capitulo, InfoVideo, Segmento


class ErrorYoutube(RuntimeError):
    """Falla al hablar con YouTube o al interpretar su respuesta."""


def _ydl(extra: dict | None = None) -> YoutubeDL:
    opciones = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "noprogress": True,
    }
    if extra:
        opciones.update(extra)
    return YoutubeDL(opciones)


def obtener_info(url: str) -> InfoVideo:
    try:
        with _ydl() as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:  # yt-dlp lanza tipos distintos según la falla
        raise ErrorYoutube(f"No pude leer el video: {exc}") from exc

    if not info or info.get("_type") == "playlist":
        raise ErrorYoutube("La URL apunta a una lista, no a un video.")

    capitulos = [
        Capitulo(inicio=float(c.get("start_time", 0)), titulo=str(c.get("title", "")).strip())
        for c in (info.get("chapters") or [])
        if c.get("title")
    ]
    fecha = info.get("upload_date") or ""
    publicado = f"{fecha[:4]}-{fecha[4:6]}-{fecha[6:]}" if len(fecha) == 8 else None

    return InfoVideo(
        id=str(info["id"]),
        titulo=str(info.get("title") or "Sin título"),
        canal=str(info.get("channel") or info.get("uploader") or "Desconocido"),
        url=str(info.get("webpage_url") or url),
        duracion=int(info.get("duration") or 0),
        publicado=publicado,
        descripcion=str(info.get("description") or ""),
        capitulos=capitulos,
        subtitulos_manuales=sorted((info.get("subtitles") or {}).keys()),
        subtitulos_automaticos=sorted((info.get("automatic_captions") or {}).keys()),
    )


def descargar_audio(url: str, carpeta: Path) -> Path:
    plantilla = carpeta / "audio.%(ext)s"
    try:
        with _ydl({"format": "bestaudio/best", "outtmpl": str(plantilla)}) as ydl:
            info = ydl.extract_info(url, download=True)
            ruta = Path(ydl.prepare_filename(info))
    except Exception as exc:
        raise ErrorYoutube(f"No pude descargar el audio: {exc}") from exc

    if not ruta.exists():
        candidatos = [p for p in carpeta.glob("audio.*") if p.suffix != ".part"]
        if not candidatos:
            raise ErrorYoutube("yt-dlp terminó sin dejar un archivo de audio.")
        ruta = candidatos[0]
    return ruta


def descargar_subtitulos(
    url: str, carpeta: Path, idiomas: list[str], automaticos: bool = False
) -> Path | None:
    """Baja los subtítulos en el primer idioma disponible de la lista."""
    extra = {
        "skip_download": True,
        "subtitleslangs": idiomas,
        "subtitlesformat": "vtt",
        "outtmpl": str(carpeta / "sub.%(ext)s"),
    }
    if automaticos:
        extra["writeautomaticsub"] = True
    else:
        extra["writesubtitles"] = True

    try:
        with _ydl(extra) as ydl:
            ydl.extract_info(url, download=True)
    except Exception as exc:
        error = exc
    else:
        error = None

    for idioma in idiomas:
        ruta = carpeta / f"sub.{idioma}.vtt"
        if ruta.exists():
            return ruta
    encontrados = sorted(carpeta.glob("sub.*.vtt"))
    if encontrados:
        return encontrados[0]
    if error is not None:
        raise ErrorYoutube(f"No pude descargar los subtítulos: {error}") from error
    return None


# --- VTT ---------------------------------------------------------------

_RE_TIEMPO = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[.,](\d{3})"
)
_RE_ETIQUETA = re.compile(r"<[^>]+>")


def _segundos(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def _limpiar(texto: str) -> str:
    texto = _RE_ETIQUETA.sub("", texto)
    texto = html.unescape(texto)
    return re.sub(r"\s+", " ", texto).strip()


def parsear_vtt(contenido: str) -> list[Segmento]:
    """Convierte un VTT en segmentos.

    Los subtítulos automáticos de YouTube repiten el texto en cada cue
    (rolling captions); se recorta el prefijo ya visto para no duplicar.
    """
    segmentos: list[Segmento] = []
    bloques = re.split(r"\n{2,}", contenido.replace("\r\n", "\n"))

    for bloque in bloques:
        lineas = [ln for ln in bloque.split("\n") if ln.strip()]
        if not lineas:
            continue
        indice_tiempo = next((i for i, ln in enumerate(lineas) if _RE_TIEMPO.search(ln)), None)
        if indice_tiempo is None:
            continue
        m = _RE_TIEMPO.search(lineas[indice_tiempo])
        assert m is not None
        inicio = _segundos(*m.groups()[:4])
        fin = _segundos(*m.groups()[4:])
        texto = _limpiar(" ".join(lineas[indice_tiempo + 1 :]))
        if not texto:
            continue

        if segmentos and texto.startswith(segmentos[-1].texto):
            texto = texto[len(segmentos[-1].texto) :].strip()
            if not texto:
                continue
        if segmentos and segmentos[-1].texto == texto:
            continue

        segmentos.append(Segmento(inicio=inicio, fin=fin, texto=texto))

    return segmentos
