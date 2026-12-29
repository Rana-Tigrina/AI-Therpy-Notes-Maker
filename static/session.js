"use strict";
const $ = (id) => document.getElementById(id);
const demo = document.body.dataset.mode === "demo";
const maxBytes = Number(document.body.dataset.max);
const maxSeconds = Number(document.body.dataset.minutes) * 60;
const steps = ["start", "transcript", "review"];
const tabs = document.querySelectorAll("[data-tab]");
const fields = document.querySelectorAll(".note");
const recordLabel = Array.from($("record")?.childNodes || []);
let audio,
  recorder,
  timer,
  elapsed,
  since,
  pending = false,
  sample = false;
let active = false,
  background,
  recordedSeconds;
const on = (id, action) => $(id)?.addEventListener("click", action);

function message(text = "") {
  $("message").hidden = !text;
  $("message").textContent = text;
  if (text) $("message").scrollIntoView({ block: "center" });
}
function checkLength() {
  if ($("longSource"))
    $("longSource").hidden = sample || $("source").value.length <= 4500;
}
$("source").addEventListener("input", checkLength);
function show(step) {
  if (step === "transcript") {
    checkLength();
    if (!demo && $("gpu")) checkDevice();
  }
  message();
  steps.forEach((id, index) => {
    $(id).hidden = id !== step;
    const link = document.querySelectorAll("nav span")[index];
    if (id === step) link.setAttribute("aria-current", "step");
    else link.removeAttribute("aria-current");
  });
  document
    .querySelectorAll(".sessionType")
    .forEach(
      (el) => (el.textContent = sample ? "Fictional example" : "Local session"),
    );
  if (audio)
    $(step === "review" ? "listen" : "replay").append(
      $("player"),
      $("bookmarks"),
    );
  if (step === "review") document.querySelector(".reference").scrollTop = 0;
  $(step).querySelector("h1").focus();
  window.scrollTo(0, 0);
}
function consent() {
  if ($("consent")?.checked) return true;
  message("Confirm consent before recording or processing session data.");
  $("consent")?.focus();
  return false;
}
let workDetail = "";
async function run(label, task) {
  workDetail = "";
  if (pending) return;
  message();
  pending = true;
  $("workspace").disabled = true;
  $("working").textContent = label;
  $("working").hidden = false;
  $("working").scrollIntoView({ block: "center" });
  const start = Date.now();
  const tick = setInterval(() => {
    $("working").textContent =
      label +
      workDetail +
      " · " +
      Math.floor((Date.now() - start) / 1000) +
      " s";
  }, 1000);
  try {
    await task();
  } catch (error) {
    message(error.message);
  } finally {
    clearInterval(tick);
    $("working").hidden = true;
    $("workspace").disabled = false;
    pending = false;
  }
}
async function readUpdates(response, notify) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pendingLine = "";
  while (true) {
    const { value, done } = await reader.read();
    pendingLine += decoder.decode(value, { stream: !done });
    const rows = pendingLine.split("\n");
    pendingLine = rows.pop();
    for (const row of rows) {
      if (!row.trim()) continue;
      const data = JSON.parse(row);
      if (data.progress) notify(data.progress);
      else return data;
    }
    if (done) throw Error("The local response stopped early. Please retry.");
  }
}
async function send(url, data, progress) {
  const headers = demo ? {} : { "X-Stream": progress ? "2" : "1" };
  let body;
  if (!demo && !sample) {
    if (!$("consent").checked) throw Error("Confirm consent to continue.");
    headers["X-Session-Consent"] = "confirmed";
  } else if (!demo) {
    // The sample session is read-only, so nothing real can be sent with this.
    headers["X-Session-Consent"] = "fictional";
    if (url === "/process_demo") {
      headers["X-Note-Model"] = $("noteModel")?.value || "scripted";
      if ($("gpuChoice") && !$("gpuChoice").hidden && $("gpu").checked)
        headers["X-Use-GPU"] = "1";
    }
  }
  if (data === "live") {
    headers["X-Draft"] = "live";
    data = null;
  }
  if (data instanceof Blob) {
    headers["Content-Type"] = "application/octet-stream";
    headers["X-Language"] = $("language").value;
    headers["X-Speech-Model"] = $("speech").value;
    body = data;
  } else if (data) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(data);
  }
  const response = await fetch(url, {
    method: "POST",
    headers,
    body,
    cache: "no-store",
  });
  if (!response.ok) {
    const info = await response.json().catch(() => ({}));
    throw Error(
      info.error ||
        (response.status === 413
          ? "File too large."
          : "Processing failed. Check the local app and retry."),
    );
  }
  if (url === "/api/export") return response.blob();
  const updates =
    progress &&
    response.headers.get("Content-Type")?.startsWith("application/x-ndjson");
  const result = updates
    ? await readUpdates(response, progress)
    : await response.json();
  if (result.error) throw Error(result.error);
  return result;
}
function release() {
  if ($("bookmarks")) {
    $("bookmarks").replaceChildren();
    $("bookmarks").hidden = true;
    $("marked").textContent = "";
  }
  const player = $("player");
  if (player?.hasAttribute("src")) {
    player.pause();
    URL.revokeObjectURL(player.src);
    player.removeAttribute("src");
    player.load();
    player.hidden = true;
  }
  audio = null;
  if ($("transcribe")) $("transcribe").hidden = true;
}
function chooseAudio(blob) {
  if (!blob?.size || blob.size > maxBytes)
    return message("This recording is empty or exceeds the size limit.");
  audio = blob;
  active = true;
  $("player").src = URL.createObjectURL(blob);
  $("player").hidden = false;
  $("transcribe").hidden = false;
}
let stopMeter;
function monitor(stream) {
  let context;
  try {
    context = new AudioContext();
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    context.createMediaStreamSource(stream).connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    let lastSignal = performance.now();
    $("level").hidden = false;
    const sample = setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      const peak = samples.reduce((v, x) => Math.max(v, Math.abs(x)), 0);
      const recording = recorder.state === "recording";
      if (!recording || peak > 0.003) lastSignal = performance.now();
      $("level").value = recording ? Math.min(1, Math.sqrt(peak * 2)) : 0;
      $("quiet").hidden = performance.now() - lastSignal < 12000;
    }, 120);
    return () => {
      clearInterval(sample);
      $("level").hidden = $("quiet").hidden = true;
      context.close();
    };
  } catch {
    context?.close();
    return null;
  }
}
function stopTracks() {
  stopMeter?.();
  stopMeter = null;
  clearInterval(timer);
  recorder?.stream.getTracks().forEach((t) => t.stop());
}
function reset() {
  if (!demo) cancelDraft();
  if (recorder) {
    recorder.onstop = null;
    if (recorder.state !== "inactive") recorder.stop();
    stopTracks();
  }
  active = false;
  discardBackground();
  release();
  document.querySelectorAll("textarea, input").forEach((e) => {
    e.value = "";
    e.checked = false;
  });
  location.reload();
}
on("clear", () => {
  if (
    (!active && !pending) ||
    confirm(
      "Discard this session? Unsaved audio and edits will be lost. An active local request may run until it finishes.",
    )
  )
    reset();
});
window.addEventListener("beforeunload", (e) => {
  if (active || pending) {
    e.preventDefault();
    e.returnValue = true;
  }
});
window.addEventListener("pagehide", stopTracks);
window.addEventListener("pageshow", (e) => {
  if (e.persisted) reset();
});

