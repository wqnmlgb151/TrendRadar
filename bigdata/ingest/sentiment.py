# coding=utf-8
"""轻量中文情感分析。

课程演示用：内置情感词典 + 否定词翻转，不依赖模型与网络。
优点是离线、可解释、结果稳定；局限是词典覆盖有限，报告中要写明。
"""

from __future__ import annotations

from typing import Iterable, Tuple

from bigdata.common.schema import Sentiment

POSITIVE_WORDS: Tuple[str, ...] = (
    "利好", "增长", "上涨", "回升", "回暖", "突破", "创新高", "新高", "成功",
    "顺利", "圆满", "优秀", "优质", "领先", "夺冠", "获奖", "表彰", "晋级",
    "胜利", "达成", "合作", "共赢", "支持", "点赞", "赞扬", "认可", "满意",
    "改善", "提升", "升级", "优化", "稳定", "安全", "可靠", "便利", "优惠",
    "免费", "惊喜", "期待", "希望", "积极", "繁荣", "发展", "复苏", "救助",
    "康复", "恢复", "暖心", "感动", "幸福", "喜悦", "利好政策", "开门红",
    "签约", "中标", "投产", "竣工", "通车", "获批", "入选", "上榜", "夺金",
)

NEGATIVE_WORDS: Tuple[str, ...] = (
    "事故", "死亡", "遇难", "受伤", "失联", "失败", "下跌", "暴跌", "亏损",
    "危机", "风险", "违规", "违法", "犯罪", "诈骗", "欺骗", "造假", "腐败",
    "污染", "疫情", "灾害", "地震", "火灾", "爆炸", "冲突", "战争", "袭击",
    "争议", "批评", "谴责", "投诉", "维权", "裁员", "失业", "破产", "罚款",
    "处罚", "逮捕", "起诉", "泄露", "崩溃", "故障", "延误", "取消", "恶化",
    "恐慌", "担忧", "愤怒", "失望", "悲剧", "质疑", "抵制", "停摆", "召回",
    "塌方", "溺水", "中毒", "感染", "重症", "求助", "困难", "紧张", "恶化",
)

NEGATIONS: Tuple[str, ...] = ("不", "没", "无", "未", "非", "别", "勿", "莫", "否")

DEFAULT_THRESHOLD = 0.15


def _count_polarity(
    text: str,
    words: Iterable[str],
    base: int,
) -> tuple[int, int]:
    """返回 (极性得分, 命中次数)；否定词会把 base 取反。"""
    score = 0
    hits = 0
    for word in words:
        start = 0
        while True:
            index = text.find(word, start)
            if index < 0:
                break
            prefix = text[max(0, index - 4) : index]
            negated = any(negation in prefix for negation in NEGATIONS)
            score += -base if negated else base
            hits += 1
            start = index + len(word)
    return score, hits


def analyze_sentiment(
    title: str,
    threshold: float = DEFAULT_THRESHOLD,
) -> Sentiment:
    """返回三分类情感与 [-1, 1] 分数。"""
    text = (title or "").strip()
    if not text:
        return Sentiment("neutral", 0.0, "lexicon-v1")

    positive_score, positive_hits = _count_polarity(text, POSITIVE_WORDS, base=1)
    negative_score, negative_hits = _count_polarity(text, NEGATIVE_WORDS, base=-1)
    hits = positive_hits + negative_hits
    if hits == 0:
        return Sentiment("neutral", 0.0, "lexicon-v1")

    score = round((positive_score + negative_score) / hits, 3)
    if score >= threshold:
        label = "positive"
    elif score <= -threshold:
        label = "negative"
    else:
        label = "neutral"
    return Sentiment(label, score, "lexicon-v1")
