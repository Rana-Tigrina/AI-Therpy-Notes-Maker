"""Create a document in memory from the reviewed fields only."""

from datetime import date
from io import BytesIO

from docx import Document
from docx.shared import Inches, Pt, RGBColor

from config.config import WorkflowError

from .summarizer import CONTROL, SECTIONS


def field(value, limit):
    if not isinstance(value, str) or len(value) > limit or CONTROL.search(value):
        raise WorkflowError("Check the length and characters in your note.", 400)
    return value.strip()


def document(payload):
    if payload.get("reviewed") is not True:
        raise WorkflowError("Review and confirm the note before export.", 400)
    notes = payload.get("notes")
    sections = {"observations": "Therapist observations", **SECTIONS}
    if not isinstance(notes, dict) or set(notes) - sections.keys():
        raise WorkflowError("Invalid note sections.", 400)
    notes = {k: field(v, 15000) for k, v in notes.items()}
    if not any(notes.values()):
        raise WorkflowError("Add at least one note before export.", 400)
    doc = Document()
    doc.core_properties.author = ""
    doc.core_properties.comments = ""
    doc.sections[0].top_margin = Inches(0.8)
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading("Therapy progress note", 0)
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
        p = doc.add_paragraph()
        p.add_run(label + "  ").bold = True
        p.add_run(value)
    for key, title in sections.items():
        if notes.get(key):
            p = doc.add_heading(level=2)
            p.add_run(title).font.color.rgb = RGBColor.from_string("19564C")
            doc.add_paragraph(notes[key])
    doc.sections[0].footer.paragraphs[
        0
    ].text = "Confidential   /   Reviewed by therapist"
    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
