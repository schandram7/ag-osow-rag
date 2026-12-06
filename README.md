# Ag OS/OW Assistant

**A question-answering assistant for agricultural oversize/overweight (OS/OW) truck movement in California, built on a Caltrans research project.**

Planners ask questions in plain English. The assistant decides where the answer lives and goes to the right place:

| Question type | Example | Where the answer comes from |
|---|---|---|
| Findings, methods, policy | "How is detectability scored for bridges?" | **Retrieval (RAG)** over the final report and the framework manual, with cited passages |
| Permit counts | "How many overweight permits were requested on I-5?" | **Exact query** of Caltrans permit request data by route (2020–2024) |
| Risk ranking | "Which bridge has the highest risk priority number?" | **Python port of the project's Excel FMEA framework**, verified against the spreadsheet |

Numbers are never left to a language model reading text: counts and risk scores are computed from the data, and every passage the model quotes is checked against the source.

## Source material

| File | What it is |
|---|---|
| Task 4315 Final Report, *Impacts of Changing Agriculture Supply Chains on California Roads and Bridges* (Caltrans, 2025), [public copy](https://rosap.ntl.bts.gov/view/dot/84990) | 100-page report: literature review of ten states, stakeholder interviews, permit analysis, FMEA case study. Converted to `corpus/task4315_report.md` (the original Word file is too large for GitHub). |
| `data/raw/Framework_Manual.docx` | Manual for the evaluation framework, converted to `corpus/framework_manual.md` |
| `data/raw/Excel_Framework_for_Critical_Ag_related_Network_Components.xlsx` | The Excel FMEA tool: corridors, ramps, bridges, Risk Priority Numbers |
| `data/raw/Oversize_Permits_Data.xlsx`, `Overweight_Permits_Data.xlsx` | Caltrans permit request counts by route for oversize/overweight farm vehicles, 2020–2024 |

## Quick start

```bash
pip install -r requirements.txt

python ask.py "Which on-ramp had 53 permit requests in 2020?"
python ask.py "How many oversize permit requests did SR-99 get?"
python ask.py "Which bridge has the highest risk priority number?"

# with a free local language model (writes fluent answers and chooses tools itself)
ollama pull qwen2.5:7b
export LLM_MODEL=qwen2.5:7b
python ask.py "Why were in-person interviews used, and what did truckers report about US 101?" --mode llm

python -m pytest -q        # 14 tests
python evaluate.py         # retrieval and routing scores
```

Without a model, the assistant still works: it routes by keywords, computes numbers exactly, and answers document questions with the best-matching sentences and their citations.

## Example

```
Q: Which bridge has the highest risk priority number?
A: Highest Risk Priority Numbers (RPN = Occurrence (5) x Detectability x Severity):
- Bridge ID 1209 (Los Angeles County, I-5): RPN 442.7
- Bridge ID 1245 (San Bernardino County, I-15): RPN 88.2
- Bridge ID 779 (Stanislaus County, SR-99): RPN 83.7

Q: What are the peak months for logging truck transportation?
A: During these visits, two logging truck drivers and two sawmill staff members mentioned that
   July and August are considered peak transportation months for logging trucks. ...
   - task4315_report.md, "In-person interviews with truckers in the logging industry along US 101", p. 52
```

## How it works

```mermaid
flowchart LR
    Q[Question] --> A{Assistant}
    A -- search_documents --> R[(Report + manual<br/>153 section-tagged passages)]
    A -- permit_counts --> P[(Permit requests by route)]
    A -- component_risk --> F[FMEA model<br/>port of the Excel tool]
    R --> G[Citation check:<br/>quotes must appear in the passage]
    P --> Ans[Answer with sources]
    F --> Ans
    G --> Ans
```

**Retrieval.**
- `scripts/prepare_corpus.py` converts the Word files to text, keeps each section heading, and reads the table of contents so every passage can cite its section and page.
- Passages are about 180 words, with a 40-word overlap so no sentence loses its context.
- Search is BM25 keyword ranking, with section titles indexed, light stemming and a few domain synonyms (OS/OW, FMEA/FEMA, ag/farm).
- `--dense` adds embedding search through the same local model server and merges the two rankings with reciprocal rank fusion.

**Tools for numbers.**
- `permit_counts` reads the permit files and normalizes route names (`I 5`, `I-5` and `Interstate 5` are the same road).
- `component_risk` reimplements the spreadsheet's formulas:
  - **Occurrence** = 5 for every component.
  - **Detectability** = age for bridges, permit requests for ramps, each scaled 1–10 within its type.
  - **Severity** = agricultural truck volume scaled 1–10, halved when the corridor meets all five performance attributes.
  - **RPN** = O × D × S.
- A test checks all ten RPNs against the Excel output.

**Agent.** With a language model, the assistant runs a bounded tool-calling loop (at most 8 turns). Every `[S#]` citation in the answer is checked: the passage must exist, and quoted words must appear in it.

## Evaluation

`eval/questions.json` has 28 hand-labeled questions across the report and manual, each tied to the section that answers it, plus 8 routing checks.

| Metric | Score |
|---|---|
| Retrieval recall@1 | 0.89 |
| Retrieval recall@3 | 1.00 |
| Mean reciprocal rank | 0.95 |
| Tool routing accuracy (no-model mode) | 1.00 (8/8) |

These questions were written by the author with the documents in hand, and the retriever was tuned on them, so treat the scores as a regression test rather than a benchmark. The next step is a held-out set written by someone else.

## Limitations and next steps

- **Retrieval questions only.** Answer quality from the language model is not yet scored; next is an automatic faithfulness check on generated answers.
- **The permit files give 2020–2024 totals by route,** not by year or month; those breakdowns are answered from the report's tables. Where the files list a route twice, the counts are added.
- **The FMEA model covers the ten components in the Excel tool.** `compute_rpn()` accepts any list of components, so a full statewide inventory can be scored the same way.
- **Possible additions:**
  - the Caltrans Transportation Permits Manual, for permit rules
  - National Bridge Inventory records, for every bridge on the network
  - a map view of high-RPN components

## Project layout

```
ask.py, evaluate.py
corpus/      report and manual as section-tagged text (+ table-of-contents page maps)
data/        permit and framework CSVs; data/raw/ has the original spreadsheets and manual
eval/        labeled questions
scripts/     prepare_corpus.py (Word -> text), prepare_data.py (Excel -> CSV)
src/ag_osow_rag/
  ingest.py      chunking with section and page tags
  retriever.py   BM25, optional embeddings, rank fusion
  tools.py       permit counts and the FMEA risk model
  assistant.py   tool-calling assistant and the no-model fallback
  answer.py      extractive answers and quote checking
  llm_client.py  minimal client for a local or hosted chat model
tests/
```
