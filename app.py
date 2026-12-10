# ==========================================================
# 진짜 오늘 점심 뭐먹지?  (Streamlit 점심 메뉴 추천 프로그램)
# ----------------------------------------------------------
# [프로그램 전체 흐름]
# 1. menus.csv(가게·메뉴·가격·도보 시간)와 menu_tags.csv(메뉴별 태그)를 읽어서
#    "가게 한 줄 + 그 메뉴의 태그"가 붙은 표를 만든다. 이 표의 한 줄을 '행'이라고 부른다.
# 2. 첫 화면에서 최근 점심·이번 주 요약을 보여 주고, '시작하기'를 누르면
#    공통 질문 3개(예산 → 도보 → 뭐가 당겨?)를 묻고, 답에 따라 갈래별 질문으로 넘어간다.
# 3. 답할 때마다 조건에 맞는 행만 남긴다.
#    - 선택지는 남은 후보로 갈 수 있는 것만 보여 준다. → "결과 없음"이 생기지 않는다.
#    - 선택지가 1개뿐이면 묻지 않고 자동으로 고른다.
#    - 후보 메뉴가 1개가 되면 질문을 멈추고 바로 결과를 보여 준다.
# 4. 질문이 다 끝났는데 후보가 2개 이상이면 "둘 중 뭐가 더 끌려?" 1:1 대결(토너먼트)을 한다.
# 5. 결과 화면: 왼쪽에 추천 메뉴, 오른쪽에 그 메뉴를 파는 가게 목록.
#    "🍽 이거 먹을거야"를 누르면 history.csv에 한 줄을 저장한다. "📍 위치 보기"는 네이버 지도를 연다.
#    (images 폴더에 메뉴 이름과 같은 사진이 있으면 이모지 대신 사진을 보여 준다)
#    - 고르기 귀찮으면 "🎰 이 질문 슬롯 돌리기"(선택지 슬롯머신) 또는 첫 화면의 "🎲 완전 랜덤 메뉴"를 쓴다.
# 6. 배경에는 images 폴더의 음식 사진으로 만든 모자이크가 천천히 흘러간다.
# 7. 📒 먹은 기록 탭에서 기록을 고치거나 지우거나 추가할 수 있고, 📊 통계 탭은 이번 주 통계를 보여 준다.
#
# [화면 상태를 기억하는 방법]
# 사용자가 '직접 고른 답'만 st.session_state에 목록으로 저장한다.
# 화면을 그릴 때마다 처음 질문부터 그 답들을 다시 적용(재생)해서 지금 위치를 계산한다.
# 그래서 "← 이전" 버튼은 목록 맨 끝의 답 하나를 지우기만 하면 된다.
#
# [실행 방법]  pip install streamlit   →   streamlit run app.py
# [점검 방법]  python app.py check      (맨 아래 [점검] 구역 설명 참고)
# ==========================================================

import os
import sys
import html
import io
import time
import random
import base64
from urllib.parse import quote
from datetime import date, timedelta

import pandas as pd
import streamlit as st

# 사진 크기 줄이기·배경 모자이크 만들기에 쓰는 Pillow (Streamlit을 설치하면 같이 설치됨)
try:
    from PIL import Image, ImageOps, ImageEnhance, ImageDraw
    PILLOW_READY = True
except ImportError:
    PILLOW_READY = False


# ==========================================================
# [설정과 디자인]
# ==========================================================

# app.py가 있는 폴더. CSV 파일 3개도 이 폴더에 둔다.
BASE_FOLDER = os.path.dirname(os.path.abspath(__file__))

MENUS_FILE = "menus.csv"
TAGS_FILE = "menu_tags.csv"
HISTORY_FILE = "history.csv"

# 모든 CSV는 이 방식으로 읽고 쓴다. (BOM 포함 UTF-8 → 윈도우 엑셀에서 한글이 안 깨짐)
CSV_ENCODING = "utf-8-sig"

# 메뉴 사진을 넣어 두는 폴더. 결과 화면에서 아래 순서로 사진을 찾는다.
#   1) 메뉴 이름과 같은 사진        예) images/돼지국밥.jpg
#   2) 카테고리(form) 이름의 사진   예) images/국밥탕.jpg  (가운뎃점·띄어쓰기는 빼고 적는다)
#   3) 큰 갈래(base) 이름의 사진    예) images/밥.jpg
# 셋 다 없으면 이모지를 대신 보여 준다.
IMAGE_FOLDER = "images"
IMAGE_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp"]

# 배경 모자이크: images 폴더의 음식 사진을 모아 만든 그림 파일 (사진이 바뀌면 자동으로 다시 만든다)
# 이름이 _로 시작하는 파일은 메뉴 사진으로 치지 않는다.
BACKGROUND_FILE = "_background_mosaic.jpg"
MOSAIC_TILE = 150      # 모자이크 한 칸 크기(픽셀)
MOSAIC_GAP = 10        # 칸 사이 틈
MOSAIC_GRID = 6        # 가로·세로 칸 수 (6 × 6 = 36칸)
TONE_COLOR = (255, 236, 220)   # 사진 색을 통일할 때 섞는 따뜻한 베이지색

# 지도 검색 링크에 가게 이름과 같이 넣을 동네 이름 (같은 이름의 다른 지역 가게가 나오지 않게)
MAP_SEARCH_AREA = "부산역"

# 각 CSV에 꼭 있어야 하는 칸 이름
MENU_COLUMNS = ["store", "menu", "price", "walk_min"]
TAG_COLUMNS = ["base", "form", "main", "broth", "noodle", "cook", "taste", "size"]
HISTORY_COLUMNS = ["date", "store", "menu", "price"]

