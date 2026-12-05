import os, re, sqlite3, uuid, asyncio, hashlib, urllib.parse
from datetime import datetime
from functools import wraps
import requests
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory
import edge_tts
from gtts import gTTS

app = Flask(__name__)
app.secret_key = os.environ.get("FLARE_SECRET_KEY", "flaregpt-secret-2026")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "flaregpt.db")
AUDIO_DIR = os.path.join(BASE_DIR, "generated_audio")
IMG_DIR = os.path.join(BASE_DIR, "generated_images")
os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(IMG_DIR, exist_ok=True)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

VOICES = {
    "ar_female": {"label": "عربي - نسائي (سلمى)", "edge": "ar-EG-SalmaNeural", "lang": "ar"},
    "ar_male":   {"label": "عربي - رجالي (حامد)", "edge": "ar-SA-HamedNeural", "lang": "ar"},
    "en_female": {"label": "إنجليزي - نسائي (Aria)", "edge": "en-US-AriaNeural", "lang": "en"},
    "en_male":   {"label": "إنجليزي - رجالي (Guy)", "edge": "en-US-GuyNeural", "lang": "en"},
}

MODES = {
    "general": "محادثة ذكية",
    "coder": "مبرمج خبير",
    "creative": "كاتب ومبدع",
    "translator": "مترجم احترافي",
}

IMAGE_STYLES = {
    "realistic": "photorealistic, ultra detailed, 8k, natural lighting",
    "anime": "high quality anime art, vibrant colors, studio lighting",
    "3d": "3d render, blender style, octane render, clean details",
    "cyberpunk": "cyberpunk neon aesthetic, futuristic lights, dramatic contrast",
    "digital": "modern digital illustration, concept art, crisp composition",
}

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS conversations (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, title TEXT NOT NULL, created_at TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, conv_id INTEGER NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, msg_type TEXT DEFAULT 'text', media_url TEXT DEFAULT '', created_at TEXT NOT NULL)")
    conn.commit()
    conn.close()

init_db()

def login_required(f):
    @wraps(f)
    def dec(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "يرجى تسجيل الدخول أولاً"}), 401
            return redirect(url_for("auth_page"))
        return f(*args, **kwargs)
    return dec

def ensure_conv(uid: int) -> int:
    conn = get_db()
    row = conn.execute("SELECT id FROM conversations WHERE user_id=? ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
    if row:
        conn.close()
        return row["id"]
    cur = conn.cursor()
    cur.execute("INSERT INTO conversations (user_id, title, created_at) VALUES (?, ?, ?)", (uid, "محادثة جديدة", datetime.utcnow().isoformat()))
    cid = cur.lastrowid
    conn.commit()
    conn.close()
    return cid

def call_gemini(prompt: str, mode: str = "general", lang: str = "auto") -> str:
    if GEMINI_API_KEY:
        sys_txt = f"Mode: {mode} | Preferred Language: {lang}. Be clear, helpful, and concise."
        for model in ["gemini-2.5-flash", "gemini-2.0-flash"]:
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}",
                    json={"contents": [{"parts": [{"text": f"{sys_txt}\n\n{prompt}"}]}]},
                    timeout=40
                )
                if r.status_code == 200:
                    parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    out = "".join(p.get("text", "") for p in parts if "text" in p).strip()
                    if out:
                        return out
            except Exception:
                continue
    return f"تم استلام رسالتك: {prompt}\n(لربط Gemini للنصوص: export GEMINI_API_KEY=\"مفتاحك_هنا\")"

async def _save_edge(text: str, voice: str, path: str):
    await edge_tts.Communicate(text, voice).save(path)

def make_audio(text: str, voice_key: str) -> str:
    v = VOICES.get(voice_key, VOICES["ar_female"])
    fn = f"tts_{uuid.uuid4().hex[:10]}.mp3"
    out = os.path.join(AUDIO_DIR, fn)
    clean = re.sub(r'[*#`_~>]+', ' ', text).strip()[:1200] or "مرحباً بك في FlareGPT"
    try:
        asyncio.run(_save_edge(clean, v["edge"], out))
        if os.path.exists(out) and os.path.getsize(out) > 400:
            return f"/media/audio/{fn}"
    except Exception:
        pass
    gTTS(text=clean, lang=v["lang"], slow=False).save(out)
    if not os.path.exists(out) or os.path.getsize(out) < 200:
        raise RuntimeError("تعذر إنشاء ملف الصوت")
    return f"/media/audio/{fn}"

