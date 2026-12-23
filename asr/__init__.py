"""Local-only speech recognition with a hard bound on decoded duration."""

import re
from io import BytesIO
from itertools import chain

from config import config
from config.config import WorkflowError

LANGUAGES = {
    "auto": "Detect language",
    "en": "English",
    "hi": "Hindi",
    "bn": "Bengali",
    "gu": "Gujarati",
    "kn": "Kannada",
    "ml": "Malayalam",
    "mr": "Marathi",
    "pa": "Punjabi",
    "ta": "Tamil",
    "te": "Telugu",
    "ur": "Urdu",
}


def decode(stream):
    import av
    import numpy as np

    pcm = BytesIO()
    rate = 16000
    # Restrict demuxers before probing and prevent resolution of external URLs.
    options = {
        "format_whitelist": "wav,mp3,flac,ogg,mov,mp4,m4a,3gp,3g2,mj2,matroska,webm",
        "protocol_whitelist": "pipe",
    }
    try:
        with av.open(stream, options=options) as audio:
            if not audio.streams.audio:
                raise WorkflowError("No audio track found.")
            resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
            for frame in chain(audio.decode(audio=0), [None]):
                if frame is not None:
                    frame.pts = None
                for mono in resampler.resample(frame):
                    pcm.write(mono.to_ndarray())
                    if pcm.tell() > rate * 2 * config.MAX_MINUTES * 60:
                        raise WorkflowError(
                            f"Audio exceeds {config.MAX_MINUTES} minutes. Split it before importing.",
                            413,
                        )
    except (av.FFmpegError, ValueError, IndexError, EOFError) as error:
        raise WorkflowError(
            "Cannot read this audio. Try a complete WAV, MP3, M4A, FLAC, OGG or WebM file."
        ) from error
    if pcm.tell() < rate:
        raise WorkflowError("Recording is empty or too short.")
    return np.frombuffer(pcm.getbuffer(), dtype=np.int16).astype(np.float32) / 32768.0


def transcribe(stream, language, variant=None):
    if language not in LANGUAGES:
        raise WorkflowError("Select a supported language.", 400)
    installed = config.installed_speech()
    variant = variant or next(iter(installed), None)
    if variant not in installed:
        raise WorkflowError(
            "Install the local speech model first, or paste a transcript.", 503
        )
    import os

    os.environ["HF_HUB_OFFLINE"] = "1"
    import onnxruntime

    onnxruntime.disable_telemetry_events()
    from faster_whisper import BatchedInferencePipeline, WhisperModel

    samples = decode(stream)
    model = WhisperModel(
        str(config.SPEECH_MODELS[variant][1]),
        device="cpu",
        compute_type="int8",
        local_files_only=True,
    )
    pipeline = BatchedInferencePipeline(model=model)
    segments, info = pipeline.transcribe(
        samples,
        language=None if language == "auto" else language,
        vad_filter=True,
        batch_size=4,
        beam_size=1,
        condition_on_previous_text=False,
    )
    lines = []
    for segment in segments:
        if segment.text.strip():
            minutes, seconds = divmod(int(segment.start), 60)
            # A batch may combine several sentences into one time range.
            # Each line links back to the beginning of that range.
            for sentence in re.split(r"(?<=[.!?।])\s+", segment.text.strip()):
                lines.append(f"[{minutes:02d}:{seconds:02d}] {sentence}")
    if not lines:
        raise WorkflowError(
            "No speech detected. Check the microphone, recording and language."
        )
    return {"text": "\n".join(lines), "language": info.language}
