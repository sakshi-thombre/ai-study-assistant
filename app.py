import hashlib
import os
import re
from html import escape
from pathlib import Path

from dotenv import load_dotenv
import streamlit as st

from study import (
    DEFAULT_MODEL,
    MAX_FILE_MB,
    MAX_PDF_PAGES,
    MAX_SOURCE_CHARS,
    SAMPLE_NOTES,
    SAMPLE_TITLE,
    STYLES,
    StudyError,
    export_sheet,
    generate_sheet,
    read_pdf,
    sample_sheet,
)

load_dotenv()
st.set_page_config(page_title="AI Study Assistant", page_icon="📚", layout="wide")


def remember_notes():
    st.session_state.notes_draft = st.session_state.pasted_notes


def use_sample():
    st.session_state.study_source = "Sample notes"


def inspect_upload(upload):
    data = upload.getvalue()
    digest = hashlib.sha256(data).hexdigest()
    parsed = st.session_state.get("parsed_pdf")
    if parsed is None or parsed[0] != digest:
        try:
            notes, pages = read_pdf(data)
            parsed = (digest, notes, pages, None)
        except StudyError as error:
            parsed = (digest, "", 0, str(error))
        st.session_state.parsed_pdf = parsed
    return parsed[1:]


def render_sheet(sheet, style, label, is_sample):
    st.subheader("Study sheet", anchor=False)
    st.caption(f"{style} · {label}")
    sections = []
    for section in sheet.sections:
        points = "".join(f"<li>{escape(point)}</li>" for point in section.points)
        sections.append(
            f'<section class="study-section"><h3>{escape(section.heading)}</h3><ul>{points}</ul></section>'
        )
    st.html("".join(sections))

    if sheet.practice:
        st.markdown("### Practice questions")
        for number, item in enumerate(sheet.practice, start=1):
            question = re.sub(r"([\[\]*_`~\\!])", r"\\\1", item.question.strip())
            with st.expander(f"{number}. {question}"):
                st.html(f'<p class="practice-answer">{escape(item.answer.strip())}</p>')

    st.download_button(
        "Download study sheet",
        export_sheet(sheet),
        file_name="study-sheet.txt",
        mime="text/plain",
        icon=":material/download:",
        on_click="ignore",
    )
    if not is_sample:
        st.caption("AI summaries can miss details. Use the original material to check important points.")


def main():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL

    st.html(Path(__file__).with_name("style.css"))
    st.html(
        """<header class="study-hero">
            <h1>AI Study Assistant<span>.</span></h1>
            <p>Turn class notes into a study sheet you can revise from.</p>
        </header>"""
    )
    source_column, results_column = st.columns([0.94, 1.06], gap="medium")
    with source_column, st.container(border=True, key="source_panel"):
        st.subheader("Study material", anchor=False)
        mode = st.segmented_control(
            "Input source", ["Paste notes", "Upload PDF", "Sample notes"],
            default="Paste notes", key="study_source", label_visibility="collapsed",
        ) or "Paste notes"
        notes = ""
        source_label = mode
        is_sample = mode == "Sample notes"
        if mode == "Upload PDF":
            st.caption(f"Text-based PDFs · up to {MAX_FILE_MB} MB and {MAX_PDF_PAGES} pages")
            upload = st.file_uploader("Upload a PDF", type="pdf", label_visibility="collapsed")
            if upload is not None:
                notes, pages, error = inspect_upload(upload)
                if error:
                    st.error(error)
                else:
                    source_label = upload.name
                    st.caption(f"{upload.name} · {pages} {'page' if pages == 1 else 'pages'}")
            else:
                st.session_state.pop("parsed_pdf", None)
        elif is_sample:
            st.markdown(f"**{SAMPLE_TITLE}**")
            with st.expander("Read the sample notes"):
                st.markdown(SAMPLE_NOTES)
            st.caption("This example uses a prepared study sheet. It works without an API key.")
        else:
            notes = st.text_area(
                "Paste your notes",
                value=st.session_state.get("notes_draft", ""),
                key="pasted_notes",
                on_change=remember_notes,
                placeholder="Paste lecture notes, a textbook excerpt, or a topic you’re revising.",
                height=178,
                max_chars=MAX_SOURCE_CHARS,
                label_visibility="collapsed",
            )
            source_label = "Pasted notes"

        style = st.radio("Study format", STYLES, horizontal=True)
        st.caption({
            "Quick recap": "The essentials in a few bullets.",
            "Exam notes": "Organized notes with key terms and examples when the source includes them.",
        }[style])
        request = (source_label, style, hashlib.sha256(notes.strip().encode()).hexdigest())
        previous = st.session_state.get("study_result")
        sheet = sample_sheet(style) if is_sample else None
        submit = False
        if not is_sample:
            if previous and previous[0] == request:
                sheet = previous[1]
            submit = st.button(
                "Generate study sheet", type="primary", icon=":material/auto_awesome:",
                width="stretch", disabled=not notes.strip() or sheet is not None,
            )
            st.caption(
                "Notes are sent to Google Gemini when you generate a study sheet."
                if api_key else
                "Gemini isn’t configured. You can still explore the sample notes."
            )
            st.button("Try sample notes", on_click=use_sample, icon=":material/menu_book:")

    with results_column, st.container(border=True, key="results_panel"):
        if submit:
            with st.spinner("Preparing your study sheet…"):
                try:
                    sheet = generate_sheet(notes, style, api_key, model)
                except StudyError as error:
                    st.error(str(error))
                else:
                    st.session_state.study_result = (request, sheet)
                    st.rerun()

        if sheet is not None:
            render_sheet(sheet, style, "Sample preview" if is_sample else source_label, is_sample)
        else:
            st.subheader("Study sheet", anchor=False)
            st.html(
                """<div class="study-empty">
                    <span class="empty-icon" aria-hidden="true">≡</span>
                    <h3>Your study sheet goes here</h3>
                    <p>Paste notes or upload a PDF to get a summary and practice questions.</p>
                </div>"""
            )


if __name__ == "__main__":
    main()
