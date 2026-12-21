/* TrendRadar 大数据大屏：10 秒刷新，读取 FastAPI。 */
const charts = {};
const THEME_KEY = "trendradar-theme";
const LANG_KEY = "trendradar-lang";
const WINDOW_KEY = "trendradar-window";
let windowSettings = { mode: "recent", minutes: 30, start: "", end: "" };
let currentLang = "zh";

const I18N = {
  zh: {
    title: "TrendRadar · 热点舆情大数据平台",
    connecting: "连接中…",
    refreshHint: "数据 10 秒",
    kpiHot: "实时热词行",
    kpiSent: "实时情感行",
    kpiNews: "新闻流行",
    kpiPlatform: "平台报表行",
    kpiTopic: "主题聚类行",
    language: "语言",
    theme: "主题",
    themeAria: "主题颜色",
    themeMidnight: "极夜蓝",
    themeObsidian: "曜石黑",
    themeEmerald: "森系绿",
    themeCrimson: "赤霞红",
    themePaper: "纸墨浅色",
    window: "统计窗口",
    windowAria: "统计窗口",
    min5: "5 分钟",
    min15: "15 分钟",
    min30: "30 分钟",
    min60: "60 分钟",
    windowNote: "仅影响图表查询范围",
    windowUnit: "分钟",
    windowRecent: "最近 N 分钟",
    windowRange: "指定时间段",
    windowModeAria: "统计窗口模式",
    windowStartAria: "开始时间",
    windowEndAria: "结束时间",
    to: "至",
    windowInvalid: "请输入 1–43200 分钟",
    windowInvalidRange: "请选择有效的开始和结束时间，且开始早于结束",
    hotwordBase: "热词 Top 20",
    keywordBase: "关键词 Top 20",
    platformBase: "平台事件数",
    trendBase: "情感趋势",
    apply: "应用",
    collectInterval: "采集间隔",
    collectAria: "采集间隔",
    collectNextIdle: "下次采集 --",
    collectNextAt: (t) => `下次采集 ${t}`,
    collectRunning: "采集中…",
    collectSaved: (n) => `采集间隔已设为 ${n} 分钟`,
    collectError: (m) => `采集间隔保存失败：${m}`,
    min1: "1 分钟",
    min10: "10 分钟",
    newsTitle: "实时新闻流",
    platformAria: "平台",
    allPlatforms: "全部平台",
    sentimentAria: "情感",
    allSentiments: "全部情感",
    sentimentPositive: "正面",
    sentimentNeutral: "中性",
    sentimentNegative: "负面",
    searchPlaceholder: "搜索标题，回车过滤",
    hotwordTitle: (n) => `近 ${n} 分钟热词 Top 20`,
    keywordTitle: (n) => `近 ${n} 分钟关键词 Top 20`,
    platformTitle: (n) => `近 ${n} 分钟平台事件数`,
    trendTitle: (n) => `近 ${n} 分钟情感趋势`,
    topicTitle: "离线主题聚类（KMeans / LDA）",
    thMethod: "方法",
    thCluster: "簇 / 主题",
    thName: "名称",
    thNews: "新闻数",
    thMetric: "指标",
    footerSource: "数据源：TrendRadar 热榜事件",
    footerRefresh: "刷新：10 秒",
    emptyHot: "暂无实时热词",
    emptyPlatform: "暂无平台报表",
    emptyKeyword: "暂无关键词报表",
    emptyTrend: "暂无情感趋势",
    emptyTopic: "暂无主题聚类",
    emptyNews: "当前筛选下没有新闻，等待新事件或调整筛选。",
    statusOk: "实时数据正常",
    newsError: (m) => `新闻流异常：${m}`,
    apiError: (m) => `接口异常：${m}`,
    countdown: (n) => `${n}秒`,
    sentiment_positive: "正面",
    sentiment_neutral: "中性",
    sentiment_negative: "负面",
    method_kmeans: "KMeans",
    method_lda: "LDA",
    platforms: {
      baidu: "百度热搜",
      "bilibili-hot-search": "哔哩哔哩热搜",
      "cls-hot": "财联社热门",
      douyin: "抖音",
      ifeng: "凤凰网",
      thepaper: "澎湃新闻",
      tieba: "贴吧",
      toutiao: "今日头条",
      "wallstreetcn-hot": "华尔街见闻",
      weibo: "微博",
      zhihu: "知乎",
    },
  },
  en: {
    title: "TrendRadar · Hot-Opinion Big Data Platform",
    connecting: "Connecting…",
    refreshHint: "Data 10s",
    kpiHot: "Realtime Hotword Rows",
    kpiSent: "Realtime Sentiment Rows",
    kpiNews: "News Feed Rows",
    kpiPlatform: "Platform Report Rows",
    kpiTopic: "Topic Cluster Rows",
    language: "Language",
    theme: "Theme",
    themeAria: "Theme color",
    themeMidnight: "Midnight",
    themeObsidian: "Obsidian",
    themeEmerald: "Emerald",
    themeCrimson: "Crimson",
    themePaper: "Paper",
    window: "Window",
    windowAria: "Statistics window",
    min5: "5 min",
    min15: "15 min",
    min30: "30 min",
    min60: "60 min",
    windowNote: "Chart lookback only",
    windowUnit: "min",
    windowRecent: "Last N minutes",
    windowRange: "Custom range",
    windowModeAria: "Statistics window mode",
    windowStartAria: "Start time",
    windowEndAria: "End time",
    to: "to",
    windowInvalid: "Enter a value from 1 to 43200 minutes",
    windowInvalidRange: "Choose a valid start and end time; start must be earlier than end",
    hotwordBase: "Top 20 Hotwords",
    keywordBase: "Top 20 Keywords",
    platformBase: "Platform Events",
    trendBase: "Sentiment Trend",
    apply: "Apply",
    collectInterval: "Collect interval",
    collectAria: "Collect interval",
    collectNextIdle: "Next collect --",
    collectNextAt: (t) => `Next collect ${t}`,
    collectRunning: "Collecting…",
    collectSaved: (n) => `Collect interval set to ${n} min`,
    collectError: (m) => `Failed to save collect interval: ${m}`,
    min1: "1 min",
    min10: "10 min",
    newsTitle: "Realtime News Feed",
    platformAria: "Platform",
    allPlatforms: "All platforms",
    sentimentAria: "Sentiment",
    allSentiments: "All sentiments",
    sentimentPositive: "Positive",
    sentimentNeutral: "Neutral",
    sentimentNegative: "Negative",
    searchPlaceholder: "Search titles, press Enter",
    hotwordTitle: (n) => `Top 20 Hotwords · Last ${n} min`,
    keywordTitle: (n) => `Top 20 Keywords · Last ${n} min`,
    platformTitle: (n) => `Platform Events · Last ${n} min`,
    trendTitle: (n) => `Sentiment Trend · Last ${n} min`,
    topicTitle: "Offline Topic Clustering (KMeans / LDA)",
    thMethod: "Method",
    thCluster: "Cluster / Topic",
    thName: "Name",
    thNews: "News Count",
    thMetric: "Metric",
    footerSource: "Source: TrendRadar hot-list events",
    footerRefresh: "Refresh: 10s",
    emptyHot: "No realtime hotwords",
    emptyPlatform: "No platform report",
    emptyKeyword: "No keyword report",
    emptyTrend: "No sentiment trend",
    emptyTopic: "No topic clusters",
    emptyNews: "No news matches the current filters. Waiting for new events or adjust filters.",
    statusOk: "Realtime data OK",
    newsError: (m) => `News feed error: ${m}`,
    apiError: (m) => `API error: ${m}`,
    countdown: (n) => `${n}s`,
    sentiment_positive: "Positive",
    sentiment_neutral: "Neutral",
    sentiment_negative: "Negative",
    method_kmeans: "KMeans",
    method_lda: "LDA",
    platforms: {
      baidu: "Baidu Hot Search",
      "bilibili-hot-search": "Bilibili Hot Search",
      "cls-hot": "CLS Hot",
      douyin: "Douyin",
      ifeng: "IFeng",
      thepaper: "The Paper",
      tieba: "Tieba",
      toutiao: "Toutiao",
      "wallstreetcn-hot": "WallstreetCN",
      weibo: "Weibo",
      zhihu: "Zhihu",
    },
  },
};

