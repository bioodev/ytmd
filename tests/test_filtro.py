from ytmd import asr
from ytmd.filtro import filtrar_segmentos


def test_descarta_creditos_de_subtitulos_inventados():
    textos = [
        "Hola a todos.",
        "Subtítulos realizados por la comunidad de Amara.org",
        "Y que no se ha hecho el video.",
    ]
    conservados, descartados = filtrar_segmentos(textos, "es")
    assert conservados == [0]
    assert [t for _, t in descartados] == textos[1:]


def test_conserva_frases_que_un_youtuber_dice_de_verdad():
    textos = ["Suscríbete al canal.", "Gracias por ver el video.", "Gracias."]
    assert filtrar_segmentos(textos, "es")[0] == [0, 1, 2]


def test_descarta_otra_escritura_solo_con_idioma_latino():
    textos = ["ご視聴ありがとうございました"]
    assert filtrar_segmentos(textos, "es")[0] == []
    assert filtrar_segmentos(textos, "auto")[0] == [0]
    assert filtrar_segmentos(textos, "ja")[0] == [0]


def test_colapsa_el_mismo_segmento_repetido_tres_veces():
    textos = ["No lo sé."] * 4 + ["Sigamos."]
    assert filtrar_segmentos(textos, "es")[0] == [0, 4]


def test_dos_repeticiones_son_habla_normal():
    assert filtrar_segmentos(["Sí.", "Sí."], "es")[0] == [0, 1]


def test_parsear_aplica_el_filtro():
    def segmento(texto):
        return {"tokens": [{"text": f" {texto}", "id": 1, "offsets": {"from": 0}}]}

    datos = {"transcription": [segmento("Hola."), segmento("www.mooji.org")]}
    descartados: list = []
    palabras = asr.parsear_salida_whisper(datos, "es", descartados)
    assert [p.texto for p in palabras] == ["Hola."]
    assert descartados == [("inventado", "www.mooji.org")]
