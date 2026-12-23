// Keep capture off the UI thread. Only transfer complete 16 kHz mono blocks.
// Prefer a quiet boundary after 90 seconds, with a hard cap of two minutes.
class SessionCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.block = new Int16Array(120 * sampleRate);
    this.used = this.quiet = 0;
    this.enabled = false;
    this.port.onmessage = ({ data }) => {
      this.enabled = data === "resume";
      if (data === "finish") this.flush(true);
    };
  }
  flush(final) {
    const pcm = this.block.slice(0, this.used);
    this.port.postMessage({ pcm, final }, [pcm.buffer]);
    this.used = this.quiet = 0;
  }
  process(inputs) {
    if (!this.enabled || !inputs[0]?.length) return true;
    for (const sample of inputs[0][0]) {
      this.block[this.used++] = Math.max(
        -32768,
        Math.min(32767, sample * 32768),
      );
      this.quiet = Math.abs(sample) < 0.015 ? this.quiet + 1 : 0;
      if (
        this.used === this.block.length ||
        (this.used >= 90 * sampleRate && this.quiet > sampleRate / 3)
      ) {
        this.flush(false);
      }
    }
    return true;
  }
}
registerProcessor("session-capture", SessionCapture);
