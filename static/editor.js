"use strict";

// Local-only session state. No client details are sent to browser storage.
let lastSource = "";
if ($("noteModel")) {
  const explain = () => {
    $("modelHelp").textContent =
      $("noteModel").value === "scripted"
        ? "No model runs. Four of its nine sentences are wrong on purpose."
        : $("noteModel").value === "nanbeige-3b"
        ? "May take longer. Check mixed-language passages closely."
        : "Check when changes happened and look for missed details.";
  };
  $("noteModel").addEventListener("change", explain);
  explain();
}
async function checkDevice() {
  $("gpu").checked = false;
  $("gpuChoice").hidden = true;
  try {
    const response = await fetch("/api/acceleration", { cache: "no-store" });
    const { gpu } = await response.json();
    if (!gpu) return;
    $("gpuName").textContent = gpu;
    $("gpuChoice").hidden = false;
  } catch {
    // Device discovery is optional. CPU drafting stays available.
  }
}
const layouts = JSON.parse($("format").dataset.layouts);
function arrangeSections() {
  $("formatHelp").textContent = {
    progress: "A separate heading for each section you fill in.",
    soap: "Subjective, Objective, Assessment and Plan. Switching formats keeps your words.",
    dap: "Data, Assessment and Plan. Switching formats keeps your words.",
  }[$("format").value];
  const groups = [];
  for (const [title, keys] of layouts[$("format").value]) {
    if (title) {
      const heading = document.createElement("h3");
      heading.textContent = title;
      groups.push(heading);
    }
    for (const key of keys) groups.push($(key).closest(".field"));
  }
  $("sections").replaceChildren(...groups);
  updateJumps();
  invalidate();
}
function updateJumps() {
  const options = [new Option("Jump to section…", "")];
  for (const field of document.querySelectorAll("#sections textarea")) {
    const needsReview = field.closest(".field").querySelector(".notice, .cue");
    options.push(
      new Option(
        field.labels[0].textContent + (needsReview ? " · Check source" : ""),
        field.id,
      ),
    );
  }
  $("jump").replaceChildren(...options);
}
$("jump").addEventListener("change", () => {
  const field = $($("jump").value);
  if (!field) return;
  field.focus({ preventScroll: true });
  field.closest(".field").scrollIntoView({ block: "start" });
  $("jump").selectedIndex = 0;
});
on("toFinish", () => {
  $("finish").scrollIntoView({ block: "center" });
  $("reviewed").focus({ preventScroll: true });
});
$("format").addEventListener("change", arrangeSections);
function prepareEditor() {
  lastSource = $("source").value;
  if ($("dictationSettings"))
    $("dictationSettings").append($("speechSettings"));
  arrangeSections();
}
// Allow typing while the model is busy. Late results must never replace a
// manually finished note, even if the stop request races the original POST.
let activeDraft, draftTimer;
function draftState(text, busy) {
  clearInterval(draftTimer);
  $("draftTime").hidden = !busy;
  if (busy) {
    const start = Date.now();
    $("draftTime").textContent = "0 s";
    draftTimer = setInterval(() => {
      $("draftTime").textContent =
        Math.floor((Date.now() - start) / 1000) + " s";
    }, 1000);
  }
  $("draftStatus").hidden = !text;
  $("draftMessage").textContent = text;
  $("stopDraft").hidden = !busy;
  $("toFinish").disabled = busy;
  $("toFinish").textContent = busy ? "Drafting…" : "Go to export ↓";
  $("revise").disabled = $("reviewed").disabled = busy;
  document.querySelectorAll(".dictate").forEach((el) => (el.disabled = busy));
}
function cancelDraft() {
  if (!activeDraft) return;
  const id = activeDraft;
  activeDraft = null;
  draftState(
    "Finishing manually. Any late draft will be ignored. Check any earlier text against the transcript.",
    false,
  );
  send("/api/cancel", { id }).catch(() => {});
}
on("stopDraft", cancelDraft);
async function startDraft() {
  if (pending || activeDraft) return;
  const id = crypto.randomUUID();
  activeDraft = id;
  invalidate();
  // Leave the previous wording available if generation fails.
  if (lastSource !== $("source").value) {
    fields.forEach((field) => $("evidence-" + field.id).replaceChildren());
    renderTranscript([]);
  }
  prepareEditor();
  show("review");
  const label = $("noteModel").selectedOptions[0].textContent;
  const gpu = !$("gpuChoice").hidden && $("gpu").checked;
  draftState(
    "Drafting locally with " +
      label +
      (gpu ? " · GPU" : " · CPU") +
      ". You can type now. Only untouched sections will update. Dictation resumes when drafting ends.",
    true,
  );
  try {
    const result = await send(
      "/api/draft",
      {
        id,
        text: $("source").value,
        model: $("noteModel").value,
        gpu,
      },
      ({ done, total }) => {
        if (activeDraft === id)
          $("draftMessage").textContent =
            "Drafting locally · Read " +
            done +
            " of " +
            total +
            " transcript lines. You can keep typing.";
      },
    );
    if (activeDraft !== id) return;
    render(result.items, result.lines, result.cues, true);
    showMustRead(result.cues, result.lines);
    showSummary(result);
    const needsSpeakers = result.items.some((item) =>
      item.caution?.startsWith("The transcript does not say who"),
    );
    draftState(
      needsSpeakers
        ? "Draft ready. The transcript does not say who spoke. Label the speakers and draft again for better checks. Your edits were kept."
        : "Draft ready. Check all sections. Your edits have been kept.",
      false,
    );
  } catch (error) {
    if (activeDraft !== id) return;
    draftState(
      "Draft unavailable. " +
        error.message +
        " Continue manually or edit the transcript to retry. Any earlier wording is unchanged.",
      false,
    );
    // The lines to read do not depend on the model.
    send("/api/cues", { text: $("source").value })
      .then((found) => showMustRead(found.cues, found.lines))
      .catch(() => {});
  } finally {
    if (activeDraft === id) activeDraft = null;
  }
}
on("quick", () => {
  if (!consent()) return;
  if (audio && !confirm("Discard this audio and open a blank note?")) return;
  discardBackground();
  release();
  $("file").value = "";
  active = true;
  document.querySelector(".reference").hidden = true;
  document.querySelector(".reviewGrid").classList.add("quick");
  document.querySelector("nav").hidden = true;
  document.querySelector("#review h1").textContent = "Quick note";
  $("instructions").textContent =
    "Fill just the sections you need. You can switch formats without losing your words.";
  $("reviewHelp").textContent =
    "Only filled sections are exported. No note model runs here.";
  $("confirmation").textContent =
    "I checked the wording, details and completeness of this note.";
  render([]);
});
on("revise", () => {
  clearQuote();
  draftState("", false);
  $("player").pause();
  $("back").hidden = false;
  $("manual").hidden = true;
  $("sourceHelp").textContent =
    "Draft again to update untouched sections. Your edits, including cleared sections, will stay. Returning without a new draft keeps the note and removes sources if the transcript changed.";
  show("transcript");
});
on("back", () => {
  $("player").pause();
  if ($("source").value !== lastSource) {
    fields.forEach((field) => $("evidence-" + field.id).replaceChildren());
    renderTranscript([]);
    updateJumps();
    invalidate();
    lastSource = $("source").value;
    show("review");
    message(
      "The transcript changed. Check this earlier note against the corrected text. Its previous source links were removed.",
    );
  } else show("review");
});
function keepEdit(container, suggestion, field) {
  const label = document.createElement("p");
  label.className = "small";
  label.textContent = "Your edit was kept.";
  container.append(label);
  if (suggestion && suggestion !== field.value) {
    const details = document.createElement("details");
    const title = document.createElement("summary");
    title.textContent = "Compare with new draft";
    const text = document.createElement("p");
    text.textContent = suggestion;
    const replace = document.createElement("button");
    replace.textContent = "Use new draft instead";
    replace.onclick = () => {
      if (!confirm("Replace your edits in this section with the new draft?"))
        return;
      field.value = suggestion;
      delete field.dataset.edited;
      details.remove();
      label.remove();
      invalidate();
      field.focus();
    };
    details.append(title, text, replace);
    container.append(details);
  }
}
function appendText(field, text) {
  const value = field.value ? field.value + "\n" + text : text;
  if (value.length > field.maxLength) {
    return false;
  }
  field.value = value;
  field.dispatchEvent(new Event("input", { bubbles: true }));
  field.focus();
  field.setSelectionRange(value.length, value.length);
  return true;
}
// Copy from the local transcript directly. Line numbers are CSS labels,
// so a selected quote contains only the actual transcript words.
function clearQuote() {
  $("selectionPanel").hidden = true;
  $("selectionPreview").textContent = "";
}
document.addEventListener("selectionchange", () => {
  if ($("review").hidden) return;
  const selection = window.getSelection();
  if (!selection?.rangeCount || selection.isCollapsed) return;
  const range = selection.getRangeAt(0);
  if (!$("original").contains(range.commonAncestorContainer)) return;
  const words = selection.toString().trim();
  if (!words) return;
  $("selectionPreview").textContent = words;
  $("selectionPanel").hidden = false;
});
on("dismissSelection", clearQuote);
on("quoteSelection", () => {
  const field = $($("quoteTarget").value);
  const words = $("selectionPreview").textContent;
  if (!words || !appendText(field, "“" + words + "”"))
    return message("Choose a shorter quote.");
  clearQuote();
  field.closest(".field").scrollIntoView({ block: "start" });
});
function quoteButton(parent, field, text, label) {
  const button = document.createElement("button");
  button.textContent = label || "Add as quote";
  button.onclick = () => {
    if (!appendText(field, label ? text : "“" + text + "”"))
      return message("Shorten the section before adding this.");
    button.textContent = "Added";
    button.disabled = true;
  };
  parent.append(button);
}

