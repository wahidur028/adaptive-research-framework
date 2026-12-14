# Claims

> INVENTED EXAMPLE. No such study was run. It shows the form of a claims file.

## C01: The dense retriever gives more correct answers than BM25
- **Statement**: With the fixed small reader and the top 5 passages, the dense retriever reaches a higher exact-match score than BM25 on the 400 held-out questions about the manuals, by at least 2 points.
- **Status**: hypothesis
- **Falsification criteria**: Refuted if the mean difference in exact match over six paired runs (same seeds, same questions) is below 2 points, or if its 95% interval includes 0. Inconclusive if the interval includes both 0 and 2 points.
- **Proof**: []
- **Evidence basis**: none yet
- **Interpretation**: If it holds, the team has a reason to change its search component for this corpus and this reader. It says nothing about larger readers.
- **Dependencies**: none

## C02: The gain comes from better retrieval, not from the reader
- **Statement**: The dense retriever has a higher recall at 5 of the passage that holds the answer than BM25 on the same questions.
- **Status**: hypothesis
- **Falsification criteria**: Refuted if recall at 5 of the dense retriever is not higher than that of BM25, with a 95% interval of the paired difference over questions that excludes 0.
- **Proof**: []
- **Evidence basis**: none yet
- **Interpretation**: Separates the retrieval step from the answering step.
- **Dependencies**: C01

## C03: Retrieval is needed at all
- **Statement**: The reader with BM25 passages reaches a higher exact-match score than the same reader without any retrieved passage.
- **Status**: hypothesis
- **Falsification criteria**: Refuted if the mean paired difference in exact match between BM25 and no retrieval is below 5 points over six runs.
- **Proof**: []
- **Evidence basis**: none yet
- **Interpretation**: Checks that the questions cannot be answered from the reader's memory alone.
- **Dependencies**: none
