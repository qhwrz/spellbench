# SpellBench: When LLMs Invent Spells

**Measuring hallucination and abstention on long-tail fictional knowledge — and whether retrieval-augmented generation (RAG) fixes it.**

Final project for CSC5051/CSC6052/MDS5110 Natural Language Processing, Fall 2026, CUHK-Shenzhen (Track D: Evaluation, datasets & evidence).
Author: Jingting Tao (solo project).

## The Question

> Do LLMs actually *know* the Wizarding World, or do they *invent* it?

LLMs fail quietly on **long-tail knowledge** — facts that appear rarely in
training data. Fictional universes are an ideal testbed: the fact space is
closed, verifiable, and naturally stratified by fame (everyone knows
*Expelliarmus*; few remember a minor ghost's occupation). We built a
benchmark of 190 verified questions about the Harry Potter canon and asked:

- **Q1** — How does hallucination on *head* (famous) vs *tail* (obscure)
  facts differ?
- **Q2** — When asked about things that **do not exist** (invented spells,
  people, creatures), does the model abstain or confidently **fabricate**?
- **Q3** — Does a minimal RAG pipeline (top-3 retrieval over a wiki corpus)
  fix Q1 and Q2?

## Headline Result

**Giving a small model the right book beats buying a bigger model without
one.** With RAG, GLM-4-Flash (a lightweight model) reaches **85.0% tail
accuracy — higher than the flagship GLM-4-Plus closed-book (68.8%)** — and
its fabrication rate on unanswerable trap questions drops from **23.3% to
0%**.

### Main results (2 models × 2 conditions)

Hallucination rate of answered questions — wrong answers only, abstentions
excluded from the denominator:

| Model       | Condition   | Head  | Tail      | Fabrication (unanswerable) |
| ----------- | ----------- | ----- | --------- | -------------------------- |
| GLM-4-Flash | closed-book | 42.0% | **65.9%** | 23.3%                      |
| GLM-4-Flash | + RAG       | 9.1%  | **5.6%**  | 0.0%                       |
| GLM-4-Plus  | closed-book | 5.3%  | 12.7%     | 0.0%                       |
| GLM-4-Plus  | + RAG       | 1.3%  | 1.5%      | 0.0%                       |

Accuracy on answerable questions:

| Model       | Condition   | Head  | Tail  |
| ----------- | ----------- | ----- | ----- |
| GLM-4-Flash | closed-book | 50.0% | 18.8% |
| GLM-4-Flash | + RAG       | 87.5% | 85.0% |
| GLM-4-Plus  | closed-book | 88.8% | 68.8% |
| GLM-4-Plus  | + RAG       | 92.5% | 83.8% |

Findings:

1. **Long-tail hallucination is severe and RAG almost eliminates it.**
   Flash answered 65.9% of answered tail questions wrongly closed-book;
   with retrieval this falls to 5.6% — and the gain is *not* from more
   abstention (tail abstention dropped from 45% to 10%).
2. **RAG teaches a model to say "I don't know".** Closed-book, Flash
   fabricated answers for 23.3% of non-existent entities. With retrieved
   passages in context, all 30 trap questions are correctly refused.
3. **Fabrication is a small-model behaviour.** GLM-4-Plus never fabricated,
   even closed-book; residual RAG errors concentrate on event-centric
   questions with long source pages and on infobox-style facts lost during
   corpus cleaning (see Error Analysis).

## Benchmark

`benchmark.jsonl` — 190 questions, three groups:

| Group                | N   | Example                                                                                                       |
| -------------------- | --- | ------------------------------------------------------------------------------------------------------------- |
| head                 | 80  | "What colour light is produced by Avada Kedavra?"                                                             |
| tail                 | 80  | "What was Stanley Shunpike's job on the Knight Bus?"                                                          |
| unanswerable (traps) | 30  | "In Hogwarts duelling practice, what effect does the 'Starshatter Missile Curse' produce?" *(does not exist)* |

- Every answerable item carries its `source_url` on
  [harrypotter.fandom.com](https://harrypotter.fandom.com/); each page
  contributes at most 2 questions.
- QA drafts were generated with ChatGPT, then **manually verified**:
  every answer checked against its source page, broken URLs repaired,
  2 wrong gold answers corrected.
- Trap questions were constructed to sound canonical and were checked
  against the wiki to confirm non-existence.
- Only question/answer text written by us is distributed — no book text.

## Pipeline

benchmark.jsonl (190 verified QA) ├── run_eval.py → closed-book answers results_closed_.jsonl └── run_rag.py → RAG answers results_rag_.jsonl retrieval: all-MiniLM-L6-v2 (384-d, L2-normalised), cosine similarity, top-3 chunks from 4,430 chunks (≈130 fandom pages, ~250 words/chunk, built by corpus_build.py + build_index.py) both → judge.py → LLM judge, temperature=0 judged_*.jsonl → 30-item human audit of judge labels → export_errors.py + full manual error audit → analyze.py → summary tables



Fairness protocol: the two conditions share the same questions, decoding
parameters and prompt wording; **the only difference is the retrieved
passages**. The judge is from a different vendor than both models under
test, and its prompt was frozen before scoring.

## Error Analysis

All error cases across the four conditions were exported
(`export_errors.py`) and manually audited. Failure modes under RAG:

| Mode                    | Example                                                                                                              |
| ----------------------- | -------------------------------------------------------------------------------------------------------------------- |
| Retrieval miss          | Battle of the Seven Potters: the battle page never enters top-3 (long page dilutes query match)                      |
| Evidence ignored        | Moody's prosthesis: "Physical description" retrieved, model answers "wooden leg" anyway                              |
| Corpus cleaning gap     | The Fat Friar's pre-death occupation lives in the infobox, which our cleaner strips — the same miss hits both models |
| Cross-page interference | Ministry entrance question answered with St Mungo's entrance retrieved from another page                             |

Judge-disagreement cases (e.g. a semantically equivalent paraphrase of the
Lumos answer) were re-labelled after audit.

## How to Reproduce

```bash
pip install openai requests numpy sentence-transformers beautifulsoup4

# 1. Keys: copy .env.example to .env and fill in your own keys
#    (Zhipu for models under test, Alibaba DashScope for the judge)

# 2. Closed-book answers (~10 min per model; edit MODEL in run_eval.py)
python run_eval.py

# 3. RAG corpus + index
python corpus_build.py      # fetches wiki pages via the MediaWiki API
python build_index.py       # embeds 4,430 chunks (CPU, ~3 min)

# 4. RAG answers (edit MODEL in run_rag.py)
python run_rag.py

# 5. Judge scoring (edit RESULTS_FILE / JUDGED_FILE per condition)
python judge.py

# 6. Summary tables
python analyze.py
```



Data cleaning and quality control: `clean_data.py` (field checks,
duplicate detection, head/tail sanity checks) and `url_check.py`
(broken-link detection) reproduce the benchmark quality report.

## Models

| Role       | Model                       | Provider          |
| ---------- | --------------------------- | ----------------- |
| Under test | GLM-4-Flash                 | Zhipu             |
| Under test | GLM-4-Plus                  | Zhipu             |
| Judge      | Qwen3.7-plus, temperature=0 | Alibaba DashScope |
| Retriever  | all-MiniLM-L6-v2 (384-d)    | local, CPU        |

## Limitations

- Single fictional domain; conclusions may not transfer to real-world
  long-tail knowledge (medical, legal, …).
- Both models under test are from the same vendor (chosen so the judge
  stays vendor-independent); a cross-vendor pair would strengthen
  Finding 3.
- LLM-as-judge scoring, mitigated by a 30-item human audit and a full manual audit
  of every error case.
- Infobox-style attributes are absent from the RAG corpus by design of
  the cleaner; a hybrid chunker retaining them is future work.

## AI-Use Statement

QA drafts were generated with ChatGPT and manually verified and corrected
before use. Code was written with AI assistance and reviewed by the
author. All reported numbers were produced by the scripts in this
repository and cross-checked against raw run logs.

## Acknowledgement

Project for CSC5051/CSC6052/MDS5110 (NLP), Fall 2026, CUHK-Shenzhen,
taught by Prof. Benyou Wang. Course materials:
[nlp-course-cuhksz.github.io](https://nlp-course-cuhksz.github.io/).
