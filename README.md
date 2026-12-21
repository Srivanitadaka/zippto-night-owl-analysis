# zippto-night-owl-analysis
Are Zippto's midnight-4 AM orders profitable? Data cleaning, unit economics, free-delivery experiment, dashboard and CFO memo.

# Zippto Night Owl: are late-night orders making or losing money?

Analysis of ~340k raw orders (16 weeks, 4 cities) to decide whether
Zippto's midnight-4 AM delivery is margin-positive.

## Deliverables
- Report + CFO memo: <link>
- Live dashboard: <link>

## Repo layout
- `sql/` or `notebooks/`: cleaning, 12 answers, margin, experiment
- `report/`: report PDF and CFO memo
- `dashboard/`: dashboard code
- `data/`: not committed (large). Download link in the brief.

## How to reproduce
1. Put the dataset files in `data/`
2. `pip install -r requirements.txt`
3. Run `python clean.py`, then `python answers.py`

## Key assumptions
- Night = 00:00-04:00 IST; since launch = on or after 28 Sep 2026
- UTC rows converted to IST before applying the night window
- Cleaned = delivered, de-duplicated, non-test orders
