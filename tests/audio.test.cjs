// Browser-independent checks of the actual capture processor and WAV framing.
const fs = require("node:fs");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const test = require("node:test");
const path = require("node:path");
const source = (name) =>
  fs.readFileSync(path.join(__dirname, "..", "static", name), "utf8");
let Capture;
const rate = 16000;
const blocks = [];
const globals = {
  sampleRate: rate,
  Blob,
  AudioWorkletProcessor: class {
    port = { postMessage: (message) => blocks.push(message) };
  },
  registerProcessor: (_, cls) => {
    Capture = cls;
  },
};
vm.runInNewContext(source("pcm.js"), globals);
vm.runInNewContext(source("background.js"), globals);

test("capture excludes paused audio and preserves all recorded samples through a split", async () => {
  const mic = new Capture();
  const feed = (value, count) =>
    mic.process([[new Float32Array(count).fill(value)]]);
  const cmd = (data) => mic.port.onmessage({ data });
  feed(0.7, 200);
  cmd("resume");
  feed(0.25, 89 * rate);
  cmd("pause");
  feed(0.7, 10000);
  cmd("resume");
  feed(0.25, 2 * rate);
  assert.equal(blocks.length, 0);
  feed(0, rate);
  assert.equal(blocks.length, 1);
  feed(-1, rate);
  cmd("finish");
  assert.equal(blocks.length, 2);
  assert.equal(blocks[1].final, true);
  assert.equal(blocks[0].pcm.length + blocks[1].pcm.length, 93 * rate);
  assert.equal(blocks[1].pcm.at(-1), -32768);
  assert.equal(blocks[0].pcm[89 * rate], 8192);
  const file = globals.waveFile(blocks[0].pcm);
  const buf = Buffer.from(await file.arrayBuffer());
  assert.equal(buf.toString("ascii", 0, 4), "RIFF");
  assert.equal(buf.readUInt32LE(24), rate);
  assert.equal(buf.readUInt32LE(40), buf.length - 44);
});
test("a continuous voice cannot grow the PCM buffer indefinitely", () => {
  blocks.length = 0;
  const mic = new Capture();
  mic.port.onmessage({ data: "resume" });
  mic.process([[new Float32Array(121 * rate).fill(0.1)]]);
  mic.port.onmessage({ data: "finish" });
  assert.deepEqual(
    blocks.map((b) => b.pcm.length),
    [120 * rate, rate],
  );
});
