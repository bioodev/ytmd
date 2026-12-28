from ytmd.markdown import agrupar, agrupar_por_capitulos, construir_markdown, formatear_tiempo, slugificar
from ytmd.modelos import Capitulo, InfoVideo, Palabra


def _palabras(textos_y_tiempos):
    return [Palabra(inicio=t, texto=x) for t, x in textos_y_tiempos]


def test_slugificar_quita_acentos_y_simbolos():
    assert slugificar("TypeScript casi tan rápido como Go, ¡sin cambiar tu código!") == (
        "typescript-casi-tan-rapido-como-go-sin-cambiar-tu-codigo"
    )
    assert slugificar("😀😀") == "video"


def test_formatear_tiempo():
    assert formatear_tiempo(5) == "00:05"
    assert formatear_tiempo(125) == "02:05"
    assert formatear_tiempo(3725) == "1:02:05"


def test_agrupar_no_corta_a_media_frase():
    palabras = _palabras(
        [
            (0, "Primera"), (1, "frase."),
            (2, "Segunda"), (3, "frase"), (4, "larga."),
            (21, "Tercera"), (22, "frase."),
        ]
    )
    parrafos = agrupar(palabras, min_seg=3, max_seg=75)
    assert [p.texto for p in parrafos] == ["Primera frase. Segunda frase larga.", "Tercera frase."]
    assert parrafos[0].inicio == 0
    assert parrafos[1].inicio == 21


def test_agrupar_vacio():
    assert agrupar([]) == []


def test_agrupar_por_capitulos():
    parrafos = agrupar(
        _palabras([(0, "Intro."), (30, "Medio."), (90, "Final.")]), cortes=[30, 90]
    )
    capitulos = [Capitulo(inicio=30, titulo="Medio"), Capitulo(inicio=90, titulo="Final")]
    bloques = agrupar_por_capitulos(parrafos, capitulos)
    assert [c.titulo if c else None for c, _ in bloques] == [None, "Medio", "Final"]
    assert bloques[0][1][0].texto == "Intro."


def test_markdown_con_frontmatter_y_capitulos():
    info = InfoVideo(
        id="abc",
        titulo="Un video",
        canal="Canal",
        url="https://youtu.be/abc",
        duracion=125,
        publicado="2026-11-11",
        capitulos=[Capitulo(inicio=30, titulo="Medio")],
    )
    md = construir_markdown(
        info,
        agrupar(_palabras([(0, "Intro."), (30, "Después.")]), cortes=[30]),
        fuente="whisper",
        modelo="ggml-small.bin",
        idioma="es",
        creado="2026-11-12",
    )
    assert 'titulo: "Un video"' in md
    assert "duracion: \"02:05\"" in md
    assert "## Introducción" in md
    assert "## 00:30 Medio" in md
    assert "[00:30](https://youtu.be/abc?t=30) Después." in md


def test_enlace_con_parametros_previos_usa_ampersand():
    info = InfoVideo(
        id="abc",
        titulo="Un video",
        canal="Canal",
        url="https://www.youtube.com/watch?v=abc",
        duracion=60,
    )
    md = construir_markdown(
        info,
        agrupar(_palabras([(5, "Hola.")])),
        fuente="whisper",
        modelo="ggml-small.bin",
        idioma="es",
        creado="2026-11-12",
    )
    assert "[00:05](https://www.youtube.com/watch?v=abc&t=5) Hola." in md
