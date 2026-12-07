import hashlib
import os
from pathlib import Path
from translations import VALID_LANGUAGE_CODES

# Install optional model dependencies from requirements-ml.txt.
# XTTS supports English (en) and Hindi (hi), but not Kannada (kn).
# Kannada generation is deliberately disabled until a validated IndicF5
# inference adapter and its model license/access requirements are configured.

def engine_status():
    return {
        "xtts": "configured" if os.getenv("ENABLE_XTTS", "false").lower() == "true" else "disabled",
        "indicf5_kannada": "not_configured",
        "speech_recognition": "configured" if os.getenv("ENABLE_WHISPER", "false").lower() == "true" else "disabled"
    }

def generate_speech(text: str, reference_wav: str, language: str, output_path: Path):
    if language == "kn":
        raise NotImplementedError(
            "Kannada voice generation is not enabled yet. The project needs a validated "
            "IndicF5 inference adapter and compatible model access before enabling Kannada."
        )
    if os.getenv("ENABLE_XTTS", "false").lower() != "true":
        raise NotImplementedError(
            "TTS model is not enabled. Follow README.md to install and enable XTTS."
        )
    from TTS.api import TTS
    model = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    model.tts_to_file(
        text=text,
        speaker_wav=reference_wav,
        language=language,
        file_path=str(output_path)
    )

def transcribe_audio(audio_path: Path, language: str) -> str:
    if os.getenv("ENABLE_WHISPER", "false").lower() != "true":
        raise NotImplementedError(
            "Speech recognition is not enabled. Follow README.md to install faster-whisper."
        )
    from faster_whisper import WhisperModel
    model_size = os.getenv("WHISPER_MODEL", "base")
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    lang = {"en": "en", "hi": "hi", "kn": "kn"}[language]
    segments, _ = model.transcribe(str(audio_path), language=lang)
    return " ".join(segment.text.strip() for segment in segments)

def generate_multilingual_tts(text: str, language: str, cache_dir: Path) -> Path:
    """Generate and cache MP3 speech for any supported patient language using gTTS."""
    if language not in VALID_LANGUAGE_CODES:
        raise ValueError(f"Unsupported language: {language}")
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("Text is required for TTS")
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{language}:{cleaned}".encode("utf-8")).hexdigest()[:24]
    out_path = cache_dir / f"tts_{language}_{digest}.mp3"
    if not out_path.exists() or out_path.stat().st_size == 0:
        from gtts import gTTS
        tts = gTTS(text=cleaned, lang=language, slow=False)
        tts.save(str(out_path))
    return out_path
