"""주소(URL)마다 어떤 화면과 데이터를 보낼지 정한다."""
from urllib.parse import quote

from flask import Blueprint, jsonify, redirect, render_template, request, url_for

from .ai_analyze import analyze
from .categories import (BANDS, FAMILIES, GROUPS, MAX_SCENTS, PRICE_MAX, SCENTS,
                         fix_price, price_text)
from .recommend import recommend_all

bp = Blueprint("main", __name__)

# 같은 검색어로 바로 열어 볼 수 있는 쇼핑몰
SHOPS = {
    "네이버 쇼핑": "https://search.shopping.naver.com/search/all?query=",
    "쿠팡": "https://www.coupang.com/np/search?q=",
    "11번가": "https://search.11st.co.kr/pc/total-search?kwd=",
    "SSG": "https://www.ssg.com/search.ssg?query=",
}


def read_choice():
    scents = [s for s in dict.fromkeys(request.args.getlist("scent")) if s in SCENTS]
    price = fix_price(request.args.get("min", 0), request.args.get("max", PRICE_MAX))
    return scents[:MAX_SCENTS], price


@bp.get("/")
def index():
    """1단계: 향과 가격대를 고르는 화면"""
    scents, price = read_choice()
    return render_template("index.html", groups=GROUPS, price_max=PRICE_MAX, max_scents=MAX_SCENTS,
                           chosen=scents, chosen_price=price)


@bp.get("/result")
def result():
    """2단계: 남자·여자 추천 상품을 나란히 보여주는 화면"""
    chosen, price = read_choice()
    if not chosen:
        return redirect(url_for("main.index"))
    men, women, extra = recommend_all(chosen, price)
    words = " ".join(SCENTS[s]["name"] for s in chosen)
    sides = []
    for gender, title, (perfumes, notice) in (("men", "남자", men), ("women", "여자", women)):
        query = quote(f"{words} {title} 향수")
        shops = {name: address + query for name, address in SHOPS.items()}
        sides.append({"gender": gender, "title": title, "shops": shops,
                      "perfumes": perfumes, "notice": notice})
    return render_template("result.html", sides=sides, extra=extra, scents=SCENTS, families=FAMILIES,
                           bands=BANDS, chosen=chosen, price=price,
                           price_text=price_text(price))


@bp.post("/api/analyze")
def api_analyze():
    """문장을 받아 향·가격 카테고리로 바꿔 준다"""
    body = request.get_json(silent=True)
    text = body.get("text") if isinstance(body, dict) else None
    if not isinstance(text, str) or not text.strip():
        return jsonify(error="원하는 향을 문장으로 적어 주세요."), 400
    return jsonify(analyze(text.strip()[:200]))