# 화면 디자인(CSS)을 한곳에 모아 둔다. 색을 바꾸고 싶으면 맨 위 :root 부분만 고치면 된다.
DESIGN_CSS = """
<style>
@import url("https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css");

:root {
    --bg-top: #FFE3CC;
    --bg-bottom: #FFF8F0;
    --orange: #FF6B35;
    --orange-dark: #E8561F;
    --orange-soft: #FFF1E8;
    --orange-line: #FFD3BD;
    --text: #2B2B2B;
    --sub: #7A6A5E;
    --card: #FFFFFF;
    --line: #F1E6DB;
}

/* ---------- 글꼴: Pretendard, 실패하면 맑은 고딕 ---------- */
.stApp, .stApp p, .stApp li, .stApp label, .stApp button, .stApp input,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp div, .stApp a {
    font-family: "Pretendard", "Malgun Gothic", "맑은 고딕", sans-serif;
}
.stApp p, .stApp li { font-size: 16px; line-height: 1.6; }

/* ---------- 앱 화면 틀: 휴대폰 크기(최대 480px) 카드 ---------- */
.stApp { background: linear-gradient(180deg, var(--bg-top) 0%, var(--bg-bottom) 55%); color: var(--text); }
header[data-testid="stHeader"] { background: transparent; }
.block-container, [data-testid="stMainBlockContainer"] {
    max-width: 480px !important;
    background: var(--card);
    border-radius: 28px;
    box-shadow: 0 18px 50px rgba(120, 60, 20, 0.15);
    padding: 22px 20px 36px 20px !important;
    margin: 28px auto 40px auto;
}
/* 진짜 휴대폰에서는 틀 없이 화면 가득 */
@media (max-width: 520px) {
    .block-container, [data-testid="stMainBlockContainer"] {
        border-radius: 0;
        box-shadow: none;
        margin: 0 auto;
        padding: 14px 14px 30px 14px !important;
    }
}

/* ---------- 칸 나누기: 좁은 화면에서도 2칸을 같은 너비로 유지 ---------- */
[data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: 10px !important; }
[data-testid="stColumn"], [data-testid="column"] {
    flex: 1 1 0 !important;
    min-width: 0 !important;
    width: auto !important;
}

/* ---------- 맨 위 제목 ---------- */
.app-header { text-align: center; margin: 2px 0 14px 0; }
.app-pill { display: inline-block; background: var(--orange-soft); color: var(--orange-dark); font-size: 12px; font-weight: 800; padding: 4px 12px; border-radius: 999px; }
.app-title { font-size: 26px; font-weight: 900; color: var(--text); letter-spacing: -0.5px; margin-top: 8px; }
.app-title span { color: var(--orange); }

/* ---------- 탭: 같은 너비의 버튼 3개 ---------- */
.stTabs [data-baseweb="tab-list"] {
    display: grid !important;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 4px;
    background: var(--orange-soft);
    border-radius: 14px;
    padding: 4px;
}
.stTabs [data-baseweb="tab"] { justify-content: center; border-radius: 10px; padding: 8px 4px; margin: 0; }
.stTabs [data-baseweb="tab"] p { font-size: 15px; font-weight: 700; color: var(--sub); }
.stTabs [aria-selected="true"] { background: var(--card); box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08); }
.stTabs [aria-selected="true"] p { color: var(--orange); }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }
.stTabs [data-baseweb="tab-panel"] { padding-top: 16px; }

/* ---------- 진행 막대 ---------- */
.stProgress > div > div > div > div { background-color: var(--orange); }
[data-testid="stProgress"] div[role="progressbar"] > div > div { background-color: var(--orange); }
[data-testid="stProgress"] p { font-size: 13px; color: var(--sub); font-weight: 600; }

/* ---------- 버튼 공통: 칸 너비를 꽉 채우고 높이를 맞춘다 ---------- */
div[data-testid="stElementContainer"]:has(> .stButton),
div[data-testid="stElementContainer"]:has(> .stLinkButton),
.stButton, .stLinkButton { width: 100% !important; }
.stButton > button, .stLinkButton > a {
    width: 100%;
    min-height: 50px;
    background: var(--card);
    color: var(--text);
    border: 2px solid var(--line);
    border-radius: 14px;
    padding: 8px 12px;
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.05);
    transition: all 0.15s ease;
}
.stButton > button p, .stLinkButton > a p { font-size: 16px; font-weight: 700; line-height: 1.3; white-space: normal; word-break: keep-all; }
.stButton > button:hover, .stLinkButton > a:hover {
    background: var(--orange);
    border-color: var(--orange);
    color: #FFFFFF;
    transform: translateY(-2px);
    box-shadow: 0 8px 18px rgba(255, 107, 53, 0.28);
}
.stButton > button:hover p, .stLinkButton > a:hover p { color: #FFFFFF; }
.stButton > button:focus { box-shadow: 0 0 0 3px rgba(255, 107, 53, 0.25); }
.stButton > button:active { transform: translateY(0); }

/* 주요 행동 버튼(오늘 이거 먹을거야, 저장): 주황 배경 + 흰 글씨 */
.stButton > button[kind="primary"],
.stButton > button[data-testid="stBaseButton-primary"] { background: var(--orange); border-color: var(--orange); color: #FFFFFF; }
.stButton > button[kind="primary"] p,
.stButton > button[data-testid="stBaseButton-primary"] p { color: #FFFFFF; }
.stButton > button[kind="primary"]:hover,
.stButton > button[data-testid="stBaseButton-primary"]:hover { background: var(--orange-dark); border-color: var(--orange-dark); }

/* 누를 수 없는 버튼 */
.stButton > button:disabled, .stButton > button:disabled:hover {
    background: #F1EBE4; border-color: #F1EBE4; color: var(--sub);
    transform: none; box-shadow: none; cursor: not-allowed;
}
.stButton > button:disabled p { color: var(--sub); }

/* ---------- 질문 선택지: 모두 같은 크기의 카드 (2칸 바둑판) ---------- */
.st-key-choice_area .stButton > button {
    height: 86px;
    background: var(--orange-soft);
    border-color: var(--orange-line);
}
.st-key-choice_area .stButton > button p { font-size: 17px; }

/* 랜덤 버튼: 점선 테두리 */
.st-key-random_area .stButton > button { border-style: dashed; border-color: var(--orange-line); background: #FFFBF7; min-height: 46px; }
.st-key-random_area .stButton > button p { font-size: 15px; }
.st-key-random_area .stButton > button:hover { border-style: solid; }

/* 이전·처음부터 버튼: 작고 차분하게 */
.st-key-nav_area .stButton > button { min-height: 44px; box-shadow: none; background: #FAF7F4; }
.st-key-nav_area .stButton > button p { font-size: 14px; color: var(--sub); }
.st-key-nav_area .stButton > button:hover p { color: #FFFFFF; }

/* 1:1 대결 버튼: 큰 카드 두 장 */
.st-key-duel_area .stButton > button { height: 130px; background: var(--orange-soft); border-color: var(--orange-line); }
.st-key-duel_area .stButton > button p { font-size: 20px; font-weight: 800; }

/* ---------- 질문 화면 글자 ---------- */
.question-step { font-size: 13px; font-weight: 800; color: var(--orange); letter-spacing: 1px; margin: 14px 0 2px 0; }
.question-title { font-size: 24px; font-weight: 900; color: var(--text); line-height: 1.35; margin: 0 0 4px 0; word-break: keep-all; }
.question-hint { font-size: 14px; color: var(--sub); margin: 0 0 14px 0; }
.or-line { text-align: center; color: var(--sub); font-size: 13px; margin: 14px 0 8px 0; }
.vs-line { text-align: center; font-size: 15px; font-weight: 900; color: var(--orange); letter-spacing: 3px; margin: 4px 0 8px 0; }
.duel-info { text-align: center; font-size: 13px; color: var(--sub); margin-top: 6px; }

/* ---------- 지금까지 고른 것(칩) ---------- */
.chip-box { background: #FBF8F5; border-radius: 14px; padding: 10px 12px; margin: 10px 0 2px 0; }
.chip-label { font-size: 12px; color: var(--sub); font-weight: 700; margin-bottom: 4px; }
.chip { display: inline-block; background: var(--card); color: #C2481B; border: 1px solid var(--orange-line); border-radius: 999px; padding: 3px 10px; margin: 3px 4px 3px 0; font-size: 13px; font-weight: 600; }
.chip-auto { background: #F4F1ED; color: var(--sub); border: 1px dashed #D5CCC1; }
.chip-auto small { font-size: 11px; }
.chip-empty { font-size: 13px; color: var(--sub); }

/* ---------- 슬롯머신 ---------- */
.slot-box { background: #2B2B2B; border: 3px solid var(--orange); border-radius: 18px; padding: 10px 10px 12px 10px; margin: 6px 0 12px 0; box-shadow: 0 8px 20px rgba(0, 0, 0, 0.18); }
.slot-title { text-align: center; color: var(--orange-line); font-size: 12px; font-weight: 900; letter-spacing: 3px; margin-bottom: 8px; }
.slot-window { background: var(--card); border-radius: 12px; overflow: hidden; }
.slot-row { text-align: center; font-size: 14px; color: #BDB5AD; padding: 6px 8px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.slot-row.current { font-size: 22px; font-weight: 900; color: var(--text); background: var(--orange-soft); border-top: 2px dashed var(--orange-line); border-bottom: 2px dashed var(--orange-line); padding: 12px 8px; }
.slot-box.done { border-color: #FFC233; }
.slot-box.done .slot-title { color: #FFC233; }
.slot-box.done .slot-row.current { background: var(--orange); color: #FFFFFF; border-color: var(--orange); }

/* ---------- 결과 카드 ---------- */
.result-card { background: var(--card); border: 2px solid var(--orange-line); border-radius: 20px; padding: 22px 18px 20px 18px; text-align: center; margin-top: 6px; }
.result-badge { display: inline-block; background: var(--orange); color: #FFFFFF; font-size: 14px; font-weight: 800; padding: 5px 16px; border-radius: 999px; }
.result-emoji { font-size: 76px; line-height: 1.1; margin: 14px 0 4px 0; }
.result-photo { width: 100%; height: 200px; object-fit: cover; border-radius: 14px; margin: 14px 0 8px 0; }
.result-menu { font-size: 34px; font-weight: 900; color: var(--text); word-break: keep-all; margin-bottom: 12px; }
.result-summary-title { font-size: 12px; font-weight: 700; color: var(--sub); margin-bottom: 2px; }
.result-summary { font-size: 13px; color: var(--sub); line-height: 1.7; }

/* ---------- 가게 카드 ---------- */
.section-title { font-size: 18px; font-weight: 900; color: var(--text); margin: 18px 0 2px 0; }
.section-sub { font-size: 13px; color: var(--sub); margin-bottom: 10px; }
[class*="st-key-store_card"] {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 16px;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.05);
    padding: 14px 14px 12px 14px;
    margin-bottom: 4px;
}
.store-top { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.store-name { font-size: 18px; font-weight: 800; color: var(--text); word-break: keep-all; }
.store-price { font-size: 18px; font-weight: 900; color: var(--orange); white-space: nowrap; }
.store-meta { font-size: 14px; color: var(--sub); margin: 2px 0 8px 0; }
.cheap-badge { display: inline-block; font-size: 11px; font-weight: 800; color: #FFFFFF; background: var(--orange); border-radius: 999px; padding: 1px 8px; margin-left: 6px; vertical-align: middle; }

/* ---------- 요약 숫자 카드 ---------- */
.metric-card { background: var(--orange-soft); border-radius: 16px; padding: 16px 16px; }
.metric-label { font-size: 13px; font-weight: 700; color: var(--sub); }
.metric-value { font-size: 26px; font-weight: 900; color: var(--text); margin-top: 2px; white-space: nowrap; }
.metric-value span { font-size: 15px; font-weight: 700; color: var(--sub); margin-left: 2px; }

/* ---------- TOP5 순위 ---------- */
.rank-box { background: #FBF8F5; border-radius: 14px; padding: 8px 14px; margin-top: 10px; }
.rank-row { font-size: 15px; padding: 8px 0; border-bottom: 1px solid var(--line); }
.rank-row:last-child { border-bottom: none; }
.rank-row b { color: var(--orange); margin-right: 8px; }

/* ---------- 안내 상자 ---------- */
.empty-box { background: #FBF8F5; border: 2px dashed var(--orange-line); border-radius: 16px; padding: 30px 18px; text-align: center; color: var(--sub); font-size: 15px; line-height: 1.7; }
.empty-box .big { font-size: 44px; margin-bottom: 6px; }
.empty-box .title { font-size: 18px; font-weight: 800; color: var(--text); margin-bottom: 4px; }
.edit-help { background: var(--orange-soft); border-radius: 12px; padding: 10px 14px; font-size: 13px; color: #8A3A14; line-height: 1.7; margin-bottom: 10px; }

/* ---------- 여백 ---------- */
.space-s { height: 8px; }
.space-m { height: 16px; }
.space-l { height: 26px; }

/* ---------- 버튼이 하나뿐일 때: 가운데 정렬 ---------- */
.st-key-random_single { width: 72% !important; margin: 0 auto !important; }

/* ---------- 첫 화면 ---------- */
.home-date { text-align: center; font-size: 13px; font-weight: 700; color: var(--sub); margin-top: 6px; }
.home-hello { text-align: center; font-size: 22px; font-weight: 900; color: var(--text); margin: 2px 0 14px 0; }
.home-photos { display: flex; gap: 8px; margin-bottom: 14px; }
.home-photo { flex: 1; position: relative; border-radius: 14px; overflow: hidden; height: 110px; box-shadow: 0 4px 12px rgba(120, 60, 20, 0.15); }
.home-photo img { width: 100%; height: 100%; object-fit: cover; display: block; }
.home-photo span { position: absolute; left: 0; right: 0; bottom: 0; padding: 14px 8px 6px 8px; font-size: 13px; font-weight: 800; color: #FFFFFF; background: linear-gradient(transparent, rgba(0, 0, 0, 0.55)); text-align: center; }
.home-emojis { text-align: center; font-size: 44px; letter-spacing: 8px; margin: 4px 0 14px 0; }
.home-card { background: #FBF8F5; border: 1px solid var(--line); border-radius: 16px; padding: 14px 16px; margin-top: 10px; }
.home-card-label { font-size: 12px; font-weight: 800; color: var(--orange); letter-spacing: 0.5px; }
.home-card-main { font-size: 18px; font-weight: 800; color: var(--text); margin-top: 2px; word-break: keep-all; }
.home-card-sub { font-size: 13px; color: var(--sub); margin-top: 2px; }
.home-tease { background: var(--orange-soft); color: #A8431A; border-radius: 12px; padding: 10px 14px; font-size: 14px; font-weight: 700; margin-top: 10px; text-align: center; }
.home-data { text-align: center; font-size: 13px; color: var(--sub); margin: 16px 0 8px 0; }
.st-key-start_area .stButton > button { height: 62px; border-radius: 16px; box-shadow: 0 8px 20px rgba(255, 107, 53, 0.30); }
.st-key-start_area .stButton > button p { font-size: 19px; font-weight: 900; }
</style>
"""


# ==========================================================
# [질문 데이터]
# ----------------------------------------------------------
# 질문을 바꾸고 싶으면 이 구역만 고치면 된다. (아래 코드는 고칠 필요 없음)
# 질문 하나는 이런 모양이다.
#   "질문id": {
#       "제목": 화면에 보이는 질문 글자 (기획서 표 그대로),
#       "칸": 이 질문이 거르는 CSV 칸 이름 (price, walk_min, 또는 태그 칸),
#       "선택지": 화면에 보이는 선택지 글자 목록. 태그 질문이면 menu_tags.csv 값과 글자가 똑같아야 한다,
#       "이하_숫자": (예산·도보만) 선택지 → 기준 숫자. 이 숫자 '이하'인 행만 남긴다,
#       "다음": 특정 답을 골랐을 때 이어지는 질문id,
#       "기본다음": "다음"에 없는 답을 골랐을 때 이어지는 질문id (None이면 질문 끝),
#   }
# ==========================================================

# 가장 먼저 묻는 질문
FIRST_QUESTION = "예산"

