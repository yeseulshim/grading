import pandas as pd
import streamlit as st

from grading import (
    create_encouragement,
    fetch_all_students,
    search_students,
    sync_data_to_db,
)

st.set_page_config(page_title="성적 확인 시스템", page_icon="📊", layout="wide")

# 세션 상태 초기화
if "searched" not in st.session_state:
    st.session_state.searched = False
if "sid_input" not in st.session_state:
    st.session_state.sid_input = ""
if "name_input" not in st.session_state:
    st.session_state.name_input = ""
if "search_results" not in st.session_state:
    st.session_state.search_results = None
if "messages" not in st.session_state:
    st.session_state.messages = []


def reset_view() -> None:
    """조회 완료 버튼 클릭 시 초기 화면 상태로 리셋."""
    st.session_state.searched = False
    st.session_state.sid_input = ""
    st.session_state.name_input = ""
    st.session_state.search_results = None
    st.session_state.messages = []


# 데이터 동기화 및 로드
sync_data_to_db()
all_df = fetch_all_students()

st.title("📊 학생 성적 확인 시스템")

# 1. 초기 대시보드: 등급별 분포(명수 및 비율) 막대그래프 + 총점 히스토그램
st.subheader("전체 성적 분포")

if all_df.empty:
    st.info(
        "현재 `data/scr.xls` (또는 `scr.xlsx`, `scr.csv`) 파일이 없어 `stat2030.db`에 저장된 학생 데이터가 0건입니다. "
        "`data/` 폴더에 성적 파일을 넣고 새로고침하면 자동으로 계산되어 표시됩니다."
    )
else:
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**등급별 분포 (명수 및 비율)**")
        grade_order = ["A", "B", "C", "F"]
        total_count = len(all_df)
        counts = all_df["grade"].value_counts().reindex(grade_order, fill_value=0)
        ratios = (counts / total_count * 100).round(1)

        dist_df = pd.DataFrame(
            {
                "등급": grade_order,
                "인원(명)": counts.values,
                "비율(%)": ratios.values,
                "표시": [f"{c}명 ({r}%)" for c, r in zip(counts.values, ratios.values)],
            }
        )
        st.bar_chart(dist_df.set_index("등급")["인원(명)"])
        st.dataframe(
            dist_df[["등급", "인원(명)", "비율(%)"]],
            use_container_width=True,
            hide_index=True,
        )

    with col2:
        st.markdown("**총점 분포 (히스토그램)**")
        bins = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
        labels = [f"{bins[i]}~{bins[i+1]}" for i in range(len(bins) - 1)]
        hist_series = pd.cut(all_df["total"], bins=bins, labels=labels, include_lowest=True)
        hist_counts = hist_series.value_counts().reindex(labels, fill_value=0)
        hist_df = pd.DataFrame({"점수 구간": labels, "학생 수": hist_counts.values}).set_index("점수 구간")
        st.bar_chart(hist_df)

st.divider()

# 2. 학생 성적 조회 입력창 (학번 또는 이름 중 하나만 입력해도 조회 가능)
st.subheader("개별 성적 조회")
with st.form("lookup_form"):
    in_col1, in_col2 = st.columns(2)
    with in_col1:
        sid_val = st.text_input("학번", key="sid_input", placeholder="예: 20260001")
    with in_col2:
        name_val = st.text_input("이름", key="name_input", placeholder="예: 홍길동")
    submitted = st.form_submit_button("성적 조회")

if submitted:
    if not sid_val.strip() and not name_val.strip():
        st.warning("학번 또는 이름 중 하나 이상을 입력해 주세요.")
    else:
        found = search_students(sid=sid_val, name=name_val)
        st.session_state.searched = True
        st.session_state.search_results = found
        st.session_state.messages = [
            create_encouragement(row["grade"])[0] for _, row in found.iterrows()
        ]

# 3. 조회 결과 한 줄 표 출력 + 등급별 응원 메시지 + [조회 완료] 초기화 버튼
if st.session_state.searched:
    results: pd.DataFrame | None = st.session_state.search_results
    if results is None or results.empty:
        st.error("일치하는 학생 정보를 찾을 수 없습니다. 입력한 학번 또는 이름을 다시 확인해 주세요.")
    else:
        st.success(f"총 {len(results)}건의 성적이 조회되었습니다.")
        display_df = results[["sid", "name", "mid", "fin", "att", "hw", "total", "rank", "grade"]].rename(
            columns={
                "sid": "학번",
                "name": "이름",
                "mid": "중간",
                "fin": "기말",
                "att": "출석",
                "hw": "과제",
                "total": "총점",
                "rank": "순위",
                "grade": "등급",
            }
        )
        st.dataframe(display_df, use_container_width=True, hide_index=True)

        for idx, (_, row) in enumerate(results.iterrows()):
            msg = st.session_state.messages[idx] if idx < len(st.session_state.messages) else ""
            st.info(f"**[{row['name']} ({row['sid']}) - {row['grade']}등급]** {msg}")

    st.button("조회 완료", on_click=reset_view, type="primary")
