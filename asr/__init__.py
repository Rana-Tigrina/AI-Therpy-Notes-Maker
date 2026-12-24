"""Local-only speech recognition with a hard bound on decoded duration."""

import re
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


RATE = 16000
BLOCK_SECONDS = 150


def decode_blocks(stream):
    """Read bounded mono PCM blocks, preferring a quiet cut near each boundary."""
    import av
    import numpy as np

    pcm = bytearray()
    produced = 0
    block = RATE * BLOCK_SECONDS
    # Restrict demuxers before probing and prevent resolution of external URLs.
    options = {
        "format_whitelist": "wav,mp3,flac,ogg,mov,mp4,m4a,3gp,3g2,mj2,matroska,webm",
        "protocol_whitelist": "pipe",
    }
    try:
        with av.open(stream, options=options) as audio:
            if not audio.streams.audio:
                raise WorkflowError("No audio track found.")
            resampler = av.AudioResampler(format="s16", layout="mono", rate=RATE)
            for frame in chain(audio.decode(audio=0), [None]):
                if frame is not None:
                    frame.pts = None
                for mono in resampler.resample(frame):
                    pcm.extend(mono.to_ndarray().tobytes())
                    if produced + len(pcm) // 2 > RATE * config.MAX_MINUTES * 60:
                        raise WorkflowError(
                            f"Audio exceeds {config.MAX_MINUTES} minutes. Split it before importing.",
                            413,
                        )
                    while len(pcm) >= 2 * block:
                        # Split at the centre of the quietest 100 ms in the
                        # last ten seconds. No overlap or discarded samples.
                        samples = np.frombuffer(
                            pcm, dtype=np.int16, count=block
                        ).astype(np.float32)
                        span = min(block // 2, 10 * RATE)
                        window = RATE // 10
                        energy = np.mean(
                            samples[-span:].reshape(-1, window) ** 2, axis=1
                        )
                        cut = block - span + int(energy.argmin()) * window + window // 2
                        yield produced, samples[:cut] / 32768.0
                        produced += cut
                        del pcm[: 2 * cut]
    except (av.FFmpegError, ValueError, IndexError, EOFError) as error:
        raise WorkflowError(
            "Cannot read this audio. Try a complete WAV, MP3, M4A, FLAC, OGG or WebM file."
        ) from error
    if not produced and len(pcm) < RATE:
        raise WorkflowError("Recording is empty or too short.")
    if pcm:
        yield produced, np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0


def decode(stream):
    """Decode short fixtures. Production inference consumes decode_blocks directly."""
    import numpy as np

    return np.concatenate([samples for _, samples in decode_blocks(stream)])


def transcribe(stream, language, variant=None, progress=None):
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

    lines = []
    languages = []
    pipeline = None
    for offset, samples in decode_blocks(stream):
        if pipeline is None:
            model = WhisperModel(
                str(config.SPEECH_MODELS[variant][1]),
                device="cpu",
                compute_type="int8",
                cpu_threads=config.CPU_THREADS,
                local_files_only=True,
            )
            pipeline = BatchedInferencePipeline(model=model)
        segments, info = pipeline.transcribe(
            samples,
            language=None if language == "auto" else language,
            vad_filter=True,
            batch_size=2,
            beam_size=1,
            condition_on_previous_text=False,
        )
        for segment in segments:
            if segment.text.strip():
                if info.language not in languages:
                    languages.append(info.language)
                minutes, seconds = divmod(int(offset / RATE + segment.start), 60)
                for sentence in re.split(r"(?<=[.!?।])\s+", segment.text.strip()):
                    lines.append(f"[{minutes:02d}:{seconds:02d}] {sentence}")
        if progress:
            progress(int((offset + len(samples)) / RATE))
    if not lines:
        raise WorkflowError(
            "No speech detected. Check the microphone, recording and language."
        )
    return {"text": "\n".join(lines), "language": ", ".join(languages)}