QUESTIONS = {
    # ---------- 공통 질문 ----------
    "예산": {
        "제목": "오늘 점심에 얼마까지 쓸까?",
        "칸": "price",
        "선택지": ["1만원 이하", "1만5천원 이하", "2만원 이하"],
        "이하_숫자": {"1만원 이하": 10000, "1만5천원 이하": 15000, "2만원 이하": 20000},
        "다음": {},
        "기본다음": "도보",
    },
    "도보": {
        "제목": "얼마나 걸을까?",
        "칸": "walk_min",
        "선택지": ["가까운 곳 (5분 이내)", "좀 걸어도 돼 (10분 이내)"],
        "이하_숫자": {"가까운 곳 (5분 이내)": 5, "좀 걸어도 돼 (10분 이내)": 10},
        "다음": {},
        "기본다음": "당김",
    },
    "당김": {
        "제목": "지금 뭐가 제일 당겨?",
        "칸": "base",
        "선택지": ["밥", "면", "빵", "분식"],
        "다음": {"밥": "밥_방식", "면": "면_방식", "빵": "빵_종류", "분식": "분식_종류"},
        "기본다음": None,
    },

    # ---------- 밥 갈래 ----------
    "밥_방식": {
        "제목": "밥을 어떻게 먹고 싶어?",
        "칸": "form",
        "선택지": ["국밥·탕", "덮밥·비빔밥", "백반·정식", "돈까스·경양식", "초밥", "볶음밥·김밥"],
        "다음": {
            "국밥·탕": "밥_국물",
            "덮밥·비빔밥": "밥_맛",
            "백반·정식": "밥_반찬",
            "초밥": "밥_초밥양",
            "볶음밥·김밥": "밥_볶음김밥",
        },
        "기본다음": None,  # 돈까스·경양식은 더 묻지 않고 바로 결과(또는 대결)
    },
    "밥_국물": {
        "제목": "국물은 어느 쪽?",
        "칸": "broth",
        "선택지": ["뽀얗고 진하게", "맑고 깔끔하게", "빨갛고 얼큰하게"],
        "다음": {},
        "기본다음": "밥_국밥재료",
    },
    "밥_국밥재료": {
        "제목": "뭐가 들어가면 좋아?",
        "칸": "main",
        "선택지": ["돼지", "소", "닭", "해산물"],
        "다음": {},
        "기본다음": None,
    },
    "밥_맛": {
        "제목": "어떤 맛이 당겨?",
        "칸": "taste",
        "선택지": ["달콤짭짤하게", "매콤하게", "담백하게"],
        "다음": {},
        "기본다음": "밥_토핑",
    },
    "밥_토핑": {
        "제목": "위에 뭐가 올라가면 좋아?",
        "칸": "main",
        "선택지": ["돼지", "소", "닭", "해산물", "채소·계란"],
        "다음": {},
        "기본다음": None,
    },
    "밥_반찬": {
        "제목": "메인 반찬은?",
        "칸": "main",
        "선택지": ["고기", "생선", "찌개"],
        "다음": {},
        "기본다음": None,
    },
    "밥_초밥양": {
        "제목": "얼마나 먹을래?",
        "칸": "size",
        "선택지": ["가볍게 한 접시", "든든하게 세트"],
        "다음": {},
        "기본다음": None,
    },
    "밥_볶음김밥": {
        "제목": "어느 쪽이 좋아?",
        "칸": "cook",  # 알맞은 칸이 없어 cook(조리 방식) 칸을 쓴다
        "선택지": ["볶음밥", "김밥·주먹밥"],
        "다음": {},
        "기본다음": None,
    },

    # ---------- 면 갈래 ----------
    "면_방식": {
        "제목": "면을 어떻게 즐길래?",
        "칸": "form",
        "선택지": ["뜨끈한 국물", "시원한 국물", "비벼서", "볶아서"],
        "다음": {
            "뜨끈한 국물": "면_국물",
            "시원한 국물": "면_시원",
            "비벼서": "면_면발",
            "볶아서": "면_면발",
        },
        "기본다음": None,
    },
    "면_국물": {
        "제목": "국물은 어느 쪽?",
        "칸": "broth",
        "선택지": ["뽀얗고 진하게", "맑고 깔끔하게", "빨갛고 얼큰하게"],
        "다음": {},
        "기본다음": "면_면발",
    },
    "면_시원": {
        "제목": "어떤 걸로?",
        "칸": "noodle",
        "선택지": ["밀면", "냉면", "콩국수·냉국수"],
        "다음": {},
        "기본다음": None,
    },
    "면_면발": {
        "제목": "어떤 면발이 좋아?",
        "칸": "noodle",
        "선택지": ["칼국수·우동", "라면·중화면", "쌀국수", "파스타"],
        "다음": {},
        "기본다음": None,
    },

    # ---------- 빵 갈래 ----------
    "빵_종류": {
        "제목": "손에 뭘 들까?",
        "칸": "form",
        "선택지": ["햄버거", "샌드위치·토스트", "피자"],
        "다음": {"햄버거": "빵_속", "샌드위치·토스트": "빵_속"},
        "기본다음": None,
    },
    "빵_속": {
        "제목": "속은 뭘로?",
        "칸": "main",
        "선택지": ["소", "닭", "해산물", "채소·계란"],
        "다음": {},
        "기본다음": None,
    },

    # ---------- 분식 갈래 ----------
    "분식_종류": {
        "제목": "분식 중에 뭐?",
        "칸": "form",
        "선택지": ["떡볶이", "만두", "순대", "튀김"],
        "다음": {"떡볶이": "분식_매운맛"},
        "기본다음": None,
    },
    "분식_매운맛": {
        "제목": "얼마나 매운 게 좋아?",
        "칸": "taste",  # 알맞은 칸이 없어 taste(맛) 칸을 재사용한다
        "선택지": ["순하게", "보통", "화끈하게"],
        "다음": {},
        "기본다음": None,
    },
}

# 선택지마다 붙일 이모지 (화면에만 쓰고, 태그 값에는 넣지 않는다)
OPTION_EMOJI = {
    # 공통
    "1만원 이하": "💵",
    "1만5천원 이하": "💰",
    "2만원 이하": "💎",
    "가까운 곳 (5분 이내)": "🚶",
    "좀 걸어도 돼 (10분 이내)": "👟",
    "밥": "🍚",
    "면": "🍜",
    "빵": "🍞",
    "분식": "🍢",
    # 밥
    "국밥·탕": "🍲",
    "덮밥·비빔밥": "🍛",
    "백반·정식": "🍱",
    "돈까스·경양식": "🍖",
    "초밥": "🍣",
    "볶음밥·김밥": "🍙",
    "뽀얗고 진하게": "🥛",
    "맑고 깔끔하게": "💧",
    "빨갛고 얼큰하게": "🌶️",
    "돼지": "🐷",
    "소": "🐮",
    "닭": "🐔",
    "해산물": "🦐",
    "채소·계란": "🥚",
    "달콤짭짤하게": "🍯",
    "매콤하게": "🔥",
    "담백하게": "🌿",
    "고기": "🥩",
    "생선": "🐟",
    "찌개": "🥘",
    "가볍게 한 접시": "🥢",
    "든든하게 세트": "🍱",
    "볶음밥": "🍳",
    "김밥·주먹밥": "🍙",
    # 면
    "뜨끈한 국물": "♨️",
    "시원한 국물": "🧊",
    "비벼서": "🥢",
    "볶아서": "🍳",
    "밀면": "🍜",
    "냉면": "❄️",
    "콩국수·냉국수": "🥣",
    "칼국수·우동": "🍥",
    "라면·중화면": "🍜",
    "쌀국수": "🌿",
    "파스타": "🍝",
    # 빵
    "햄버거": "🍔",
    "샌드위치·토스트": "🥪",
    "피자": "🍕",
    # 분식
    "떡볶이": "🍢",
    "만두": "🥟",
    "순대": "🌭",
    "튀김": "🍤",
    "순하게": "😊",
    "보통": "🙂",
    "화끈하게": "🔥",
}


# ==========================================================
# [데이터 읽기]
# ==========================================================

def read_csv_file(filename, needed_columns):
    """CSV 파일 하나를 UTF-8(BOM)로 읽어 표로 돌려준다. 문제가 있으면 (None, 안내 문구)를 돌려준다."""
    path = os.path.join(BASE_FOLDER, filename)

    if not os.path.exists(path):
        return None, f"📂 '{filename}' 파일이 없어요. app.py와 같은 폴더에 넣어 주세요."

    try:
        table = pd.read_csv(path, encoding=CSV_ENCODING, dtype=str)
    except pd.errors.EmptyDataError:
        return None, f"📂 '{filename}' 파일이 비어 있어요. 첫 줄에 칸 이름({', '.join(needed_columns)})을 적어 주세요."
    except UnicodeDecodeError:
        return None, f"🔤 '{filename}'의 한글이 깨졌어요. 엑셀에서 'CSV UTF-8(쉼표로 분리)' 형식으로 다시 저장해 주세요."
    except Exception as error:
        return None, f"⚠️ '{filename}'을(를) 읽다가 문제가 생겼어요: {error}"

    # 칸 이름 앞뒤의 공백을 지운다 (예: " price" → "price")
    clean_names = []
    for name in table.columns:
        clean_names.append(str(name).strip())
    table.columns = clean_names

    # 꼭 필요한 칸이 다 있는지 확인한다
    missing_columns = []
    for column in needed_columns:
        if column not in table.columns:
            missing_columns.append(column)
    if len(missing_columns) > 0:
        return None, f"⚠️ '{filename}'에 이 칸이 없어요: {', '.join(missing_columns)} (필요한 칸: {', '.join(needed_columns)})"

    # 빈칸은 빈 글자("")로 바꾸고, 글자 앞뒤 공백을 지운다
    table = table.fillna("")
    for column in needed_columns:
        table[column] = table[column].astype(str).str.strip()

    return table, ""


def load_menu_rows():
    """menus.csv와 menu_tags.csv를 읽어 '가게 한 줄 + 메뉴 태그'가 붙은 표를 만든다."""
    menus, message = read_csv_file(MENUS_FILE, MENU_COLUMNS)
    if menus is None:
        return None, message

    tag_file_columns = ["menu"] + TAG_COLUMNS
    tags, message = read_csv_file(TAGS_FILE, tag_file_columns)
    if tags is None:
        return None, message

    # 1단계: 가격과 도보 시간을 숫자로 바꾼다 (숫자가 아니면 빈칸이 됨)
    menus = menus.copy()
    menus["price"] = pd.to_numeric(menus["price"], errors="coerce")
    menus["walk_min"] = pd.to_numeric(menus["walk_min"], errors="coerce")

    # 2단계: 숫자가 비었거나 이름이 빈 줄은 버린다
    menus = menus.dropna(subset=["price", "walk_min"])
    menus = menus[menus["store"] != ""]
    menus = menus[menus["menu"] != ""]
    menus = menus.copy()
    menus["price"] = menus["price"].astype(int)
    menus["walk_min"] = menus["walk_min"].astype(int)

    if len(menus) == 0:
        return None, f"📂 '{MENUS_FILE}'에 쓸 수 있는 메뉴 줄이 없어요. 가격과 도보 시간은 숫자로 적어 주세요."

    # 3단계: 태그 파일에 같은 메뉴가 두 번 있으면 첫 줄만 쓴다
    tags = tags.drop_duplicates(subset=["menu"], keep="first")

    # 4단계: 메뉴 이름을 기준으로 가게 줄에 태그를 붙인다
    rows = menus.merge(tags[tag_file_columns], on="menu", how="left")
    for column in TAG_COLUMNS:
        rows[column] = rows[column].fillna("")

    rows = rows.reset_index(drop=True)
    return rows, ""


def get_menus_without_tags(rows):
    """menu_tags.csv에 태그(base)가 없어서 추천에 나올 수 없는 메뉴 이름을 찾는다."""
    no_tag_rows = rows[rows["base"] == ""]
    names = no_tag_rows["menu"].unique().tolist()
    names.sort()
    return names


# ==========================================================
# [질문]
# ==========================================================

def get_next_question_id(question, answer):
    """고른 답을 보고 다음 질문id를 정한다. 없으면 None(질문 끝)."""
    if answer in question["다음"]:
        return question["다음"][answer]
    return question["기본다음"]


def count_remaining_questions(question_id):
    """이 질문부터 끝까지 가장 길게 남은 질문 수를 센다. (진행 막대 계산용, 자기 자신을 다시 부르는 함수)"""
    if question_id is None:
        return 0

    question = QUESTIONS[question_id]
    next_ids = list(question["다음"].values())
    next_ids.append(question["기본다음"])

    longest = 0
    for next_id in next_ids:
        length = count_remaining_questions(next_id)
        if length > longest:
            longest = length
    return 1 + longest


def run_questions(rows, user_answers):
    """지금까지 고른 답을 첫 질문부터 다시 적용해서, 지금 어느 질문에 있는지 계산한다."""
    # 사용자가 고른 답 목록을 '질문id → 답' 사전으로 바꿔 둔다
    answer_book = {}
    for item in user_answers:
        answer_book[item["질문"]] = item["답"]

    steps = []             # 지금까지 정해진 답 (자동으로 고른 것 포함)
    current_rows = rows    # 아직 남아 있는 행
    question_id = FIRST_QUESTION

    while question_id is not None:
        # 후보 메뉴가 1개 이하가 되면 더 묻지 않는다
        if len(get_menu_names(current_rows)) <= 1:
            break

        question = QUESTIONS[question_id]
        options = get_available_options(current_rows, question)

        if len(options) == 0:
            # 남은 메뉴에 이 질문의 태그가 하나도 없음 → 묻지 않고 넘어간다
            question_id = question["기본다음"]
            continue

        if len(options) == 1:
            # 선택지가 하나뿐 → 자동으로 고른다
            answer = options[0]
            is_auto = True
        elif question_id in answer_book and answer_book[question_id] in options:
            # 사용자가 이미 고른 답이 있다
            answer = answer_book[question_id]
            is_auto = False
        else:
            # 아직 답하지 않은 질문 → 여기서 멈추고 화면에 이 질문을 보여 준다
            return {
                "상태": "질문중",
                "질문id": question_id,
                "선택지": options,
                "단계": steps,
                "행": current_rows,
                "후보": get_menu_names(current_rows),
            }

        current_rows = filter_rows(current_rows, question, answer)
        steps.append({"질문": question_id, "답": answer, "자동": is_auto})
        question_id = get_next_question_id(question, answer)

    return {
        "상태": "끝",
        "질문id": None,
        "선택지": [],
        "단계": steps,
        "행": current_rows,
        "후보": get_menu_names(current_rows),
    }


