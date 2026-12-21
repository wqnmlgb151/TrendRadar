/* TrendRadar 大数据大屏：10 秒刷新，读取 FastAPI。 */
const charts = {};
const THEME_KEY = "trendradar-theme";
const SENTIMENT_COLORS = {
  positive: "#34d399",
  neutral: "#94a3b8",
  negative: "#f87171",
};
let AXIS_LABEL = { color: "#94a3b8", fontSize: 11 };
let SPLIT_LINE = { lineStyle: { color: "rgba(148,163,184,0.12)" } };
let AXIS_LINE = { lineStyle: { color: "rgba(148,163,184,0.3)" } };
let CHART_COLORS = {
  accent: "#38bdf8",
  yellow: "#fbbf24",
  violet: "#a78bfa",
  empty: "#64748b",
  muted: "#94a3b8",
};

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function refreshPalette() {
  SENTIMENT_COLORS.positive = cssVar("--green");
  SENTIMENT_COLORS.neutral = cssVar("--muted");
  SENTIMENT_COLORS.negative = cssVar("--red");
  AXIS_LABEL = { color: cssVar("--muted"), fontSize: 11 };
  SPLIT_LINE = { lineStyle: { color: cssVar("--chart-grid") } };
  AXIS_LINE = { lineStyle: { color: cssVar("--chart-axis") } };
  CHART_COLORS = {
    accent: cssVar("--accent"),
    yellow: cssVar("--yellow"),
    violet: cssVar("--violet"),
    empty: cssVar("--chart-empty"),
    muted: cssVar("--muted"),
  };
}

function applyTheme(theme) {
  const select = document.getElementById("themeSelect");
  const allowed = select ? [...select.options].map((option) => option.value) : [];
  if (allowed.length && !allowed.includes(theme)) theme = allowed[0];
  document.documentElement.dataset.theme = theme;
  if (select) select.value = theme;
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch (error) {
    /* 隐私模式下忽略本地存储失败 */
  }
  refreshPalette();
}

function initTheme() {
  const select = document.getElementById("themeSelect");
  if (!select) return;
  let saved = "midnight";
  try {
    saved = localStorage.getItem(THEME_KEY) || "midnight";
  } catch (error) {
    saved = "midnight";
  }
  applyTheme(saved);
  select.addEventListener("change", () => {
    applyTheme(select.value);
    refresh();
  });
}

function chart(id) {
  if (!charts[id]) {
    charts[id] = echarts.init(document.getElementById(id));
  }
  return charts[id];
}

async function getJSON(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`${url} -> HTTP ${response.status}`);
  }
  return response.json();
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function safeUrl(value) {
  try {
    const url = new URL(String(value || ""));
    return ["http:", "https:"].includes(url.protocol) ? url.href : "#";
  } catch {
    return "#";
  }
}

function formatEventTime(value) {
  return String(value || "").replace("T", " ").slice(5, 16);
}

function setStatus(ok, text) {
  const dot = document.getElementById("status-dot");
  dot.className = `dot ${ok ? "ok" : "error"}`;
  document.getElementById("status-text").textContent = text;
}

function emptyOption(message) {
  return {
    title: {
      text: message,
      left: "center",
      top: "middle",
      textStyle: { color: CHART_COLORS.empty, fontSize: 13, fontWeight: "normal" },
    },
    xAxis: { show: false },
    yAxis: { show: false },
    series: [],
  };
}

