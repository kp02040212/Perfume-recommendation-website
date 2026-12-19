"""사용자가 고르는 카테고리(향 50가지, 가격대) 정의."""
import json
from pathlib import Path

MAX_SCENTS = 3

# 화면에 보이는 향 묶음. 향을 추가하려면 data/scents.json만 고치면 된다.
GROUPS = json.loads((Path(__file__).parent / "data" / "scents.json").read_text(encoding="utf-8"))
SCENTS = {s["key"]: {**s, "color": g["color"]} for g in GROUPS for s in g["scents"]}

# 50가지 향을 크게 묶은 7가지 계열. 예시 데이터와 2차 검색에 쓴다.
FAMILIES = {
    "floral": {"name": "플라워", "color": "#cf3f75"},
    "wood":   {"name": "우드", "color": "#84532c"},
    "citrus": {"name": "시트러스", "color": "#d18a00"},
    "fruity": {"name": "프루티", "color": "#d4502d"},
    "musk":   {"name": "머스크", "color": "#7b70ad"},
    "sweet":  {"name": "바닐라", "color": "#a8641f"},
    "aqua":   {"name": "아쿠아", "color": "#1f7f9c"},
}

# 가격 슬라이더 범위(단위: 만원). 오른쪽 끝(PRICE_MAX)은 "제한 없음"을 뜻한다.
PRICE_MAX = 30

# 예시 향수의 대략적인 가격대: (이름, 시작, 끝) 단위는 만원
BANDS = {
    "low":  ("7만원 이하", 0, 7),
    "mid":  ("7만~15만원", 7, 15),
    "high": ("15만원 이상", 15, float("inf")),
}


def fix_price(low, high):
    """(최저, 최고)를 슬라이더 범위 안의 올바른 값으로 맞춘다."""
    try:
        low, high = int(low), int(high)
    except (TypeError, ValueError, OverflowError):
        return 0, PRICE_MAX
    low = max(0, min(low, PRICE_MAX - 1))
    high = max(low + 1, min(high, PRICE_MAX))
    return low, high


def price_text(price):
    low, high = price
    if low == 0 and high == PRICE_MAX:
        return "전체"
    if low == 0:
        return f"{high}만원 이하"
    if high == PRICE_MAX:
        return f"{low}만원 이상"
    return f"{low}만~{high}만원"
