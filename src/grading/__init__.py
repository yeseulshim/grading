from __future__ import annotations

import os
import random
import sqlite3
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "stat2030.db"

FALLBACK_MESSAGES: dict[str, list[str]] = {
    "A": [
        "꾸준한 노력과 성실함이 돋보이는 훌륭한 성적입니다! 지금의 학습 리듬을 계속 이어가세요.",
        "탁월한 성취를 이룬 것을 진심으로 축하합니다. 앞으로의 도전에서도 멋진 결과를 기대할게요!",
        "스스로 세운 기준을 끝까지 지켜낸 값진 결과입니다. 자신감을 가지고 다음 목표도 향해 나아가세요.",
    ],
    "B": [
        "안정적이고 성실한 학습 태도가 잘 드러나는 좋은 성적입니다. 한 단계 더 도약할 충분한 잠재력이 있어요!",
        "꾸준히 쌓아온 실력이 좋은 결과로 이어졌습니다. 부족했던 부분만 살짝 보완하면 다음엔 더 빛날 거예요.",
        "끝까지 포기하지 않고 완주한 점이 정말 멋집니다. 다음 학기에는 한 걸음 더 성장한 모습을 기대할게요!",
    ],
    "C": [
        "한 학기 동안 수고 많았습니다. 이번 경험을 발판 삼아 학습 전략을 조금만 다듬으면 훨씬 좋은 결과가 있을 거예요.",
        "끝까지 과정을 마친 것 자체가 의미 있는 첫걸음입니다. 부족했던 부분을 차근차근 채워나가 봅시다!",
        "지금의 결과보다 앞으로 성장할 가능성이 훨씬 큽니다. 스스로를 믿고 다음 도전을 준비해 보세요.",
    ],
    "F": [
        "이번 결과는 잠시 쉬어가는 과정일 뿐, 여러분의 가능성까지 평가하는 것은 아닙니다. 다시 시작할 수 있도록 응원합니다!",
        "아쉬움이 크겠지만 원인을 돌아보고 다시 준비한다면 분명히 극복할 수 있습니다. 포기하지 말고 한 걸음씩 다시 나아가요.",
        "누구나 예상치 못한 어려움을 겪을 수 있습니다. 이번 경험을 디딤돌 삼아 다음 기회에는 꼭 좋은 결실을 맺길 진심으로 응원합니다.",
    ],
}


def calculate_attendance(absent: int | float) -> int:
    """결석 횟수에 따른 출석 점수(10점 만점) 산정."""
    if pd.isna(absent):
        return 0
    absent_count = int(absent)
    if absent_count <= 1:
        return 10
    if absent_count <= 3:
        return 8
    if absent_count <= 5:
        return 6
    return 0


def find_input_file(data_dir: Path = DATA_DIR) -> Path | None:
    """data 폴더에서 scr.xls, scr.xlsx, scr.csv 순서로 입력 파일을 탐색."""
    for filename in ("scr.xls", "scr.xlsx", "scr.csv"):
        candidate = data_dir / filename
        if candidate.exists():
            return candidate
    return None


def load_raw_scores(file_path: Path) -> pd.DataFrame:
    """CSV 또는 Excel 파일을 DataFrame으로 로드."""
    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        try:
            return pd.read_csv(file_path, encoding="utf-8-sig")
        except UnicodeDecodeError:
            return pd.read_csv(file_path, encoding="cp949")
    return pd.read_excel(file_path)


def process_grades(df: pd.DataFrame) -> pd.DataFrame:
    """전처리 및 att, total, rank, grade 계산."""
    result = df.copy()
    result.columns = [str(c).strip().lower() for c in result.columns]

    if "name" not in result.columns:
        result["name"] = ""

    result["sid"] = result["sid"].astype(str).str.strip()
    result["name"] = result["name"].fillna("").astype(str).str.strip()
    result["dept"] = result["dept"].fillna("").astype(str).str.strip()

    for col in ("mid", "fin", "absent", "hw"):
        result[col] = pd.to_numeric(result[col], errors="coerce").fillna(0)

    result["absent"] = result["absent"].astype(int)
    result["att"] = result["absent"].apply(calculate_attendance)
    result["total"] = (result["mid"] + result["fin"] + result["att"] + result["hw"]).round(2)

    # 원본 순서 보존용 인덱스 (동점자 발생 시 원본 순서 우선)
    result["_orig_order"] = range(len(result))
    result = result.sort_values(by=["total", "_orig_order"], ascending=[False, True]).reset_index(drop=True)

    # 총점 순위 (1등이 최고점, 동점자는 동일 순위 부여)
    result["rank"] = result["total"].rank(method="min", ascending=False).astype(int)

    n = len(result)
    max_a = int(n * 0.30)
    max_ab = int(n * 0.70)
    max_abc = int(n * 0.95)

    grades: list[str] = []
    for idx, row in result.iterrows():
        if row["att"] == 0 or row["hw"] == 0:
            grades.append("F")
        elif idx < max_a:
            grades.append("A")
        elif idx < max_ab:
            grades.append("B")
        elif idx < max_abc:
            grades.append("C")
        else:
            grades.append("F")

    result["grade"] = grades
    cols = ["sid", "name", "dept", "mid", "fin", "absent", "att", "hw", "total", "rank", "grade"]
    return result[cols]


