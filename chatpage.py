import streamlit as st
import requests
import uuid
import fitz  # PyMuPDF to extract text from PDF

API_URL = "https://web-production-fc794.up.railway.app/api/ask/"  # Django backend endpoint

# --- Helper function to extract text from uploaded PDF ---
def extract_text_from_pdf(file):
    text = ""
    doc = fitz.open(stream=file.read(), filetype="pdf")
    for page in doc:
        text += page.get_text("text") + "\n"
    return text


# --- App config & light CSS polish ---
st.set_page_config(page_title="Legal Advisor Bot", page_icon="⚖️", layout="wide")
st.markdown(
    """
    <style>
    /* Page spacing */
    .block-container {padding-top: 1.2rem;}
    /* Center main chat area */
    .chat-main {max-width: 900px; margin: 0 auto;}
    /* Chat message readability */
    .stChatMessage .stMarkdown {font-size: 1rem; line-height: 1.6;}
    /* Sidebar tone (dark) */
    section[data-testid="stSidebar"] {background: #0f172a; border-right: 1px solid #1f2937;}
    /* Compact expander header */
    .streamlit-expanderHeader {font-size: 0.95rem;}
    /* Scrollable conversation list */
    .conv-list {max-height: 50vh; overflow-y: auto; margin-top: .25rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Conversation state helpers ---
def _ensure_state():
    if "conversations" not in st.session_state:
        st.session_state.conversations = {}
    if "conversation_order" not in st.session_state:
        st.session_state.conversation_order = []
    if "active_conversation_id" not in st.session_state:
        st.session_state.active_conversation_id = None
    if "jurisdiction" not in st.session_state:
        st.session_state.jurisdiction = "IN"
    if "pending_pdf_text" not in st.session_state:
        st.session_state.pending_pdf_text = None


def create_new_conversation(title: str = "New chat") -> str:
    conversation_id = str(uuid.uuid4())
    st.session_state.conversations[conversation_id] = {
        "title": title,
        "messages": [],
    }
    st.session_state.conversation_order.insert(0, conversation_id)
    st.session_state.active_conversation_id = conversation_id
    return conversation_id


def get_active_conversation():
    active_id = st.session_state.active_conversation_id
    if not active_id or active_id not in st.session_state.conversations:
        active_id = create_new_conversation()
    return active_id, st.session_state.conversations[active_id]


_ensure_state()


# --- Sidebar: conversations & settings ---
with st.sidebar:
    st.title("💬 Conversations")
    if st.button("➕ New chat", use_container_width=True):
        create_new_conversation()

    # Conversation selection as buttons
    if st.session_state.conversation_order:
        st.markdown('<div class="conv-list">', unsafe_allow_html=True)
        for cid in st.session_state.conversation_order:
            title = st.session_state.conversations[cid]["title"] or "New chat"
            is_active = cid == st.session_state.active_conversation_id
            if st.button(title[:42] or "New chat", key=f"conv_{cid}", use_container_width=True, type="primary" if is_active else "secondary"):
                st.session_state.active_conversation_id = cid
        st.markdown('</div>', unsafe_allow_html=True)
    else:
        st.caption("No conversations yet. Start a new chat!")

    st.divider()
    st.subheader("Settings")
    st.session_state.jurisdiction = st.selectbox(
        "Jurisdiction",
        options=["IN", "US", "UK", "EU"],
        index=["IN", "US", "UK", "EU"].index(st.session_state.jurisdiction)
        if st.session_state.jurisdiction in ["IN", "US", "UK", "EU"]
        else 0,
        help="Used by the backend to tailor responses.",
    )

    with st.expander("Attach PDF to next message (optional)"):
        uploaded_file = st.file_uploader(
            "Upload a PDF",
            type=["pdf"],
            key="pdf_uploader_sidebar",
        )
        if uploaded_file is not None:
            try:
                st.session_state.pending_pdf_text = extract_text_from_pdf(uploaded_file)
                st.success("PDF processed ✔️. It will be sent with your next message.")
            except Exception as e:
                st.error(f"Failed to process PDF: {e}")
                st.session_state.pending_pdf_text = None
        if st.session_state.pending_pdf_text:
            if st.button("Clear attachment", use_container_width=True):
                st.session_state.pending_pdf_text = None


# --- Main area: Title and current conversation ---
active_id, active_conv = get_active_conversation()

# Centered main content
_, main_col, _ = st.columns([0.15, 0.7, 0.15])
with main_col:
    st.markdown('<div class="chat-main">', unsafe_allow_html=True)
    st.title("⚖️ Legal Advisor Bot")

    # Render existing messages in ChatGPT-like view
    for message in active_conv["messages"]:
        role = message.get("role", "assistant")
        content = message.get("content", "")
        citations = message.get("citations", [])
        with st.chat_message("user" if role == "user" else "assistant", avatar="🧑‍⚖️" if role == "user" else "🤖"):
            st.markdown(content)
            if role != "user" and citations:
                with st.expander("View citations"):
                    st.json(citations)

    # Empty state with suggestions
    if len(active_conv["messages"]) == 0:
        st.markdown("\n")
        st.caption("Welcome! Ask a legal question to get started, or try one of these:")
        suggestions = [
            "What are the steps to register a private limited company in IN?",
            "What is the process for filing an FIR?",
            "Explain the doctrine of consideration in simple terms.",
            "Summarize the key points in the attached PDF.",
        ]
        c1, c2 = st.columns(2)
        if c1.button(suggestions[0], use_container_width=True):
            st.session_state["suggested_prompt"] = suggestions[0]
        if c2.button(suggestions[1], use_container_width=True):
            st.session_state["suggested_prompt"] = suggestions[1]
        if c1.button(suggestions[2], use_container_width=True):
            st.session_state["suggested_prompt"] = suggestions[2]
        if c2.button(suggestions[3], use_container_width=True):
            st.session_state["suggested_prompt"] = suggestions[3]

    # Determine prompt (chat input or clicked suggestion)
    suggested = st.session_state.pop("suggested_prompt", None) if "suggested_prompt" in st.session_state else None
    prompt = suggested if suggested else st.chat_input("Ask a legal question…")
    if prompt is not None and str(prompt).strip():
        # Add user's message to conversation
        active_conv["messages"].append({"role": "user", "content": prompt})
        if not active_conv["title"] or active_conv["title"] == "New chat":
            active_conv["title"] = str(prompt)[:48]

        payload = {
            "question": prompt,
            "jurisdiction": st.session_state.jurisdiction,
            "extra_context": st.session_state.get("pending_pdf_text"),
        }

        try:
            with st.chat_message("assistant", avatar="🤖"):
                with st.spinner("Thinking…"):
                    response = requests.post(API_URL, json=payload)
                    if response.status_code == 200:
                        data = response.json()
                        answer = data.get("answer", "No answer received.")
                        citations = data.get("citations", [])
                        st.markdown(answer)
                        if citations:
                            with st.expander("View citations"):
                                st.json(citations)
                        # Persist assistant message
                        active_conv["messages"].append(
                            {"role": "assistant", "content": answer, "citations": citations}
                        )
                    else:
                        st.error(f"Backend error: {response.status_code}")
                        active_conv["messages"].append(
                            {
                                "role": "assistant",
                                "content": f"Backend error: {response.status_code}",
                            }
                        )
        except Exception as e:
            st.error(f"Request failed: {e}")
            active_conv["messages"].append(
                {"role": "assistant", "content": f"Request failed: {e}"}
            )
        finally:
            # Clear the pending attachment after sending
            st.session_state.pending_pdf_text = None

    st.markdown('</div>', unsafe_allow_html=True)

