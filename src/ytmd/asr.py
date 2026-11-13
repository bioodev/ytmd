"""Motores de transcripción.

El core no sabe qué hay detrás: solo pide palabras con tiempos. Hoy el motor
disponible es `vibe-server` (whisper.cpp), que ya viene instalado en este
equipo. Para la futura API o para otro servidor basta con implementar
`MotorASR` y registrarlo en `crear_motor`.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Protocol

from .modelos import Palabra

# Modelos que whisper.cpp entiende, con el nombre del archivo ggml.
MODELOS = {
    "tiny": "ggml-tiny.bin",
    "base": "ggml-base.bin",
    "small": "ggml-small.bin",
    "medium": "ggml-medium.bin",
    "large-v3": "ggml-large-v3.bin",
    "large-v3-turbo": "ggml-large-v3-turbo.bin",
}

DIRECTORIOS_MODELOS = (
    Path.home() / ".local/share/voxtype/models",
    Path.home() / ".local/share/github.com.thewh1teagle.vibe",
)

_RE_SALIDA = re.compile(
    r"\[(\d{1,2}):(\d{2}):(\d{2})\.(\d{3})\s*-->\s*[\d:.]+\]\s*(.*)"
)


class ErrorASR(RuntimeError):
    """No hay motor disponible o la transcripción falló."""


class MotorASR(Protocol):
    nombre: str

    def transcribir(self, audio: Path, idioma: str, pista: str | None = None) -> list[Palabra]:
        """Devuelve las palabras del audio con su tiempo de inicio en segundos."""
        ...


def ruta_modelo(nombre: str) -> Path:
    archivo = MODELOS.get(nombre)
    if archivo is None:
        opciones = ", ".join(sorted(MODELOS))
        raise ErrorASR(f"Modelo desconocido: {nombre}. Opciones: {opciones}.")
    for carpeta in DIRECTORIOS_MODELOS:
        ruta = carpeta / archivo
        if ruta.exists():
            return ruta
    buscado = " y ".join(str(c / archivo) for c in DIRECTORIOS_MODELOS)
    raise ErrorASR(f"No encontré {archivo}. Lo busqué en {buscado}.")


def parsear_salida_vibe(salida: str) -> list[Palabra]:
    """Lee las líneas `[hh:mm:ss.mmm --> hh:mm:ss.mmm] palabra`."""
    palabras: list[Palabra] = []
    for linea in salida.splitlines():
        m = _RE_SALIDA.match(linea)
        if not m:
            continue
        h, mm, ss, ms, texto = m.groups()
        texto = texto.strip()
        if not texto:
            continue
        inicio = int(h) * 3600 + int(mm) * 60 + int(ss) + int(ms) / 1000
        palabras.append(Palabra(inicio=inicio, texto=texto))
    return palabras


class VibeServerASR:
    """whisper.cpp a través del binario `vibe-server` que instala Vibe."""

    nombre = "vibe-server"

    def __init__(self, modelo: str = "small") -> None:
        binario = shutil.which("vibe-server")
        if binario is None:
            raise ErrorASR(
                "No encontré `vibe-server` en el PATH. Instala Vibe o usa otro motor con --asr."
            )
        self.binario = binario
        self.modelo = modelo
        self.ruta = ruta_modelo(modelo)

    def transcribir(self, audio: Path, idioma: str, pista: str | None = None) -> list[Palabra]:
        comando = [
            self.binario,
            "transcribe",
            "--word-timestamps",
            "-l",
            idioma,
            str(self.ruta),
            str(audio),
        ]
        if pista:
            comando[2:2] = ["--prompt", pista]

        proceso = subprocess.run(comando, capture_output=True, text=True)
        if proceso.returncode != 0:
            detalle = (proceso.stderr or proceso.stdout).strip().splitlines()
            cola = " | ".join(detalle[-3:]) if detalle else "sin detalle"
            raise ErrorASR(f"vibe-server falló (código {proceso.returncode}): {cola}")

        palabras = parsear_salida_vibe(proceso.stdout)
        if not palabras:
            raise ErrorASR("vibe-server no devolvió texto; revisa el audio o el idioma.")
        return palabras


def crear_motor(nombre: str, modelo: str) -> MotorASR:
    if nombre in {"vibe", "auto"}:
        return VibeServerASR(modelo=modelo)
    if nombre == "openai":
        raise ErrorASR(
            "El motor `openai` todavía no está implementado. Añade una clase que llame a "
            "`/audio/transcriptions` y regístrala en crear_motor()."
        )
    raise ErrorASR(f"Motor desconocido: {nombre}. Disponibles: vibe, openai.")