def init_db(db_path: Path = DB_PATH) -> None:
    """stat2030.db에 students 테이블 생성."""
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                sid TEXT PRIMARY KEY,
                name TEXT,
                dept TEXT,
                mid REAL,
                fin REAL,
                absent INTEGER,
                att INTEGER,
                hw REAL,
                total REAL,
                rank INTEGER,
                grade TEXT
            )
            """
        )
        conn.commit()


def sync_data_to_db(data_dir: Path = DATA_DIR, db_path: Path = DB_PATH) -> int:
    """입력 파일이 존재하면 성적을 계산해 SQLite DB에 저장하고 저장된 행 수 반환."""
    init_db(db_path)
    input_file = find_input_file(data_dir)
    if input_file is None:
        return get_student_count(db_path)

    raw_df = load_raw_scores(input_file)
    processed_df = process_grades(raw_df)

    with sqlite3.connect(db_path) as conn:
        processed_df.to_sql("students", conn, if_exists="replace", index=False)
        conn.commit()

    return len(processed_df)


def get_student_count(db_path: Path = DB_PATH) -> int:
    """DB에 저장된 학생 수 반환."""
    if not db_path.exists():
        return 0
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute("SELECT COUNT(*) FROM students")
        return int(cur.fetchone()[0])


def fetch_all_students(db_path: Path = DB_PATH) -> pd.DataFrame:
    """전체 학생 성적 데이터 조회."""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM students ORDER BY rank ASC, sid ASC", conn)


def search_students(sid: str = "", name: str = "", db_path: Path = DB_PATH) -> pd.DataFrame:
    """학번 또는 이름(둘 중 하나만 입력해도 조회 가능)으로 학생 성적 검색."""
    init_db(db_path)
    sid_clean = sid.strip()
    name_clean = name.strip()

    if not sid_clean and not name_clean:
        return pd.DataFrame()

    conditions: list[str] = []
    params: list[str] = []

    if sid_clean:
        conditions.append("sid = ?")
        params.append(sid_clean)
    if name_clean:
        conditions.append("name = ?")
        params.append(name_clean)

    where_clause = " AND ".join(conditions)
    query = f"SELECT * FROM students WHERE {where_clause} ORDER BY rank ASC, sid ASC"

    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(query, conn, params=params)


def create_encouragement(
    grade: str,
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> tuple[str, str]:
    """OpenAI 호환 LLM API가 설정된 경우 다채로운 한국어 격려 메시지를 생성하고, 미설정 시 기본 메시지 반환."""
    normalized_grade = str(grade).upper().strip()
    fallback_options = FALLBACK_MESSAGES.get(normalized_grade, FALLBACK_MESSAGES["C"])
    fallback = random.choice(fallback_options)

    resolved_key = (api_key if api_key is not None else os.getenv("OPENAI_API_KEY", "")).strip()
    if not resolved_key:
        return fallback, "fallback"

    try:
        from openai import OpenAI

        base_url = os.getenv("OPENAI_BASE_URL", "").strip() or None
        client = OpenAI(api_key=resolved_key, base_url=base_url)
        response = client.chat.completions.create(
            model=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "당신은 대학 학습자를 응원하는 따뜻하고 현실적인 한국어 코치입니다. "
                        "등급에 맞춰 매번 다른 표현의 짧은 격려 메시지 1~2문장을 작성하세요. "
                        "F에는 위로와 재도전 응원을, 다른 등급에는 구체적인 칭찬과 성장 응원을 담으세요. "
                        "학생의 이름, 학번, 점수 등 개인정보를 묻거나 추측하지 말고, 과장하거나 훈계하지 마세요."
                    ),
                },
                {
                    "role": "user",
                    "content": f"학생의 등급은 {normalized_grade}입니다. 격려 메시지를 작성해 주세요.",
                },
            ],
            temperature=0.9,
            max_tokens=120,
            frequency_penalty=0.5,
        )
        message = response.choices[0].message.content
        if message and message.strip():
            return message.strip(), "llm"
    except Exception:
        pass

    return fallback, "fallback"