function tr(key, ...args) {
  const dict = I18N[currentLang] || I18N.zh;
  const value = dict[key] ?? I18N.zh[key] ?? key;
  return typeof value === "function" ? value(...args) : value;
}

function sentimentLabel(value) {
  const key = String(value || "neutral");
  return tr("sentiment_" + key);
}

function platformLabel(item) {
  const id = String(item.platform_id || "");
  const map = (I18N[currentLang] || I18N.zh).platforms || {};
  return map[id] || item.platform_name || id;
}

function methodLabel(value) {
  const key = "method_" + String(value || "");
  return tr(key);
}

function applyLanguage(lang) {
  currentLang = lang === "en" ? "en" : "zh";
  document.documentElement.lang = currentLang === "zh" ? "zh-CN" : "en";
  document.documentElement.dataset.lang = currentLang;
  document.title = tr("title");
  const select = document.getElementById("langSelect");
  if (select) select.value = currentLang;
  try {
    localStorage.setItem(LANG_KEY, currentLang);
  } catch (error) {
    /* 隐私模式下忽略本地存储失败 */
  }
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = tr(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.setAttribute("placeholder", tr(el.dataset.i18nPlaceholder));
  });
  document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
    el.setAttribute("aria-label", tr(el.dataset.i18nAria));
  });
  const topicTitle = document.getElementById("topicTitle");
  if (topicTitle) topicTitle.textContent = tr("topicTitle");
  updateWindowTitles();
  updateCountdowns();
  if (lastCollectConfig) renderCollectConfig(lastCollectConfig);
}

