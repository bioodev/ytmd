from pathlib import Path

import pytest

from ytmd import asr


def _token(texto: str, inicio_ms: int, id_token: int = 1) -> dict:
    return {
        "text": texto,
        "id": id_token,
        "offsets": {"from": inicio_ms, "to": inicio_ms + 100},
    }


DATOS_WHISPER = {
    "transcription": [
        {
            "tokens": [
                _token("[_BEG_]", 0, 50364),
                _token(" Hola", 320),
                _token(" mun", 500),
                _token("do", 650),
                _token(".", 700),
            ]
        },
        {
            "tokens": [
                _token(" Type", 2000),
                _token("Script", 2150),
                _token(" está", 2400),
                _token(" bien", 2550),
                _token(".", 2700),
            ]
        },
    ]
}


def test_parsear_salida_whisper_une_subtokens_y_omite_especiales():
    palabras = asr.parsear_salida_whisper(DATOS_WHISPER)
    assert [p.texto for p in palabras] == ["Hola", "mundo.", "TypeScript", "está", "bien."]
    assert palabras[0].inicio == 0.32
    assert palabras[1].inicio == 0.5
    assert palabras[2].inicio == 2.0


def test_parsear_salida_whisper_sin_tokens_devuelve_lista_vacia():
    assert asr.parsear_salida_whisper({"transcription": []}) == []


def test_modelo_desconocido_falla_con_opciones():
    with pytest.raises(asr.ErrorASR, match="Modelo desconocido"):
        asr.ruta_modelo("enorme")


def test_ruta_modelo_busca_en_los_directorios_configurados(tmp_path, monkeypatch):
    (tmp_path / "ggml-small.bin").write_bytes(b"")
    monkeypatch.setattr(asr, "DIRECTORIOS_MODELOS", (tmp_path,))
    assert asr.ruta_modelo("small") == tmp_path / "ggml-small.bin"


def test_motor_vibe_se_retiro_con_un_mensaje_util():
    with pytest.raises(asr.ErrorASR, match="se retiró"):
        asr.crear_motor("vibe", "small")


def test_variable_ytmd_modelos_tiene_prioridad(tmp_path, monkeypatch):
    propia = tmp_path / "propia"
    otra = tmp_path / "otra"
    for carpeta in (propia, otra):
        carpeta.mkdir()
        (carpeta / "ggml-small.bin").write_bytes(b"")
    monkeypatch.setattr(asr, "DIRECTORIOS_MODELOS", (otra,))
    monkeypatch.setenv("YTMD_MODELOS", str(propia))
    assert asr.ruta_modelo("small") == propia / "ggml-small.bin"


def test_variable_ytmd_whisper_cli_elige_el_binario(tmp_path, monkeypatch):
    binario = tmp_path / "whisper-cli"
    binario.write_text("")
    binario.chmod(0o755)
    monkeypatch.setenv("YTMD_WHISPER_CLI", str(binario))
    assert asr._buscar_binario() == binario


def test_variable_ytmd_whisper_cli_mal_puesta_falla(tmp_path, monkeypatch):
    monkeypatch.setenv("YTMD_WHISPER_CLI", str(tmp_path / "no-existe"))
    with pytest.raises(asr.ErrorASR, match="YTMD_WHISPER_CLI"):
        asr._buscar_binario()
