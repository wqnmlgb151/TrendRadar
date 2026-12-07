# coding=utf-8
"""标题分词。

优先使用 jieba；未安装时退化为「英文/数字 + 中文二元组」，
保证 Producer 在没有重依赖时也能跑通与测试。
"""

from __future__ import annotations

import re
from typing import List, Optional

try:  # pragma: no cover - 环境相关
    import jieba

    HAS_JIEBA = True
except ImportError:  # pragma: no cover
    jieba = None  # type: ignore[assignment]
    HAS_JIEBA = False

STOPWORDS = frozenset(
    {
        "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一",
        "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着",
        "没有", "看", "好", "自己", "这", "那", "来", "被", "与", "为", "对",
        "将", "从", "以", "及", "等", "但", "或", "而", "于", "中", "由",
        "可", "可以", "已", "已经", "还", "更", "最", "再", "因为", "所以",
        "如果", "虽然", "然而", "什么", "怎么", "如何", "哪", "哪些", "多少",
        "几", "这个", "那个", "他们", "她们", "我们", "你们", "大家", "这样",
        "那样", "怎样", "这么", "那么", "非常", "特别", "应该", "可能",
        "能够", "需要", "必须", "一定", "肯定", "确实", "正在", "曾经",
        "将要", "即将", "刚刚", "马上", "立刻", "回应", "发布", "表示",
        "称", "曝", "官方", "最新", "重磅", "突发", "热搜", "刷屏", "引发",
        "关注", "网友", "评论", "转发", "点赞", "视频", "图片", "记者",
        "报道", "消息", "今天", "昨日", "今年", "目前", "现在",
    }
)

_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_+#.\-]*|\d+(?:\.\d+)?|[一-鿿]+")
_CHINESE_RE = re.compile(r"^[一-鿿]+$")


def _fallback_tokens(text: str) -> List[str]:
    tokens: List[str] = []
    for match in _TOKEN_RE.finditer(text):
        part = match.group(0)
        if _CHINESE_RE.match(part):
            if len(part) <= 2:
                tokens.append(part)
            else:
                tokens.extend(part[index : index + 2] for index in range(len(part) - 1))
        else:
            tokens.append(part)
    return tokens


def _keep(token: str) -> bool:
    if not token or token in STOPWORDS:
        return False
    if token.isdigit():
        return False
    if len(token) < 2:
        return False
    return any(ch.isalnum() or "一" <= ch <= "鿿" for ch in token)


def tokenize(
    text: str,
    use_jieba: Optional[bool] = None,
    max_tokens: int = 50,
) -> List[str]:
    """清洗并分词；去重、去停用词、限制长度。"""
    cleaned = _URL_RE.sub(" ", text or "")
    run_jieba = HAS_JIEBA if use_jieba is None else (use_jieba and HAS_JIEBA)

    if run_jieba and jieba is not None:
        raw = jieba.lcut(cleaned, cut_all=False)
    else:
        raw = _fallback_tokens(cleaned)

    result: List[str] = []
    seen = set()
    for token in raw:
        normalized = token.strip().lower()
        if normalized in seen or not _keep(normalized):
            continue
        seen.add(normalized)
        result.append(normalized)
        if len(result) >= max_tokens:
            break
    return result
