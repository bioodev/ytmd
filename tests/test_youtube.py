from ytmd.asr import parsear_salida_vibe
from ytmd.youtube import parsear_vtt

VTT_MANUAL = """WEBVTT
Kind: captions
Language: es

00:00:01.000 --> 00:00:03.500
<c>Hola</c> a todos.

00:00:03.500 --> 00:00:06.000
Hoy hablamos de &amp; TypeScript.
"""

VTT_AUTO = """WEBVTT

00:00:00.000 --> 00:00:02.000
sabías que

00:00:00.000 --> 00:00:04.000
sabías que TypeScript está

00:00:04.000 --> 00:00:06.000
TypeScript está a punto
"""


def test_vtt_manual_limpia_etiquetas_y_entidades():
    segmentos = parsear_vtt(VTT_MANUAL)
    assert [s.texto for s in segmentos] == ["Hola a todos.", "Hoy hablamos de & TypeScript."]
    assert segmentos[0].inicio == 1.0
    assert segmentos[1].fin == 6.0


def test_vtt_automatico_no_duplica_cues_solapados():
    segmentos = parsear_vtt(VTT_AUTO)
    assert " ".join(s.texto for s in segmentos) == "sabías que TypeScript está a punto"


def test_vtt_sin_cues_devuelve_lista_vacia():
    assert parsear_vtt("WEBVTT\n\n") == []


def test_parsear_salida_vibe():
    salida = (
        "[00:00:01.500 --> 00:00:01.900] Hola\n"
        "[00:00:01.900 --> 00:00:02.400] mundo\n"
        "[01:02:03.250 --> 01:02:03.900] final\n"
    )
    palabras = parsear_salida_vibe(salida)
    assert [p.texto for p in palabras] == ["Hola", "mundo", "final"]
    assert palabras[0].inicio == 1.5
    assert palabras[2].inicio == 3723.25
