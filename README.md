# 🎬 ytmd

![Python](https://img.shields.io/badge/Python-3.11%2B-green?logo=python) ![whisper.cpp](https://img.shields.io/badge/whisper.cpp-VAD%20Silero-blue) ![yt-dlp](https://img.shields.io/badge/yt--dlp-2026.10.26%2B-blue) ![Licencia](https://img.shields.io/badge/licencia-MIT-green)

> Convierte un video de YouTube en un Markdown con su transcripción, capítulos y enlaces a cada momento, transcribiendo en tu propio equipo.

## ✨ Qué incluye

- **Markdown citable:** metadatos, capítulos del video y un enlace al segundo exacto por párrafo.
- **Subtítulos manuales primero:** si el video los trae, no se descarga audio.
- **Transcripción local** con [whisper.cpp](https://github.com/ggml-org/whisper.cpp) y VAD de Silero.
- **Menos texto inventado:** el VAD salta los silencios y un filtro descarta créditos de
  subtítulos falsos, otras escrituras y bucles. Cada descarte se muestra en pantalla.
- **Limpieza:** el audio se borra al terminar, salvo que pidas conservarlo.

## 🔄 Cómo funciona

![Arquitectura: yt-dlp lee el video; si trae subtítulos se usan y, si no, whisper.cpp transcribe el audio; el resultado es transcripcion.md y metadata.json](docs/img/arquitectura.png)

Los subtítulos manuales tienen prioridad. Los automáticos solo se usan con `--subs`. El diagrama se genera con [Trama](https://github.com/bioodev/trama) desde [docs/arquitectura.trama](docs/arquitectura.trama).

---

## ⚙️ Requisitos

| | Qué | Para qué |
|---|---|---|
| 🐍 | [uv](https://docs.astral.sh/uv/) y Python 3.11 o superior | Instalar y ejecutar `ytmd` |
| 🎞️ | `ffmpeg` en el PATH | Preparar el audio |
| 🟨 | [Deno](https://deno.com) 2.3 o superior | `yt-dlp` lo usa para leer YouTube |
| 🗣️ | `whisper-cli` de whisper.cpp | Transcribir |
| 🔨 | `git`, `cmake` y un compilador C++ | Compilar whisper.cpp |

## 📥 Instalación

Probado en Linux. En macOS y Windows no se ha probado.

### 1. whisper.cpp y sus modelos

```bash
git clone https://github.com/ggml-org/whisper.cpp.git
cd whisper.cpp
cmake -B build
cmake --build build -j --config Release
sh ./models/download-ggml-model.sh large-v3-turbo
sh ./models/download-vad-model.sh silero-v6.2.0
```

El modelo `large-v3-turbo` pesa 1,5 GB; `small`, 466 MB. Para usar la GPU con
Vulkan, compila con `cmake -B build -DGGML_VULKAN=1`.

Desde la misma carpeta, indica a `ytmd` dónde quedaron:

```bash
export YTMD_WHISPER_CLI="$PWD/build/bin/whisper-cli"
export YTMD_MODELOS="$PWD/models"
```

Para que se mantengan, agrega esas dos líneas con las rutas completas a tu `~/.bashrc`.

### 2. ytmd

Desde la carpeta de este repositorio:

```bash
uv tool install .
ytmd --help
```

## 🔧 Configuración

| Variable | Para qué | Obligatoria |
|---|---|---|
| `YTMD_WHISPER_CLI` | Ruta de `whisper-cli` | No, si está en el PATH |
| `YTMD_MODELOS` | Carpeta con los modelos `ggml-*.bin` y el VAD | No, si están en una carpeta habitual |

Sin `YTMD_MODELOS`, los modelos se buscan en `~/.local/share/voxtype/models/`,
`~/.local/opt/whisper.cpp/models/` y `~/.local/share/whisper.cpp/models/`.

| Opción | Para qué | Por defecto |
|---|---|---|
| `--idioma`, `-l` | Idioma del audio (admite `auto`) | `es` |
| `--modelo` | Modelo de whisper.cpp | `large-v3-turbo` |
| `--subs` | Usar subtítulos automáticos si no hay manuales | No |
| `--pista` | Nombres propios y jerga para orientar a whisper | — |
| `--conservar-audio` | No borrar el audio | No |
| `--out`, `-o` | Carpeta raíz de salida | `~/transcripciones` |
| `--forzar` | Sobrescribir la carpeta si ya existe | No |

## 🚀 Uso

```bash
ytmd "https://www.youtube.com/watch?v=ID"
ytmd "https://youtu.be/ID" --modelo small --pista "Rust, WebAssembly, Docker"
```

Salida (ejemplo):

```text
~/transcripciones/titulo-del-video/
├── transcripcion.md
└── metadata.json
```

```markdown
## 00:00 Introducción
[00:00](https://www.youtube.com/watch?v=ID&t=0) Texto del primer párrafo…
```

## 🤖 Skill para agentes

[skill/SKILL.md](skill/SKILL.md) le enseña a un agente a transcribir y resumir videos con `ytmd`. Para Claude Code:

```bash
mkdir -p ~/.claude/skills/ytmd
cp skill/SKILL.md ~/.claude/skills/ytmd/
```

## 🧪 Pruebas

```bash
uv run pytest
```

## ⚠️ Limitaciones

- **Términos de YouTube:** descargar audio puede ir contra ellos. Úsalo para fines
  personales y con videos que tengas derecho a transcribir.
- Un video por ejecución; sin listas ni canales.
- No distingue quién habla.
- La transcripción puede tener errores, sobre todo en nombres técnicos; `--pista` ayuda.
- YouTube cambia a menudo: si falla la descarga, actualiza `yt-dlp`.

## 🗂️ Estructura

```text
src/ytmd/
├── cli.py        ← comandos y opciones
├── core.py       ← orquesta el proceso completo
├── youtube.py    ← metadatos, audio y subtítulos
├── asr.py        ← whisper-cli y lectura de su salida
├── filtro.py     ← descarta texto inventado
├── markdown.py   ← párrafos, capítulos y Markdown
└── modelos.py    ← tipos de datos
skill/            ← instrucciones para agentes
tests/            ← pruebas
```

---

## 📚 Referencias

| Proyecto | Uso en `ytmd` |
|---|---|
| [whisper.cpp](https://github.com/ggml-org/whisper.cpp) | Transcripción |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Metadatos, audio y subtítulos |

## ⚖️ Licencia

[MIT](LICENSE).

## 👤 Autoría

Proyecto de Enrique Fernández Mora (@bioodev). Se escribió con agentes de IA, bajo su dirección.