# ==========================================================
# [거르기]
# ==========================================================

def filter_rows(rows, question, answer):
    """질문 하나의 답으로 조건에 맞는 행(가게+메뉴)만 남긴다."""
    column = question["칸"]

    if "이하_숫자" in question:
        # 예산·도보 질문: 숫자 칸이 기준값 '이하'인 행만 남긴다
        limit = question["이하_숫자"][answer]
        matched = rows[rows[column] <= limit]
    else:
        # 태그 질문: 태그 칸의 글자가 답과 똑같은 행만 남긴다
        matched = rows[rows[column] == answer]

    return matched


def get_available_options(rows, question):
    """남은 후보로 갈 수 있는 선택지만 골라 돌려준다. (그래서 '결과 없음'이 안 생긴다)"""
    available = []
    for option in question["선택지"]:
        matched = filter_rows(rows, question, option)
        if len(matched) > 0:
            available.append(option)
    return available


def get_menu_names(rows):
    """남은 행에 들어 있는 메뉴 이름을 중복 없이 가나다순으로 돌려준다."""
    names = rows["menu"].unique().tolist()
    names.sort()
    return names


# ==========================================================
# [결과]
# ==========================================================

def run_duel(candidates, picks):
    """후보를 2개씩 맞붙이는 토너먼트를 처음부터 다시 진행해서, 지금 대결 또는 우승 메뉴를 찾는다."""
    # 줄 서 있는 메뉴들. 앞의 2개가 맞붙고, 이긴 메뉴는 줄 맨 뒤로 간다.
    queue = list(candidates)
    done_count = 0

    for pick in picks:
        if len(queue) < 2:
            break
        first_menu = queue[0]
        second_menu = queue[1]
        if pick != first_menu and pick != second_menu:
            break  # 지금 대결과 맞지 않는 선택은 무시한다
        queue = queue[2:]
        queue.append(pick)
        done_count = done_count + 1

    result = {
        "총경기": max(len(candidates) - 1, 0),
        "치른경기": done_count,
        "대결": None,
        "우승": None,
    }
    if len(queue) == 1:
        result["우승"] = queue[0]
    elif len(queue) >= 2:
        result["대결"] = (queue[0], queue[1])
    return result


def get_store_list(rows, menu):
    """그 메뉴를 파는 조건에 맞는 가게를 가격이 싼 순 → 도보가 짧은 순으로 정렬한다."""
    stores = rows[rows["menu"] == menu]
    stores = stores.sort_values(by=["price", "walk_min"])
    stores = stores.drop_duplicates(subset=["store"], keep="first")
    stores = stores.reset_index(drop=True)
    return stores


def get_menu_emoji(rows, menu):
    """메뉴에 어울리는 이모지를 고른다. (form 태그 → base 태그 → 기본 그릇 순서)"""
    menu_rows = rows[rows["menu"] == menu]
    if len(menu_rows) == 0:
        return "🍽️"

    first_row = menu_rows.iloc[0]
    if first_row["form"] in OPTION_EMOJI:
        return OPTION_EMOJI[first_row["form"]]
    if first_row["base"] in OPTION_EMOJI:
        return OPTION_EMOJI[first_row["base"]]
    return "🍽️"


def get_option_label(option):
    """선택지 글자 앞에 이모지를 붙인 화면용 글자를 만든다."""
    if option in OPTION_EMOJI:
        return OPTION_EMOJI[option] + " " + option
    return option


def format_won(price):
    """숫자를 '9,000원' 모양 글자로 바꾼다."""
    return f"{int(price):,}원"


def make_photo_file_name(name):
    """사진 파일 이름용으로 가운뎃점(·)과 띄어쓰기를 뺀다. 예) '국밥·탕' → '국밥탕', '뜨끈한 국물' → '뜨끈한국물'"""
    return name.replace("·", "").replace(" ", "")


def find_photo_file(name):
    """images 폴더에서 이 이름의 사진을 찾는다. '국밥·탕'과 '국밥탕'처럼 가운뎃점·띄어쓰기가 있든 없든 찾는다."""
    names_to_try = [name, make_photo_file_name(name)]
    for file_name in names_to_try:
        for extension in IMAGE_EXTENSIONS:
            path = os.path.join(BASE_FOLDER, IMAGE_FOLDER, file_name + extension)
            if os.path.exists(path):
                return path
    return None


def find_menu_photo(rows, menu):
    """메뉴에 맞는 사진을 찾는다. 메뉴 사진 → 카테고리(form) 사진 → 큰 갈래(base) 사진 순서. 없으면 None."""
    names_to_try = [menu]

    menu_rows = rows[rows["menu"] == menu]
    if len(menu_rows) > 0:
        first_row = menu_rows.iloc[0]
        if first_row["form"] != "":
            names_to_try.append(first_row["form"])
        if first_row["base"] != "":
            names_to_try.append(first_row["base"])

    for name in names_to_try:
        path = find_photo_file(name)
        if path is not None:
            return path
    return None


def list_food_photos():
    """images 폴더의 음식 사진 파일 경로를 모두 모은다. (이름이 _로 시작하는 파일은 뺀다)"""
    folder = os.path.join(BASE_FOLDER, IMAGE_FOLDER)
    if not os.path.isdir(folder):
        return []
    photo_paths = []
    for file_name in sorted(os.listdir(folder)):
        name, extension = os.path.splitext(file_name)
        if file_name.startswith("_"):
            continue
        if extension.lower() in IMAGE_EXTENSIONS:
            photo_paths.append(os.path.join(folder, file_name))
    return photo_paths


def make_image_data_uri(photo_path, max_size):
    """사진을 max_size 픽셀 이하로 줄여서 HTML에 바로 넣을 수 있는 글자(data URI)로 만든다."""
    if PILLOW_READY:
        try:
            photo = Image.open(photo_path)
            photo.draft("RGB", (max_size * 2, max_size * 2))   # 큰 jpg를 빨리 여는 방법
            photo = ImageOps.exif_transpose(photo).convert("RGB")  # 휴대폰 사진이 눕지 않게
            photo.thumbnail((max_size, max_size))
            buffer = io.BytesIO()
            photo.save(buffer, format="JPEG", quality=82)
            photo_text = base64.b64encode(buffer.getvalue()).decode("ascii")
            return "data:image/jpeg;base64," + photo_text
        except Exception:
            pass

    # Pillow를 못 쓰면 원본 그대로 넣는다
    extension = os.path.splitext(photo_path)[1].lower().replace(".", "")
    if extension == "jpg":
        extension = "jpeg"
    with open(photo_path, "rb") as photo_file:
        photo_text = base64.b64encode(photo_file.read()).decode("ascii")
    return f"data:image/{extension};base64," + photo_text


def make_photo_html(photo_path):
    """결과 카드에 넣을 <img> 글자를 만든다. (사진을 800픽셀로 줄여서 넣음)"""
    return f'<img class="result-photo" src="{make_image_data_uri(photo_path, 800)}">'


def build_background_mosaic(photo_paths, save_path):
    """음식 사진들을 작은 칸으로 잘라 붙여 배경용 모자이크 그림을 만든다. 색은 베이지로 살짝 덮어 통일한다."""
    cell = MOSAIC_TILE + MOSAIC_GAP
    canvas_size = cell * MOSAIC_GRID
    canvas = Image.new("RGB", (canvas_size, canvas_size), TONE_COLOR)

    # 둥근 모서리 모양 (칸마다 같은 모양을 쓴다)
    corner_mask = Image.new("L", (MOSAIC_TILE, MOSAIC_TILE), 0)
    ImageDraw.Draw(corner_mask).rounded_rectangle((0, 0, MOSAIC_TILE - 1, MOSAIC_TILE - 1), radius=22, fill=255)
    tone_layer = Image.new("RGB", (MOSAIC_TILE, MOSAIC_TILE), TONE_COLOR)

    # 사진 순서를 섞되, 매번 같은 순서가 나오게 한다 (seed 고정)
    shuffled = list(photo_paths)
    random.Random(7).shuffle(shuffled)

    for index in range(MOSAIC_GRID * MOSAIC_GRID):
        photo_path = shuffled[index % len(shuffled)]
        try:
            tile = Image.open(photo_path)
            tile.draft("RGB", (MOSAIC_TILE * 2, MOSAIC_TILE * 2))
            tile = ImageOps.exif_transpose(tile).convert("RGB")
        except Exception:
            continue
        tile = ImageOps.fit(tile, (MOSAIC_TILE, MOSAIC_TILE))
        tile = ImageEnhance.Color(tile).enhance(0.8)        # 색을 조금 빼서 차분하게
        tile = Image.blend(tile, tone_layer, 0.30)           # 베이지를 30% 섞어 톤 통일

        row = index // MOSAIC_GRID
        column = index % MOSAIC_GRID
        x = column * cell + MOSAIC_GAP // 2
        y = row * cell + MOSAIC_GAP // 2
        canvas.paste(tile, (x, y), corner_mask)

    canvas.save(save_path, format="JPEG", quality=72)


def get_background_mosaic_uri():
    """배경 모자이크 그림을 글자(data URI)로 돌려준다. 사진이 새로 바뀌었으면 다시 만든다. 사진이 없으면 None."""
    if not PILLOW_READY:
        return None
    photo_paths = list_food_photos()
    if len(photo_paths) == 0:
        return None

    save_path = os.path.join(BASE_FOLDER, IMAGE_FOLDER, BACKGROUND_FILE)

    # 가장 최근에 바뀐 사진보다 모자이크가 오래됐으면 다시 만든다
    newest_time = 0
    for photo_path in photo_paths:
        changed_time = os.path.getmtime(photo_path)
        if changed_time > newest_time:
            newest_time = changed_time
    need_new = (not os.path.exists(save_path)) or os.path.getmtime(save_path) < newest_time

    try:
        if need_new:
            build_background_mosaic(photo_paths, save_path)
        with open(save_path, "rb") as mosaic_file:
            mosaic_text = base64.b64encode(mosaic_file.read()).decode("ascii")
    except Exception:
        return None
    return "data:image/jpeg;base64," + mosaic_text


def get_map_url(store_name):
    """가게 이름으로 네이버 지도 검색 주소를 만든다."""
    search_words = store_name + " " + MAP_SEARCH_AREA
    return "https://map.naver.com/p/search/" + quote(search_words)


# ==========================================================
# [기록]
# ==========================================================

def load_history():
    """history.csv를 읽어 먹은 기록 표를 돌려준다. 파일이 없거나 비었으면 빈 표."""
    path = os.path.join(BASE_FOLDER, HISTORY_FILE)
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return pd.DataFrame(columns=HISTORY_COLUMNS), ""

    history, message = read_csv_file(HISTORY_FILE, HISTORY_COLUMNS)
    if history is None:
        return None, message

    history = history.copy()
    history["price"] = pd.to_numeric(history["price"], errors="coerce").fillna(0).astype(int)
    return history, ""


def save_history(store, menu, price):
    """먹은 기록 한 줄(date, store, menu, price)을 history.csv 끝에 덧붙인다."""
    path = os.path.join(BASE_FOLDER, HISTORY_FILE)

    # 기존 기록을 글자 그대로 읽는다 (파일이 없거나 비었으면 새로 시작)
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        history = None
    else:
        history, message = read_csv_file(HISTORY_FILE, HISTORY_COLUMNS)
        if history is None:
            return False, message + " 그래서 기록을 저장하지 못했어요."

    new_row = pd.DataFrame([{
        "date": date.today().isoformat(),
        "store": store,
        "menu": menu,
        "price": str(int(price)),
    }])

    if history is None or len(history) == 0:
        combined = new_row
    else:
        combined = pd.concat([history, new_row], ignore_index=True)

    try:
        combined.to_csv(path, index=False, encoding=CSV_ENCODING)
    except PermissionError:
        return False, "💾 history.csv가 엑셀 같은 다른 프로그램에서 열려 있어서 저장하지 못했어요. 파일을 닫고 다시 눌러 주세요."
    except Exception as error:
        return False, f"💾 기록을 저장하다가 문제가 생겼어요: {error}"

    return True, ""