function timeNow() {
  return (
    elapsed +
    (recorder.state === "recording" ? (performance.now() - since) / 1000 : 0)
  );
}
function updateClock() {
  const t = Math.floor(timeNow());
  $("clock").textContent = [Math.floor(t / 60), t % 60]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
  if (t >= maxSeconds - 1 && recorder.state !== "inactive") recorder.stop();
}
function discardBackground() {
  background?.cancel();
  background = null;
  if ($("backgroundStatus")) $("backgroundStatus").textContent = "";
  if ($("language")) $("language").disabled = false;
  if ($("speech")) $("speech").disabled = false;
  if ($("consent")) $("consent").disabled = false;
}
function lockCapture(value) {
  $("background").disabled = value;
  $("language").disabled = $("speech").disabled = value || !!background;
  tabs.forEach((t) => (t.disabled = value));
  if ($("sample")) $("sample").disabled = value;
  $("quick").disabled = value;
  $("mark").hidden = !value;
  $("mark").disabled = true;
  $("consent").disabled = value || !!background;
  $("pause").hidden = !value;
}
on("record", async () => {
  if (recorder && recorder.state !== "inactive") {
    $("record").disabled = $("pause").disabled = $("mark").disabled = true;
    recorder.stop();
    return;
  }
  if (!consent()) return;
  if (!navigator.mediaDevices || !window.MediaRecorder)
    return message(
      "Recording unavailable. Try a recent browser or upload audio.",
    );
  if (audio && !confirm("Replace your current recording?")) return;
  message();
  $("record").disabled = true;
  discardBackground();
  lockCapture(true);
  $("pause").disabled = true;
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    recorder = new MediaRecorder(stream, { audioBitsPerSecond: 64000 });
    if ($("background").checked) {
      const notify = (text) => ($("backgroundStatus").textContent = text);
      try {
        background = await backgroundCapture(
          stream,
          (blob) => send("/api/transcribe", blob),
          notify,
        );
        notify("Transcribing in sections of up to two minutes.");
      } catch {
        notify("Background mode unavailable. Transcribe after stopping.");
      }
    }
    const parts = [];
    let bytes = 0;
    recorder.ondataavailable = (e) => {
      parts.push(e.data);
      bytes += e.data.size;
      if (bytes > maxBytes - 1024 * 1024 && recorder.state !== "inactive")
        recorder.stop();
    };
    recorder.onerror = () =>
      message(
        "Recording interrupted. Check the available audio before continuing.",
      );
    recorder.onstop = () => {
      recordedSeconds =
        elapsed + (since === null ? 0 : (performance.now() - since) / 1000);
      background?.stop();
      stopTracks();
      lockCapture(false);
      $("record").disabled = false;
      $("record").classList.remove("live");
      $("record").textContent = "Record again";
      $("micStatus").textContent = "Microphone off · Check playback";
      $("pause").textContent = "Pause";
      chooseAudio(new Blob(parts, { type: recorder.mimeType }));
      $("bookmarks").hidden = !audio || !$("bookmarks").childElementCount;
    };
    recorder.start(1000);
    $("pause").disabled = $("mark").disabled = false;
    stopMeter = monitor(stream);
    background?.command("resume");
    release();
    active = true;
    elapsed = 0;
    since = performance.now();
    updateClock();
    timer = setInterval(updateClock, 500);
    $("record").textContent = "Stop recording";
    $("record").classList.add("live");
    $("micStatus").textContent = "Recording on this device";
  } catch {
    discardBackground();
    stream?.getTracks().forEach((t) => t.stop());
    lockCapture(false);
    message(
      "Could not start recording. Check microphone permissions or upload audio.",
    );
  } finally {
    $("record").disabled = false;
  }
});
on("pause", () => {
  if (!recorder) return;
  if (recorder.state === "recording") {
    elapsed = timeNow();
    recorder.pause();
    since = null;
    background?.command("pause");
    $("mark").disabled = true;
    $("pause").textContent = "Resume";
    $("micStatus").textContent = "Paused · Microphone connected";
  } else if (recorder.state === "paused") {
    since = performance.now();
    recorder.resume();
    $("mark").disabled = false;
    background?.command("resume");
    $("pause").textContent = "Pause";
    $("micStatus").textContent = "Recording on this device";
  }
});
tabs.forEach((tab) =>
  tab.addEventListener("click", () => {
    if (tab.getAttribute("aria-pressed") === "true") return;
    if (audio && !confirm("Discard this audio selection and switch input?"))
      return;
    message();
    discardBackground();
    release();
    $("file").value = "";
    $("clock").textContent = "00:00";
    $("micStatus").textContent = "Microphone off";
    $("record").replaceChildren(...recordLabel);
    tabs.forEach((t) => {
      t.setAttribute("aria-pressed", String(t === tab));
      $(t.dataset.tab).hidden = t !== tab;
    });
    $("capture").hidden = tab.dataset.tab === "type";
  }),
);
if (!demo && !$("speech")) {
  document.querySelector('[data-tab="type"]').click();
  document
    .querySelectorAll('[data-tab="mic"], [data-tab="upload"]')
    .forEach((tab) => (tab.disabled = true));
}
$("file")?.addEventListener("change", (e) => {
  message();
  if (!consent()) {
    e.target.value = "";
    release();
    return;
  }
  release();
  chooseAudio(e.target.files[0]);
});
on("transcribe", () => {
  if (!consent() || !audio) return;
  $("player").pause();
  run(
    "Transcribing on this computer. Long sessions may take several minutes or more.",
    async () => {
      let result = await background?.result(recordedSeconds);
      discardBackground();
      if (!result)
        result = await send("/api/transcribe", audio, ({ done }) => {
          workDetail =
            " Processed " +
            Math.floor(done / 60) +
            " min " +
            (done % 60) +
            " s of audio.";
        });
      $("source").value = result.text;
      const languageNames = new Intl.DisplayNames(["en"], { type: "language" });
      $("sourceLabel").textContent =
        "Transcript · " +
        result.language
          .split(", ")
          .map((code) =>
            /^[a-z]{2,3}$/.test(code) ? languageNames.of(code) : code,
          )
          .join(", ");
      show("transcript");
      if (result.text.length > $("source").maxLength) {
        message(
          "This transcript exceeds the draft limit. Shorten it or write manually.",
        );
      }
    },
  );
});
on("enter", () => {
  if (consent()) {
    active = true;
    show("transcript");
    $("source").focus({ preventScroll: true });
  }
});
on("sample", () => {
  if (audio && !confirm("Discard this recording and use a fictional example?"))
    return;
  discardBackground();
  release();
  sample = true;
  active = false;
  $("source").value = $("fixture").content.textContent;
  $("source").readOnly = true;
  if (!demo) {
    $("manual").hidden = $("revise").hidden = $("speakerTools").hidden = true;
    $("sourceHelp").textContent =
      "This fictional example is read-only. Clear the session to start your own.";
    if ($("scripted")) {
      $("scripted").hidden = $("scripted").disabled = false;
      $("noteModel").value = "scripted";
      $("noteModel").dispatchEvent(new Event("change"));
    } else $("generate").textContent = "See the checked draft →";
    $("generate").hidden = false;
    if ($("noModel")) $("noModel").hidden = true;
    document
      .querySelectorAll("#dictationSettings, .dictate")
      .forEach((e) => (e.hidden = true));
  }
  show("transcript");
});
// Keep time markers in place so a corrected speaker label still links to audio.
document.querySelectorAll("[data-role]").forEach((button) => {
  button.addEventListener("click", () => {
    const input = $("source");
    if (!input.value.trim() || input.readOnly) return;
    const start = input.value.lastIndexOf("\n", input.selectionStart - 1) + 1;
    const next = input.value.indexOf("\n", start);
    const line = input.value.slice(start, next < 0 ? undefined : next);
    if (!line.trim()) return;
    const previous = line.match(
      /^(\s*(?:\[\d+:\d+\]\s*)?)(?:(?:client|patient|therapist|clinician|counsell?or)\s*:\s*)?/i,
    );
    const label = previous[1] + button.dataset.role + ": ";
    input.setRangeText(label, start, start + previous[0].length, "end");
    input.focus();
  });
});

