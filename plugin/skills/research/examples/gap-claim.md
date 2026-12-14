# Gap claim

> INVENTED EXAMPLE. No such study was run. The papers "A" to "C" do not exist. It shows the form of a gap claim.

## The gap in one sentence

No published work compares BM25 with a small open dense retriever for question answering over technical product manuals when the reader is a language model small enough for a 2 GB GPU.

## Search record

| Round | Place | Query | Date | Results looked at | Close works found |
|---|---|---|---|---|---|
| 1 | arXiv | dense retrieval BM25 technical documentation question answering | 2 Dec 2026 | 40 | Paper A, Paper B |
| 2 | Semantic Scholar | retrieval-augmented generation small language model domain manuals | 2 Dec 2026 | 30 | Paper C |
| 3 | ACL Anthology | BM25 strong baseline out-of-domain dense retriever | 2 Dec 2026 | 25 | none new |
| 4 | Open web | benchmark retrieval product manuals leaderboard | 2 Dec 2026 | 20 | none |

Citation chasing: backward and forward from Paper A and Paper B found Paper C again and nothing closer.
The search stopped after round 4 brought no new close work.

## The closest work

| Work (link opened) | Read | What it does | Data and result | The precise difference from this study |
|---|---|---|---|---|
| Paper A (invented) | full text | Compares BM25 and dense retrievers out of domain | 18 public datasets; BM25 wins on several | No manuals; retrieval only, no answers; no small reader |
| Paper B (invented) | full text | Retrieval-augmented answers over software documentation | One large hosted model as reader | Reader is far larger than fits here; no BM25 baseline reported |
| Paper C (invented) | abstract only | Small language models as readers | General-knowledge questions | Not technical text; one retriever only. Full text not read, so no claim is made about its details. |

## Why the gap matters

The documentation team must decide on its search component, and the published comparisons do not cover its setting: technical text and a small local reader.

## Can this study close it?

Yes, in the reduced setting of the plan: one corpus, one small reader, 400 questions. It cannot say anything about large readers or other languages.

## What would show that the gap is not real

A paper that reports BM25 against a dense retriever on technical manuals with a reader of about 1 billion parameters or fewer.

## What was not searched

Work in languages other than English. Company blogs and product documentation of vendors. Papers before 2020.
