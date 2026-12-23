@echo off
python sql\clean.py && python sql\answers.py && python sql\experiment.py && python sql\scenarios.py && python dashboard\build_data.py
echo Done. Start the dashboard with: python -m streamlit run dashboard\app.py