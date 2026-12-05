let currentConvId = null;

document.querySelectorAll(".custom-select").forEach(w => {
  const tr = w.querySelector(".select-trigger");
  const mn = w.querySelector(".select-menu");
  const inp = document.getElementById(w.dataset.target);
  const lbl = tr.querySelector("strong");

  tr.addEventListener("click", e => {
    e.stopPropagation();
    const wasOpen = w.classList.contains("open");
    document.querySelectorAll(".custom-select.open").forEach(o => o.classList.remove("open"));
    if (!wasOpen) {
      const rect = tr.getBoundingClientRect();
      mn.style.top = `${Math.round(rect.bottom + 6)}px`;
      mn.style.right = `${Math.max(10, Math.round(window.innerWidth - rect.right))}px`;
      w.classList.add("open");
    }
  });

  mn.querySelectorAll(".select-option").forEach(opt => {
    opt.addEventListener("click", () => {
      mn.querySelectorAll(".select-option").forEach(o => o.classList.remove("selected"));
      opt.classList.add("selected");
      inp.value = opt.dataset.value;
      lbl.textContent = opt.dataset.label;
      w.classList.remove("open");
    });
  });
});

document.addEventListener("click", () => {
  document.querySelectorAll(".custom-select.open").forEach(w => w.classList.remove("open"));
});

function toggleSidebar(s) {
  const sb = document.getElementById("sidebar");
  const bd = document.getElementById("sidebar-backdrop");
  const next = typeof s === "boolean" ? s : !sb.classList.contains("open");
  sb.classList.toggle("open", next);
  bd.classList.toggle("open", next);
}

function openSettings() { document.getElementById("settings-modal").classList.add("open"); }
function closeSettings(e) {
  if (!e || e.target.id === "settings-modal") document.getElementById("settings-modal").classList.remove("open");
}

function setTheme(t) {
  document.documentElement.setAttribute("data-theme", t);
  localStorage.setItem("flare_theme", t);
  document.querySelectorAll(".theme-pill").forEach(p => p.classList.toggle("active", p.dataset.themeVal === t));
}

function setMotion(m) {
  document.documentElement.setAttribute("data-motion", m);
  localStorage.setItem("flare_motion", m);
}

(function () {
  const t = localStorage.getItem("flare_theme") || "emerald";
  const m = localStorage.getItem("flare_motion") || "smooth";
  setTheme(t);
  setMotion(m);
  const ms = document.getElementById("motion-select");
  if (ms) ms.value = m;
})();

const promptEl = document.getElementById("prompt-input");
function autoGrowInput() {
  promptEl.style.height = "auto";
  promptEl.style.height = `${Math.min(promptEl.scrollHeight, 120)}px`;
}
promptEl.addEventListener("input", autoGrowInput);
promptEl.addEventListener("focus", () => setTimeout(scrollBottom, 120));

function scrollBottom() {
  const f = document.getElementById("chat-feed");
  requestAnimationFrame(() => { f.scrollTop = f.scrollHeight; });
}

function addPending(txt = "جاري المعالجة...") {
  removePending();
  const r = document.createElement("div");
  r.className = "msg-row assistant";
  r.id = "pending-row";
  const b = document.createElement("div");
  b.className = "msg-bubble";
  b.textContent = txt;
  r.appendChild(b);
  document.getElementById("chat-feed").appendChild(r);
  scrollBottom();
}

function removePending() {
  const r = document.getElementById("pending-row");
  if (r) r.remove();
}

function appendMessage(role, content, msgType = "text", mediaUrl = "") {
  const row = document.createElement("div");
  row.className = `msg-row ${role}`;
  const bub = document.createElement("div");
  bub.className = "msg-bubble";
  bub.textContent = content;
  row.appendChild(bub);

  if (msgType === "image" && mediaUrl) {
    const img = document.createElement("img");
    img.src = mediaUrl;
    img.className = "msg-img";
    img.onload = scrollBottom;
    row.appendChild(img);

    const tools = document.createElement("div");
    tools.className = "msg-tools";
    const dl = document.createElement("a");
    dl.href = mediaUrl;
    dl.download = "flaregpt-image.jpg";
    dl.className = "tool-link";
    dl.textContent = "تحميل الصورة";
    tools.appendChild(dl);
    row.appendChild(tools);
  } else if (mediaUrl && (msgType === "audio" || mediaUrl.includes("/audio/"))) {
    const tools = document.createElement("div");
    tools.className = "msg-tools";
    const au = document.createElement("audio");
    au.controls = true;
    au.src = mediaUrl;
    tools.appendChild(au);
    const dl = document.createElement("a");
    dl.href = mediaUrl;
    dl.download = "flaregpt-audio.mp3";
    dl.className = "tool-link";
    dl.textContent = "تحميل الصوت";
    tools.appendChild(dl);
    row.appendChild(tools);
  } else if (role === "assistant" && content) {
    const tools = document.createElement("div");
    tools.className = "msg-tools";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "tool-btn";
    btn.textContent = "تشغيل صوتي";
    btn.onclick = () => speakText(content, btn);
    tools.appendChild(btn);
    row.appendChild(tools);
  }

  document.getElementById("chat-feed").appendChild(row);
  scrollBottom();
}