def make_editor_table(history):
    """먹은 기록을 최신순으로 정렬하고, 수정 표에 쓸 한글 칸 이름으로 바꾼다."""
    table = history.copy()
    # 같은 날짜끼리는 나중에 저장한 줄이 위로 오도록 원래 순서 번호를 붙여 둔다
    table["순서"] = range(len(table))
    table = table.sort_values(by=["date", "순서"], ascending=[False, False])
    table = table.reset_index(drop=True)

    # 기록이 0줄이어도 칸마다 종류(날짜·글자·숫자)를 확실히 정해 둔다
    editor_table = pd.DataFrame({
        "날짜": pd.to_datetime(table["date"], errors="coerce"),
        "가게": table["store"].astype(str),
        "메뉴": table["menu"].astype(str),
        "가격": pd.to_numeric(table["price"], errors="coerce").astype("Int64"),
    })
    return editor_table


def save_edited_history(edited_table):
    """수정 표의 내용을 검사한 뒤 history.csv에 통째로 다시 저장한다."""
    new_rows = []
    problems = []

    # 화면은 최신순이므로 거꾸로 읽어서 원래(오래된 것부터) 순서로 되돌린다
    row_count = len(edited_table)
    for position in range(row_count - 1, -1, -1):
        row = edited_table.iloc[position]
        line_number = position + 1

        meal_date = row["날짜"]
        store = row["가게"]
        menu = row["메뉴"]
        price = row["가격"]

        # 완전히 빈 줄은 그냥 건너뛴다
        if pd.isna(meal_date) and pd.isna(store) and pd.isna(menu) and pd.isna(price):
            continue

        if pd.isna(meal_date):
            problems.append(f"{line_number}번째 줄: 날짜가 비어 있어요.")
            continue
        if pd.isna(store) or str(store).strip() == "":
            problems.append(f"{line_number}번째 줄: 가게 이름이 비어 있어요.")
            continue
        if pd.isna(menu) or str(menu).strip() == "":
            problems.append(f"{line_number}번째 줄: 메뉴가 비어 있어요.")
            continue
        if pd.isna(price) or int(price) < 0:
            problems.append(f"{line_number}번째 줄: 가격을 숫자로 적어 주세요.")
            continue

        new_rows.append({
            "date": pd.Timestamp(meal_date).date().isoformat(),
            "store": str(store).strip(),
            "menu": str(menu).strip(),
            "price": int(price),
        })

    if len(problems) > 0:
        return False, "저장하지 못했어요. 이 부분을 고쳐 주세요: " + " / ".join(problems)

    new_history = pd.DataFrame(new_rows, columns=HISTORY_COLUMNS)
    # 날짜순으로 정리한다 (같은 날짜끼리는 원래 순서 유지)
    new_history = new_history.sort_values(by="date", kind="stable")

    path = os.path.join(BASE_FOLDER, HISTORY_FILE)
    try:
        new_history.to_csv(path, index=False, encoding=CSV_ENCODING)
    except PermissionError:
        return False, "💾 history.csv가 엑셀 같은 다른 프로그램에서 열려 있어서 저장하지 못했어요. 파일을 닫고 다시 눌러 주세요."
    except Exception as error:
        return False, f"💾 기록을 저장하다가 문제가 생겼어요: {error}"

    return True, ""


# ==========================================================
# [통계]
# ==========================================================

def get_this_week_range(today):
    """오늘이 속한 주의 월요일과 일요일 날짜를 구한다."""
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


def get_week_records(history, monday, sunday):
    """먹은 기록 중 월요일~일요일 사이의 줄만 남긴다."""
    records = history.copy()
    records["날짜"] = pd.to_datetime(records["date"], errors="coerce")
    records = records.dropna(subset=["날짜"])
    records["날짜"] = records["날짜"].dt.date

    records = records[records["날짜"] >= monday]
    records = records[records["날짜"] <= sunday]
    return records


def get_top_menus(records, how_many):
    """가장 많이 먹은 메뉴를 횟수 순으로 how_many개 돌려준다."""
    counts = records["menu"].value_counts().head(how_many)
    top_table = pd.DataFrame({
        "메뉴": counts.index.tolist(),
        "먹은 횟수": counts.values.tolist(),
    })
    return top_table


# ==========================================================
# [화면 그리기]
# ==========================================================

def init_session_state():
    """처음 실행할 때 화면 상태를 담을 칸을 만든다."""
    # "사용자_답": 사용자가 직접 고른 답 목록. [{"질문": 질문id, "답": 선택지 글자}, ...] (고른 순서대로)
    if "사용자_답" not in st.session_state:
        st.session_state["사용자_답"] = []
    # "대결_선택": 1:1 대결에서 이긴 쪽으로 고른 메뉴 이름 목록 (고른 순서대로)
    if "대결_선택" not in st.session_state:
        st.session_state["대결_선택"] = []
    # "저장한_가게": 지금 결과 화면에서 이미 저장한 가게 이름. 없으면 None → 두 번 저장 막기
    if "저장한_가게" not in st.session_state:
        st.session_state["저장한_가게"] = None
    # "풍선_보여주기": 저장 직후 화면에서 풍선을 딱 한 번 띄우기 위한 표시 (True/False)
    if "풍선_보여주기" not in st.session_state:
        st.session_state["풍선_보여주기"] = False
    # "랜덤_메뉴": '완전 랜덤' 버튼으로 뽑은 메뉴 이름. 없으면 None (질문으로 고르는 중)
    if "랜덤_메뉴" not in st.session_state:
        st.session_state["랜덤_메뉴"] = None
    # "기록표_번호": 먹은 기록 수정 표를 새로 그릴 때마다 1씩 올리는 번호 (저장·되돌리기 후 표 초기화용)
    if "기록표_번호" not in st.session_state:
        st.session_state["기록표_번호"] = 0
    # "기록_저장됨": 기록 수정을 저장한 직후 안내 문구를 한 번 보여 주기 위한 표시 (True/False)
    if "기록_저장됨" not in st.session_state:
        st.session_state["기록_저장됨"] = False
    # "시작함": 첫 화면에서 '시작하기'를 눌렀는지 (False면 첫 화면을 보여 준다)
    if "시작함" not in st.session_state:
        st.session_state["시작함"] = False


def reset_save_flags():
    """결과 화면이 바뀌면 '이미 저장함' 표시를 지운다."""
    st.session_state["저장한_가게"] = None
    st.session_state["풍선_보여주기"] = False


# ---------- 슬롯머신 ----------

def make_slot_html(top_text, middle_text, bottom_text, is_done):
    """슬롯머신 한 장면(위·가운데·아래 세 줄)의 HTML을 만든다."""
    if is_done:
        box_class = "slot-box done"
        title = "🎉 당 첨 🎉"
    else:
        box_class = "slot-box"
        title = "🎰 두 구 두 구"
    return (
        f'<div class="{box_class}">'
        f'<div class="slot-title">{title}</div>'
        '<div class="slot-window">'
        f'<div class="slot-row">{html.escape(top_text)}</div>'
        f'<div class="slot-row current">{html.escape(middle_text)}</div>'
        f'<div class="slot-row">{html.escape(bottom_text)}</div>'
        '</div></div>'
    )


def spin_slot_machine(placeholder, labels, final_label):
    """슬롯머신처럼 글자를 빠르게 돌리다가 점점 느려지며 final_label에서 멈춘다. (약 2초)"""
    step_count = 18

    # 1단계: 돌아갈 순서를 미리 만든다. 바로 앞과 같은 글자가 연달아 나오지 않게 하고, 마지막은 당첨 글자.
    sequence = []
    for step in range(step_count - 1):
        candidate = random.choice(labels)
        if len(labels) > 1:
            while len(sequence) > 0 and candidate == sequence[-1]:
                candidate = random.choice(labels)
        sequence.append(candidate)
    sequence.append(final_label)

    # 2단계: 한 장면씩 보여 준다. 뒤로 갈수록 멈추는 시간이 길어져서 '점점 느려지는' 느낌이 난다.
    for step in range(step_count):
        if step > 0:
            top_text = sequence[step - 1]
        else:
            top_text = random.choice(labels)
        if step + 1 < step_count:
            bottom_text = sequence[step + 1]
        else:
            bottom_text = random.choice(labels)

        placeholder.markdown(make_slot_html(top_text, sequence[step], bottom_text, False), unsafe_allow_html=True)
        slow_down = (step / step_count) * (step / step_count)
        time.sleep(0.03 + slow_down * 0.17)

    # 3단계: 당첨 장면을 잠깐 보여 준다
    placeholder.markdown(make_slot_html(sequence[-2], final_label, random.choice(labels), True), unsafe_allow_html=True)
    time.sleep(0.7)


# ---------- 버튼을 눌렀을 때 하는 일 ----------

def choose_answer(question_id, option):
    """질문의 선택지를 눌렀을 때: 답을 저장하고 화면을 다시 그린다."""
    st.session_state["사용자_답"].append({"질문": question_id, "답": option})
    st.session_state["대결_선택"] = []
    st.session_state["랜덤_메뉴"] = None
    reset_save_flags()
    st.rerun()


def choose_random_option(question_id, options, placeholder):
    """'🎰 슬롯머신 돌리기': 선택지 중 하나를 무작위로 뽑고, 슬롯머신을 돌린 뒤 그 답을 고른다."""
    picked_option = random.choice(options)
    labels = []
    for option in options:
        labels.append(get_option_label(option))
    spin_slot_machine(placeholder, labels, get_option_label(picked_option))
    choose_answer(question_id, picked_option)


def choose_duel(menu):
    """1:1 대결에서 메뉴를 골랐을 때: 고른 메뉴를 저장하고 화면을 다시 그린다."""
    st.session_state["대결_선택"].append(menu)
    reset_save_flags()
    st.rerun()


def choose_random_duel(rows, left_menu, right_menu, placeholder):
    """대결에서 '🎰 슬롯머신': 두 메뉴 중 하나를 무작위로 뽑는다."""
    picked_menu = random.choice([left_menu, right_menu])
    left_label = get_menu_emoji(rows, left_menu) + " " + left_menu
    right_label = get_menu_emoji(rows, right_menu) + " " + right_menu
    picked_label = get_menu_emoji(rows, picked_menu) + " " + picked_menu
    spin_slot_machine(placeholder, [left_label, right_label], picked_label)
    choose_duel(picked_menu)


def start_full_random(rows, placeholder):
    """'🎰 완전 랜덤': 질문 없이 전체 메뉴 중 하나를 슬롯머신으로 바로 뽑는다."""
    tagged_rows = rows[rows["base"] != ""]
    menu_names = get_menu_names(tagged_rows)
    if len(menu_names) == 0:
        return

    # 다시 뽑을 때 같은 메뉴가 연속으로 나오지 않게 한다 (메뉴가 2개 이상일 때)
    choices = list(menu_names)
    previous_menu = st.session_state["랜덤_메뉴"]
    if previous_menu in choices and len(choices) > 1:
        choices.remove(previous_menu)
    picked_menu = random.choice(choices)

    labels = []
    for menu in menu_names:
        labels.append(get_menu_emoji(rows, menu) + " " + menu)
    spin_slot_machine(placeholder, labels, get_menu_emoji(rows, picked_menu) + " " + picked_menu)

    st.session_state["사용자_답"] = []
    st.session_state["대결_선택"] = []
    st.session_state["랜덤_메뉴"] = picked_menu
    reset_save_flags()
    st.rerun()


def start_app():
    """첫 화면의 '시작하기': 첫 질문으로 넘어간다."""
    st.session_state["시작함"] = True
    st.session_state["사용자_답"] = []
    st.session_state["대결_선택"] = []
    st.session_state["랜덤_메뉴"] = None
    reset_save_flags()
    st.rerun()