def make_image(prompt: str, aspect: str = "1:1", style: str = "realistic", enhance: bool = True) -> tuple[str, str]:
    st = IMAGE_STYLES.get(style, IMAGE_STYLES["realistic"])
    final_prompt = f"{prompt}, {st}" if enhance else prompt
    dims = {"1:1": (1024, 1024), "16:9": (1280, 720), "9:16": (720, 1280)}
    w, h = dims.get(aspect, (1024, 1024))
    seed = uuid.uuid4().int % 9999999
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(final_prompt)}?width={w}&height={h}&seed={seed}&nologo=true"
    fn = f"img_{uuid.uuid4().hex[:10]}.jpg"
    out = os.path.join(IMG_DIR, fn)
    r = requests.get(url, timeout=75)
    r.raise_for_status()
    if len(r.content) < 500:
        raise RuntimeError("لم يتم استلام صورة صالحة")
    with open(out, "wb") as f:
        f.write(r.content)
    return f"/media/images/{fn}", final_prompt

@app.route("/auth")
def auth_page():
    return redirect(url_for("index")) if "user_id" in session else render_template("auth.html")

@app.route("/api/register", methods=["POST"])
def api_register():
    d = request.get_json(silent=True) or {}
    u, p = (d.get("username") or "").strip(), (d.get("password") or "").strip()
    if len(u) < 2 or len(p) < 4:
        return jsonify({"error": "اسم المستخدم (2+) وكلمة المرور (4+) مطلوبة"}), 400
    conn = get_db()
    if conn.execute("SELECT id FROM users WHERE username=?", (u,)).fetchone():
        conn.close()
        return jsonify({"error": "اسم المستخدم موجود مسبقاً"}), 409
    now = datetime.utcnow().isoformat()
    cur = conn.cursor()
    cur.execute("INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)", (u, hash_pw(p), now))
    uid = cur.lastrowid
    cur.execute("INSERT INTO conversations (user_id, title, created_at) VALUES (?, ?, ?)", (uid, "محادثة جديدة", now))
    conn.commit()
    conn.close()
    session["user_id"], session["username"] = uid, u
    return jsonify({"ok": True})

@app.route("/api/login", methods=["POST"])
def api_login():
    d = request.get_json(silent=True) or {}
    u, p = (d.get("username") or "").strip(), (d.get("password") or "").strip()
    user = get_db().execute("SELECT id, username, password_hash FROM users WHERE username=?", (u,)).fetchone()
    if not user or user["password_hash"] != hash_pw(p):
        return jsonify({"error": "بيانات الدخول غير صحيحة"}), 401
    session["user_id"], session["username"] = user["id"], user["username"]
    return jsonify({"ok": True})

@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True})

@app.route("/")
@login_required
def index():
    return render_template("index.html", username=session.get("username", "user"), modes=MODES, voices={k: v["label"] for k, v in VOICES.items()}, styles=list(IMAGE_STYLES.keys()))

@app.route("/api/conversations")
@login_required
def api_conversations():
    uid = session["user_id"]
    ensure_conv(uid)
    rows = get_db().execute("SELECT id, title FROM conversations WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()
    return jsonify({"conversations": [dict(r) for r in rows]})

@app.route("/api/conversations/new", methods=["POST"])
@login_required
def api_new_conv():
    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO conversations (user_id, title, created_at) VALUES (?, ?, ?)", (uid, "محادثة جديدة", datetime.utcnow().isoformat()))
    cid = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"id": cid})

@app.route("/api/history")
@login_required
def api_history():
    uid = session["user_id"]
    cid = request.args.get("conv_id", type=int) or ensure_conv(uid)
    rows = get_db().execute("SELECT role, content, msg_type, media_url FROM messages WHERE user_id=? AND conv_id=? ORDER BY id ASC", (uid, cid)).fetchall()
    return jsonify({"conv_id": cid, "messages": [dict(r) for r in rows]})

@app.route("/api/clear", methods=["POST"])
@login_required
def api_clear():
    uid = session["user_id"]
    conn = get_db()
    conn.execute("DELETE FROM messages WHERE user_id=?", (uid,))
    conn.execute("DELETE FROM conversations WHERE user_id=?", (uid,))
    cur = conn.cursor()
    cur.execute("INSERT INTO conversations (user_id, title, created_at) VALUES (?, ?, ?)", (uid, "محادثة جديدة", datetime.utcnow().isoformat()))
    cid = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "conv_id": cid})

