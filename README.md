# Zippto Night Owl: are late-night orders making or losing money?

Analysis of ~340k raw orders (16 weeks, 4 cities) to decide whether Zippto's midnight-4 AM delivery is margin-positive.

**Answer:** night orders lose Rs 21.52 each (day: +Rs 97.17), mainly from fixed store cost in Hyderabad and Gurugram. Free delivery raised night orders 14.9% but cut night margin 31%, and its lift fades. Recommendation: end free delivery, pause two cities, keep Bengaluru and Mumbai.

## Deliverables
- Report with CFO memo: report/Zippto_Night_Owl_Report.pdf (memo alone: report/Zippto_CFO_Memo.pdf)
- Live dashboard: https://zippto-night-owl-analysis-abcomwpngemu6jd9hwfzg6.streamlit.app

## Repo layout
- `sql/` : profiling, cleaning, the 12 answers, experiment, scenarios, bonus
- `dashboard/` : Streamlit app and slim data
- `report/` : report, memo, cleaning log, result tables
- `data/` : not committed (large). Download link is in the brief.

## How to reproduce
1. `pip install pandas scipy streamlit`
2. Put the dataset files in `data/`
3. Run `run_all.bat` (or the scripts in order: `sql\clean.py`, `sql\answers.py`, `sql\experiment.py`, `sql\scenarios.py`, `dashboard\build_data.py`)
4. `python -m streamlit run dashboard\app.py`

## Key assumptions
- Night = 00:00-04:00 IST; since launch = on or after 28 Sep 2026
- UTC rows ('Z' suffix) converted to IST before the night window is applied
- Cleaned = delivered, de-duplicated by order_id, non-test orders; refunds linked to the original order