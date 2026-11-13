from __future__ import annotations

from pydantic import BaseModel, Field


class Palabra(BaseModel):
    """Una palabra con su tiempo de inicio, tal como la entrega el motor ASR."""

    inicio: float
    texto: str


class Segmento(BaseModel):
    """Frase o cue con inicio y fin, venga de subtítulos o del motor ASR."""

    inicio: float
    fin: float
    texto: str


class Parrafo(BaseModel):
    """Bloque de texto con el segundo del video donde empieza."""

    inicio: float
    texto: str


class Capitulo(BaseModel):
    """Capítulo declarado por el autor del video."""

    inicio: float
    titulo: str


class InfoVideo(BaseModel):
    """Metadatos que nos interesan de YouTube (no el volcado completo de yt-dlp)."""

    id: str
    titulo: str
    canal: str
    url: str
    duracion: int
    publicado: str | None = None
    descripcion: str = ""
    capitulos: list[Capitulo] = Field(default_factory=list)
    subtitulos_manuales: list[str] = Field(default_factory=list)
    subtitulos_automaticos: list[str] = Field(default_factory=list)