@app.route("/api/chat", methods=["POST"])
@login_required
def api_chat():
    d = request.get_json(silent=True) or {}
    msg = (d.get("message") or "").strip()
    if not msg:
        return jsonify({"error": "اكتب رسالة أولاً"}), 400
    uid = session["user_id"]
    cid = int(d.get("conv_id") or ensure_conv(uid))
    now = datetime.utcnow().isoformat()
    conn = get_db()
    conn.execute("UPDATE conversations SET title=? WHERE id=? AND user_id=? AND title='محادثة جديدة'", (msg[:32], cid, uid))
    conn.execute("INSERT INTO messages (user_id, conv_id, role, content, msg_type, media_url, created_at) VALUES (?, ?, 'user', ?, 'text', '', ?)", (uid, cid, msg, now))
    reply = call_gemini(msg, d.get("mode", "general"), d.get("lang", "auto"))
    audio_url = ""
    if d.get("auto_tts"):
        try:
            audio_url = make_audio(reply, d.get("voice", "ar_female"))
        except Exception:
            audio_url = ""
    conn.execute("INSERT INTO messages (user_id, conv_id, role, content, msg_type, media_url, created_at) VALUES (?, ?, 'assistant', ?, 'text', ?, ?)", (uid, cid, reply, audio_url, datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()
    return jsonify({"conv_id": cid, "reply": reply, "audio_url": audio_url})

@app.route("/api/image", methods=["POST"])
@login_required
def api_image():
    d = request.get_json(silent=True) or {}
    p = (d.get("prompt") or "").strip()
    if not p:
        return jsonify({"error": "اكتب وصف الصورة أولاً"}), 400
    uid = session["user_id"]
    cid = int(d.get("conv_id") or ensure_conv(uid))
    conn = get_db()
    conn.execute("UPDATE conversations SET title=? WHERE id=? AND user_id=? AND title='محادثة جديدة'", (p[:32], cid, uid))
    conn.execute("INSERT INTO messages (user_id, conv_id, role, content, msg_type, media_url, created_at) VALUES (?, ?, 'user', ?, 'text', '', ?)", (uid, cid, f"صورة: {p}", datetime.utcnow().isoformat()))
    try:
        url, fp = make_image(p, d.get("aspect", "1:1"), d.get("style", "realistic"), bool(d.get("enhance", True)))
        cap = f"تم إنشاء الصورة ({fp})"
        conn.execute("INSERT INTO messages (user_id, conv_id, role, content, msg_type, media_url, created_at) VALUES (?, ?, 'assistant', ?, 'image', ?, ?)", (uid, cid, cap, url, datetime.utcnow().isoformat()))
        conn.commit()
        conn.close()
        return jsonify({"conv_id": cid, "image_url": url, "caption": cap})
    except Exception as e:
        conn.commit()
        conn.close()
        return jsonify({"error": f"خطأ إنشاء الصورة: {e}"}), 500

@app.route("/api/tts", methods=["POST"])
@login_required
def api_tts():
    d = request.get_json(silent=True) or {}
    t = (d.get("text") or "").strip()
    if not t:
        return jsonify({"error": "اكتب نصاً لتحويله إلى صوت"}), 400
    uid = session["user_id"]
    cid = int(d.get("conv_id") or ensure_conv(uid))
    try:
        url = make_audio(t, d.get("voice", "ar_female"))
        conn = get_db()
        conn.execute("UPDATE conversations SET title=? WHERE id=? AND user_id=? AND title='محادثة جديدة'", (t[:32], cid, uid))
        conn.execute("INSERT INTO messages (user_id, conv_id, role, content, msg_type, media_url, created_at) VALUES (?, ?, 'assistant', ?, 'audio', ?, ?)", (uid, cid, f"صوت: {t[:90]}", url, datetime.utcnow().isoformat()))
        conn.commit()
        conn.close()
        return jsonify({"conv_id": cid, "audio_url": url})
    except Exception as e:
        return jsonify({"error": f"خطأ إنشاء الصوت: {e}"}), 500

@app.route("/media/audio/<path:filename>")
@login_required
def serve_audio(filename):
    return send_from_directory(AUDIO_DIR, filename)

@app.route("/media/images/<path:filename>")
@login_required
def serve_image(filename):
    return send_from_directory(IMG_DIR, filename)


@app.route("/favicon.ico")
def favicon_ico():
    fav = os.path.join(app.root_path, "static", "favicon.png")
    if os.path.exists(fav):
        return send_from_directory(os.path.join(app.root_path, "static"), "favicon.png", mimetype="image/png")
    return "", 204

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5050)), threaded=True)
