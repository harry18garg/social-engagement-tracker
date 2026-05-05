// Dashboard page: KPI cards, trend chart, channel mix, top posts.

const PLATFORM_LABELS = {
  meta_facebook: "Facebook",
  meta_instagram: "Instagram",
  youtube: "YouTube",
  linkedin: "LinkedIn",
  x: "X",
};

const PLATFORM_COLORS = {
  meta_facebook: "#1877F2",
  meta_instagram: "#E1306C",
  youtube: "#FF0000",
  linkedin: "#0A66C2",
  x: "#0F1419",
};

let trendChart, mixChart, postChart;
let allPosts = [];
let selectedPostId = null;

async function loadDashboard() {
  const res = await fetch("/api/dashboard");
  const data = await res.json();

  document.getElementById("generated-at").textContent =
    "Updated " + new Date(data.generated_at).toLocaleString();

  renderKPIs(data.summaries);
  renderTrend(data.timeseries);
  renderMix(data.summaries);
  renderTopPosts(data.top_posts);
  allPosts = data.posts || data.top_posts || [];
  renderPostExplorer();
}

function renderKPIs(summaries) {
  const grid = document.getElementById("kpi-grid");
  grid.innerHTML = "";
  if (!summaries.length) {
    grid.innerHTML =
      '<div class="col-span-full text-center text-slate-500 py-10">No platforms configured yet. <a href="/settings" class="text-indigo-600 hover:underline">Open Settings</a> to add one.</div>';
    return;
  }
  for (const s of summaries) {
    const deltaClass = s.delta_pct >= 0 ? "delta-up" : "delta-down";
    const arrow = s.delta_pct >= 0 ? "▲" : "▼";
    grid.insertAdjacentHTML(
      "beforeend",
      `<div class="kpi-card border border-slate-200 rounded-xl p-5">
        <div class="flex items-center justify-between mb-2">
          <span class="platform-pill platform-${s.platform}">${PLATFORM_LABELS[s.platform] || s.platform}</span>
          <span class="${deltaClass} text-xs font-semibold">${arrow} ${Math.abs(s.delta_pct).toFixed(1)}%</span>
        </div>
        <p class="text-2xl font-bold">${s.followers.toLocaleString()}</p>
        <p class="text-xs text-slate-500">followers</p>
        <div class="mt-3 pt-3 border-t border-slate-100 text-xs text-slate-600 flex justify-between">
          <span>${s.posts_30d} posts</span>
          <span>${s.engagement_rate.toFixed(2)}% engagement</span>
        </div>
      </div>`
    );
  }
}

function renderTrend(series) {
  const labels = series.map((p) => p.date.slice(5));
  const ctx = document.getElementById("trend-chart");
  const note = document.getElementById("trend-note");
  const total = series.reduce((acc, p) => acc + p.likes + p.comments + p.shares + p.impressions, 0);
  if (note) {
    note.textContent = total === 0
      ? "No daily activity yet — tracking begins now. Refresh the dashboard tomorrow to see day-over-day changes."
      : "Daily likes, comments, shares, and views from snapshot deltas.";
  }
  if (trendChart) trendChart.destroy();
  trendChart = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Likes",
          data: series.map((p) => p.likes),
          borderColor: "#6366f1",
          backgroundColor: "rgba(99,102,241,0.1)",
          tension: 0.35,
          fill: true,
        },
        {
          label: "Comments",
          data: series.map((p) => p.comments),
          borderColor: "#ec4899",
          tension: 0.35,
        },
        {
          label: "Shares",
          data: series.map((p) => p.shares),
          borderColor: "#10b981",
          tension: 0.35,
        },
        {
          label: "Views",
          data: series.map((p) => p.impressions),
          borderColor: "#f59e0b",
          tension: 0.35,
          hidden: true,
        },
      ],
    },
    options: {
      plugins: { legend: { position: "bottom" } },
      scales: { y: { beginAtZero: true } },
    },
  });
}