function renderTranscript(items, lines, preserveSearch = false) {
  const original = $("original");
  $("filter").hidden = !lines;
  if (!preserveSearch) $("find").value = "";
  lines = lines || $("source").value.split("\n");
  const cited = new Set(
    items
      .filter((item) => item.note)
      .flatMap((item) => item.sources.map((s) => s.line)),
  );
  const renderLines = () => {
    if (!demo) clearQuote();
    original.replaceChildren();
    const term = $("find").value.trim().toLowerCase();
    lines.forEach((text, index) => {
      if (term && !text.toLowerCase().includes(term)) return;
      if ($("onlyMissing").checked && cited.has(index + 1)) return;
      const row = document.createElement("span");
      row.dataset.number = index + 1;
      row.textContent = text;
      original.append(row);
    });
    if (!original.childElementCount)
      original.textContent = term
        ? "No matches in these lines."
        : "Every line has a citation. Details can still be missing.";
  };
  $("onlyMissing").checked = false;
  $("onlyMissing").onchange = renderLines;
  $("find").oninput = renderLines;
  renderLines();
}

// Lines a therapist should read whether or not the draft used them.
function showMustRead(cues, lines) {
  const box = $("mustRead");
  const found = cues?.safety || [];
  box.replaceChildren();
  box.hidden = !cues;
  if (!cues) return;
  const heading = document.createElement("strong");
  heading.textContent = found.length
    ? "Read before signing · " +
      found.length +
      (found.length === 1 ? " line" : " lines")
    : "No line matched the safety word list";
  const limit = document.createElement("p");
  limit.className = "small";
  limit.textContent = found.length
    ? "Found by a word list, not a risk check. It misses some lines, so read the whole transcript."
    : "That does not mean there was nothing. The list misses some lines, so read the whole transcript.";
  box.append(heading);
  for (const number of found) {
    const quote = document.createElement("p");
    quote.textContent = number + " · " + lines[number - 1];
    box.append(quote);
    if (!demo) quoteButton(box, $("safety"), lines[number - 1]);
  }
  box.append(limit);
}
function showSummary(result) {
  const box = $("checkSummary");
  const passed = result.items.filter((i) => i.note).length;
  const held = result.items.length - passed;
  const parts = [];
  if (result.items.length)
    parts.push(
      passed +
        (passed === 1 ? " sentence" : " sentences") +
        " passed the checks and " +
        held +
        (held === 1 ? " was" : " were") +
        " held back for you to decide. The checks miss some mistakes.",
    );
  if (result.scripted)
    parts.unshift("Prewritten draft with 4 planted mistakes. The checks are real.");
  for (const [from, to] of result.skipped || [])
    parts.push(
      "Lines " + from + " to " + to + " could not be drafted. Read them yourself.",
    );
  box.textContent = parts.join(" ");
  box.hidden = !parts.length;
}

