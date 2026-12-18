# Multilingual Self-Correcting SQL Data Analyst (English / Hinglish / Hindi)

A modular Text-to-SQL Data Analyst Agent powered by **Groq** (`Llama-3.3-70B` / `Qwen`) and **SQLite** that understands **English**, **Hinglish**, and **Hindi (Devanagari)** queries, enforces read-only SQL safety guardrails, self-corrects broken queries automatically, and evaluates **Pass@1 vs. Pass@Retry** across all three languages.

## Project Structure

```text
multilingual-sql-agent/
├── data/
│   ├── seed_db.py                # Generates deterministic retail_india.db
│   └── retail_india.db           # Seeded SQLite database (4 tables, 240 orders)
├── src/
│   ├── schema_utils.py           # Schema inspection + Hindi/Hinglish glossary + language detector
│   ├── sql_guard.py              # Read-only SELECT/WITH validator & safe SQLite executor
│   ├── llm_client.py             # Groq API client with latency & token telemetry
│   └── sql_agent.py              # Self-correcting multilingual SQL agent loop
├── eval/
│   ├── queries.json              # 24 paired queries (8 tasks x English / Hinglish / Hindi)
│   └── benchmark.py              # Offline ground-truth check + live Pass@1 vs Pass@Retry eval
├── notebooks/
│   └── multilingual_sql_agent_colab.ipynb
├── tests/
│   └── test_sql_agent.py         # Offline unit tests (mocked LLM + real SQLite)
├── app.py                        # Streamlit UI with Plotly charts & self-correction trace
├── requirements.txt
└── .env.example
```

## Quick Start (Local)

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your free Groq API key from `console.groq.com/keys`.
3. Run offline unit tests & ground-truth benchmark verification:
   ```bash
   python tests/test_sql_agent.py
   python eval/benchmark.py --offline-check
   ```
4. Launch the Streamlit app:
   ```bash
   streamlit run app.py
   ```
5. Run the full 24-query multilingual benchmark (requires `GROQ_API_KEY`):
   ```bash
   python eval/benchmark.py
   ```

## Google Colab Usage

Upload this folder to Google Colab (`/content/multilingual-sql-agent`) and open `notebooks/multilingual_sql_agent_colab.ipynb`.
