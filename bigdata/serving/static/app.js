/* TrendRadar 大数据大屏：10 秒刷新，读取 FastAPI。 */
const charts = {};
const SENTIMENT_COLORS = {
  positive: "#34d399",
  neutral: "#94a3b8",
  negative: "#f87171",
};
const AXIS_LABEL = { color: "#94a3b8", fontSize: 11 };
const SPLIT_LINE = { lineStyle: { color: "rgba(148,163,184,0.12)" } };
const AXIS_LINE = { lineStyle: { color: "rgba(148,163,184,0.3)" } };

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
      textStyle: { color: "#64748b", fontSize: 13, fontWeight: "normal" },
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
          itemStyle: { color: "#38bdf8", borderRadius: [0, 4, 4, 0] },
        },
      ],
    },
    true,
  );
}

function renderSentiment(items) {
  const instance = chart("sentimentChart");
  if (!items.length) {
    instance.setOption(emptyOption("暂无实时情感数据"), true);
    return;
  }
  const platforms = [...new Set(items.map((item) => item.platform_id))];
  const labels = ["positive", "neutral", "negative"];
  const series = labels.map((label) => ({
    name: label,
    type: "bar",
    stack: "total",
    barWidth: "56%",
    itemStyle: { color: SENTIMENT_COLORS[label] },
    data: platforms.map((platform) =>
      items
        .filter((item) => item.platform_id === platform && item.sentiment_label === label)
        .reduce((sum, item) => sum + Number(item.event_count), 0),
    ),
  }));
  instance.setOption(
    {
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { top: 0, textStyle: { color: "#94a3b8" } },
      grid: { left: 40, right: 16, top: 34, bottom: 68 },
      xAxis: {
        type: "category",
        data: platforms,
        axisLabel: { ...AXIS_LABEL, rotate: 24, interval: 0 },
        axisLine: AXIS_LINE,
      },
      yAxis: { type: "value", axisLabel: AXIS_LABEL, splitLine: SPLIT_LINE, axisLine: AXIS_LINE },
      series,
    },
    true,
  );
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
          itemStyle: { color: "#a78bfa", borderRadius: [4, 4, 0, 0] },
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
          itemStyle: { color: "#fbbf24", borderRadius: [0, 4, 4, 0] },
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
  const hours = [...new Set(items.map((item) => item.hr))].sort();
  const labels = ["positive", "neutral", "negative"];
  const series = labels.map((label) => ({
    name: label,
    type: "line",
    smooth: true,
    symbolSize: 4,
    lineStyle: { width: 2, color: SENTIMENT_COLORS[label] },
    itemStyle: { color: SENTIMENT_COLORS[label] },
    areaStyle: { opacity: 0.08 },
    data: hours.map((hour) =>
      items
        .filter((item) => item.hr === hour && item.sentiment_label === label)
        .reduce((sum, item) => sum + Number(item.event_count), 0),
    ),
  }));
  instance.setOption(
    {
      tooltip: { trigger: "axis" },
      legend: { top: 0, textStyle: { color: "#94a3b8" } },
      grid: { left: 44, right: 24, top: 34, bottom: 30 },
      xAxis: { type: "category", data: hours, axisLabel: AXIS_LABEL, axisLine: AXIS_LINE },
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

async function refresh() {
  try {
    const [health, hotwords, sentiment, platforms, keywords, trend, topics] =
      await Promise.all([
        getJSON("/api/health"),
        getJSON("/api/realtime/hotwords?limit=20"),
        getJSON("/api/realtime/sentiment"),
        getJSON("/api/offline/platform-activity"),
        getJSON("/api/offline/keywords?limit=20"),
        getJSON("/api/offline/sentiment-trend"),
        getJSON("/api/offline/topics"),
      ]);

    const db = health.db || {};
    document.getElementById("kpi-hot").textContent = Number(
      db.hotword_rows || 0,
    ).toLocaleString();
    document.getElementById("kpi-sent").textContent = Number(
      db.sentiment_rows || 0,
    ).toLocaleString();
    document.getElementById("kpi-platform").textContent = Number(
      db.platform_rows || 0,
    ).toLocaleString();
    document.getElementById("kpi-topic").textContent = Number(
      db.topic_rows || 0,
    ).toLocaleString();

    renderHotwords(hotwords.items || []);
    renderSentiment(sentiment.items || []);
    renderPlatforms(platforms.items || []);
    renderKeywords(keywords.items || []);
    renderTrend(trend.items || []);
    renderTopics(topics.items || []);

    setStatus(true, "实时数据正常");
    document.getElementById("last-update").textContent = new Date().toLocaleTimeString(
      "zh-CN",
      { hour12: false },
    );
  } catch (error) {
    setStatus(false, `接口异常：${error.message}`);
  }
}

window.addEventListener("resize", () => {
  Object.values(charts).forEach((instance) => instance.resize());
});

refresh();
setInterval(refresh, 10000);
