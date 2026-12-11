import io, re, mimetypes, hmac, os, base64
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

# ---------- LOOK AND FEEL ----------
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;600&display=swap');
.stApp{background:radial-gradient(ellipse at 50% 15%, #2a0505 0%, #0a0203 55%, #000 100%);}
header[data-testid="stHeader"]{background:transparent;}
[data-testid="stBottom"] > div{background:transparent;}
section[data-testid="stSidebar"]{background:#0c0405;border-right:1px solid #5a0f0f;}
.hud{max-width:420px;margin:0 auto 18px auto;padding:14px;border:1px solid #5a0f0f;
border-radius:6px;box-shadow:0 0 30px rgba(255,40,20,.15) inset;text-align:center;
font-family:'Orbitron',sans-serif;}
.hud-title{color:#ff3b2a;font-size:11px;letter-spacing:3px;text-align:left;}
.hud img{width:70%;mix-blend-mode:lighten;}
.hud-status{color:#ff6a55;letter-spacing:6px;font-size:13px;margin:6px 0 10px 0;}
.wave{display:flex;gap:3px;height:40px;align-items:center;justify-content:center;}
.wave span{width:3px;height:6px;background:#ff3b2a;opacity:.45;}
.wave.on span{opacity:1;animation:bar 1s ease-in-out infinite;}
@keyframes bar{0%,100%{height:5px}50%{height:34px}}
[data-testid="stChatMessage"]{background:rgba(40,8,8,.45);border:1px solid #4a0e0e;border-radius:6px;}
.stButton>button{background:transparent;color:#ff3b2a;border:1px solid #ff3b2a;
letter-spacing:2px;font-family:'Orbitron',sans-serif;}
.stButton>button:hover{background:#ff3b2a;color:#000;border:1px solid #ff3b2a;}
"""
st.markdown("<style>" + CSS + "</style>", unsafe_allow_html=True)

FACE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 340">
<defs>
<linearGradient id="m" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#eeeef2"/><stop offset="0.5" stop-color="#8a8a92"/>
<stop offset="1" stop-color="#26262c"/></linearGradient>
<filter id="g" x="-50%" y="-50%" width="200%" height="200%">
<feGaussianBlur stdDeviation="4" result="b"/>
<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<path d="M150 20 C230 20 260 100 250 190 C245 250 200 320 150 325 C100 320 55 250 50 190 C40 100 70 20 150 20Z"
fill="url(#m)" stroke="#555" stroke-width="2"/>
<path d="M150 28 L150 150" stroke="#ff2a1a" stroke-width="8" filter="url(#g)"/>
<polygon points="82,172 132,184 126,206 90,198" fill="#ff3b2a" filter="url(#g)"/>
<polygon points="218,172 168,184 174,206 210,198" fill="#ff3b2a" filter="url(#g)"/>
<path d="M105 262 L195 262 L185 305 L115 305Z" fill="#1a1a1e" stroke="#ff2a1a" stroke-width="2"/>
<path d="M118 280 L182 280" stroke="#ff2a1a" stroke-width="2"/>
</svg>"""

def face_src():
    if os.path.exists("face.png"):
        with open("face.png", "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode()
    return "data:image/svg+xml;base64," + base64.b64encode(FACE_SVG.encode()).decode()

def render_header(status):
    on = "on" if status in ("SPEAKING", "THINKING") else ""
    bars = "".join(
        f'<span style="animation-delay:-{(i * 37 % 100) / 100:.2f}s"></span>'
        for i in range(48))
    return (
        '<div class="hud">'
        '<div class="hud-title">J.A.R.V.I.S. // NEURAL INTERFACE</div>'
        f'<img src="{face_src()}">'
        f'<div class="hud-status">— {status} —</div>'
        f'<div class="wave {on}">{bars}</div>'
        '</div>'
    )

# ---------- HEADER + LOGIN ----------
logged_in = bool(st.session_state.get("auth_user"))
header = st.empty()
header.markdown(render_header("ONLINE" if logged_in else "LOCKED"),
                unsafe_allow_html=True)

if not logged_in:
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
    st.session_state.client = genai.Client(api_key=api_key)
    st.session_state.chat = st.session_state.client.chats.create(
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

    header.markdown(render_header("THINKING"), unsafe_allow_html=True)
    with st.chat_message("assistant"):
        with st.spinner("Thinking, sir..."):
            try:
                reply = st.session_state.chat.send_message(parts).text
            except Exception as e:
                reply = f"My apologies, sir. Something went wrong: {e}"
        st.write(reply)
        header.markdown(render_header("SPEAKING"), unsafe_allow_html=True)
        if speak_replies:
            try:
                speak(reply)
            except Exception:
                pass
    st.session_state.history.append({"role": "assistant", "text": reply})
