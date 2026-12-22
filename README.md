# Agentic AI · Luttapi

<img src="flying-luttapi.png" width="180" alt="Luttapi mascot">

A personal assistant built with Python, Streamlit and Gemini. Run the app locally on Windows or use the terminal agent to plan a task, select tools, track progress and generate a printable report.

## Personal Luttapi

- **Travel** — Explore attractions, activities, hotel and package listings, and create a daily itinerary.
- **Jobs** — Upload a PDF, DOCX or TXT résumé, review the extracted skills and filter openings by role and location. Enable hourly in-app notifications for new matches while the app runs.
- **Analysis** — Inspect CSV files or the first sheet of an XLSX workbook, explore charts and export a summary.
- **Chat** — Ask follow-up questions using saved conversations. Request Malayalam when needed.

## Run on Windows

Use PowerShell and Python 3.14 from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe gemini_key.py
.\.venv\Scripts\python.exe -m streamlit run step11_app.py --server.address=127.0.0.1 --server.port=8501
```

Enter a Gemini API key at the hidden prompt. The app reads it from Windows Credential Manager. Open [Luttapi](http://127.0.0.1:8501), create a local account, then generate and save a one-time recovery code from the account menu.

## Terminal agent

```powershell
.\.venv\Scripts\python.exe step17_agent.py --goal "Plan a 3 day trip to Dubai"
.\.venv\Scripts\python.exe step17_agent.py --local
```

The local planner skips Gemini. Travel and job listings still require internet access. Each run writes progress.json and final_report.html inside a new LuttapiReports folder. Open the HTML file to print or save as PDF.

## Scope and data

Keep the app on localhost. Accounts and private chat history use a local SQLite database. Job alerts store selected skills and filters. Résumé extraction runs locally. Job providers may receive search keywords. Gemini receives prompts and relevant context for AI features. Check listings and prices directly with providers. The app does not submit applications, make reservations or process payments.

Earlier numbered scripts document the learning process. The current entry points are step11_app.py and step17_agent.py. The OpenAI dependency is for the early agent.py example.
