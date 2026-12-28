"""Interfaz de línea de comandos."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from .core import ErrorYtmd, Opciones, transcribir

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Convierte un video de YouTube en Markdown con transcripción y timestamps.",
)


@app.command()
def transcribir_comando(
    url: str = typer.Argument(..., help="URL del video de YouTube."),
    idioma: str = typer.Option("es", "--idioma", "-l", help="Idioma del audio (o 'auto')."),
    modelo: str = typer.Option(
        "large-v3-turbo",
        "--modelo",
        help="Modelo whisper.cpp: large-v3-turbo (por defecto), small, medium, large-v3…",
    ),
    asr: str = typer.Option(
        "whisper", "--asr", help="Motor de transcripción. Hoy solo existe whisper (whisper-cli + VAD)."
    ),
    subs: bool = typer.Option(
        False, "--subs", help="Usar subtítulos automáticos de YouTube si no hay manuales."
    ),
    out: Path | None = typer.Option(
        None, "--out", "-o", help="Carpeta raíz de salida (por defecto ~/transcripciones)."
    ),
    conservar_audio: bool = typer.Option(
        False, "--conservar-audio", help="No borrar el audio descargado."
    ),
    forzar: bool = typer.Option(
        False, "--forzar", help="Sobrescribir la carpeta si ya existe."
    ),
    pista: str | None = typer.Option(
        None, "--pista", help="Texto de contexto para whisper (nombres propios, jerga)."
    ),
) -> None:
    """Descarga un video y escribe su transcripción en Markdown."""
    consola = Console()
    try:
        transcribir(
            Opciones(
                url=url,
                idioma=idioma,
                modelo=modelo,
                motor=asr,
                usar_subs=subs,
                out=out,
                conservar_audio=conservar_audio,
                forzar=forzar,
                pista=pista,
            ),
            consola,
        )
    except (ErrorYtmd, RuntimeError) as exc:
        consola.print(f"[red]✗[/] {exc}")
        raise typer.Exit(code=1) from exc


def main() -> None:
    app()


if __name__ == "__main__":
    main()