def go_back():
    """'← 이전': 마지막으로 고른 것 하나를 지운다. (랜덤 결과 → 대결 선택 → 질문 답 → 첫 화면 순서)"""
    if st.session_state["랜덤_메뉴"] is not None:
        st.session_state["랜덤_메뉴"] = None
    elif len(st.session_state["대결_선택"]) > 0:
        st.session_state["대결_선택"].pop()
    elif len(st.session_state["사용자_답"]) > 0:
        st.session_state["사용자_답"].pop()
    else:
        st.session_state["시작함"] = False   # 첫 질문에서 누르면 첫 화면으로
    reset_save_flags()
    st.rerun()


def restart():
    """'🏠 처음으로': 고른 답을 모두 지우고 첫 화면으로 돌아간다."""
    st.session_state["사용자_답"] = []
    st.session_state["대결_선택"] = []
    st.session_state["랜덤_메뉴"] = None
    st.session_state["시작함"] = False
    reset_save_flags()
    st.rerun()


def eat_here(store, menu, price):
    """'🍽 오늘 이거 먹을거야': 기록을 저장한다. 같은 화면에서 이미 저장했으면 다시 저장하지 않는다."""
    if st.session_state["저장한_가게"] is not None:
        return
    is_saved, message = save_history(store, menu, price)
    if is_saved:
        st.session_state["저장한_가게"] = store
        st.session_state["풍선_보여주기"] = True
        st.rerun()
    else:
        st.error(message)


# ---------- 작은 화면 조각 ----------

def draw_html(html_text):
    """HTML 조각을 화면에 그린다."""
    st.markdown(html_text, unsafe_allow_html=True)


def draw_header():
    """맨 위 프로그램 제목을 그린다."""
    draw_html(
        '<div class="app-header">'
        '<span class="app-pill">📍 부산역 2번 출구 근처</span>'
        '<div class="app-title">🍱 진짜 <span>오늘 점심</span> 뭐먹지?</div>'
        '</div>'
    )


def draw_empty_box(emoji, title, message):
    """기록이 없을 때 보여 줄 친절한 안내 상자를 그린다."""
    draw_html(
        '<div class="empty-box">'
        f'<div class="big">{emoji}</div>'
        f'<div class="title">{title}</div>'
        f'<div>{message}</div>'
        '</div>'
    )


def draw_metric_card(label, value, unit):
    """요약 숫자 카드 하나를 그린다."""
    draw_html(
        '<div class="metric-card">'
        f'<div class="metric-label">{label}</div>'
        f'<div class="metric-value">{value}<span>{unit}</span></div>'
        '</div>'
    )


def make_chips_html(steps):
    """지금까지 고른 답을 알약(칩) 모양 HTML로 만든다. 자동으로 넘어간 답도 함께 보여 준다."""
    if len(steps) == 0:
        inner = '<span class="chip-empty">아직 고른 게 없어요</span>'
    else:
        inner = ""
        for step in steps:
            label = html.escape(get_option_label(step["답"]))
            if step["자동"]:
                inner = inner + f'<span class="chip chip-auto">{label} <small>(자동)</small></span>'
            else:
                inner = inner + f'<span class="chip">{label}</span>'
    return '<div class="chip-box"><div class="chip-label">✔ 지금까지 고른 것</div>' + inner + '</div>'


def draw_nav_buttons(can_go_back):
    """'← 이전'과 '🏠 처음으로' 버튼을 같은 크기로 나란히 그린다."""
    draw_html('<div class="space-m"></div>')
    with st.container(key="nav_area"):
        left_column, right_column = st.columns(2)
        with left_column:
            if st.button("← 이전", key="nav_back", disabled=not can_go_back):
                go_back()
        with right_column:
            if st.button("🏠 처음으로", key="nav_restart"):
                restart()


def draw_background():
    """images 폴더의 음식 사진으로 만든 모자이크를 배경에 깔고, 천천히 비스듬히 흘러가게 한다."""
    mosaic_uri = get_background_mosaic_uri()
    if mosaic_uri is None:
        return   # 사진이 없으면 기본 베이지 배경 그대로

    # 모자이크 한 장을 화면에 보이는 크기 (그림의 절반 크기 → 선명하게 보임)
    tile_size = (MOSAIC_TILE + MOSAIC_GAP) * MOSAIC_GRID // 2
    draw_html(
        "<style>"
        ".stApp { isolation: isolate; background: #FFF1E4 !important; }"   # 위치 방식(position)은 건드리지 않는다
        '[data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"], .main { background: transparent !important; }'
        # 모자이크 층: 화면보다 크게 깔고 비스듬히 기울인 뒤, 한 장 크기만큼 천천히 움직이면 끊김 없이 반복된다
        ".stApp::before {"
        "  content: ''; position: fixed; top: -800px; left: -800px; right: -800px; bottom: -800px;"
        f"  background-image: url('{mosaic_uri}');"
        f"  background-size: {tile_size}px {tile_size}px; background-repeat: repeat;"
        "  transform: rotate(-8deg);"
        "  animation: food-drift 70s linear infinite;"
        "  z-index: -2; pointer-events: none;"
        "}"
        "@keyframes food-drift {"
        "  from { transform: rotate(-8deg) translate3d(0, 0, 0); }"
        f"  to {{ transform: rotate(-8deg) translate3d(-{tile_size}px, -{tile_size}px, 0); }}"
        "}"
        # 색 덮개 층: 가운데는 밝게, 가장자리는 주황빛으로 살짝 → 전체 색감 통일
        ".stApp::after {"
        "  content: ''; position: fixed; top: 0; left: 0; right: 0; bottom: 0;"
        "  background: radial-gradient(ellipse at center, rgba(255, 246, 238, 0.62) 0%, rgba(255, 228, 206, 0.80) 100%);"
        "  z-index: -1; pointer-events: none;"
        "}"
        "@media (prefers-reduced-motion: reduce) { .stApp::before { animation: none; } }"
        "</style>"
    )


# ---------- 첫 화면 ----------

def make_last_meal_card(history, rows, today):
    """첫 화면용: 오늘·어제·최근에 먹은 점심을 한 장짜리 카드 HTML로 만든다."""
    if history is None or len(history) == 0:
        return (
            '<div class="home-card"><div class="home-card-label">🍽 최근 점심</div>'
            '<div class="home-card-main">아직 기록이 없어요</div>'
            '<div class="home-card-sub">오늘이 첫 기록이 되겠네요!</div></div>'
        )

    records = history.copy()
    records["날짜"] = pd.to_datetime(records["date"], errors="coerce").dt.date
    records = records.dropna(subset=["날짜"])
    if len(records) == 0:
        return ""

    yesterday = today - timedelta(days=1)
    today_records = records[records["날짜"] == today]
    yesterday_records = records[records["날짜"] == yesterday]

    # 오늘 기록 → 어제 기록 → 가장 최근 기록 순서로 하나 고른다
    if len(today_records) > 0:
        meal = today_records.iloc[-1]
        label = "✅ 오늘 점심 (이미 골랐어요)"
    elif len(yesterday_records) > 0:
        meal = yesterday_records.iloc[-1]
        label = "🕘 어제 점심"
    else:
        meal = records.iloc[-1]
        label = f"🕘 최근 점심 ({meal['날짜'].month}/{meal['날짜'].day})"

    menu = str(meal["menu"])
    emoji = get_menu_emoji(rows, menu)
    return (
        '<div class="home-card">'
        f'<div class="home-card-label">{label}</div>'
        f'<div class="home-card-main">{emoji} {html.escape(menu)}</div>'
        f'<div class="home-card-sub">{html.escape(str(meal["store"]))} · {format_won(meal["price"])}</div>'
        '</div>'
    )


def draw_home(rows):
    """첫 화면: 날짜 인사, 음식 사진, 최근 점심, 이번 주 요약, '시작하기' 버튼을 그린다."""
    today = date.today()
    weekday_names = ["월", "화", "수", "목", "금", "토", "일"]
    draw_html(
        f'<div class="home-date">{today.month}월 {today.day}일 {weekday_names[today.weekday()]}요일</div>'
        '<div class="home-hello">오늘 점심, 같이 골라 볼까요? 🍽</div>'
    )

    # 음식 사진 3장 (사진이 없으면 이모지)
    photo_paths = list_food_photos()
    if len(photo_paths) > 0:
        picked_paths = random.sample(photo_paths, min(3, len(photo_paths)))
        photos_html = '<div class="home-photos">'
        for photo_path in picked_paths:
            menu_name = os.path.splitext(os.path.basename(photo_path))[0]
            photos_html = photos_html + (
                '<div class="home-photo">'
                f'<img src="{make_image_data_uri(photo_path, 300)}">'
                f'<span>{html.escape(menu_name)}</span>'
                '</div>'
            )
        photos_html = photos_html + '</div>'
        draw_html(photos_html)
    else:
        draw_html('<div class="home-emojis">🍲🍜🍔🍣🍢</div>')

    # 최근 점심 카드
    history, message = load_history()
    draw_html(make_last_meal_card(history, rows, today))

    # 이번 주 요약
    if history is not None and len(history) > 0:
        monday, sunday = get_this_week_range(today)
        week_records = get_week_records(history, monday, sunday)
        draw_html('<div class="space-s"></div>')
        left_column, right_column = st.columns(2)
        with left_column:
            draw_metric_card("💸 이번 주 지출", f"{int(week_records['price'].sum()):,}", "원")
        with right_column:
            draw_metric_card("🍚 이번 주 점심", f"{len(week_records)}", "끼")

        # 같은 메뉴를 이번 주에 2번 이상 먹었으면 한마디
        if len(week_records) > 0:
            top_menus = get_top_menus(week_records, 1)
            top_menu = str(top_menus.iloc[0]["메뉴"])
            top_count = int(top_menus.iloc[0]["먹은 횟수"])
            if top_count >= 2:
                draw_html(f'<div class="home-tease">😏 이번 주 {html.escape(top_menu)}만 {top_count}번째예요. 오늘은 다른 거 어때요?</div>')

    # 준비된 데이터 양
    store_count = len(rows["store"].unique())
    menu_count = len(get_menu_names(rows))
    draw_html(f'<div class="home-data">🏪 부산역 근처 가게 {store_count}곳 · 🍽 메뉴 {menu_count}개 준비 완료</div>')

    with st.container(key="start_area"):
        if st.button("🍽 오늘 점심 고르러 가기", key="start", type="primary"):
            start_app()


# ---------- 질문 화면 ----------

def draw_question_screen(state):
    """질문 단계 화면: 진행 막대, 고른 것 칩, 질문 제목, 2칸 바둑판 선택지, 슬롯머신 버튼을 그린다."""
    steps = state["단계"]
    question_id = state["질문id"]
    question = QUESTIONS[question_id]
    options = state["선택지"]

    # 진행 막대: 지금까지 정한 답 수 ÷ (정한 답 수 + 앞으로 남은 최대 질문 수)
    done_count = len(steps)
    remaining_count = count_remaining_questions(question_id)
    progress_value = done_count / (done_count + remaining_count)
    st.progress(progress_value, text=f"{done_count}개 정했어요 · 남은 후보 {len(state['후보'])}개")

    draw_html(make_chips_html(steps))
    draw_html(f'<div class="question-step">QUESTION {done_count + 1}</div>')
    draw_html(f'<div class="question-title">{html.escape(question["제목"])}</div>')
    draw_html('<div class="space-s"></div>')

    # 선택지는 항상 한 줄에 2개씩. 홀수면 마지막 줄 오른쪽은 비워 둔다 (그래서 모든 상자 크기가 같다)
    with st.container(key="choice_area"):
        for start in range(0, len(options), 2):
            left_column, right_column = st.columns(2)
            row_columns = [left_column, right_column]
            for position in range(2):
                if start + position >= len(options):
                    break
                option = options[start + position]
                with row_columns[position]:
                    if st.button(get_option_label(option), key=f"choice_{question_id}_{option}"):
                        choose_answer(question_id, option)

    # 고르기 귀찮을 때: 슬롯머신 (첫 질문은 버튼 2개 나란히, 그다음부터는 1개 가운데)
    is_first_question = len(st.session_state["사용자_답"]) == 0
    with st.container(key="random_area"):
        draw_html('<div class="or-line">— 고르기 귀찮다면 —</div>')
        slot_placeholder = st.empty()   # 슬롯머신이 돌아갈 자리
        if is_first_question:
            left_column, right_column = st.columns(2)
            with left_column:
                if st.button("🎰 이 질문 슬롯 돌리기", key=f"random_{question_id}"):
                    choose_random_option(question_id, options, slot_placeholder)
            with right_column:
                if st.button("🎲 완전 랜덤 메뉴", key="random_all"):
                    start_full_random(state["행"], slot_placeholder)
        else:
            with st.container(key="random_single"):
                if st.button("🎰 이 질문 슬롯 돌리기", key=f"random_{question_id}"):
                    choose_random_option(question_id, options, slot_placeholder)

    draw_nav_buttons(True)   # 첫 질문에서 '이전'을 누르면 첫 화면으로 간다


