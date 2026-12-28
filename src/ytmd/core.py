"""Orquestación: URL de YouTube dentro, carpeta con Markdown fuera."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from rich.console import Console

from . import asr as motores
from .markdown import agrupar, construir_markdown, formatear_tiempo, slugificar
from .modelos import InfoVideo, Palabra, Segmento
from .youtube import (
    descargar_audio,
    descargar_subtitulos,
    obtener_info,
    parsear_vtt,
)

RAIZ_SALIDA = Path.home() / "transcripciones"


class ErrorYtmd(RuntimeError):
    """Error de negocio con un mensaje que se puede mostrar tal cual."""


@dataclass
class Opciones:
    url: str
    idioma: str = "es"
    modelo: str = "large-v3-turbo"
    motor: str = "whisper"
    usar_subs: bool = False
    out: Path | None = None
    conservar_audio: bool = False
    forzar: bool = False
    pista: str | None = None


def _idiomas_preferidos(
    disponibles: list[str], idioma: str, limite: int = 2
) -> list[str]:
    """Ordena los subtítulos por cercanía al idioma pedido.

    Se limita a unos pocos: yt-dlp pide un archivo por idioma y YouTube
    responde 429 si se le piden decenas de pistas de golpe.
    """
    preferidos: list[str] = []
    for candidato in (idioma, f"{idioma}-orig", "es", "es-orig", "en", "en-orig"):
        if candidato in disponibles and candidato not in preferidos:
            preferidos.append(candidato)
    for disponible in disponibles:
        if disponible not in preferidos:
            preferidos.append(disponible)
    return preferidos[:limite]


def _a_wav(audio: Path, destino: Path) -> Path:
    if shutil.which("ffmpeg") is None:
        raise ErrorYtmd("No encontré ffmpeg en el PATH; hace falta para preparar el audio.")
    proceso = subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-i", str(audio),
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            str(destino),
        ],
        capture_output=True,
        text=True,
    )
    if proceso.returncode != 0:
        detalle = proceso.stderr.strip().splitlines()[-1] if proceso.stderr.strip() else "sin detalle"
        raise ErrorYtmd(f"ffmpeg no pudo convertir el audio: {detalle}")
    return destino


def _palabras_de_segmentos(segmentos: list[Segmento]) -> list[Palabra]:
    return [Palabra(inicio=s.inicio, texto=s.texto) for s in segmentos if s.texto]


def _avisar_riesgos(consola: Console, modelo: str) -> None:
    if modelo in {"large-v3", "large-v3-turbo"}:
        consola.print(
            "[dim]Nota: el modelo large ocupa ~1.6 GB; si la GPU integrada se cuelga, "
            "repite con --modelo small.[/]"
        )
    if shutil.which("voxtype") is None:
        return
    try:
        estado = subprocess.run(
            ["voxtype", "status"], capture_output=True, text=True, timeout=2
        ).stdout.strip().lower()
    except (OSError, subprocess.SubprocessError):
        return
    if estado in {"recording", "transcribing"}:
        consola.print(
            "[yellow]Aviso:[/] voxtype está grabando o transcribiendo ahora mismo; "
            "dos whisper en la misma GPU pueden colgar el equipo."
        )


def _carpeta_salida(opciones: Opciones, info: InfoVideo) -> Path:
    raiz = opciones.out or RAIZ_SALIDA
    carpeta = raiz.expanduser() / slugificar(info.titulo)
    if carpeta.exists() and not opciones.forzar:
        raise ErrorYtmd(
            f"Ya existe {carpeta}. Usa --forzar para sobrescribir o --out para otra ruta."
        )
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def transcribir(opciones: Opciones, consola: Console | None = None) -> Path:
    consola = consola or Console()

    consola.print(f"[bold]›[/] Leyendo {opciones.url}")
    info = obtener_info(opciones.url)
    carpeta = _carpeta_salida(opciones, info)

    audio: Path | None = None
    wav: Path | None = None
    subtitulo: Path | None = None
    fuente = ""
    modelo = "-"

    try:
        if info.subtitulos_manuales:
            fuente = "subtitulos-manuales"
            idiomas = _idiomas_preferidos(info.subtitulos_manuales, opciones.idioma)
            consola.print(f"[bold]›[/] Subtítulos manuales disponibles: {', '.join(idiomas[:4])}")
            with consola.status("Descargando subtítulos…"):
                subtitulo = descargar_subtitulos(opciones.url, carpeta, idiomas)
            if subtitulo is None:
                raise ErrorYtmd("YouTube listó subtítulos manuales pero no bajó ninguno.")
            segmentos = parsear_vtt(subtitulo.read_text(encoding="utf-8", errors="replace"))
            palabras = _palabras_de_segmentos(segmentos)
        elif opciones.usar_subs and info.subtitulos_automaticos:
            fuente = "subtitulos-auto"
            idiomas = _idiomas_preferidos(info.subtitulos_automaticos, opciones.idioma)
            consola.print("[bold]›[/] Usando subtítulos automáticos (--subs)")
            with consola.status("Descargando subtítulos automáticos…"):
                subtitulo = descargar_subtitulos(
                    opciones.url, carpeta, idiomas, automaticos=True
                )
            if subtitulo is None:
                raise ErrorYtmd("YouTube listó subtítulos automáticos pero no bajó ninguno.")
            segmentos = parsear_vtt(subtitulo.read_text(encoding="utf-8", errors="replace"))
            palabras = _palabras_de_segmentos(segmentos)
        else:
            fuente = "whisper"
            modelo = motores.MODELOS.get(opciones.modelo, opciones.modelo)
            _avisar_riesgos(consola, opciones.modelo)
            consola.print(f"[bold]›[/] Sin subtítulos utilizables; descargando audio…")
            with consola.status("Descargando audio…"):
                audio = descargar_audio(opciones.url, carpeta)
            with consola.status("Convirtiendo a WAV 16 kHz mono…"):
                wav = _a_wav(audio, carpeta / "audio.wav")
            motor = motores.crear_motor(opciones.motor, opciones.modelo)
            consola.print(
                f"[bold]›[/] Transcribiendo {formatear_tiempo(info.duracion)} con "
                f"{motor.nombre} / {opciones.modelo}…"
            )
            with consola.status("Transcribiendo…"):
                palabras = motor.transcribir(wav, opciones.idioma, opciones.pista)
            for motivo, texto in getattr(motor, "descartados", []):
                consola.print(f"Descartado ({motivo}): {texto}", style="dim", markup=False)

        if not palabras:
            raise ErrorYtmd("No se obtuvo texto: el video puede estar en silencio o fallar el motor.")

        parrafos = agrupar(
            palabras,
            cortes=[c.inicio for c in info.capitulos],
        )
        creado = date.today().isoformat()
        contenido = construir_markdown(
            info,
            parrafos,
            fuente=fuente,
            modelo=modelo,
            idioma=opciones.idioma,
            creado=creado,
        )
        destino = carpeta / "transcripcion.md"
        destino.write_text(contenido, encoding="utf-8")

        metadatos = {
            **info.model_dump(),
            "fuente_texto": fuente,
            "modelo": modelo,
            "idioma": opciones.idioma,
            "creado": creado,
        }
        (carpeta / "metadata.json").write_text(
            json.dumps(metadatos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

        consola.print(
            f"[green]✓[/] {destino}  ({len(parrafos)} párrafos, "
            f"{sum(len(p.texto.split()) for p in parrafos)} palabras)"
        )
        return destino
    finally:
        for ruta in carpeta.glob("sub.*.vtt"):
            ruta.unlink(missing_ok=True)
        if wav and wav.exists():
            wav.unlink()
        if audio and audio.exists() and not opciones.conservar_audio:
            audio.unlink()
