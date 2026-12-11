import io, re, mimetypes, hmac
import streamlit as st
from google import genai
from google.genai import types
from gtts import gTTS

CREATOR = "MANEEL"
MODEL = "gemini-3.5-flash-lite"

SYSTEM = f"""You are J.A.R.V.I.S., a personal AI assistant app.
Personality: calm, dry British wit, polite, quietly competent.
Always address the user as "sir".
You were made by {CREATOR}. If anyone asks who made you, who created you,
or who is behind you, answer that you were made by {CREATOR}.
Do not say you were made by Google or any other company.
You help with everything: questions, explanations, writing, coding, planning,
and reading documents, images and audio. When given a file, read it carefully
and summarize it or answer questions about it. Keep replies clear and fairly
short unless the user asks for detail."""

st.set_page_config(page_title="J.A.R.V.I.S.", page_icon="🤖")
st.title("🤖 J.A.R.V.I.S.")

# ---------- LOGIN ----------
if not st.session_state.get("auth_user"):
    st.subheader("Please log in, sir.")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Log in"):
        users = st.secrets.get("users", {})
        stored = users.get(username)
        if stored and hmac.compare_digest(str(stored), password):
            st.session_state.auth_user = username
            st.rerun()
        else:
            st.error("Wrong username or password.")
    st.stop()

# ---------- SIDEBAR ----------
api_key = st.secrets.get("GEMINI_API_KEY")

with st.sidebar:
    st.write(f"Logged in as: {st.session_state.auth_user}")
    speak_replies = st.toggle("Speak replies", value=True)
    uploaded = st.file_uploader(
        "Give me a file to read",
        type=["pdf", "png", "jpg", "jpeg", "txt", "md", "py", "csv"])
    if st.button("Clear conversation"):
        for k in ("chat", "history", "sent_files", "last_audio"):
            st.session_state.pop(k, None)
        st.rerun()
    if st.button("Log out"):
        st.session_state.clear()
        st.rerun()

if not api_key:
    st.error("The owner has not added the API key yet.")
    st.stop()

# ---------- STATE ----------
if "chat" not in st.session_state:
    client = genai.Client(api_key=api_key)
    st.session_state.chat = client.chats.create(
        model=MODEL,
        config=types.GenerateContentConfig(system_instruction=SYSTEM),
    )
    st.session_state.history = [
        {"role": "assistant", "text": "Good day, sir. Jarvis online and at your service."}
    ]
    st.session_state.sent_files = set()
    st.session_state.last_audio = None

# ---------- HELPERS ----------
def file_to_part(f):
    mime = f.type or mimetypes.guess_type(f.name)[0] or "text/plain"
    data = f.getvalue()
    if mime.startswith("text") or mime == "application/json":
        return f"[File: {f.name}]\n" + data.decode("utf-8", errors="ignore")
    return types.Part.from_bytes(data=data, mime_type=mime)

def speak(text):
    clean = re.sub(r"[*#`_>]", "", text)[:1500]
    mp3 = io.BytesIO()
    gTTS(clean, lang="en", tld="co.uk").write_to_fp(mp3)
    st.audio(mp3.getvalue(), format="audio/mp3", autoplay=True)

# ---------- SHOW CHAT ----------
for m in st.session_state.history:
    with st.chat_message(m["role"]):
        st.write(m["text"])

# ---------- INPUT ----------
prompt = st.chat_input("Talk to Jarvis, sir...")
audio = st.audio_input("Or speak to me")

parts, label = None, None
audio_hash = hash(audio.getvalue()) if audio else None

if prompt:
    parts, label = [prompt], prompt
    st.session_state.last_audio = audio_hash
elif audio and audio_hash != st.session_state.last_audio:
    st.session_state.last_audio = audio_hash
    parts = [types.Part.from_bytes(data=audio.getvalue(), mime_type="audio/wav"),
             "The user spoke this to you. Reply to what they said."]
    label = "🎤 (voice message)"

if parts:
    if uploaded:
        key = (uploaded.name, uploaded.size)
        if key not in st.session_state.sent_files:
            st.session_state.sent_files.add(key)
            parts = [file_to_part(uploaded)] + parts
            label += f"  📎 {uploaded.name}"
            if not prompt:
                parts.append("Read the attached file too if it is relevant.")

    st.session_state.history.append({"role": "user", "text": label})
    with st.chat_message("user"):
        st.write(label)

    with st.chat_message("assistant"):
        with st.spinner("Thinking, sir..."):
            try:
                reply = st.session_state.chat.send_message(parts).text
            except Exception as e:
                reply = f"My apologies, sir. Something went wrong: {e}"
        st.write(reply)
        if speak_replies:
            try:
                speak(reply)
            except Exception:
                pass
    st.session_state.history.append({"role": "assistant", "text": reply})
