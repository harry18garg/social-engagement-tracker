// Settings page: load current settings, save updates, preserve masked secrets.

async function loadSettings() {
  const res = await fetch("/api/settings");
  const settings = await res.json();
  applyToForm(settings);
}

function applyToForm(settings) {
  const form = document.getElementById("settings-form");
  for (const [platform, cfg] of Object.entries(settings.platforms || {})) {
    for (const [key, value] of Object.entries(cfg)) {
      const input = form.elements.namedItem(`${platform}.${key}`);
      if (!input) continue;
      if (input.type === "checkbox") {
        input.checked = Boolean(value);
      } else {
        input.value = value || "";
      }
    }
  }
  for (const [k, v] of Object.entries(settings.ai || {})) {
    const input = form.elements.namedItem(`ai.${k}`);
    if (input) input.value = v || "";
  }
}

function readForm() {
  const form = document.getElementById("settings-form");
  const out = {
    platforms: { meta: {}, youtube: {}, linkedin: {}, x: {} },
    ai: {},
    refresh_minutes: 60,
  };
  for (const el of form.elements) {
    if (!el.name || !el.name.includes(".")) continue;
    const [section, key] = el.name.split(".");
    const value = el.type === "checkbox" ? el.checked : el.value;
    if (section === "ai") {
      out.ai[key] = value;
    } else {
      out.platforms[section] = out.platforms[section] || {};
      out.platforms[section][key] = value;
    }
  }
  return out;
}

document.getElementById("settings-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const status = document.getElementById("status");
  status.textContent = "Saving…";
  status.className = "text-sm text-slate-500";
  try {
    const res = await fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(readForm()),
    });
    if (!res.ok) throw new Error(await res.text());
    const updated = await res.json();
    applyToForm(updated);
    status.textContent = "Saved · secrets masked for safety.";
    status.className = "text-sm text-green-600";
  } catch (err) {
    status.textContent = "Save failed — check the server logs.";
    status.className = "text-sm text-red-600";
    console.error(err);
  }
});

loadSettings();

// Real-time credential validation per platform.
function platformCredentials(platform) {
  const form = document.getElementById("settings-form");
  const creds = {};
  for (const el of form.elements) {
    if (!el.name || !el.name.startsWith(`${platform}.`)) continue;
    const key = el.name.slice(platform.length + 1);
    if (key === "enabled") continue;
    creds[key] = el.type === "checkbox" ? el.checked : el.value;
  }
  return creds;
}

document.querySelectorAll("[data-test-platform]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const platform = btn.dataset.testPlatform;
    const out = document.querySelector(`[data-test-result="${platform}"]`);
    out.textContent = "Testing…";
    out.className = "text-xs text-slate-500";
    btn.disabled = true;
    try {
      const res = await fetch(`/api/settings/validate/${platform}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ credentials: platformCredentials(platform) }),
      });
      const data = await res.json();
      if (res.ok && data.ok) {
        let msg = `✓ ${data.message}`;
        if (data.details && data.details.subscribers) {
          msg += ` (${Number(data.details.subscribers).toLocaleString()} subscribers, ${Number(data.details.videos || 0).toLocaleString()} videos)`;
        }
        out.textContent = msg;
        out.className = "text-xs text-green-600";
      } else {
        out.textContent = `✗ ${data.message || data.detail || "Validation failed."}`;
        out.className = "text-xs text-red-600";
      }
    } catch (err) {
      out.textContent = `✗ ${err.message}`;
      out.className = "text-xs text-red-600";
    } finally {
      btn.disabled = false;
    }
  });
});