function invalidate() {
  $("reviewed").checked = false;
  $("viewText").disabled = $("export").disabled = true;
  $("plain").value = $("copyStatus").textContent = "";
  $("textPanel").hidden = true;
}
$("review").addEventListener("input", (e) => {
  if (e.target.matches(".note")) e.target.dataset.edited = "true";
  if (e.target.closest(".field, .metadata")) invalidate();
});
$("reviewed").addEventListener("change", () => {
  if (!$("reviewed").checked) invalidate();
  else $("viewText").disabled = $("export").disabled = false;
});
function reviewedRecord() {
  return {
    notes: Object.fromEntries(
      Array.from(document.querySelectorAll("#sections textarea"), (f) => [
        f.id,
        f.value,
      ]),
    ),
    reviewed: $("reviewed").checked,
    format: $("format").value,
    date: $("date").value,
    reference: $("reference").value,
    therapist: $("therapist").value,
  };
}
on("export", () =>
  run("Preparing your Word file…", async () => {
    const file = await send("/api/export", reviewedRecord());
    const link = document.createElement("a");
    link.href = URL.createObjectURL(file);
    link.download = "therapy-note.docx";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    message(
      "Download requested. Check your saved document, then clear this session.",
    );
  }),
);
on("viewText", async () => {
  await run("Formatting reviewed text…", async () => {
    $("plain").value = (await send("/api/text", reviewedRecord())).text;
    $("textPanel").hidden = false;
  });
  if (!$("textPanel").hidden) $("plain").focus();
});
on("copy", async () => {
  const text = $("plain").value;
  if (!$("reviewed").checked || !text) return;
  try {
    await navigator.clipboard.writeText(text);
    $("copyStatus").textContent =
      "Copied. Check the destination before pasting.";
  } catch {
    $("plain").select();
    $("copyStatus").textContent =
      "Text selected. Use your device’s Copy command.";
  }
});