async function speakText(text, btn) {
  const voice = document.getElementById("voice-select").value;
  btn.disabled = true;
  btn.textContent = "جاري التوليد...";
  try {
    const r = await fetch("/api/tts", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text, voice, conv_id: currentConvId})
    });
    const d = await r.json();
    if (r.ok && d.audio_url) {
      new Audio(d.audio_url).play();
      btn.textContent = "إعادة الاستماع";
    } else {
      alert(d.error || "فشل الصوت");
      btn.textContent = "تشغيل صوتي";
    }
  } catch {
    alert("خطأ اتصال بالصوت");
    btn.textContent = "تشغيل صوتي";
  } finally {
    btn.disabled = false;
  }
}

async function sendMessage() {
  const text = promptEl.value.trim();
  if (!text) return;
  appendMessage("user", text);
  promptEl.value = "";
  autoGrowInput();
  addPending("جاري التفكير...");
  try {
    const r = await fetch("/api/chat", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        message: text,
        conv_id: currentConvId,
        mode: document.getElementById("mode-select").value,
        voice: document.getElementById("voice-select").value,
        aspect: document.getElementById("aspect-select").value,
        style: document.getElementById("style-select").value,
        lang: document.getElementById("lang-select").value,
        enhance: document.getElementById("enhance-prompt").checked,
        auto_tts: document.getElementById("auto-tts").checked
      })
    });
    const d = await r.json();
    removePending();
    if (r.ok) {
      currentConvId = d.conv_id;
      appendMessage("assistant", d.reply, "text", d.audio_url || "");
      await loadConversations();
    } else {
      appendMessage("assistant", d.error || "خطأ");
    }
  } catch {
    removePending();
    appendMessage("assistant", "تعذر الاتصال بالسيرفر");
  }
}

async function generateImageAction() {
  const prompt = promptEl.value.trim();
  if (!prompt) return alert("اكتب وصف الصورة أولاً");
  appendMessage("user", `إنشاء صورة: ${prompt}`);
  promptEl.value = "";
  autoGrowInput();
  addPending("جاري إنشاء الصورة...");
  try {
    const r = await fetch("/api/image", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        prompt,
        conv_id: currentConvId,
        aspect: document.getElementById("aspect-select").value,
        style: document.getElementById("style-select").value,
        enhance: document.getElementById("enhance-prompt").checked
      })
    });
    const d = await r.json();
    removePending();
    if (r.ok) {
      currentConvId = d.conv_id;
      appendMessage("assistant", d.caption, "image", d.image_url);
      await loadConversations();
    } else {
      appendMessage("assistant", d.error || "تعذر إنشاء الصورة");
    }
  } catch {
    removePending();
    appendMessage("assistant", "تعذر إنشاء الصورة");
  }
}

async function generateAudioAction() {
  const text = promptEl.value.trim();
  if (!text) return alert("اكتب نصاً لتحويله إلى صوت");
  appendMessage("user", `إنشاء صوت: ${text}`);
  promptEl.value = "";
  autoGrowInput();
  addPending("جاري إنشاء الصوت...");
  try {
    const r = await fetch("/api/tts", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text, voice: document.getElementById("voice-select").value, conv_id: currentConvId})
    });
    const d = await r.json();
    removePending();
    if (r.ok) {
      currentConvId = d.conv_id;
      appendMessage("assistant", "تم إنشاء الصوت", "audio", d.audio_url);
      await loadConversations();
    } else {
      appendMessage("assistant", d.error || "تعذر إنشاء الصوت");
    }
  } catch {
    removePending();
    appendMessage("assistant", "تعذر إنشاء الصوت");
  }
}

async function loadConversations() {
  const r = await fetch("/api/conversations");
  if (!r.ok) return;
  const d = await r.json();
  const list = document.getElementById("conv-list");
  list.innerHTML = "";
  const convs = d.conversations || [];
  if (!currentConvId && convs.length) currentConvId = convs[0].id;
  convs.forEach(c => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `conv-item ${c.id === currentConvId ? "active" : ""}`;
    b.textContent = c.title || "محادثة";
    b.onclick = () => {
      currentConvId = c.id;
      loadConversations();
      loadHistory(c.id);
      toggleSidebar(false);
    };
    list.appendChild(b);
  });
}

async function createNewConversation() {
  const r = await fetch("/api/conversations/new", {method: "POST"});
  if (!r.ok) return;
  const d = await r.json();
  currentConvId = d.id;
  document.getElementById("chat-feed").innerHTML = "";
  await loadConversations();
  toggleSidebar(false);
}

async function loadHistory(cid) {
  const r = await fetch(`/api/history${cid ? `?conv_id=${cid}` : ""}`);
  if (!r.ok) return;
  const d = await r.json();
  currentConvId = d.conv_id;
  const f = document.getElementById("chat-feed");
  f.innerHTML = "";
  (d.messages || []).forEach(m => appendMessage(m.role, m.content, m.msg_type, m.media_url));
}

async function clearAllChats() {
  const r = await fetch("/api/clear", {method: "POST"});
  if (!r.ok) return;
  const d = await r.json();
  currentConvId = d.conv_id;
  document.getElementById("chat-feed").innerHTML = "";
  await loadConversations();
  closeSettings();
}

async function logout() {
  await fetch("/api/logout", {method: "POST"});
  window.location.href = "/auth";
}

promptEl.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

(async function () {
  await loadConversations();
  await loadHistory(currentConvId);
})();
