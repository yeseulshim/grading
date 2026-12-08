# grading (학생 성적 확인 시스템)

CSV 또는 Excel(`data/scr.xls`, `data/scr.xlsx`, `data/scr.csv`) 성적 파일을 읽어 출석점수, 총점, 순위, 등급을 계산한 뒤 SQLite(`stat2030.db`)에 저장하고 Streamlit 웹 대시보드로 조회하는 시스템입니다.

## 설치 및 실행

```bash
cd /home/kilroy/prj/grading
uv sync
uv run streamlit run app.py --server.address 0.0.0.0 --server.port 8501