// Dictation has its own short-lived recorder. Review the transcript in the
// dialog first so a recognition error cannot overwrite a clinician's words.
if ($("dictation")) {
  const dialog = $("dictation");
  const status = $("voiceStatus");
  const spoken = $("spoken");
  let current;
  function stopVoice(capture) {
    clearInterval(capture.timer);
    if (capture.recorder?.state === "recording") capture.recorder.stop();
    capture.stream?.getTracks().forEach((track) => track.stop());
  }
  function dismiss() {
    const capture = current;
    current = null;
    if (capture) stopVoice(capture);
    spoken.value = "";
    dialog.close();
  }
  dialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    dismiss();
  });
  window.addEventListener("pagehide", dismiss);
  on("cancelVoice", dismiss);
  on("stopVoice", () => stopVoice(current));
  on("addVoice", () => {
    if (!spoken.value.trim()) {
      status.textContent = "Check the text before adding it.";
      return;
    }
    const field = current.field;
    if (!appendText(field, spoken.value.trim())) {
      status.textContent = "Shorten this text to fit the note section.";
      return;
    }
    dismiss();
    field.focus();
  });

  async function dictate(field, label) {
    if (current || pending || sample || !consent()) return;
    $("player").pause();
    const capture = { field };
    current = capture;
    $("dictationTitle").textContent = label;
    status.textContent = "Waiting for microphone access…";
    spoken.hidden = $("addVoice").hidden = $("stopVoice").hidden = true;
    dialog.showModal();
    try {
      capture.stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });
      if (capture !== current) return stopVoice(capture);
      const mic = new MediaRecorder(capture.stream, {
        audioBitsPerSecond: 64000,
      });
      capture.recorder = mic;
      const parts = [];
      mic.ondataavailable = (event) => parts.push(event.data);
      mic.onerror = () => {
        capture.failed = true;
        stopVoice(capture);
      };
      mic.onstop = async () => {
        stopVoice(capture);
        if (capture !== current) return;
        $("stopVoice").hidden = true;
        if (capture.failed) {
          status.textContent = "Recording interrupted. Cancel to try again.";
          return;
        }
        status.textContent = "Microphone off. Transcribing on this computer…";
        try {
          const result = await send(
            "/api/transcribe",
            new Blob(parts, { type: mic.mimeType }),
          );
          if (capture !== current) return;
          spoken.value = result.text
            .replace(/^\[\d+:\d+\]\s*/gm, "")
            .replaceAll("\n", " ")
            .trim();
          status.textContent =
            "Check the text. It will go after anything already in this section.";
          $("addVoice").hidden = spoken.hidden = false;
          spoken.focus();
        } catch (error) {
          if (capture === current) status.textContent = error.message;
        }
      };
      mic.start();
      const start = performance.now();
      status.textContent = "Recording on this computer";
      $("stopVoice").hidden = false;
      $("stopVoice").focus();
      capture.timer = setInterval(() => {
        const remaining = 90 - Math.floor((performance.now() - start) / 1000);
        if (remaining <= 0) return stopVoice(capture);
        $("stopVoice").textContent =
          "Stop dictation · " + remaining + " s left";
      }, 1000);
      $("stopVoice").textContent = "Stop dictation";
    } catch {
      stopVoice(capture);
      if (current === capture)
        status.textContent =
          "Microphone unavailable. Check permissions or type this section.";
    }
  }
  document.querySelectorAll("#sections textarea").forEach((field) => {
    const label = field.labels[0];
    const button = document.createElement("button");
    button.className = "dictate";
    button.textContent = "Dictate";
    button.setAttribute("aria-label", "Dictate " + label.textContent);
    button.onclick = () => dictate(field, label.textContent);
    const row = document.createElement("div");
    row.className = "row fieldHeading";
    label.before(row);
    row.append(label, button);
  });
}
