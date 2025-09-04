# pages/2_Update_RAG.py
import streamlit as st
import requests

API_URL = "http://localhost:8000/api/upload/"  # Django backend ingestion endpoint

st.set_page_config(page_title="Update Legal Knowledge Base", layout="wide")

st.title("📚 Update Legal Knowledge Base")

st.markdown("Upload **legal documents** to update the RAG knowledge base.")

uploaded_file = st.file_uploader("Upload PDF or TXT document", type=["pdf", "txt"])

if uploaded_file is not None:
    if st.button("Upload to RAG"):
        try:
            files = {"file": (uploaded_file.name, uploaded_file, uploaded_file.type)}
            response = requests.post(API_URL, files=files)

            if response.status_code == 200:
                st.success("✅ Document successfully ingested into RAG!")
            else:
                st.error(f"Backend error: {response.status_code} → {response.text}")
        except Exception as e:
            st.error(f"Upload failed: {e}")
