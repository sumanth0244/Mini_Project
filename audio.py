from pathlib import Path
from pydub import AudioSegment

MAX_BYTES = 20 * 1024 * 1024
ALLOWED = {
    "audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp3",
    "audio/mp4", "audio/m4a", "audio/webm", "video/webm",
    "application/octet-stream"
}

def validate_audio(upload):
    if upload.content_type not in ALLOWED:
        raise ValueError("Unsupported audio type. Upload WAV, MP3, M4A or WebM.")
    # The actual byte limit is enforced while reading in production deployments.
    if upload.filename and Path(upload.filename).suffix.lower() not in {
        ".wav", ".mp3", ".m4a", ".webm", ".mp4"
    }:
        raise ValueError("Unsupported filename extension.")

def save_as_wav(source: Path, destination: Path):
    try:
        audio = AudioSegment.from_file(source)
        audio = audio.set_channels(1).set_frame_rate(24000)
        audio.export(destination, format="wav")
    except Exception as exc:
        raise ValueError(
            "Could not decode this audio. Install FFmpeg and ensure it is on PATH. "
            f"Decoder details: {exc}"
        )
