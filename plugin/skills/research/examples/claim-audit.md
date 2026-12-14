# Claim audit

> INVENTED EXAMPLE. No such study was run. It shows the form of a claim audit.

## C01: The dense retriever gives more correct answers than BM25
- **Status**: supported
- **Evidence basis**: Confirmation on the 100 questions set aside, six paired runs: the mean difference in exact match was above the 2 point margin and its 95% interval excluded 0 (confirmation-result.md, table 1). Holds for this corpus and this small reader only.
- **Proof**: E01

## C02: The gain comes from better retrieval, not from the reader
- **Status**: inconclusive
- **Evidence basis**: Recall at 5 was higher for the dense retriever, but the interval of the paired difference over questions included 0 (results.md, section C02).
- **Proof**: E02

## C03: Retrieval is needed at all
- **Status**: supported
- **Evidence basis**: BM25 was more than 5 points above the reader without retrieval in every paired run (confirmation-result.md, table 2).
- **Proof**: E01
