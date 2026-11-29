import json
import os
import re
import time
import requests
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="HealthMate AI", page_icon="💚")

HISTORY_FILE = "chat_history.json"
PERSIST = os.path.exists(os.path.join(".streamlit", "secrets.toml"))

SYSTEM = (
    "You are a friendly health education assistant. Reply in the same "
    "language the user writes in (English, Telugu, or Telugu in English "
    "letters). Keep answers under 150 words. Do not diagnose or suggest "
    "medicines. For serious symptoms, tell the user to see a doctor or "
    "call 112. Only answer health, nutrition, fitness, yoga and wellbeing "
    "questions. "
    "Do NOT add any picture line by default. ONLY if the user explicitly "
    "asks for a picture, photo or image, write on the very last line "
    "IMAGE: followed by the exact English Wikipedia article title of the "
    "thing they want to see (examples: IMAGE: Banana, IMAGE: Heart, "
    "IMAGE: Tadasana). If they did not ask for a picture, write no IMAGE line."
)

SKIP = ("image", "tts", "live", "audio", "native", "robotics",
        "computer", "embedding", "imagen", "veo")

YOGA = {
    "Tadasana (Mountain Pose)": ("Tadasana", "Improves posture and balance.", [
        "Stand with feet together, arms by your sides.",
        "Press feet into the ground and lengthen the spine.",
        "Raise arms overhead and stretch upward.",
        "Breathe deeply, hold 30 seconds."]),
    "Vrikshasana (Tree Pose)": ("Vrikshasana", "Improves balance and focus.", [
        "Stand tall and shift weight to the left foot.",
        "Place the right foot on the left inner thigh or calf, not the knee.",
        "Join palms at the chest or raise overhead.",
        "Hold 20-30 seconds, then switch sides."]),
    "Bhujangasana (Cobra Pose)": ("Bhujangasana", "Strengthens the back and opens the chest.", [
        "Lie on your stomach with palms under the shoulders.",
        "Inhale and lift the chest, keeping hips on the floor.",
        "Keep shoulders relaxed and look forward.",
        "Hold 15-20 seconds, then lower slowly."]),
    "Trikonasana (Triangle Pose)": ("Trikonasana", "Stretches the sides and legs.", [
        "Stand with feet wide apart.",
        "Turn the right foot out and extend arms sideways.",
        "Bend sideways over the right leg, right hand to the shin.",
        "Raise the left arm. Hold 20 seconds, then switch."]),
    "Balasana (Child's Pose)": ("Balasana", "A gentle resting pose that relaxes the back.", [
        "Kneel and sit back on your heels.",
        "Fold forward with arms stretched ahead.",
        "Rest your forehead on the floor.",
        "Breathe slowly for 30-60 seconds."]),
    "Downward Dog": ("Downward-facing_dog", "Stretches the whole back of the body.", [
        "Start on hands and knees.",
        "Lift hips up and back to form an inverted V.",
        "Press hands down and keep the spine long.",
        "Hold 20-30 seconds."]),
    "Virabhadrasana (Warrior Pose)": ("Virabhadrasana", "Builds leg strength and stamina.", [
        "Step feet wide apart.",
        "Turn the right foot out and bend the right knee.",
        "Raise arms to shoulder height and look over the right hand.",
        "Hold 20 seconds, then switch sides."]),
    "Padmasana (Lotus Pose)": ("Padmasana", "A seated pose for meditation and breathing.", [
        "Sit with legs stretched out.",
        "Place each foot on the opposite thigh (skip if painful).",
        "Keep the spine straight, hands on knees.",
        "Breathe calmly. Beginners can sit cross-legged instead."]),
    "Shavasana (Relaxation Pose)": ("Shavasana", "Deep relaxation at the end of practice.", [
        "Lie flat on your back with feet apart.",
        "Rest arms by your sides, palms up.",
        "Close your eyes and relax every muscle.",
        "Stay 3-5 minutes."]),
    "Paschimottanasana (Seated Forward Bend)": ("Paschimottanasana", "Stretches the back and hamstrings.", [
        "Sit with legs stretched forward.",
        "Inhale and raise the arms up.",
        "Exhale and fold forward from the hips.",
        "Hold the shins or feet for 20-30 seconds."]),
}