function renderMix(summaries) {
  const ctx = document.getElementById("mix-chart");
  if (mixChart) mixChart.destroy();
  if (!summaries.length) return;
  mixChart = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: summaries.map((s) => PLATFORM_LABELS[s.platform] || s.platform),
      datasets: [
        {
          data: summaries.map((s) => s.followers),
          backgroundColor: summaries.map((s) => PLATFORM_COLORS[s.platform] || "#94a3b8"),
        },
      ],
    },
    options: {
      plugins: { legend: { position: "bottom" } },
    },
  });
}

function renderTopPosts(posts) {
  const container = document.getElementById("top-posts");
  container.innerHTML = "";
  for (const p of posts) {
    const date = new Date(p.posted_at).toLocaleDateString();
    const sentimentClass = `sentiment-${p.sentiment || "neutral"}`;
    const sentimentLabel = (p.sentiment || "neutral").toUpperCase();
    container.insertAdjacentHTML(
      "beforeend",
      `<article class="border border-slate-200 rounded-lg p-4">
        <div class="flex items-center justify-between mb-2">
          <span class="platform-pill platform-${p.platform}">${PLATFORM_LABELS[p.platform] || p.platform}</span>
          <span class="text-xs ${sentimentClass} font-semibold">${sentimentLabel}</span>
        </div>
        <p class="text-sm mb-3">${escapeHtml(p.text || "(no caption)")}</p>
        <div class="text-xs text-slate-500 flex gap-4">
          <span>👍 ${p.likes.toLocaleString()}</span>
          <span>💬 ${p.comments.toLocaleString()}</span>
          <span>🔁 ${p.shares.toLocaleString()}</span>
          <span class="ml-auto">${date}</span>
        </div>
      </article>`
    );
  }
}

function escapeHtml(s) {
  const div = document.createElement("div");
  div.textContent = s;
  return div.innerHTML;
}

function platformLabel(p) {
  return PLATFORM_LABELS[p] || p;
}

function getFilteredPosts() {
  const filter = document.getElementById("platform-filter").value;
  return filter === "all" ? allPosts : allPosts.filter((p) => p.platform === filter);
}

function renderPostExplorer() {
  const filterSel = document.getElementById("platform-filter");
  const pickerSel = document.getElementById("post-picker");
  const listEl = document.getElementById("post-list");

  // Populate platform filter once.
  if (!filterSel.dataset.populated) {
    const platforms = Array.from(new Set(allPosts.map((p) => p.platform)));
    filterSel.innerHTML =
      `<option value="all">All platforms</option>` +
      platforms.map((p) => `<option value="${p}">${platformLabel(p)}</option>`).join("");
    filterSel.dataset.populated = "1";
    filterSel.addEventListener("change", renderPostExplorer);
    pickerSel.addEventListener("change", (e) => selectPost(e.target.value));
  }

  const posts = getFilteredPosts();
  if (!posts.length) {
    pickerSel.innerHTML = `<option>No posts available</option>`;
    listEl.innerHTML = `<p class="text-sm text-slate-500 p-3">No posts found. Configure a platform on the Settings page.</p>`;
    document.getElementById("post-detail").innerHTML =
      `<p class="text-sm text-slate-500">No posts to display.</p>`;
    return;
  }

  pickerSel.innerHTML = posts
    .map((p) => {
      const date = new Date(p.posted_at).toLocaleDateString();
      const title = (p.text || "(no caption)").slice(0, 70);
      return `<option value="${p.id}">[${platformLabel(p.platform)}] ${escapeHtml(title)} · ${date}</option>`;
    })
    .join("");

  listEl.innerHTML = posts
    .map((p) => {
      const date = new Date(p.posted_at).toLocaleDateString();
      const active = p.id === selectedPostId ? "ring-2 ring-indigo-500 bg-indigo-50" : "hover:bg-slate-50";
      return `<button type="button" data-post-id="${p.id}" class="w-full text-left border border-slate-200 rounded-lg p-3 ${active}">
        <div class="flex items-center justify-between mb-1">
          <span class="platform-pill platform-${p.platform} text-xs">${platformLabel(p.platform)}</span>
          <span class="text-xs text-slate-500">${date}</span>
        </div>
        <p class="text-sm font-medium line-clamp-2">${escapeHtml(p.text || "(no caption)")}</p>
        <p class="text-xs text-slate-500 mt-1">👍 ${p.likes.toLocaleString()} · 💬 ${p.comments.toLocaleString()} · 👁️ ${p.impressions.toLocaleString()}</p>
      </button>`;
    })
    .join("");
  listEl.querySelectorAll("[data-post-id]").forEach((el) => {
    el.addEventListener("click", () => selectPost(el.dataset.postId));
  });

  // Default selection: keep current if still visible, else first.
  if (!posts.find((p) => p.id === selectedPostId)) {
    selectPost(posts[0].id);
  } else {
    pickerSel.value = selectedPostId;
    renderPostDetail(posts.find((p) => p.id === selectedPostId));
  }
}

