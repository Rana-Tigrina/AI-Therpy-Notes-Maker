"""One reviewed record supplies both the Word document and plain text."""

from datetime import UTC, date, datetime
from io import BytesIO

from docx import Document
from docx.shared import Inches, Pt, RGBColor

from config.config import WorkflowError

from .summarizer import CONTROL, SECTIONS

# Only SECTIONS may be generated. Observations and assessment are clinician-only.
FIELDS = {
    "observations": "Therapist observations",
    **SECTIONS,
    "assessment": "Therapist assessment",
}
LAYOUTS = {
    "progress": [("", list(FIELDS))],
    "dap": [
        (
            "Data",
            [
                "concerns",
                "progress",
                "observations",
                "interventions",
                "response",
                "safety",
            ],
        ),
        ("Assessment", ["assessment"]),
        ("Plan", ["plan"]),
    ],
    "soap": [
        ("Subjective", ["concerns", "progress", "response", "safety"]),
        ("Objective", ["observations", "interventions"]),
        ("Assessment", ["assessment"]),
        ("Plan", ["plan"]),
    ],
}
TITLES = {
    "progress": "Therapy progress note",
    "dap": "DAP progress note",
    "soap": "SOAP progress note",
}


def field(value, limit):
    if not isinstance(value, str) or len(value) > limit or CONTROL.search(value):
        raise WorkflowError("Check the length and characters in your note.", 400)
    return value.strip()


def reviewed_record(payload):
    if payload.get("reviewed") is not True:
        raise WorkflowError("Review and confirm the note before export.", 400)
    layout = payload.get("format", "progress")
    if not isinstance(layout, str) or layout not in LAYOUTS:
        raise WorkflowError("Choose a valid note format.", 400)
    notes = payload.get("notes")
    if not isinstance(notes, dict) or set(notes) - FIELDS.keys():
        raise WorkflowError("Invalid note sections.", 400)
    notes = {k: field(v, 15000) for k, v in notes.items()}
    if not any(notes.values()):
        raise WorkflowError("Add at least one note before export.", 400)
    metadata = []
    for key, label in [
        ("date", "Session date"),
        ("reference", "Client reference"),
        ("therapist", "Therapist"),
    ]:
        value = field(payload.get(key, ""), 80)
        if not value:
            continue
        if key == "date":
            try:
                date.fromisoformat(value)
            except ValueError as error:
                raise WorkflowError("Check the session date.", 400) from error
        metadata.append((label, value))
    sections = []
    for group, keys in LAYOUTS[layout]:
        populated = [(FIELDS[key], notes[key]) for key in keys if notes.get(key)]
        if not populated:
            continue
        if not group:
            sections.extend(populated)
        elif len(keys) == 1:
            sections.append((group, populated[0][1]))
        else:
            sections.append(
                (group, "\n".join(f"{title} — {value}" for title, value in populated))
            )
    return TITLES[layout], metadata, sections


def plain_text(payload):
    title, metadata, sections = reviewed_record(payload)
    header = "\n".join([title] + [f"{k}  {v}" for k, v in metadata])
    return "\n\n".join([header] + [f"{k}\n{v}" for k, v in sections])


def document(payload):
    title, metadata, sections = reviewed_record(payload)
    doc = Document()
    doc.core_properties.author = ""
    doc.core_properties.comments = ""
    # The library's template is dated 2013. A record needs its real date.
    now = datetime.now(UTC).replace(tzinfo=None)
    doc.core_properties.created = doc.core_properties.modified = now
    doc.core_properties.title = title
    doc.sections[0].top_margin = Inches(0.8)
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(title, 0)
    for label, value in metadata:
        p = doc.add_paragraph()
        p.add_run(label + "  ").bold = True
        p.add_run(value)
    for label, value in sections:
        p = doc.add_heading(level=2)
        p.add_run(label).font.color.rgb = RGBColor.from_string("19564C")
        doc.add_paragraph(value)
    footer = doc.sections[0].footer.paragraphs[0]
    footer.text = "Confidential   /   Reviewed by therapist"
    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