# =========================================================
# DESIGN AND EFFECTS
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Poppins', sans-serif; }
.stApp { background: linear-gradient(135deg, #f3faf5, #e3f4ea); }
footer { visibility: hidden; }

[data-testid="stSidebar"] { background: linear-gradient(180deg, #145c43, #2a8a65); }
[data-testid="stSidebar"] * { color: white !important; }
[data-testid="stSidebar"] input { color: #145c43 !important; }
[data-testid="stSidebar"] .stButton>button { background: white; border: 0; }
[data-testid="stSidebar"] .stButton button p { color: #145c43 !important; font-weight: 600; }

.hero { background: linear-gradient(120deg, #145c43, #31966d, #4cc38a);
        background-size: 200% 200%; animation: flow 8s ease infinite;
        padding: 26px 28px; border-radius: 22px; margin-bottom: 18px;
        box-shadow: 0 8px 24px rgba(20,92,67,.25); }
.hero h1 { color: white; margin: 0; font-size: 30px; font-weight: 700; }
.hero p { color: #e2f5e9; margin: 6px 0 0 0; }
@keyframes flow { 0%{background-position:0% 50%} 50%{background-position:100% 50%}
                  100%{background-position:0% 50%} }

.heart { display: inline-block; animation: beat .9s infinite; }
@keyframes beat { 0%,100%{transform:scale(1)} 15%{transform:scale(1.25)}
                  30%{transform:scale(1)} 45%{transform:scale(1.15)} 60%{transform:scale(1)} }

[data-testid="stChatMessage"] { background: white; border-radius: 16px;
        border: 1px solid #dceee2; box-shadow: 0 4px 14px rgba(28,85,57,.08);
        animation: fadeUp .5s ease; }
@keyframes fadeUp { from{opacity:0; transform:translateY(14px)} to{opacity:1; transform:none} }

.stButton>button { background: #247653; color: white; border: 0;
        border-radius: 12px; padding: 8px 18px; transition: all .2s ease; }
.stButton>button:hover { transform: translateY(-2px);
        box-shadow: 0 6px 14px rgba(22,88,60,.3); }

[data-testid="stImage"] img { border-radius: 16px;
        box-shadow: 0 6px 18px rgba(0,0,0,.18); transition: transform .3s ease; }
[data-testid="stImage"] img:hover { transform: scale(1.03); }
</style>
""", unsafe_allow_html=True)

# Welcome splash (plays once per session)
if "splash_done" not in st.session_state:
    splash = st.empty()
    splash.markdown(
        '<div style="min-height:70vh;display:flex;flex-direction:column;'
        'align-items:center;justify-content:center;text-align:center;">'
        '<div class="heart" style="font-size:110px;">❤️</div>'
        '<div style="font-size:clamp(28px,6vw,56px);font-weight:700;color:#145c43;">'
        'WELCOME TO<br>HEALTHMATE AI</div></div>',
        unsafe_allow_html=True,
    )
    time.sleep(2.5)
    splash.empty()
    st.session_state.splash_done = True


def hero(title, subtitle):
    st.markdown(
        f'<div class="hero"><h1><span class="heart">💚</span> {title}</h1>'
        f'<p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )

# =========================================================
# FUNCTIONS
# =========================================================


def load_history():
    if PERSIST and os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_history(messages):
    if not PERSIST:
        return 
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(messages, f, ensure_ascii=False)


def get_models(client):
    names = []
    for m in client.models.list():
        actions = getattr(m, "supported_actions", None) or []
        name = m.name.replace("models/", "")
        if "generateContent" in actions and "flash" in name:
            if not any(s in name for s in SKIP):
                names.append(name)
    names.sort(key=lambda n: ("lite" not in n, n))
    return names


def ask_ai(client, contents):
    errors = []
    tried = []
    cached = st.session_state.get("model")
    if cached:
        tried.append(cached)
    try:
        for name in get_models(client)[:6]:
            if name not in tried:
                tried.append(name)
    except Exception as e:
        errors.append(f"list models: {str(e)[:200]}")
    for model in tried[:5]:
        try:
            reply = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(system_instruction=SYSTEM),
            )
            st.session_state.model = model
            return reply.text, errors
        except Exception as e:
            errors.append(f"{model}: {str(e)[:120]}")
    st.session_state.model = None
    return None, errors


def split_image(text):
    """Remove the 'IMAGE: title' line from the answer and return both."""
    image = None
    match = re.search(r"^[\*\s]*IMAGE[\*\s]*:[\*\s]*(.*?)[\*\s]*$",
                      text, re.I | re.M)
    if match:
        image = match.group(1).strip()
        text = (text[:match.start()] + text[match.end():]).strip()
    if not image or image.lower() in ("none", "n/a"):
        image = None
    return text, image


def wants_image(text):
    t = text.lower()
    if re.search(r"\b(pic|pics|picture|pictures|photo|photos|image|images|"
                 r"chupinchu|choopinchu|chupinchandi|chupinchava)\b", t):
        return True
    return any(w in text for w in ("ఫోటో", "పిక్", "చూపించు", "బొమ్మ", "ఇమేజ్"))


@st.cache_data(ttl=3600, show_spinner=False)
def wiki_image(title):
    headers = {"User-Agent": "HealthMateAI/1.0"}
    try:
        r = requests.get(
            "https://en.wikipedia.org/api/rest_v1/page/summary/"
            + requests.utils.quote(title.replace(" ", "_")),
            timeout=8, headers=headers,
        )
        if r.status_code == 200:
            d = r.json()
            if d.get("type") == "disambiguation":
                return None
            if "originalimage" in d:
                return d["originalimage"]["source"]
            if "thumbnail" in d:
                return d["thumbnail"]["source"]
    except Exception:
        pass
    return None


def show_img(url):
    try:
        st.image(url, width=400)
        st.caption("Picture: Wikipedia")
    except Exception:
        pass

# =========================================================
# SIDEBAR
# =========================================================

if "messages" not in st.session_state:
    st.session_state.messages = load_history()

st.sidebar.title("💚 HealthMate AI")

try:
    key = st.secrets["GEMINI_API_KEY"]
except Exception:
    key = st.sidebar.text_input("Gemini API key", type="password")

page = st.sidebar.radio("Menu", ["💬 Chat", "🧘 Yoga"])

if st.sidebar.button("🗑️ Clear chat"):
    st.session_state.messages = []
    save_history([])
    st.rerun()

# =========================================================
# CHAT
# =========================================================

if page == "💬 Chat":
    hero("HealthMate AI", "Ask anything about health, food, fitness and yoga")
    st.caption("Health education only. Not a doctor. "
               "Tip: say 'banana picture ivvu' to get a picture.")

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.write(m["content"])
            if m.get("image"):
                show_img(m["image"])

    question = st.chat_input("Ask a health question")

    if question:
        st.chat_message("user").write(question)
        if not key:
            st.warning("Paste your API key in the left sidebar first.")
        else:
            client = genai.Client(
                api_key=key,
                http_options=types.HttpOptions(timeout=25000),
            )
            contents = []
            for m in st.session_state.messages[-10:]:
                role = "user" if m["role"] == "user" else "model"
                contents.append(
                    types.Content(role=role, parts=[types.Part(text=m["content"])])
                )
            contents.append(
                types.Content(role="user", parts=[types.Part(text=question)])
            )
            with st.spinner("Thinking 💚..."):
                raw, errors = ask_ai(client, contents)
            if raw:
                answer, topic = split_image(raw)
                image_url = wiki_image(topic) if (topic and wants_image(question)) else None
                with st.chat_message("assistant"):
                    st.write(answer)
                    if image_url:
                        show_img(image_url)
                st.session_state.messages.append({"role": "user", "content": question})
                st.session_state.messages.append(
                    {"role": "assistant", "content": answer, "image": image_url}
                )
                save_history(st.session_state.messages)
                st.toast("Answer ready 💚")
            else:
                st.error("Could not get an answer. Details below.")
                for line in errors:
                    st.caption(line)

# =========================================================
# YOGA
# =========================================================

if page == "🧘 Yoga":
    hero("Yoga Guide", "Pick an asana to see the pose and the steps")
    pose = st.selectbox("Select an asana", list(YOGA.keys()))
    wiki_title, benefit, steps = YOGA[pose]

    local = os.path.join("images", wiki_title.lower() + ".jpg")
    if os.path.exists(local):
        st.image(local, width=400)
    else:
        with st.spinner("Loading picture..."):
            url = wiki_image(wiki_title)
        if url:
            show_img(url)
        else:
            st.info("Picture not available. Check your internet connection.")

    st.subheader(pose)
    st.write(f"**Benefit:** {benefit}")
    st.markdown("**Steps:**")
    for i, s in enumerate(steps, 1):
        st.write(f"{i}. {s}")
    st.caption("Practice on a mat, never force a pose. If you have an injury or "
               "health condition, learn from a qualified instructor.")