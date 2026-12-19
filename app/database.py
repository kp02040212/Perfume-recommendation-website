"""SQLite 데이터베이스: 표를 만들고, perfumes.json을 넣고, 조회한다."""
import json
import os
import sqlite3
import tempfile
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "perfumes.json"
DB_FILE = Path(__file__).parent / "data" / "perfumes.db"


def connect():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """서버가 켜질 때마다 JSON 내용으로 DB 파일을 새로 만든다.

    향수를 추가·수정하려면 perfumes.json만 고치고 다시 실행하면 된다.
    임시 파일에 완성한 뒤 바꿔치기해서, 만드는 도중의 DB가 보이지 않게 한다.
    """
    perfumes = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    fd, temp_name = tempfile.mkstemp(suffix=".db", dir=DB_FILE.parent)
    os.close(fd)
    conn = sqlite3.connect(temp_name)
    conn.execute("""
        CREATE TABLE perfumes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            brand TEXT NOT NULL,
            gender TEXT NOT NULL CHECK (gender IN ('men', 'women', 'unisex')),
            main_scent TEXT NOT NULL,
            sub_scent TEXT,
            price_band TEXT NOT NULL CHECK (price_band IN ('low', 'mid', 'high')),
            notes TEXT NOT NULL,
            feeling TEXT NOT NULL,
            match TEXT NOT NULL
        )""")
    conn.executemany("""
        INSERT INTO perfumes
            (name, brand, gender, main_scent, sub_scent, price_band, notes, feeling, match)
        VALUES
            (:name, :brand, :gender, :main_scent, :sub_scent, :price_band, :notes, :feeling, :match)
        """, perfumes)
    conn.commit()
    conn.close()
    os.replace(temp_name, DB_FILE)


def find_perfumes(gender):
    """해당 성별이거나 남녀공용인 향수를 모두 가져온다."""
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM perfumes WHERE gender IN (?, 'unisex')", [gender]).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]