function renderHotwords(items) {
  const instance = chart("hotwordChart");
  if (!items.length) {
    instance.setOption(emptyOption("暂无实时热词"), true);
    return;
  }
  const data = [...items].reverse();
  instance.setOption(
    {
      grid: { left: 84, right: 24, top: 10, bottom: 20 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      xAxis: { type: "value", axisLabel: AXIS_LABEL, splitLine: SPLIT_LINE, axisLine: AXIS_LINE },
      yAxis: {
        type: "category",
        data: data.map((item) => item.keyword),
        axisLabel: AXIS_LABEL,
        axisTick: { show: false },
        axisLine: { show: false },
      },
      series: [
        {
          type: "bar",
          data: data.map((item) => Number(item.mention_count)),
          barWidth: "58%",
          itemStyle: { color: CHART_COLORS.accent, borderRadius: [0, 4, 4, 0] },
        },
      ],
    },
    true,
  );
}

function populatePlatformFilter(items) {
  const select = document.getElementById("newsPlatform");
  const current = select.value;
  const seen = new Set();
  const options = ['<option value="">全部平台</option>'];
  items.forEach((item) => {
    const id = String(item.platform_id || "");
    if (!id || seen.has(id)) return;
    seen.add(id);
    const name = item.platform_name || id;
    options.push(`<option value="${escapeHtml(id)}">${escapeHtml(name)}</option>`);
  });
  select.innerHTML = options.join("");
  if (seen.has(current)) select.value = current;
}

function renderNews(items) {
  const container = document.getElementById("newsList");
  if (!items.length) {
    container.innerHTML = '<div class="news-empty">当前筛选下没有新闻，等待新事件或调整筛选。</div>';
    return;
  }
  container.innerHTML = items
    .map((item) => {
      const url = safeUrl(item.url || item.mobile_url);
      const title = escapeHtml(item.title);
      const platform = escapeHtml(item.platform_name || item.platform_id);
      const sentiment = escapeHtml(item.sentiment_label || "neutral");
      const rank = Number(item.news_rank ?? item.rank ?? 0);
      const time = formatEventTime(item.event_time);
      return `
        <article class="news-item">
          <div class="news-meta">
            <span class="tag">${platform}</span>
            <span>${escapeHtml(time)}</span>
            <span class="rank">#${rank}</span>
            <span class="sentiment ${sentiment}">${sentiment}</span>
          </div>
          <a class="news-title" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${title}</a>
        </article>`;
    })
    .join("");
}

function renderPlatforms(items) {
  const instance = chart("platformChart");
  if (!items.length) {
    instance.setOption(emptyOption("暂无平台报表"), true);
    return;
  }
  const names = items.map((item) => item.platform_name || item.platform_id);
  instance.setOption(
    {
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      grid: { left: 40, right: 18, top: 14, bottom: 74 },
      xAxis: {
        type: "category",
        data: names,
        axisLabel: { ...AXIS_LABEL, rotate: 30, interval: 0 },
        axisLine: AXIS_LINE,
      },
      yAxis: { type: "value", axisLabel: AXIS_LABEL, splitLine: SPLIT_LINE, axisLine: AXIS_LINE },
      series: [
        {
          type: "bar",
          data: items.map((item) => Number(item.event_count)),
          barWidth: "55%",
          itemStyle: { color: CHART_COLORS.violet, borderRadius: [4, 4, 0, 0] },
        },
      ],
    },
    true,
  );
}

function renderKeywords(items) {
  const instance = chart("keywordChart");
  if (!items.length) {
    instance.setOption(emptyOption("暂无关键词报表"), true);
    return;
  }
  const data = [...items].reverse();
  instance.setOption(
    {
      grid: { left: 84, right: 24, top: 10, bottom: 20 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      xAxis: { type: "value", axisLabel: AXIS_LABEL, splitLine: SPLIT_LINE, axisLine: AXIS_LINE },
      yAxis: {
        type: "category",
        data: data.map((item) => item.keyword),
        axisLabel: AXIS_LABEL,
        axisTick: { show: false },
        axisLine: { show: false },
      },
      series: [
        {
          type: "bar",
          data: data.map((item) => Number(item.mention_count)),
          barWidth: "58%",
          itemStyle: { color: CHART_COLORS.yellow, borderRadius: [0, 4, 4, 0] },
        },
      ],
    },
    true,
  );
}

function renderTrend(items) {
  const instance = chart("trendChart");
  if (!items.length) {
    instance.setOption(emptyOption("暂无情感趋势"), true);
    return;
  }
  const times = [...new Set(items.map((item) => item.window_end))].sort();
  const labels = ["positive", "neutral", "negative"];
  const series = labels.map((label) => ({
    name: label,
    type: "line",
    smooth: true,
    symbolSize: 4,
    lineStyle: { width: 2, color: SENTIMENT_COLORS[label] },
    itemStyle: { color: SENTIMENT_COLORS[label] },
    areaStyle: { opacity: 0.08 },
    data: times.map((time) =>
      items
        .filter((item) => item.window_end === time && item.sentiment_label === label)
        .reduce((sum, item) => sum + Number(item.event_count), 0),
    ),
  }));
  instance.setOption(
    {
      tooltip: { trigger: "axis" },
      legend: { top: 0, textStyle: { color: CHART_COLORS.muted } },
      grid: { left: 44, right: 24, top: 34, bottom: 30 },
      xAxis: {
        type: "category",
        data: times.map((time) => formatEventTime(time).slice(6)),
        axisLabel: AXIS_LABEL,
        axisLine: AXIS_LINE,
      },
      yAxis: { type: "value", axisLabel: AXIS_LABEL, splitLine: SPLIT_LINE, axisLine: AXIS_LINE },
      series,
    },
    true,
  );
}

function renderTopics(items) {
  const tbody = document.querySelector("#topicTable tbody");
  if (!items.length) {
    tbody.innerHTML = '<tr><td colspan="5" class="muted">暂无主题聚类</td></tr>';
    return;
  }
  tbody.innerHTML = items
    .map(
      (item) => `
        <tr>
          <td><span class="tag">${escapeHtml(item.method)}</span></td>
          <td>${escapeHtml(item.cluster_id)}</td>
          <td>${escapeHtml(item.cluster_name)}</td>
          <td>${Number(item.news_count).toLocaleString()}</td>
          <td>${Number(item.metric).toFixed(4)}</td>
        </tr>`,
    )
    .join("");
}

async function fetchNews() {
  const platform = document.getElementById("newsPlatform").value;
  const sentiment = document.getElementById("newsSentiment").value;
  const keyword = document.getElementById("newsKeyword").value.trim();
  const params = new URLSearchParams({ limit: "36" });
  if (platform) params.set("platform", platform);
  if (sentiment) params.set("sentiment", sentiment);
  if (keyword) params.set("keyword", keyword);
  return getJSON(`/api/realtime/news?${params.toString()}`);
}

function selectedMinutes() {
  return Number(document.getElementById("windowSelect")?.value || 30);
}

function updateWindowTitles(minutes) {
  const hotword = document.getElementById("hotwordTitle");
  const keyword = document.getElementById("keywordTitle");
  const platform = document.getElementById("platformTitle");
  const trend = document.getElementById("trendTitle");
  if (hotword) hotword.textContent = `近 ${minutes} 分钟热词 Top 20`;
  if (keyword) keyword.textContent = `近 ${minutes} 分钟关键词 Top 20`;
  if (platform) platform.textContent = `近 ${minutes} 分钟平台事件数`;
  if (trend) trend.textContent = `近 ${minutes} 分钟情感趋势`;
}

let nextRefreshAt = Date.now() + 10000;

function updateCountdowns() {
  const left = Math.max(0, Math.ceil((nextRefreshAt - Date.now()) / 1000));
  document.querySelectorAll(".refresh-countdown").forEach((el) => {
    el.textContent = `${left}s`;
  });
}

async function refreshNewsOnly() {
  try {
    const news = await fetchNews();
    renderNews(news.items || []);
    setStatus(true, "实时数据正常");
  } catch (error) {
    setStatus(false, `新闻流异常：${error.message}`);
  }
}

async function refresh() {
  try {
    const minutes = selectedMinutes();
    updateWindowTitles(minutes);
    nextRefreshAt = Date.now() + 10000;
    const [health, hotwords, platforms, keywords, trend, topics, news] =
      await Promise.all([
        getJSON("/api/health"),
        getJSON(`/api/realtime/hotwords?limit=20&minutes=${minutes}`),
        getJSON(`/api/realtime/platforms?minutes=${minutes}`),
        getJSON(`/api/realtime/keywords?limit=20&minutes=${minutes}`),
        getJSON(`/api/realtime/sentiment-trend?minutes=${minutes}`),
        getJSON("/api/offline/topics"),
        fetchNews(),
      ]);

    const db = health.db || {};
    document.getElementById("kpi-hot").textContent = Number(
      db.hotword_rows || 0,
    ).toLocaleString();
    document.getElementById("kpi-sent").textContent = Number(
      db.sentiment_rows || 0,
    ).toLocaleString();
    document.getElementById("kpi-news").textContent = Number(
      db.news_rows || 0,
    ).toLocaleString();
    document.getElementById("kpi-platform").textContent = Number(
      db.platform_rows || 0,
    ).toLocaleString();
    document.getElementById("kpi-topic").textContent = Number(
      db.topic_rows || 0,
    ).toLocaleString();

    populatePlatformFilter(platforms.items || []);
    renderHotwords(hotwords.items || []);
    renderPlatforms(platforms.items || []);
    renderNews(news.items || []);
    renderKeywords(keywords.items || []);
    renderTrend(trend.items || []);
    renderTopics(topics.items || []);

    setStatus(true, "实时数据正常");
  } catch (error) {
    setStatus(false, `接口异常：${error.message}`);
  }
}

["newsPlatform", "newsSentiment"].forEach((id) => {
  document.getElementById(id).addEventListener("change", refreshNewsOnly);
});
document.getElementById("windowSelect").addEventListener("change", () => {
  refresh();
});
document.getElementById("newsKeyword").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    refreshNewsOnly();
  }
});

window.addEventListener("resize", () => {
  Object.values(charts).forEach((instance) => instance.resize());
});

function updateClock() {
  const el = document.getElementById("last-update");
  if (el) {
    el.textContent = new Date().toLocaleTimeString("zh-CN", { hour12: false });
  }
}

updateClock();
updateCountdowns();
setInterval(() => {
  updateClock();
  updateCountdowns();
}, 1000);
initTheme();
refresh();
setInterval(refresh, 10000);
