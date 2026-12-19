"""쇼핑 API: SerpApi의 구글 쇼핑 검색으로 실제 판매 중인 상품을 가져온다.

- find_offers: 향수 이름으로 검색해 사진, 가격, 판매처를 찾는다.
- find_by_scent: "커피 향수"처럼 향 이름으로 검색한다.
무료 요금제는 월 250회라서, 같은 검색은 7일 동안 저장해 둔 결과를 다시 쓴다.
"""
import json
import os
import re
import sqlite3
import time
from pathlib import Path

import requests

from .categories import PRICE_MAX, SCENTS

API_URL = "https://serpapi.com/search"
CACHE_FILE = Path(__file__).parent / "data" / "cache.db"
CACHE_SECONDS = 7 * 24 * 60 * 60
MAX_OFFERS = 3         # 향수 하나에 보여줄 판매처 수
MIN_COST = 10000       # 이보다 싸면 샘플이나 소분 상품일 때가 많다
MIN_SIZE = 10          # 이보다 작은 용량(ml)은 샘플로 보고 뺀다

PERFUME_WORDS = ["향수", "퍼퓸", "퍼품", "오드", "코롱", "뚜왈렛", "edp", "edt", "perfume", "parfum", "cologne", "toilette"]
NOT_PERFUME = ["디퓨저", "캔들", "방향제", "샴푸", "섬유", "차량용", "공병", "룸스프레이", "바디워시", "샤워",
               "핸드크림", "바디로션", "바디크림", "로션", "디스펜서", "향수병", "데오", "비누", "솝",
               "바디미스트", "헤어미스트", "샘플", "소분", "미니어처", "시향", "타입", "diffuser", "candle",
               "lotion", "deodorant", "showergel", "sample", "type"]
MEN_WORDS = ["남성", "남자", "옴므", "포맨", "formen", "homme"]
WOMEN_WORDS = ["여성", "여자", "우먼", "forwomen", "forher", "femme"]
BOTH_WORDS = ["남녀", "공용", "유니섹스", "unisex", "남여", "남자여자", "여자남자", "남성여성", "여성남성"]


class ShoppingError(Exception):
    """쇼핑 API를 쓸 수 없을 때(키 오류, 한도 초과, 연결 실패 등)"""


def has_key():
    return bool(os.environ.get("SERPAPI_KEY"))


# ---------- 저장해 둔 검색 결과(캐시) ----------
def cache_connect():
    conn = sqlite3.connect(CACHE_FILE, timeout=10)
    conn.execute("CREATE TABLE IF NOT EXISTS cache (query TEXT PRIMARY KEY, body TEXT, saved_at REAL)")
    return conn


def cache_get(key):
    conn = cache_connect()
    try:
        row = conn.execute("SELECT body FROM cache WHERE query = ? AND saved_at > ?",
                           (key, time.time() - CACHE_SECONDS)).fetchone()
    finally:
        conn.close()
    return json.loads(row[0]) if row else None


def cache_set(key, items):
    conn = cache_connect()
    try:
        conn.execute("REPLACE INTO cache VALUES (?, ?, ?)",
                     (key, json.dumps(items, ensure_ascii=False), time.time()))
        conn.commit()
    finally:
        conn.close()


# ---------- API 호출 ----------
def call_api(query):
    saved = cache_get(query)
    if saved is not None:
        return saved
    params = {"engine": "google_shopping", "q": query, "gl": "kr", "hl": "ko",
              "google_domain": "google.co.kr", "api_key": os.environ["SERPAPI_KEY"].strip()}
    try:
        response = requests.get(API_URL, params=params, timeout=25)
    except requests.RequestException as error:
        # 오류 내용에는 API 키가 든 주소가 있으므로 종류만 남긴다
        raise ShoppingError(type(error).__name__) from None
    if response.status_code != 200:
        raise ShoppingError(f"HTTP {response.status_code}")
    try:
        items = response.json().get("shopping_results") or []
    except (ValueError, AttributeError):
        raise ShoppingError("응답 형식 오류") from None
    cache_set(query, items)
    return items


