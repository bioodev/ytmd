# ytmd

Convierte un video de YouTube en un Markdown con su transcripción, capítulos y
timestamps enlazados al video. Descarga el audio solo si hace falta y lo borra
al terminar.

**Estado:** CLI v0.1.0 funcional. Pendientes: instalable, glosario post-ASR, MCP
y API (ver [PROGRESS.md](PROGRESS.md)).

## Requisitos

- `ffmpeg` en el PATH.
- Un motor de transcripción para los videos sin subtítulos utilizables:
  - **whisper-cli** (por defecto): el binario de whisper.cpp con Vulkan y el VAD de
    Silero. Los modelos `ggml-*.bin` y `ggml-silero-vad.bin` se buscan en
    `~/.local/share/voxtype/models/`, `~/.local/opt/whisper.cpp/models/` y
    `~/.local/share/whisper.cpp/models/`. El binario se busca en el PATH o en
    `~/.local/opt/whisper.cpp/bin/`.
- `yt-dlp` se instala como dependencia de Python; no hace falta el binario.

## Instalación

```bash
uv sync
uv run ytmd --help
```

## Uso

```bash
ytmd "https://www.youtube.com/watch?v=ID"
ytmd "https://youtu.be/ID" --modelo large-v3-turbo --conservar-audio
ytmd "https://youtu.be/ID" --subs          # fuerza subtítulos (aunque sean automáticos)
ytmd "https://youtu.be/ID" --out ./salida --forzar
```

| Opción | Descripción |
|---|---|
| `--idioma`, `-l` | Idioma del audio (default `es`, admite `auto`). |
| `--modelo` | `large-v3-turbo` por defecto (mejor calidad); `small` si la iGPU va justa. |
| `--asr` | Motor: `whisper` (whisper-cli + VAD) por defecto; `openai` es el punto de extensión. |
| `--subs` | Usa los subtítulos automáticos de YouTube si no hay manuales. |
| `--conservar-audio` | No borra el audio descargado. |
| `--out`, `-o` | Carpeta raíz de salida (default `~/transcripciones`). |
| `--forzar` | Sobrescribe la carpeta si ya existe. |
| `--pista` | Texto de contexto para whisper (nombres propios, jerga). |

Salida por defecto:

```
~/transcripciones/<slug-del-titulo>/
├── transcripcion.md
└── metadata.json
```

## Cómo elige la fuente del texto

1. Subtítulos **manuales** del idioma pedido (o `es`, o el primero disponible).
2. Si solo hay **automáticos**: whisper, salvo `--subs`, que usa los de YouTube.
3. Sin subtítulos: descarga el audio, lo convierte a WAV 16 kHz mono y transcribe.

## Motores ASR

El core solo conoce el contrato `MotorASR.transcribir(audio, idioma) -> list[Palabra]`
(ver `src/ytmd/asr.py`). Hoy está implementado `WhisperCliASR`, que ejecuta
`whisper-cli` con `--vad --vad-model ggml-silero-vad.bin` y lee el JSON de
`-ojf`. Añadir otro motor (p. ej. un endpoint compatible con OpenAI) es una clase
nueva y una línea en `crear_motor`.

El VAD no es opcional: sin él, whisper inventa frases en los silencios y en la
música. `--pista` se pasa como `--prompt` para nombres propios y jerga.

`whisper-cli` es una dependencia local, no de arquitectura: la API o el MCP
pueden usar un motor remoto sin tocar descarga, capítulos ni Markdown.

## Documentación

- [CONTEXT.md](CONTEXT.md) — vocabulario, arquitectura e invariantes.
- [PROGRESS.md](PROGRESS.md) — estado por fases y pendientes.
- [docs/decision.md](docs/decision.md) — decisiones de diseño y alternativas descartadas.

## Pruebas

```bash
uv run pytest
```
