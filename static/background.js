// The primary MediaRecorder still captures a complete track for playback and retry.
function waveFile(pcm) {
  const header = new ArrayBuffer(44);
  const view = new DataView(header);
  const name = (i, text) =>
    [...text].forEach((c, k) => view.setUint8(i + k, c.charCodeAt(0)));
  name(0, "RIFF");
  view.setUint32(4, pcm.byteLength + 36, true);
  name(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, 16000, true);
  view.setUint32(28, 32000, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  name(36, "data");
  view.setUint32(40, pcm.byteLength, true);
  return new Blob([header, pcm], { type: "audio/wav" });
}

async function backgroundCapture(stream, transcribe, notify) {
  const ctx = new AudioContext({ sampleRate: 16000 });
  try {
    await ctx.resume();
    await ctx.audioWorklet.addModule("/static/pcm.js");
    const node = new AudioWorkletNode(ctx, "session-capture", {
      numberOfOutputs: 0,
    });
    ctx.createMediaStreamSource(stream).connect(node);
    let seconds = 0,
      failed = false,
      closed = false,
      finishTimer;
    let queue = Promise.resolve();
    const chunks = [],
      languages = new Set();
    let complete;
    const done = new Promise((resolve) => {
      complete = resolve;
    });
    function close() {
      if (closed) return;
      closed = true;
      clearTimeout(finishTimer);
      node.port.close();
      ctx.close();
      complete();
    }
    function fail() {
      if (!closed) close();
      failed = true;
      notify(
        "Background transcription unavailable. Transcribe the full recording after stopping.",
      );
    }
    node.onprocessorerror = fail;
    node.port.onmessage = ({ data: { pcm, final } }) => {
      if (closed) return;
      if (pcm.length) {
        const offset = Math.floor(seconds);
        seconds += pcm.length / 16000;
        const end = Math.floor(seconds);
        queue = queue
          .then(async () => {
            if (failed) return;
            const transcript = await transcribe(waveFile(pcm));
            languages.add(transcript.language);
            chunks.push(
              transcript.text.replace(/^\[(\d+):(\d+)\]/gm, (_, m, s) => {
                const total = offset + Number(m) * 60 + Number(s);
                return (
                  "[" +
                  [Math.floor(total / 60), total % 60]
                    .map((n) => String(n).padStart(2, "0"))
                    .join(":") +
                  "]"
                );
              }),
            );
            if (!failed)
              notify(
                "Transcribed through " +
                  Math.floor(end / 60) +
                  " min " +
                  (end % 60) +
                  " s",
              );
          })
          .catch(fail);
      }
      if (final) close();
    };
    return {
      command(name) {
        if (!closed) node.port.postMessage(name);
      },
      stop() {
        if (!closed) {
          finishTimer = setTimeout(fail, 3000);
          this.command("finish");
        }
      },
      cancel() {
        failed = true;
        close();
      },
      async result(expected) {
        await done;
        await queue;
        if (failed || !chunks.length || Math.abs(expected - seconds) > 2)
          return null;
        return { text: chunks.join("\n"), language: [...languages].join(", ") };
      },
    };
  } catch (error) {
    ctx.close();
    throw error;
  }
}
