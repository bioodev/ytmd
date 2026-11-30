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
