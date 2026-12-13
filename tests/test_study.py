import io
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from google.genai.errors import ClientError
from PyPDF2 import PdfWriter
from PyPDF2.generic import DecodedStreamObject, DictionaryObject, NameObject
from streamlit.testing.v1 import AppTest

from study import MAX_SOURCE_CHARS, StudyError, export_sheet, generate_sheet, read_pdf, sample_sheet

APP = Path(__file__).resolve().parents[1] / "app.py"


def pdf_bytes(notes="", password=None):
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    page = writer.pages[0]
    if notes:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 5 20 Td ({notes}) Tj ET".encode())
        page[NameObject("/Contents")] = stream
    if password:
        writer.encrypt(password)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


class StudyTests(TestCase):
    def test_extract_readable_pdf(self):
        self.assertEqual(read_pdf(pdf_bytes("A test note")), ("A test note", 1))

    def test_reject_invalid_empty_and_locked_pdfs(self):
        cases = [
            (b"wrong file type", "does not look like a PDF"),
            (b"%PDF-1.4\ntruncated", "could not be read"),
            (pdf_bytes(), "No readable text"),
            (pdf_bytes(password="locked"), "password protected"),
        ]
        for data, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(StudyError, message):
                read_pdf(data)

    @patch("study.genai.Client")
    def test_generation_checks_input_and_key_before_connecting(self, client):
        for source, key, message in [
            ("  ", "test-key", "Add some notes"),
            ("a" * (MAX_SOURCE_CHARS + 1), "test-key", "exceeds"),
            ("Some notes", "", "not configured"),
        ]:
            with self.subTest(message=message), self.assertRaisesRegex(StudyError, message):
                generate_sheet(source, "Quick recap", key, "test-model")
        client.assert_not_called()

    @patch("study.genai.Client")
    def test_valid_sheet_and_safe_provider_errors(self, client):
        request = client.return_value.__enter__.return_value.models.generate_content
        sheet = sample_sheet("Quick recap")
        request.return_value.text = sheet.model_dump_json()
        self.assertEqual(generate_sheet("Some notes", "Quick recap", "test-key", "test-model"), sheet)
        self.assertEqual(request.call_args.kwargs["contents"], "Some notes")
        self.assertIn("Practice questions", export_sheet(sheet))

        request.return_value.text = '{"sections":[],"practice":[]}'
        with self.assertRaisesRegex(StudyError, "empty study sheet"):
            generate_sheet("Some notes", "Quick recap", "test-key", "test-model")

        request.side_effect = ClientError(429, {"error": {"message": "provider details", "status": "RESOURCE_EXHAUSTED"}})
        with self.assertRaisesRegex(StudyError, "usage limit"):
            generate_sheet("Some notes", "Quick recap", "test-key", "test-model")


class WorkspaceTests(TestCase):
    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"})
    @patch("study.generate_sheet")
    @patch("streamlit.file_uploader")
    def test_valid_pdf_reaches_generation(self, uploader, generate):
        uploader.return_value = SimpleNamespace(name="test.pdf", getvalue=lambda: pdf_bytes("PDF source"))
        generate.return_value = sample_sheet("Quick recap")
        app = AppTest.from_file(str(APP)).run()
        app.get("button_group")[0].set_value("Upload PDF").run()
        self.assertTrue(any("test.pdf · 1 page" in caption.value for caption in app.caption))
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(generate.call_args.args[0], "PDF source")
        self.assertEqual(len(app.expander), 2)

    @patch("study.genai.Client")
    def test_sample_formats_require_no_gemini_call(self, client):
        app = AppTest.from_file(str(APP)).run()
        next(button for button in app.button if button.label == "Try sample notes").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.expander), 3)
        app.radio[0].set_value("Exam notes").run()
        self.assertTrue(any("Exam notes · Sample preview" in caption.value for caption in app.caption))
        self.assertFalse(app.exception)
        client.assert_not_called()

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"})
    @patch("study.generate_sheet")
    def test_pasted_notes_persist_without_duplicate_generation(self, generate):
        generate.return_value = sample_sheet("Quick recap")
        app = AppTest.from_file(str(APP)).run()
        app.text_area[0].set_value("Technical notes and x = 1").run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.expander), 2)
        app.run()
        self.assertEqual(len(app.expander), 2)
        self.assertTrue(app.button[0].disabled)
        generate.assert_called_once()
        app.text_area[0].set_value("Different notes").run()
        self.assertEqual(len(app.expander), 0)
        self.assertFalse(app.button[0].disabled)