function selectPost(id) {
  selectedPostId = id;
  const post = allPosts.find((p) => p.id === id);
  if (!post) return;
  document.getElementById("post-picker").value = id;
  document.querySelectorAll("#post-list [data-post-id]").forEach((el) => {
    if (el.dataset.postId === id) {
      el.classList.add("ring-2", "ring-indigo-500", "bg-indigo-50");
    } else {
      el.classList.remove("ring-2", "ring-indigo-500", "bg-indigo-50");
    }
  });
  renderPostDetail(post);
}

function renderPostDetail(p) {
  const total = p.likes + p.comments + p.shares;
  const engagementRate = p.impressions ? ((total / p.impressions) * 100).toFixed(2) : "0.00";
  const sentimentClass = `sentiment-${p.sentiment || "neutral"}`;
  const sentimentLabel = (p.sentiment || "neutral").toUpperCase();
  const date = new Date(p.posted_at).toLocaleString();
  const link = p.url
    ? `<a href="${p.url}" target="_blank" rel="noopener" class="text-indigo-600 hover:underline">Open original ↗</a>`
    : "";

  document.getElementById("post-detail").innerHTML = `
    <div class="flex items-center justify-between mb-3 flex-wrap gap-2">
      <span class="platform-pill platform-${p.platform}">${platformLabel(p.platform)}</span>
      <span class="text-xs ${sentimentClass} font-semibold">${sentimentLabel}</span>
    </div>
    <h4 class="text-base font-semibold mb-1">${escapeHtml(p.text || "(no caption)")}</h4>
    <p class="text-xs text-slate-500 mb-4">By ${escapeHtml(p.author || "")} · ${date} ${link ? "· " + link : ""}</p>
    <div class="grid grid-cols-2 md:grid-cols-5 gap-3 mb-5">
      <div class="border border-slate-200 rounded-lg p-3"><p class="text-xs text-slate-500">Likes</p><p class="text-lg font-bold">${p.likes.toLocaleString()}</p></div>
      <div class="border border-slate-200 rounded-lg p-3"><p class="text-xs text-slate-500">Comments</p><p class="text-lg font-bold">${p.comments.toLocaleString()}</p></div>
      <div class="border border-slate-200 rounded-lg p-3"><p class="text-xs text-slate-500">Shares</p><p class="text-lg font-bold">${p.shares.toLocaleString()}</p></div>
      <div class="border border-slate-200 rounded-lg p-3"><p class="text-xs text-slate-500">Views / Impressions</p><p class="text-lg font-bold">${p.impressions.toLocaleString()}</p></div>
      <div class="border border-slate-200 rounded-lg p-3"><p class="text-xs text-slate-500">Engagement rate</p><p class="text-lg font-bold">${engagementRate}%</p></div>
    </div>
    <canvas id="post-chart" height="120"></canvas>
  `;

  const ctx = document.getElementById("post-chart");
  if (postChart) postChart.destroy();
  postChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: ["Likes", "Comments", "Shares", "Views"],
      datasets: [
        {
          label: "Count",
          data: [p.likes, p.comments, p.shares, p.impressions],
          backgroundColor: ["#6366f1", "#ec4899", "#10b981", "#f59e0b"],
        },
      ],
    },
    options: {
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true } },
    },
  });
}

document.getElementById("refresh-btn").addEventListener("click", loadDashboard);
loadDashboard();