# ---------- 결과 고르기 ----------
def squeeze(text):
    """띄어쓰기와 대소문자 차이를 없앤다. '쿨 워터'와 '쿨워터'를 같게 본다."""
    return re.sub(r"\s+", "", text).lower()


def is_perfume(title):
    text = squeeze(title)
    return any(w in text for w in PERFUME_WORDS) and not any(w in text for w in NOT_PERFUME)


def right_gender(title, gender):
    """반대 성별 전용 상품이면 False"""
    text = squeeze(title)
    if gender == "unisex" or any(w in text for w in BOTH_WORDS):
        return True
    # '쿨워터 맨 EDT'처럼 제품명 끝에 붙은 '맨'은 남성용 표시다
    text = re.sub(r"맨(?=edt|edp|오드|향수|\d|$)", "맨남성", text)
    mine, other = (MEN_WORDS, WOMEN_WORDS) if gender == "men" else (WOMEN_WORDS, MEN_WORDS)
    return any(w in text for w in mine) or not any(w in text for w in other)


def same_perfume(title, match):
    """찾던 향수가 맞는지 확인한다. match의 '-단어'는 제목에 있으면 안 되는 말이다."""
    text = squeeze(title)
    words = match.split("|")
    wanted = [w for w in words if not w.startswith("-")]
    banned = [w[1:] for w in words if w.startswith("-")]
    return any(w in text for w in wanted) and not any(w in text for w in banned)


def to_product(item, price):
    """API 응답 1개를 화면에 쓸 모양으로 바꾼다. 쓸 수 없거나 가격 범위 밖이면 None"""
    title = item.get("title") or ""
    link = item.get("product_link") or item.get("link") or ""
    cost = item.get("extracted_price")
    if not title or not link.startswith("https://") or not isinstance(cost, (int, float)):
        return None
    low = max(price[0] * 10000, MIN_COST)
    high = price[1] * 10000 if price[1] < PRICE_MAX else float("inf")
    if not low <= cost <= high:
        return None
    sizes = {float(n) for n in re.findall(r"(\d+(?:\.\d+)?)\s*(?:ml|㎖)", title, re.IGNORECASE)}
    if sizes and max(sizes) < MIN_SIZE:
        return None
    # 제목에 용량이 여러 개면 어느 것의 가격인지 알 수 없어 표시하지 않는다
    size = f"{sizes.pop():g}ml" if len(sizes) == 1 else ""
    image = item.get("thumbnail") or ""
    return {"title": title, "link": link, "shop": item.get("source") or "판매처 미표시",
            "price": f"{int(cost):,}원", "size": size,
            "image": image if image.startswith("https://") else ""}


def find_offers(perfume, price):
    """향수 하나를 파는 곳을 쇼핑몰마다 1개씩, 최대 3곳 찾는다."""
    offers, shops = [], set()
    for item in call_api(f"{perfume['brand']} {perfume['name']} 향수"):
        title = item.get("title") or ""
        if not (is_perfume(title) and same_perfume(title, perfume["match"])
                and right_gender(title, perfume["gender"])):
            continue
        product = to_product(item, price)
        if product and product["shop"] not in shops:
            shops.add(product["shop"])
            offers.append(product)
            if len(offers) == MAX_OFFERS:
                break
    return offers


def find_by_scent(scent_key, price, limit):
    """'커피 향수'처럼 검색해, 제목에 그 향이 적힌 향수만 고른다."""
    scent = SCENTS[scent_key]
    words = {squeeze(w) for w in [scent["name"], *scent["search"].split(), *scent["words"]]}
    words = {w for w in words if len(w) >= 2}
    products, shops = [], set()
    for item in call_api(f"{scent['name']} 향 향수"):
        title = item.get("title") or ""
        if not is_perfume(title) or not any(w in squeeze(title) for w in words):
            continue
        product = to_product(item, price)
        if product and product["shop"] not in shops:
            shops.add(product["shop"])
            products.append({**product, "scent": scent["name"], "color": scent["color"]})
            if len(products) == limit:
                break
    return products