function initLanguage() {
  const select = document.getElementById("langSelect");
  let saved = "zh";
  try {
    saved = localStorage.getItem(LANG_KEY) || "zh";
  } catch (error) {
    saved = "zh";
  }
  applyLanguage(saved);
  if (select) {
    select.addEventListener("change", () => {
      applyLanguage(select.value);
      refresh();
    });
  }
}

const SENTIMENT_COLORS = {
  positive: "#34d399",
  neutral: "#94a3b8",
  negative: "#f87171",
};
let AXIS_LABEL = { color: "#94a3b8", fontSize: 11 };
let SPLIT_LINE = { lineStyle: { color: "rgba(148,163,184,0.12)" } };
let AXIS_LINE = { lineStyle: { color: "rgba(148,163,184,0.3)" } };
let lastCollectConfig = null;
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
    instance.setOption(emptyOption(tr("emptyHot")), true);
    return;
  }
  const data = [...items].reverse();
  instance.setOption(
    {
      grid: { left: 84, right: 24, top: 28, bottom: 20 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      xAxis: { type: "value", axisLabel: AXIS_LABEL, splitLine: SPLIT_LINE, axisLine: AXIS_LINE },
      yAxis: {
        type: "category",
        data: data.map((item) => item.keyword),
        axisLabel: { ...AXIS_LABEL, interval: 0 },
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
  const options = [`<option value="">${escapeHtml(tr("allPlatforms"))}</option>`];
  items.forEach((item) => {
    const id = String(item.platform_id || "");
    if (!id || seen.has(id)) return;
    seen.add(id);
    const name = platformLabel(item);
    options.push(`<option value="${escapeHtml(id)}">${escapeHtml(name)}</option>`);
  });
  select.innerHTML = options.join("");
  if (seen.has(current)) select.value = current;
}

function renderNews(items) {
  const container = document.getElementById("newsList");
  if (!items.length) {
    container.innerHTML = `<div class="news-empty">${escapeHtml(tr("emptyNews"))}</div>`;
    return;
  }
  container.innerHTML = items
    .map((item) => {
      const url = safeUrl(item.url || item.mobile_url);
      const title = escapeHtml(item.title);
      const platform = escapeHtml(platformLabel(item));
      const sentimentKey = item.sentiment_label || "neutral";
      const sentiment = escapeHtml(sentimentLabel(sentimentKey));
      const rank = Number(item.news_rank ?? item.rank ?? 0);
      const time = formatEventTime(item.event_time);
      return `
        <article class="news-item">
          <div class="news-meta">
            <span class="tag">${platform}</span>
            <span>${escapeHtml(time)}</span>
            <span class="rank">#${rank}</span>
            <span class="sentiment ${sentimentKey}">${sentiment}</span>
          </div>
          <a class="news-title" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${title}</a>
        </article>`;
    })
    .join("");
}

function renderPlatforms(items) {
  const instance = chart("platformChart");
  if (!items.length) {
    instance.setOption(emptyOption(tr("emptyPlatform")), true);
    return;
  }
  const names = items.map((item) => platformLabel(item));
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
    instance.setOption(emptyOption(tr("emptyKeyword")), true);
    return;
  }
  const data = [...items].reverse();
  instance.setOption(
    {
      grid: { left: 84, right: 24, top: 28, bottom: 20 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      xAxis: { type: "value", axisLabel: AXIS_LABEL, splitLine: SPLIT_LINE, axisLine: AXIS_LINE },
      yAxis: {
        type: "category",
        data: data.map((item) => item.keyword),
        axisLabel: { ...AXIS_LABEL, interval: 0 },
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

function parseReportMinute(value) {
  const match = String(value || "").match(/(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  if (!match) return null;
  const [, y, mo, d, h, mi] = match;
  return {
    key: `${y}-${mo}-${d}T${h}:${mi}`,
    label: `${h}:${mi}`,
    ts: Date.UTC(Number(y), Number(mo) - 1, Number(d), Number(h), Number(mi)),
  };
}

function buildTrendBuckets(items, windowInfo) {
  const parsed = items
    .map((item) => parseReportMinute(item.report_time || item.window_end))
    .filter(Boolean);
  let start = parseReportMinute(windowInfo.start_ts);
  let end = parseReportMinute(windowInfo.end_ts);
  if ((!start || !end) && parsed.length) {
    const tsList = parsed.map((item) => item.ts);
    start = { ts: Math.min(...tsList) };
    end = { ts: Math.max(...tsList) };
  }
  if (!start || !end || end.ts < start.ts) {
    const uniq = [...new Map(parsed.map((item) => [item.key, item])).values()].sort((a, b) => a.ts - b.ts);
    return { startTs: uniq[0]?.ts || 0, step: 60000, buckets: uniq.map((item, index) => ({ key: String(index), label: item.label })) };
  }
  const span = end.ts - start.ts;
  let step = 60000;
  if (span > 60 * 60000) step = 5 * 60000;
  if (span > 6 * 60 * 60000) step = 15 * 60000;
  if (span > 24 * 60 * 60000) step = 60 * 60000;
  if (span > 7 * 24 * 60 * 60000) step = 24 * 60 * 60000;
  const multiDay = span > 24 * 60 * 60000;
  const buckets = [];
  for (let ts = start.ts; ts <= end.ts; ts += step) {
    const date = new Date(ts);
    const hh = String(date.getUTCHours()).padStart(2, "0");
    const mm = String(date.getUTCMinutes()).padStart(2, "0");
    const mo = String(date.getUTCMonth() + 1).padStart(2, "0");
    const dd = String(date.getUTCDate()).padStart(2, "0");
    buckets.push({
      key: String(buckets.length),
      label: multiDay ? `${mo}-${dd} ${hh}:${mm}` : `${hh}:${mm}`,
    });
  }
  return { startTs: start.ts, step, buckets };
}

function renderTrend(items, windowInfo = {}) {
  const instance = chart("trendChart");
  if (!items.length) {
    instance.setOption(emptyOption(tr("emptyTrend")), true);
    return;
  }
  const { startTs, step, buckets } = buildTrendBuckets(items, windowInfo);
  const labels = ["positive", "neutral", "negative"];
  const byBucket = new Map();
  items.forEach((item) => {
    const parsed = parseReportMinute(item.report_time || item.window_end);
    if (!parsed || !step) return;
    const index = Math.floor((parsed.ts - startTs) / step);
    if (index < 0 || index >= buckets.length) return;
    const key = String(index);
    if (!byBucket.has(key)) {
      byBucket.set(key, { positive: 0, neutral: 0, negative: 0 });
    }
    const bucket = byBucket.get(key);
    const sentiment = item.sentiment_label || "neutral";
    bucket[sentiment] = (bucket[sentiment] || 0) + Number(item.event_count || 0);
  });
  const series = labels.map((label) => ({
    name: sentimentLabel(label),
    type: "line",
    smooth: true,
    symbolSize: 5,
    connectNulls: true,
    lineStyle: { width: 2, color: SENTIMENT_COLORS[label] },
    itemStyle: { color: SENTIMENT_COLORS[label] },
    areaStyle: { opacity: 0.08 },
    data: buckets.map((_, index) => (byBucket.get(String(index)) || {})[label] || 0),
  }));
  instance.setOption(
    {
      tooltip: { trigger: "axis" },
      legend: { top: 0, textStyle: { color: CHART_COLORS.muted } },
      grid: { left: 44, right: 24, top: 34, bottom: 30 },
      xAxis: {
        type: "category",
        data: buckets.map((bucket) => bucket.label),
        axisLabel: { ...AXIS_LABEL, hideOverlap: true },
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
    tbody.innerHTML = `<tr><td colspan="5" class="muted">${escapeHtml(tr("emptyTopic"))}</td></tr>`;
    return;
  }
  tbody.innerHTML = items
    .map(
      (item) => `
        <tr>
          <td><span class="tag">${escapeHtml(methodLabel(item.method))}</span></td>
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

function clampMinutes(value) {
  const raw = Number(value);
  if (!Number.isFinite(raw)) return 30;
  return Math.max(1, Math.min(43200, Math.round(raw)));
}

function localInputValue(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function normalizeLocalValue(value) {
  const match = String(value || "").match(/(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})/);
  return match ? `${match[1]}T${match[2]}` : "";
}

function ensureRangeDefaults() {
  if (windowSettings.start && windowSettings.end) return;
  const end = new Date();
  const start = new Date(end.getTime() - 60 * 60 * 1000);
  windowSettings.start = localInputValue(start);
  windowSettings.end = localInputValue(end);
}

function loadWindowSettings() {
  {
    let saved = null;
    try {
      saved = localStorage.getItem(WINDOW_KEY);
    } catch (error) {
      saved = null;
    }
    let parsed = null;
    try {
      parsed = saved ? JSON.parse(saved) : null;
    } catch (error) {
      parsed = saved;
    }
    if (typeof parsed === "string" || typeof parsed === "number") {
      return { mode: "recent", minutes: clampMinutes(parsed), start: "", end: "" };
    }
    const cfg = {
      mode: parsed && parsed.mode === "range" ? "range" : "recent",
      minutes: clampMinutes(parsed && parsed.minutes),
      start: normalizeLocalValue(parsed && parsed.start),
      end: normalizeLocalValue(parsed && parsed.end),
    };
    if (cfg.mode === "range" && (!cfg.start || !cfg.end)) {
      const end = new Date();
      const start = new Date(end.getTime() - 60 * 60 * 1000);
      cfg.start = localInputValue(start);
      cfg.end = localInputValue(end);
    }
    return cfg;
  }
  return { mode: "recent", minutes: 30, start: "", end: "" };
}

function saveWindowSettings() {
  try {
    localStorage.setItem(WINDOW_KEY, JSON.stringify(windowSettings));
  } catch (error) {
    /* 隐私模式下忽略本地存储失败 */
  }
}

function selectedMinutes() {
  return clampMinutes(windowSettings.minutes);
}

function windowRangeLabel() {
  if (windowSettings.mode !== "range") return "";
  const fmt = (value) => String(value || "").replace("T", " ").slice(5, 16);
  return `${fmt(windowSettings.start)} ${tr("to")} ${fmt(windowSettings.end)}`;
}

function windowQueryParams() {
  if (windowSettings.mode === "range") {
    return `start=${encodeURIComponent(windowSettings.start)}&end=${encodeURIComponent(windowSettings.end)}`;
  }
  return `minutes=${encodeURIComponent(selectedMinutes())}`;
}

function syncWindowInputs() {
  const mode = document.getElementById("windowMode");
  const minutes = document.getElementById("windowMinutes");
  const start = document.getElementById("windowStart");
  const end = document.getElementById("windowEnd");
  const recentBox = document.getElementById("windowRecentBox");
  const rangeBox = document.getElementById("windowRangeBox");
  if (mode) mode.value = windowSettings.mode;
  if (minutes) minutes.value = String(selectedMinutes());
  if (start) start.value = windowSettings.start || "";
  if (end) end.value = windowSettings.end || "";
  if (recentBox) recentBox.hidden = windowSettings.mode !== "recent";
  if (rangeBox) rangeBox.hidden = windowSettings.mode !== "range";
}

function updateWindowTitles() {
  const hotword = document.getElementById("hotwordTitle");
  const keyword = document.getElementById("keywordTitle");
  const platform = document.getElementById("platformTitle");
  const trend = document.getElementById("trendTitle");
  const range = windowRangeLabel();
  if (range) {
    const suffix = currentLang === "zh" ? `（${range}）` : ` (${range})`;
    if (hotword) hotword.textContent = tr("hotwordBase") + suffix;
    if (keyword) keyword.textContent = tr("keywordBase") + suffix;
    if (platform) platform.textContent = tr("platformBase") + suffix;
    if (trend) trend.textContent = tr("trendBase") + suffix;
  } else {
    const minutes = selectedMinutes();
    if (hotword) hotword.textContent = tr("hotwordTitle", minutes);
    if (keyword) keyword.textContent = tr("keywordTitle", minutes);
    if (platform) platform.textContent = tr("platformTitle", minutes);
    if (trend) trend.textContent = tr("trendTitle", minutes);
  }
}

let nextRefreshAt = Date.now() + 10000;

function updateCountdowns() {
  const left = Math.max(0, Math.ceil((nextRefreshAt - Date.now()) / 1000));
  document.querySelectorAll(".refresh-countdown").forEach((el) => {
    el.textContent = tr("countdown", left);
  });
}

async function refreshNewsOnly() {
  try {
    const news = await fetchNews();
    renderNews(news.items || []);
    setStatus(true, tr("statusOk"));
  } catch (error) {
    setStatus(false, tr("newsError", error.message));
  }
}

async function refresh() {
  try {
    const query = windowQueryParams();
    updateWindowTitles();
    nextRefreshAt = Date.now() + 10000;
    const [health, hotwords, platforms, keywords, trend, topics, collect, news] =
      await Promise.all([
        getJSON("/api/health"),
        getJSON(`/api/realtime/hotwords?limit=20&${query}`),
        getJSON(`/api/realtime/platforms?${query}`),
        getJSON(`/api/realtime/keywords?limit=20&${query}`),
        getJSON(`/api/realtime/sentiment-trend?${query}`),
        getJSON("/api/offline/topics"),
        getJSON("/api/config/collect"),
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
    renderTrend(trend.items || [], trend.window || {});
    renderTopics(topics.items || []);
    renderCollectConfig(collect);

    setStatus(true, tr("statusOk"));
  } catch (error) {
    setStatus(false, tr("apiError", error.message));
  }
}

["newsPlatform", "newsSentiment"].forEach((id) => {
  document.getElementById(id).addEventListener("change", refreshNewsOnly);
});
function applyWindowFromInputs() {
  const modeSelect = document.getElementById("windowMode");
  const mode = modeSelect ? modeSelect.value : "recent";
  if (mode === "range") {
    const start = normalizeLocalValue(document.getElementById("windowStart")?.value);
    const end = normalizeLocalValue(document.getElementById("windowEnd")?.value);
    if (!start || !end || start >= end) {
      setStatus(false, tr("windowInvalidRange"));
      return;
    }
    windowSettings = { mode: "range", minutes: selectedMinutes(), start, end };
  } else {
    const raw = Number(document.getElementById("windowMinutes")?.value);
    if (!Number.isFinite(raw) || raw < 1 || raw > 43200) {
      setStatus(false, tr("windowInvalid"));
      return;
    }
    windowSettings = { mode: "recent", minutes: clampMinutes(raw), start: windowSettings.start, end: windowSettings.end };
  }
  saveWindowSettings();
  syncWindowInputs();
  updateWindowTitles();
  refresh();
}

function initWindow() {
  windowSettings = loadWindowSettings();
  const modeSelect = document.getElementById("windowMode");
  if (!modeSelect) return;
  if (windowSettings.mode === "range") ensureRangeDefaults();
  syncWindowInputs();

  modeSelect.addEventListener("change", () => {
    windowSettings.mode = modeSelect.value === "range" ? "range" : "recent";
    if (windowSettings.mode === "range") ensureRangeDefaults();
    syncWindowInputs();
    updateWindowTitles();
    refresh();
  });

  const apply = () => applyWindowFromInputs();
  document.getElementById("windowApply")?.addEventListener("click", apply);
  ["windowMinutes", "windowStart", "windowEnd"].forEach((id) => {
    const input = document.getElementById(id);
    if (!input) return;
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        apply();
      }
    });
  });
}


function renderCollectConfig(cfg) {
  lastCollectConfig = cfg;
  const select = document.getElementById("collectInterval");
  if (select && cfg && cfg.interval_minutes) {
    if ([...select.options].some((option) => option.value === String(cfg.interval_minutes))) {
      select.value = String(cfg.interval_minutes);
    }
  }
  const label = document.getElementById("collectNext");
  if (!label) return;
  if (!cfg) {
    label.textContent = tr("collectNextIdle");
  } else if (cfg.running) {
    label.textContent = tr("collectRunning");
  } else if (cfg.next_run_at) {
    const date = new Date(cfg.next_run_at);
    const time = Number.isNaN(date.getTime())
      ? "--"
      : date.toLocaleTimeString("zh-CN", { hour12: false });
    label.textContent = tr("collectNextAt", time);
  } else {
    label.textContent = tr("collectNextIdle");
  }
}

async function updateCollectInterval() {
  const select = document.getElementById("collectInterval");
  if (!select) return;
  const minutes = Number(select.value);
  try {
    const response = await fetch(`/api/config/collect?interval_minutes=${encodeURIComponent(minutes)}`, {
      method: "POST",
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const cfg = await response.json();
    renderCollectConfig(cfg);
    setStatus(true, tr("collectSaved", cfg.interval_minutes));
  } catch (error) {
    setStatus(false, tr("collectError", error.message));
  }
}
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
initWindow();
const collectSelect = document.getElementById("collectInterval");
if (collectSelect) collectSelect.addEventListener("change", updateCollectInterval);
initLanguage();
initTheme();
refresh();
setInterval(refresh, 10000);
