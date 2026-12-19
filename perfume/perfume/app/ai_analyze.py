"""사용자가 쓴 문장을 향·가격 카테고리로 바꾼다.

ANTHROPIC_API_KEY가 있으면 AI(Claude)가, 없거나 실패하면 키워드 규칙이 분석한다.
AI는 카테고리만 고르고 상품은 쇼핑 API나 DB에서 찾으므로, 없는 향수를 지어낼 수 없다.
"""
import json
import os
import re

import requests

from .categories import MAX_SCENTS, PRICE_MAX, SCENTS, fix_price

CHEAP_WORDS = ["저렴", "싼", "가성비", "학생"]
LUXURY_WORDS = ["고급", "비싼", "니치", "명품"]


def find_price(text):
    """문장에서 (최저, 최고) 가격을 만원 단위로 찾는다. 예: '5만원 이하' -> (0, 5)"""
    between = re.search(r"(\d+)\s*만?\s*원?\s*(?:~|-|에서|부터)\s*(\d+)\s*만", text)
    if between:
        return fix_price(*between.groups())
    amount = re.search(r"(\d+)\s*만\s*원?\s*(이상|넘|부터|대)?", text)
    if amount:
        value, word = int(amount[1]), amount[2]
        if word == "대":  # '5만원대'는 5만~6만, '10만원대'는 10만~20만
            return fix_price(value, value + (10 if value % 10 == 0 else 1))
        return fix_price(value, PRICE_MAX) if word else fix_price(0, value)
    if any(w in text for w in CHEAP_WORDS):
        return 0, 7
    if any(w in text for w in LUXURY_WORDS):
        return 15, PRICE_MAX
    return 0, PRICE_MAX


def analyze_by_keyword(text):
    """향마다 적어 둔 단어(scents.json의 words)가 문장에 있는지 찾는다."""
    joined = text.replace(" ", "")
    # 한 글자 단어('비', '꽃' 등)는 다른 말에 섞이기 쉬워 띄어 쓴 말의 첫머리에서만 찾는다
    tokens = text.split()
    found = []
    for key, scent in SCENTS.items():
        for word in scent["words"]:
            if len(word) == 1:
                hit = any(t in (word, word + "향", word + "냄새", word + "내음") for t in tokens)
            else:
                hit = word in joined
            if hit:
                found.append((joined.index(word), key))
                break
    scents = [key for _, key in sorted(found)][:MAX_SCENTS]
    low, high = find_price(text)
    return {"scents": scents, "min": low, "max": high, "mode": "keyword"}


def analyze_by_ai(text, api_key):
    scent_guide = {k: f"{v['name']}({v['hint']})" for k, v in SCENTS.items()}
    system = (
        "사용자의 문장에서 원하는 향과 가격대를 골라 JSON만 출력하세요. "
        f"scents는 다음 키 중 1~3개: {json.dumps(scent_guide, ensure_ascii=False)}. "
        f"min과 max는 가격 범위이며 단위는 만원, 0~{PRICE_MAX}의 정수(언급이 없으면 0과 {PRICE_MAX}). "
        '향수와 무관한 문장이면 scents를 빈 배열로 두세요. 형식: {"scents": ["rain"], "min": 0, "max": 10}'
    )
    response = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
        json={
            "model": os.environ.get("AI_MODEL", "claude-haiku-5-5"),
            "max_tokens": 1000,
            "system": system,
            "messages": [{"role": "user", "content": text}],
        },
        timeout=20,
    )
    response.raise_for_status()
    answer = "".join(b.get("text", "") for b in response.json()["content"])
    result = json.loads(answer[answer.index("{"):answer.rindex("}") + 1])
    # AI의 답도 그대로 믿지 않고, 우리가 정한 카테고리만 남긴다
    scents = [s for s in result.get("scents", []) if s in SCENTS][:MAX_SCENTS]
    low, high = fix_price(result.get("min"), result.get("max"))
    return {"scents": scents, "min": low, "max": high, "mode": "ai"}


def analyze(text):
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if api_key:
        try:
            return analyze_by_ai(text, api_key)
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as error:
            print("AI 분석 실패, 키워드 분석으로 대신합니다:", type(error).__name__)
    return analyze_by_keyword(text)
