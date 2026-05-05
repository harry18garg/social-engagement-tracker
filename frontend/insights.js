// AI insights page: load narrative summary, render conversational Q&A.

async function loadInsights() {
  const res = await fetch("/api/insights");
  const data = await res.json();
  document.getElementById("headline").textContent = data.headline;
  const bullets = document.getElementById("bullets");
  bullets.innerHTML = "";
  for (const b of data.bullets) {
    const li = document.createElement("li");
    li.className = "flex gap-2";
    li.innerHTML = `<span aria-hidden="true">▸</span><span>${escapeHtml(b)}</span>`;
    bullets.appendChild(li);
  }
  const actions = document.getElementById("actions");
  actions.innerHTML = "";
  for (const a of data.recommended_actions) {
    const li = document.createElement("li");
    li.className = "flex gap-2";
    li.innerHTML = `<span class="text-indigo-600 font-bold">→</span><span>${escapeHtml(a)}</span>`;
    actions.appendChild(li);
  }
}

function escapeHtml(s) {
  const div = document.createElement("div");
  div.textContent = s;
  return div.innerHTML;
}

function appendChat(role, text) {
  const log = document.getElementById("chat-log");
  const wrap = document.createElement("div");
  wrap.className = role === "user" ? "flex justify-end" : "flex justify-start";
  const bubble = document.createElement("div");
  bubble.className =
    (role === "user" ? "chat-bubble-user" : "chat-bubble-assistant") +
    " px-4 py-2 text-sm max-w-[80%]";
  bubble.textContent = text;
  wrap.appendChild(bubble);
  log.appendChild(wrap);
  log.scrollTop = log.scrollHeight;
}

document.getElementById("chat-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = document.getElementById("chat-input");
  const question = input.value.trim();
  if (!question) return;
  input.value = "";
  appendChat("user", question);
  appendChat("assistant", "Thinking…");
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const data = await res.json();
    const log = document.getElementById("chat-log");
    log.lastElementChild.remove();
    appendChat("assistant", data.answer);
  } catch (err) {
    const log = document.getElementById("chat-log");
    log.lastElementChild.remove();
    appendChat("assistant", "Sorry — something went wrong while answering.");
  }
});

loadInsights();