# ---------- 1:1 대결 화면 ----------

def draw_duel_menu(rows, menu, button_key):
    """1:1 대결에서 메뉴 하나의 큰 버튼과 짧은 정보를 그린다."""
    emoji = get_menu_emoji(rows, menu)
    if st.button(f"{emoji} {menu}", key=button_key):
        choose_duel(menu)
    stores = get_store_list(rows, menu)
    lowest_price = stores["price"].min()
    draw_html(f'<div class="duel-info">최저 {format_won(lowest_price)} · {len(stores)}곳</div>')


def draw_duel_screen(state, duel):
    """1:1 대결 화면: '둘 중 뭐가 더 끌려?'와 두 메뉴 버튼, 슬롯머신 버튼을 그린다."""
    rows = state["행"]
    total_count = duel["총경기"]
    done_count = duel["치른경기"]

    st.progress(done_count / total_count, text=f"질문 끝! 1:1 대결 {done_count + 1} / {total_count}")
    draw_html(make_chips_html(state["단계"]))
    draw_html(f'<div class="question-step">⚔️ ROUND {done_count + 1} / {total_count}</div>')
    draw_html('<div class="question-title">둘 중 뭐가 더 끌려?</div>')
    draw_html(f'<div class="question-hint">남은 후보 {len(state["후보"])}개를 2개씩 맞붙여요</div>')

    left_menu = duel["대결"][0]
    right_menu = duel["대결"][1]

    draw_html('<div class="vs-line">VS</div>')
    with st.container(key="duel_area"):
        left_column, right_column = st.columns(2)
        with left_column:
            draw_duel_menu(rows, left_menu, "duel_left")
        with right_column:
            draw_duel_menu(rows, right_menu, "duel_right")

    with st.container(key="random_area"):
        draw_html('<div class="or-line">— 둘 다 좋다면 —</div>')
        slot_placeholder = st.empty()
        with st.container(key="random_single"):
            if st.button("🎰 슬롯으로 정하기", key="random_duel"):
                choose_random_duel(rows, left_menu, right_menu, slot_placeholder)

    can_go_back = len(st.session_state["대결_선택"]) > 0 or len(st.session_state["사용자_답"]) > 0
    draw_nav_buttons(can_go_back)


# ---------- 결과 화면 ----------

def draw_result_screen(rows, steps, winner, how):
    """결과 화면: 위에 추천 메뉴 카드, 아래에 가게 카드 목록(먹을거야 버튼, 지도 버튼)을 그린다.
    how: 어떻게 정해졌는지 ("질문", "대결", "랜덤")"""
    saved_store = st.session_state["저장한_가게"]

    st.progress(1.0, text="완료! 오늘의 점심이 정해졌어요 🎉")

    # 저장 직후에만 성공 메시지와 풍선을 보여 준다
    if saved_store is not None:
        st.success(f"✅ 오늘 점심은 '{saved_store}'의 {winner}! 📒 먹은 기록에 적어 뒀어요.")
    if st.session_state["풍선_보여주기"]:
        st.balloons()
        st.session_state["풍선_보여주기"] = False

    # ----- 추천 메뉴 카드 -----
    if how == "랜덤":
        summary_title = "어떻게 골랐나"
        summary_text = "🎲 질문 없이 완전 랜덤으로 뽑았어요"
    else:
        summary_title = "내가 고른 조건"
        summary_parts = []
        for step in steps:
            summary_parts.append(html.escape(get_option_label(step["답"])))
        if how == "대결":
            summary_parts.append("⚔️ 1:1 대결 우승")
        if len(summary_parts) == 0:
            summary_text = "조건에 맞는 메뉴가 하나뿐이라 바로 정해졌어요"
        else:
            summary_text = " · ".join(summary_parts)

    # 사진이 있으면 사진, 없으면 이모지
    photo_path = find_menu_photo(rows, winner)
    if photo_path is None:
        picture_html = f'<div class="result-emoji">{get_menu_emoji(rows, winner)}</div>'
    else:
        picture_html = make_photo_html(photo_path)

    draw_html(
        '<div class="result-card">'
        '<div class="result-badge">🎉 오늘의 추천!</div>'
        + picture_html +
        f'<div class="result-menu">{html.escape(winner)}</div>'
        f'<div class="result-summary-title">{summary_title}</div>'
        f'<div class="result-summary">{summary_text}</div>'
        '</div>'
    )

    if how == "랜덤":
        with st.container(key="random_area"):
            draw_html('<div class="space-s"></div>')
            slot_placeholder = st.empty()
            with st.container(key="random_single"):
                if st.button("🎲 다른 걸로 다시 뽑기", key="random_again"):
                    all_rows, message = load_menu_rows()
                    start_full_random(all_rows, slot_placeholder)

    # ----- 가게 카드 목록 -----
    stores = get_store_list(rows, winner)
    draw_html(f'<div class="section-title">🏪 먹으러 갈 곳 {len(stores)}곳</div>')
    draw_html('<div class="section-sub">싼 순 → 가까운 순 · 📍를 누르면 네이버 지도</div>')

    for index in range(len(stores)):
        store_row = stores.iloc[index]
        store_name = store_row["store"]
        price = int(store_row["price"])
        walk_min = int(store_row["walk_min"])

        badge = ""
        if index == 0 and len(stores) > 1:
            badge = '<span class="cheap-badge">최저가</span>'

        with st.container(key=f"store_card_{index}"):
            draw_html(
                '<div class="store-top">'
                f'<div class="store-name">{html.escape(store_name)}{badge}</div>'
                f'<div class="store-price">{format_won(price)}</div>'
                '</div>'
                f'<div class="store-meta">🚶 도보 {walk_min}분</div>'
            )

            # 이미 저장했으면 버튼을 잠가서 두 번 저장되지 않게 한다
            if saved_store is None:
                button_label = "🍽 이거 먹을거야"
                is_locked = False
            elif saved_store == store_name:
                button_label = "✔ 기록 완료"
                is_locked = True
            else:
                button_label = "🍽 이거 먹을거야"
                is_locked = True

            eat_column, map_column = st.columns(2)
            with eat_column:
                if st.button(button_label, key=f"eat_{index}", type="primary", disabled=is_locked):
                    eat_here(store_name, winner, price)
            with map_column:
                st.link_button("📍 위치 보기", get_map_url(store_name))

    can_go_back = (
        st.session_state["랜덤_메뉴"] is not None
        or len(st.session_state["대결_선택"]) > 0
        or len(st.session_state["사용자_답"]) > 0
    )
    draw_nav_buttons(can_go_back)


# ---------- 탭 3개 ----------

def draw_lunch_tab():
    """🍽 오늘의 점심 탭: 질문 → (대결) → 결과 중 지금 단계에 맞는 화면을 그린다."""
    rows, message = load_menu_rows()
    if rows is None:
        st.info(message)
        return

    missing_menus = get_menus_without_tags(rows)
    if len(missing_menus) > 0:
        st.warning("🏷 menu_tags.csv에 태그가 없어 추천에 안 나오는 메뉴: " + ", ".join(missing_menus))

    # 아직 '시작하기'를 안 눌렀으면 첫 화면
    if not st.session_state["시작함"]:
        draw_home(rows)
        return

    # '완전 랜덤'으로 뽑은 메뉴가 있으면 바로 결과 화면
    random_menu = st.session_state["랜덤_메뉴"]
    if random_menu is not None:
        if random_menu in get_menu_names(rows):
            draw_result_screen(rows, [], random_menu, "랜덤")
            return
        st.session_state["랜덤_메뉴"] = None  # 데이터가 바뀌어 메뉴가 없어졌으면 처음으로

    state = run_questions(rows, st.session_state["사용자_답"])

    if state["상태"] == "질문중":
        draw_question_screen(state)
        return

    candidates = state["후보"]
    if len(candidates) == 0:
        st.info("조건에 맞는 메뉴를 찾지 못했어요. 🔄 처음부터 다시 골라 주세요.")
        draw_nav_buttons(True)
        return

    if len(candidates) == 1:
        draw_result_screen(state["행"], state["단계"], candidates[0], "질문")
        return

    # 후보가 2개 이상 → 1:1 대결
    duel = run_duel(candidates, st.session_state["대결_선택"])
    if duel["우승"] is None:
        draw_duel_screen(state, duel)
    else:
        draw_result_screen(state["행"], state["단계"], duel["우승"], "대결")


def draw_history_tab():
    """📒 먹은 기록 탭: 요약 숫자 2개와, 고치고·지우고·추가할 수 있는 기록 표를 그린다."""
    history, message = load_history()
    if history is None:
        st.warning(message)
        return

    if st.session_state["기록_저장됨"]:
        st.success("💾 고친 내용을 저장했어요!")
        st.session_state["기록_저장됨"] = False

    if len(history) == 0:
        draw_empty_box(
            "📒",
            "아직 먹은 기록이 없어요",
            "점심 메뉴를 고르고 '🍽 이거 먹을거야'를 누르면<br>여기에 차곡차곡 쌓여요!",
        )
    else:
        total_meals = len(history)
        total_spent = int(history["price"].sum())
        left_column, right_column = st.columns(2)
        with left_column:
            draw_metric_card("🍚 먹은 점심", f"{total_meals:,}", "끼")
        with right_column:
            draw_metric_card("💸 총 지출", f"{total_spent:,}", "원")

    draw_html('<div class="section-title">🗓 먹은 기록 (최신순)</div>')
    draw_html(
        '<div class="edit-help">'
        '✏️ <b>고치기</b> 칸을 두 번 눌러요<br>'
        '➕ <b>추가</b> 표 맨 아래 빈 줄에 적어요<br>'
        '🗑 <b>지우기</b> 줄 맨 왼쪽을 눌러 고르고 휴지통 아이콘<br>'
        '다 고쳤으면 꼭 <b>💾 저장</b>을 눌러 주세요.'
        '</div>'
    )

    # 표 이름(key)에 번호를 붙여 두고, 저장·되돌리기 때 번호를 바꿔서 표를 새로 그린다
    editor_key = f"history_editor_{st.session_state['기록표_번호']}"
    edited_table = st.data_editor(
        make_editor_table(history),
        key=editor_key,
        num_rows="dynamic",
        hide_index=True,
        column_config={
            "날짜": st.column_config.DateColumn("날짜", format="YYYY-MM-DD", required=True),
            "가게": st.column_config.TextColumn("가게", required=True),
            "메뉴": st.column_config.TextColumn("메뉴", required=True),
            "가격": st.column_config.NumberColumn("가격", min_value=0, step=500, format="%d원", required=True),
        },
    )

    save_column, undo_column = st.columns(2)
    with save_column:
        if st.button("💾 저장", key="history_save", type="primary"):
            is_saved, message = save_edited_history(edited_table)
            if is_saved:
                st.session_state["기록표_번호"] = st.session_state["기록표_번호"] + 1
                st.session_state["기록_저장됨"] = True
                st.rerun()
            else:
                st.error(message)
    with undo_column:
        if st.button("↩ 고친 것 취소", key="history_undo"):
            st.session_state["기록표_번호"] = st.session_state["기록표_번호"] + 1
            st.rerun()


