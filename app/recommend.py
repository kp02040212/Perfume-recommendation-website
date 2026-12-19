"""추천 규칙: 고른 향에 맞는 향수를 DB에서 뽑고, 쇼핑 API로 실제 판매 정보를 붙인다."""
from concurrent.futures import ThreadPoolExecutor

from .categories import BANDS, FAMILIES, PRICE_MAX, SCENTS
from .database import find_perfumes
from .shopping_api import ShoppingError, find_by_scent, find_offers, has_key

PER_SIDE = 5        # 성별마다 추천할 향수 수
SCENT_PRODUCTS = 6  # 아래쪽에 보여줄 향 이름 검색 상품 수


def in_range(band, price):
    """향수의 대략적인 가격대가 고른 범위와 겹치는지 확인한다."""
    low, high = price
    _, start, end = BANDS[band]
    return start < (high if high < PRICE_MAX else float("inf")) and end > low


def has_note(perfume, scent):
    """향수 설명(notes)에 고른 향이 직접 적혀 있는지 확인한다."""
    text = perfume["notes"].replace("로즈우드", "나무")  # 로즈우드는 장미가 아니라 나무 이름
    notes = text.split(", ")
    return any(w in notes or (len(w) >= 2 and w in text) for w in SCENTS[scent]["words"])


def score(perfume, scent, price):
    """향이 직접 들어감 4점, 대표 계열 3점, 보조 계열 2점, 성별 전용 1점, 가격대 일치 5점.

    향이 전혀 안 맞으면 0점."""
    family = SCENTS[scent]["family"]
    points = 4 * has_note(perfume, scent)
    points += 3 * (perfume["main_scent"] == family) + 2 * (perfume["sub_scent"] == family)
    if points == 0:
        return 0
    return points + (perfume["gender"] != "unisex") + 5 * in_range(perfume["price_band"], price)


def pick_perfumes(gender, scents, price):
    """고른 향마다 돌아가며 점수가 가장 높은 향수를 하나씩 뽑는다."""
    perfumes = find_perfumes(gender)
    ranked = {}
    for scent in scents:
        matched = [p for p in perfumes if score(p, scent, price)]
        ranked[scent] = sorted(matched, key=lambda p: score(p, scent, price), reverse=True)

    picked, ids = [], set()
    while len(picked) < PER_SIDE and any(ranked.values()):
        for scent in scents:
            while ranked[scent] and ranked[scent][0]["id"] in ids:
                ranked[scent].pop(0)
            if ranked[scent] and len(picked) < PER_SIDE:
                p = ranked[scent].pop(0)
                ids.add(p["id"])
                name = SCENTS[scent]["name"]
                family = FAMILIES[SCENTS[scent]["family"]]["name"]
                reason = f"{name} 향이 들어 있어요" if has_note(p, scent) else f"{name}에 가까운 {family} 계열"
                picked.append({**p, "reason": reason, "offers": []})
    return picked


def finish_side(picked, results):
    """검색 결과를 향수에 붙이고, 안내 문구를 정한다."""
    if results is None:
        return picked, "쇼핑 API 키가 없어서 판매 정보 없이 향수만 보여드려요."
    errors = [r for r in results if isinstance(r, ShoppingError)]
    for perfume, offers in zip(picked, results):
        perfume["offers"] = offers if isinstance(offers, list) else []
    on_sale = [p for p in picked if p["offers"]]
    if on_sale:
        return on_sale, ""
    if errors:
        print("쇼핑 API 오류:", errors[0])
        return picked, "지금 쇼핑몰 검색이 안 돼서 판매 정보 없이 향수만 보여드려요."
    return picked, "이 가격 범위에서 파는 곳을 찾지 못했어요. 가격 범위를 넓혀 보세요."


def safe(function, *args):
    """검색 하나가 실패해도 나머지는 보여줄 수 있게 오류를 결과로 돌려준다."""
    try:
        return function(*args)
    except ShoppingError as error:
        return error


def recommend_all(scents, price):
    """(남자, 여자, 향 이름으로 찾은 상품)을 만든다. 검색은 동시에 해서 시간을 줄인다."""
    men = pick_perfumes("men", scents, price)
    women = pick_perfumes("women", scents, price)
    if not has_key():
        return finish_side(men, None), finish_side(women, None), []

    # 남녀공용 향수가 양쪽에 있어도 검색은 한 번만 한다
    unique = {p["id"]: p for p in men + women}
    limit = SCENT_PRODUCTS // len(scents)
    with ThreadPoolExecutor(max_workers=8) as pool:
        offer_jobs = {i: pool.submit(safe, find_offers, p, price) for i, p in unique.items()}
        scent_jobs = [pool.submit(safe, find_by_scent, s, price, limit) for s in scents]
        offers = {i: job.result() for i, job in offer_jobs.items()}
        by_scent = [job.result() for job in scent_jobs]
    extra = [p for found in by_scent if isinstance(found, list) for p in found]
    return (finish_side(men, [offers[p["id"]] for p in men]),
            finish_side(women, [offers[p["id"]] for p in women]), extra)
