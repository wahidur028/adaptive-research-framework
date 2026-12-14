# Protocol

> INVENTED EXAMPLE. No such study was run. It shows the form of a protocol.

## E01: Exact match of BM25, dense and no retrieval
- **Verifies**: C01, C03
- **Setup**: Corpus: the manuals, version of 1 Nov 2026, split into passages of 200 words with 40 words overlap. Questions: 600 written from the manuals, split by manual into 100 validation, 400 test, 100 set aside for confirmation. Reader: one small open language model, fixed version, temperature 0.7. Hardware: as `arf machine` showed.
- **Procedure**: 1. Build both indexes from the same passages. 2. Choose the embedding model and k on the validation questions only, with the same number of trials for each retriever. 3. For each of six seeds, answer the 400 test questions with each method. 4. Score with normalised exact match. 5. Run `arf stats` on the six paired scores.
- **Metrics**: Exact match after normalisation of case, punctuation and articles, in percent.
- **Expected outcome**: Dense is better than BM25, and BM25 is better than no retrieval.
- **Baselines**: BM25 with default settings and with settings tuned on validation; the reader without retrieval.

## E02: Recall of the answer passage
- **Verifies**: C02
- **Setup**: As E01. Each question has the id of the passage it was written from.
- **Procedure**: 1. Retrieve the top 5 passages for each test question with each retriever. 2. Score 1 if the answer passage is among them. 3. Run `arf stats` on the 400 paired scores.
- **Metrics**: Recall at 5, in percent.
- **Expected outcome**: Dense is higher than BM25.
- **Baselines**: BM25.