function render(items, lines, cues = {}, arriving = false) {
  if (!demo && !arriving) prepareEditor();
  renderTranscript(items, lines, arriving);
  fields.forEach((field) => {
    const matches = items.filter((i) => i.section === field.id);
    const suggestion = matches
      .map((i) => i.note)
      .filter(Boolean)
      .join("\n");
    const container = $("evidence-" + field.id);
    container.replaceChildren();
    if (field.dataset.edited) {
      keepEdit(container, suggestion, field);
    } else field.value = suggestion;
    field.rows = Math.min(
      12,
      Math.max(3, Math.ceil(field.value.length / 55) + 1),
    );
    // Safety lines have their own box above the note.
    const extra = field.id === "safety" ? [] : cues[field.id] || [];
    if (extra.length) {
      const check = document.createElement("details");
      check.className = "cue";
      check.open = extra.length <= 3;
      const heading = document.createElement("summary");
      const topic = {
        plan: "possible actions or proposals",
        progress: "possible changes",
      }[field.id];
      heading.textContent =
        "Check for " +
        topic +
        " · " +
        extra.length +
        " additional " +
        (extra.length === 1 ? "line" : "lines");
      check.append(heading);
      for (const number of extra) {
        const quote = document.createElement("p");
        quote.textContent = number + " · " + lines[number - 1];
        check.append(quote);
        if (!demo) quoteButton(check, field, lines[number - 1]);
      }
      container.append(check);
    }
    matches.forEach((item) => {
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      const numbers = item.sources.map((source) => source.line);
      summary.textContent =
        (item.warning ? "Held back · " : "View source · ") +
        (numbers.length === 1 ? "Line " : "Lines ") +
        numbers.join(", ");
      if (item.warning || item.caution) {
        details.open = true;
        details.className = "notice";
      }
      details.append(summary);
      if (item.warning) {
        const reason = document.createElement("strong");
        reason.textContent = item.warning;
        details.append(reason);
        if (item.suggestion) {
          const wording = document.createElement("p");
          wording.className = "heldText";
          wording.textContent = "The draft said: " + item.suggestion;
          details.append(wording);
          if (!demo)
            quoteButton(details, field, item.suggestion, "Use this sentence");
        }
      }
      if (item.caution) {
        const hint = document.createElement("strong");
        hint.textContent = item.caution;
        details.append(hint);
      }
      for (const source of item.sources) {
        const p = document.createElement("p");
        p.textContent = source.line + " · " + source.text;
        details.append(p);
        if (item.warning && !demo)
          quoteButton(details, field, source.text);
        const stamp = source.text.match(/^\[(\d+):(\d+)\]/);
        if (audio && stamp) {
          const replay = document.createElement("button");
          replay.textContent = "Play from " + stamp[0];
          replay.onclick = () =>
            playAt(Number(stamp[1]) * 60 + Number(stamp[2]) - 1);
          details.append(replay);
        }
      }
      container.append(details);
    });
  });
  if (!demo) {
    invalidate();
    updateJumps();
  }
  if (!arriving) show("review");
}
on("generate", () => {
  if (!$("source").value.trim()) return message("Enter session text first.");
  $("player")?.pause();
  if (!sample) return startDraft();
  openSample();
});
function openSample(mode) {
  run(
    mode ? "Drafting the sample with Gemini…" : "Opening the sample draft…",
    async () => {
      const result = await send("/process_demo", mode);
      render(result.items, result.lines, result.cues);
      showMustRead(result.cues, result.lines);
      showSummary(result);
    },
  );
}
on("live", () => openSample("live"));
on("manual", () =>
  run("Opening the editor…", async () => {
    $("player").pause();
    const text = $("source").value;
    const found = text.trim() ? await send("/api/cues", { text }) : null;
    render([]);
    showSummary({ items: [] });
    showMustRead(found?.cues, found?.lines);
  }),
);

function playAt(seconds) {
  const player = $("player");
  player.currentTime = Math.max(0, seconds);
  player
    .play()
    .catch(() => message("Use the audio player to check this source."));
}
on("mark", () => {
  if (recorder?.state !== "recording") return;
  const seconds = Math.floor(timeNow());
  const button = document.createElement("button");
  button.textContent =
    "↺ " +
    Math.floor(seconds / 60) +
    ":" +
    String(seconds % 60).padStart(2, "0");
  button.title = "Replay from five seconds before this moment";
  button.onclick = () => playAt(seconds - 5);
  $("bookmarks").append(button);
  $("marked").textContent =
    "Marked " + button.textContent.slice(2) + " for replay";
});
