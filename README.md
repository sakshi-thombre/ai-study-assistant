# AI Study Assistant

Upload a text-based PDF or paste class notes. The Streamlit app uses Gemini to produce a quick recap or a structured exam revision sheet, with practice questions and revealable answers. You can download the study sheet as plain text.

## Run locally

Use Python 3.11 or newer.

```bash
git clone https://github.com/sakshi-thombre/ai-study-assistant.git
cd ai-study-assistant
python -m venv .venv
```

Activate the environment with `source .venv/bin/activate` on macOS or Linux, or `.venv\Scripts\Activate.ps1` in Windows PowerShell. Then run:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Choose **Sample notes** to try both formats, the practice questions, and the download without a key. The sample results are prepared in advance.

## Enable Gemini for your own notes

Copy `.env.example` to `.env` and set `GEMINI_API_KEY` before launching the app. The default model is `gemini-3.5-flash-lite`. Set `GEMINI_MODEL` if your Google AI project uses another compatible model. On a hosted deployment, configure both values through the host's server-side environment or secrets settings. Streamlit Community Cloud accepts a top-level `GEMINI_API_KEY` in its app secrets.

Use `app.py` as the Streamlit entry point. Start by testing both input paths with non-sensitive study material. The app sends extracted or pasted text to Google when you click **Generate study sheet**. Gemini usage is charged or counted against the configured project's limits. The app does not write uploaded files or summaries to disk.

## Input limits

PDFs must contain a readable text layer, be no larger than 12 MB, and have at most 120 pages. Each request accepts at most 60,000 characters. If a PDF contains only scanned images, use an OCR-enabled copy or paste the text. Complex layouts such as columns may extract in an unexpected order. Use the original source to check important details in AI-generated summaries.

## Tests

```bash
python -m unittest discover -s tests
```

Tests exercise input validation and Streamlit's sample and custom-note flows. Gemini responses are mocked.
