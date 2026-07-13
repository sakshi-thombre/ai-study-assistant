import streamlit as st
import google.generativeai as genai
from dotenv import load_dotenv
import os
from PyPDF2 import PdfReader

load_dotenv()

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

model = genai.GenerativeModel("models/gemini-2.5-flash")

st.title("AI Study Assistant")

notes = ""

uploaded_file = st.file_uploader("Upload your PDF", type="pdf")

if uploaded_file:

    pdf_reader = PdfReader(uploaded_file)

    for page in pdf_reader.pages:
        notes += page.extract_text()

else:
    notes = st.text_area("Paste your notes here")

if st.button("Summarize"):

    prompt = f"""
    Summarize these notes in simple bullet points:

    {notes}
    """
    with st.spinner("Generating summary..."):
        response = model.generate_content(prompt)

    st.subheader("Summary")
    st.write(response.text)