def draw_stats_tab():
    """📊 통계 탭: 이번 주 지출액과 자주 먹은 메뉴 TOP5 막대 차트를 그린다."""
    history, message = load_history()
    if history is None:
        st.warning(message)
        return

    if len(history) == 0:
        draw_empty_box("📊", "아직 통계를 낼 기록이 없어요", "점심을 기록하면 이번 주 지출과<br>자주 먹은 메뉴를 보여 드릴게요!")
        return

    monday, sunday = get_this_week_range(date.today())
    draw_html(f'<div class="section-title">📅 이번 주 ({monday.month}/{monday.day} 월 ~ {sunday.month}/{sunday.day} 일)</div>')
    draw_html('<div class="space-s"></div>')

    week_records = get_week_records(history, monday, sunday)
    if len(week_records) == 0:
        draw_empty_box("🗓", "이번 주에는 아직 기록이 없어요", "이번 주 첫 점심을 기록해 보세요!")
        return

    week_spent = int(week_records["price"].sum())
    week_meals = len(week_records)

    left_column, right_column = st.columns(2)
    with left_column:
        draw_metric_card("💸 이번 주 지출", f"{week_spent:,}", "원")
    with right_column:
        draw_metric_card("🍚 이번 주 점심", f"{week_meals:,}", "끼")

    draw_html('<div class="section-title">🏆 이번 주 자주 먹은 메뉴 TOP5</div>')
    draw_html('<div class="space-s"></div>')

    top_menus = get_top_menus(week_records, 5)
    st.bar_chart(top_menus, x="메뉴", y="먹은 횟수", color="#FF6B35")

    rank_html = '<div class="rank-box">'
    for index in range(len(top_menus)):
        menu = html.escape(str(top_menus.iloc[index]["메뉴"]))
        count = int(top_menus.iloc[index]["먹은 횟수"])
        rank_html = rank_html + f'<div class="rank-row"><b>{index + 1}위</b>{menu} · {count}번</div>'
    rank_html = rank_html + '</div>'
    draw_html(rank_html)


def main():
    """앱 전체를 그린다: 설정 → 디자인 → 제목 → 탭 3개."""
    st.set_page_config(page_title="진짜 오늘 점심 뭐먹지?", page_icon="🍱", layout="centered")
    draw_html(DESIGN_CSS)
    draw_background()
    init_session_state()
    draw_header()

    lunch_tab, history_tab, stats_tab = st.tabs(["🍽 점심 고르기", "📒 먹은 기록", "📊 통계"])
    with lunch_tab:
        draw_lunch_tab()
    with history_tab:
        draw_history_tab()
    with stats_tab:
        draw_stats_tab()




# ==========================================================
# [점검]
# ----------------------------------------------------------
# 앱 화면과는 따로, 터미널에서 데이터와 질문 구조를 자동으로 검사하는 구역이다.
#
# 쓰는 방법 (app.py가 있는 폴더에서):
#     python app.py check        → 요약만 보기
#     python app.py check all    → 모든 질문 경로와 결과를 한 줄씩 보기
#
# 하는 일:
#   1) 질문 데이터: "다음"에 적은 선택지·질문id가 실제로 있는지
#   2) menu_tags.csv: 태그 값이 질문 선택지 글자와 똑같은지 (띄어쓰기·가운뎃점까지)
#   3) 모든 질문 경로(예산·도보 포함)를 자동으로 끝까지 눌러 보고,
#      결과가 0개인 경로가 없는지, 대결까지 하면 정확히 1개가 남는지
#   4) 데이터가 없어 화면에 한 번도 안 나오는 선택지, 결과로 한 번도 안 나오는 메뉴 알림
# streamlit run app.py로 실행할 때는 이 구역이 돌지 않는다.
# ==========================================================

def run_self_check(show_all_paths):
    """모든 질문 경로를 자동으로 돌려서 결과가 정확히 1개 나오는지 확인하고 보고서를 출력한다."""
    print("=" * 60)
    print("[점검] 진짜 오늘 점심 뭐먹지? - 데이터와 질문 경로 자동 검사")
    print("=" * 60)

    rows, message = load_menu_rows()
    if rows is None:
        print("[중단] " + message)
        return

    problems = []   # 꼭 고쳐야 하는 문제
    notices = []    # 알아 두면 좋은 내용

    # 1) 질문 데이터 점검
    for question_id in QUESTIONS:
        question = QUESTIONS[question_id]
        for option in question["다음"]:
            if option not in question["선택지"]:
                problems.append(f"질문 '{question_id}'의 '다음'에 선택지에 없는 답 '{option}'이 있어요.")
            next_id = question["다음"][option]
            if next_id is not None and next_id not in QUESTIONS:
                problems.append(f"질문 '{question_id}'의 다음 질문 '{next_id}'이(가) 없어요.")
        next_id = question["기본다음"]
        if next_id is not None and next_id not in QUESTIONS:
            problems.append(f"질문 '{question_id}'의 기본다음 '{next_id}'이(가) 없어요.")

    # 2) 태그 값이 질문 선택지(태그 사전)에 있는지
    allowed_values = {}
    for column in TAG_COLUMNS:
        allowed_values[column] = []
    for question_id in QUESTIONS:
        question = QUESTIONS[question_id]
        if question["칸"] in allowed_values:
            for option in question["선택지"]:
                allowed_values[question["칸"]].append(option)

    for column in TAG_COLUMNS:
        for value in rows[column].unique().tolist():
            if value != "" and value not in allowed_values[column]:
                wrong_rows = rows[rows[column] == value]
                menu_list = ", ".join(wrong_rows["menu"].unique().tolist())
                problems.append(f"menu_tags.csv의 {column} 칸 값 '{value}'은(는) 질문 선택지에 없어요. (메뉴: {menu_list})")

    missing_menus = get_menus_without_tags(rows)
    if len(missing_menus) > 0:
        problems.append("menu_tags.csv에 태그가 없는 메뉴: " + ", ".join(missing_menus))

    # 3) 모든 경로 자동으로 돌리기 (스택: 아직 끝까지 안 가 본 '답 목록'을 쌓아 두는 곳)
    stack = [[]]
    finished_paths = []
    shown_options = []    # 화면에 한 번이라도 나온 (질문id, 선택지)
    result_menus = []     # 결과(대결 전 후보)로 한 번이라도 나온 메뉴

    while len(stack) > 0:
        answers = stack.pop()
        state = run_questions(rows, answers)

        for step in state["단계"]:
            pair = (step["질문"], step["답"])
            if pair not in shown_options:
                shown_options.append(pair)

        if state["상태"] == "질문중":
            for option in state["선택지"]:
                pair = (state["질문id"], option)
                if pair not in shown_options:
                    shown_options.append(pair)
                new_answers = list(answers)
                new_answers.append({"질문": state["질문id"], "답": option})
                stack.append(new_answers)
            continue

        # 질문이 끝난 경로
        candidates = state["후보"]
        if len(candidates) == 0:
            path_text = " > ".join(get_path_texts(state["단계"]))
            problems.append(f"결과가 0개인 경로가 있어요: {path_text}")
            continue

        for menu in candidates:
            if menu not in result_menus:
                result_menus.append(menu)

        # 대결을 끝까지 해 본다 (늘 왼쪽 메뉴를 고르는 방식으로 흉내)
        picks = []
        duel = run_duel(candidates, picks)
        while duel["우승"] is None and duel["대결"] is not None:
            picks.append(duel["대결"][0])
            duel = run_duel(candidates, picks)
        if duel["우승"] is None:
            problems.append(f"대결이 끝나지 않는 후보가 있어요: {candidates}")
            continue

        finished_paths.append({"단계": state["단계"], "후보": candidates, "우승": duel["우승"]})

    # 4) 화면에 한 번도 안 나오는 선택지
    for question_id in QUESTIONS:
        for option in QUESTIONS[question_id]["선택지"]:
            if (question_id, option) not in shown_options:
                notices.append(f"질문 '{QUESTIONS[question_id]['제목']}'의 선택지 '{option}'은(는) 데이터가 없어 화면에 안 나와요.")

    # 5) 결과로 한 번도 안 나오는 메뉴
    all_menus = get_menu_names(rows)
    for menu in all_menus:
        if menu not in result_menus:
            notices.append(f"메뉴 '{menu}'은(는) 어떤 경로로도 결과에 안 나와요. (태그 값을 확인해 보세요)")

    # 6) 사진 점검: 카테고리(form)마다 사진이 있는지, 사진이 안 나오는 메뉴는 몇 개인지
    form_names = []
    for form in rows["form"].unique().tolist():
        if form != "" and form not in form_names:
            form_names.append(form)
    forms_without_photo = []
    for form in form_names:
        if find_photo_file(form) is None:
            forms_without_photo.append(form)
    menus_without_photo = 0
    menus_without_own_photo = []   # 메뉴 이름 사진이 따로 없는 메뉴
    for menu in all_menus:
        if find_menu_photo(rows, menu) is None:
            menus_without_photo = menus_without_photo + 1
        if find_photo_file(menu) is None:
            menus_without_own_photo.append(menu)

    # ----- 보고서 출력 -----
    duel_count = 0
    biggest = 0
    for path in finished_paths:
        if len(path["후보"]) >= 2:
            duel_count = duel_count + 1
        if len(path["후보"]) > biggest:
            biggest = len(path["후보"])

    print(f"가게 줄 수: {len(rows)}  /  메뉴 수: {len(all_menus)}  /  질문 수: {len(QUESTIONS)}")
    print(f"끝까지 가 본 경로: {len(finished_paths)}개")
    print(f"  - 질문만으로 1개가 된 경로: {len(finished_paths) - duel_count}개")
    print(f"  - 1:1 대결로 1개를 고른 경로: {duel_count}개 (가장 많은 후보 {biggest}개)")
    print(f"결과로 나올 수 있는 메뉴: {len(result_menus)}개 / 전체 {len(all_menus)}개")
    print(f"[사진] 메뉴 사진 {len(all_menus) - len(menus_without_own_photo)}개 / 전체 메뉴 {len(all_menus)}개"
          f"  /  카테고리 사진 {len(form_names) - len(forms_without_photo)}개 / {len(form_names)}개"
          f"  /  이모지로 나오는 메뉴 {menus_without_photo}개")
    if len(menus_without_own_photo) > 0 and len(menus_without_own_photo) < len(all_menus):
        print("       메뉴 사진이 없는 메뉴: " + ", ".join(menus_without_own_photo)
              + "  (images 폴더에 메뉴이름.jpg로 넣어 주세요. 없으면 카테고리 사진 → 이모지 순서로 나와요)")

    if show_all_paths:
        print("-" * 60)
        for path in finished_paths:
            path_text = " > ".join(get_path_texts(path["단계"]))
            if len(path["후보"]) >= 2:
                print(f"{path_text}  =>  대결 {path['후보']}  =>  {path['우승']}")
            else:
                print(f"{path_text}  =>  {path['우승']}")

    print("-" * 60)
    if len(notices) > 0:
        print("[알림] 고치지 않아도 앱은 잘 돌아가요.")
        for notice in notices:
            print("  - " + notice)
    if len(problems) == 0:
        print("[통과] 어떤 답을 골라도 결과가 정확히 1개 나와요.")
    else:
        print(f"[문제] {len(problems)}개를 고쳐 주세요.")
        for problem in problems:
            print("  - " + problem)
    print("=" * 60)


def get_path_texts(steps):
    """점검 보고서용: 경로의 답을 글자 목록으로 만든다. 자동으로 고른 답에는 (자동)을 붙인다."""
    texts = []
    for step in steps:
        if step["자동"]:
            texts.append(step["답"] + "(자동)")
        else:
            texts.append(step["답"])
    return texts


# ==========================================================
# 프로그램 시작점
#   streamlit run app.py      → 앱 화면 (main)
#   python app.py check       → 점검 보고서 (run_self_check)
# ==========================================================
if len(sys.argv) >= 2 and sys.argv[1] == "check":
    show_all = len(sys.argv) >= 3 and sys.argv[2] == "all"
    run_self_check(show_all)
else:
    main()
