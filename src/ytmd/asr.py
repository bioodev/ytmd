"""Motores de transcripción.

El core no sabe qué hay detrás: solo pide palabras con tiempos. Hoy el motor
disponible es `whisper-cli` (whisper.cpp con Vulkan y VAD), que se compila
aparte (ver README). Para la futura API o para otro servidor basta con
implementar `MotorASR` y registrarlo en `crear_motor`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

from .filtro import filtrar_segmentos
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
    Path.home() / ".local/opt/whisper.cpp/models",
    Path.home() / ".local/share/whisper.cpp/models",
)

# Nombres que ha usado el VAD de Silero en las distintas instalaciones.
NOMBRES_VAD = ("ggml-silero-vad.bin", "ggml-silero-v6.2.0.bin")

# Los tokens especiales de whisper.cpp (BEG, LANG, TIMESTAMP…) llevan ids por
# encima de este umbral y no forman parte del texto transcrito.
ID_TOKEN_ESPECIAL = 50257

# Binarios donde suele quedar whisper-cli si no está en el PATH.
RUTAS_BINARIO = (
    Path.home() / ".local/opt/whisper.cpp/bin/whisper-cli",
    Path.home() / ".local/bin/whisper-cli",
)


class ErrorASR(RuntimeError):
    """No hay motor disponible o la transcripción falló."""


class MotorASR(Protocol):
    nombre: str

    def transcribir(self, audio: Path, idioma: str, pista: str | None = None) -> list[Palabra]:
        """Devuelve las palabras del audio con su tiempo de inicio en segundos."""
        ...


def _directorios_modelos() -> tuple[Path, ...]:
    """Carpetas donde buscar modelos; `YTMD_MODELOS` va primero."""
    propia = os.environ.get("YTMD_MODELOS")
    if propia:
        return (Path(propia).expanduser(), *DIRECTORIOS_MODELOS)
    return DIRECTORIOS_MODELOS


def _buscar_en_directorios(archivo: str) -> Path | None:
    for carpeta in _directorios_modelos():
        ruta = carpeta / archivo
        if ruta.exists():
            return ruta
    return None


def ruta_modelo(nombre: str) -> Path:
    archivo = MODELOS.get(nombre)
    if archivo is None:
        opciones = ", ".join(sorted(MODELOS))
        raise ErrorASR(f"Modelo desconocido: {nombre}. Opciones: {opciones}.")
    ruta = _buscar_en_directorios(archivo)
    if ruta is not None:
        return ruta
    buscado = " y ".join(str(c / archivo) for c in _directorios_modelos())
    raise ErrorASR(f"No encontré {archivo}. Lo busqué en {buscado}.")


def ruta_vad() -> Path:
    """Devuelve el modelo de Silero; el VAD no es opcional para este motor."""
    for nombre in NOMBRES_VAD:
        ruta = _buscar_en_directorios(nombre)
        if ruta is not None:
            return ruta
    buscado = " y ".join(str(c) for c in _directorios_modelos())
    nombres = " o ".join(NOMBRES_VAD)
    raise ErrorASR(f"No encontré el VAD ({nombres}). Lo busqué en {buscado}.")


def parsear_salida_whisper(
    datos: dict,
    idioma: str = "es",
    descartados: list[tuple[str, str]] | None = None,
) -> list[Palabra]:
    """Convierte el JSON de `whisper-cli -ojf` en palabras con su inicio.

    whisper.cpp parte las palabras en sub-tokens (``" Type"`` + ``"Script"``):
    el espacio inicial marca una palabra nueva y el resto se le pega. Los
    tiempos siguen siendo contiguos, así que los párrafos se cortan por
    puntuación, no por silencios.
    """
    segmentos = datos.get("transcription", [])
    textos = [
        "".join(
            t.get("text", "")
            for t in s.get("tokens", [])
            if t.get("id", 0) < ID_TOKEN_ESPECIAL
        )
        for s in segmentos
    ]
    conservados, fuera = filtrar_segmentos(textos, idioma)
    if descartados is not None:
        descartados.extend(fuera)

    palabras: list[Palabra] = []
    for segmento in (segmentos[i] for i in conservados):
        actual = ""
        inicio = 0.0
        for token in segmento.get("tokens", []):
            if token.get("id", 0) >= ID_TOKEN_ESPECIAL:
                continue
            texto = token.get("text", "")
            if not texto.strip():
                continue
            offset = token.get("offsets", {}).get("from", 0) / 1000
            if texto.startswith(" ") or not actual:
                if actual:
                    palabras.append(Palabra(inicio=inicio, texto=actual))
                actual = texto.strip()
                inicio = offset
            else:
                actual += texto
        if actual:
            palabras.append(Palabra(inicio=inicio, texto=actual))
    return palabras


def _buscar_binario() -> Path:
    indicado = os.environ.get("YTMD_WHISPER_CLI")
    if indicado:
        ruta = Path(indicado).expanduser()
        if ruta.is_file() and os.access(ruta, os.X_OK):
            return ruta
        raise ErrorASR(f"YTMD_WHISPER_CLI no apunta a un ejecutable: {ruta}")
    encontrado = shutil.which("whisper-cli")
    if encontrado:
        return Path(encontrado)
    for ruta in RUTAS_BINARIO:
        if ruta.exists():
            return ruta
    raise ErrorASR(
        "No encontré `whisper-cli`. Compila whisper.cpp y ponlo en el PATH, "
        "o indica su ruta en YTMD_WHISPER_CLI."
    )


class WhisperCliASR:
    """whisper.cpp con VAD a través del binario `whisper-cli`."""

    nombre = "whisper-cli"

    def __init__(self, modelo: str = "small") -> None:
        self.binario = _buscar_binario()
        self.modelo = modelo
        self.ruta = ruta_modelo(modelo)
        self.vad = ruta_vad()
        self.descartados: list[tuple[str, str]] = []

    def _entorno(self) -> dict[str, str]:
        """whisper-cli enlaza `libwhisper.so` desde su propio directorio lib."""
        entorno = os.environ.copy()
        lib = self.binario.parent.parent / "lib"
        if lib.is_dir():
            previo = entorno.get("LD_LIBRARY_PATH")
            entorno["LD_LIBRARY_PATH"] = f"{lib}:{previo}" if previo else str(lib)
        return entorno

    def transcribir(self, audio: Path, idioma: str, pista: str | None = None) -> list[Palabra]:
        with tempfile.TemporaryDirectory(prefix="ytmd-asr-") as carpeta:
            prefijo = Path(carpeta) / "salida"
            comando = [
                str(self.binario),
                "-m", str(self.ruta),
                "-f", str(audio),
                "-l", idioma,
                "-t", str(os.cpu_count() or 4),
                "--vad",
                "--vad-model", str(self.vad),
                "-sns",
                "-ojf",
                "-of", str(prefijo),
                "-np",
            ]
            if pista:
                comando += ["--prompt", pista]

            proceso = subprocess.run(
                comando, capture_output=True, text=True, env=self._entorno()
            )
            if proceso.returncode != 0:
                detalle = (proceso.stderr or proceso.stdout).strip().splitlines()
                cola = " | ".join(detalle[-3:]) if detalle else "sin detalle"
                raise ErrorASR(f"whisper-cli falló (código {proceso.returncode}): {cola}")

            salida = prefijo.with_suffix(".json")
            if not salida.exists():
                raise ErrorASR("whisper-cli no escribió el JSON de la transcripción.")

            palabras = parsear_salida_whisper(
                json.loads(salida.read_text(encoding="utf-8")),
                idioma,
                self.descartados,
            )
        if not palabras:
            raise ErrorASR("whisper-cli no devolvió texto; revisa el audio o el idioma.")
        return palabras


def crear_motor(nombre: str, modelo: str) -> MotorASR:
    if nombre in {"whisper", "auto"}:
        return WhisperCliASR(modelo=modelo)
    if nombre == "openai":
        raise ErrorASR(
            "El motor `openai` todavía no está implementado. Añade una clase que llame a "
            "`/audio/transcriptions` y regístrala en crear_motor()."
        )
    if nombre == "vibe":
        raise ErrorASR(
            "El motor `vibe` se retiró: ignora el VAD y alucina en los silencios. "
            "Usa `--asr whisper` (whisper-cli con Silero)."
        )
    raise ErrorASR(f"Motor desconocido: {nombre}. Disponibles: whisper, openai.")
