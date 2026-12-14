# Evaluating language models, retrieval systems and agents

Use this, together with `arf guide statistics`, when the study measures a large language model, a retrieval-augmented system or an agent. It applies to the `validation-plan` (stage 3) and to `results` (stage 5).

## Contents

- Why these evaluations go wrong
- Fix the system under test
- Contamination: has the model seen the test?
- Prompts are settings
- Scoring the answers
- Retrieval-augmented systems
- Agents and tools
- Cost and hardware
- Check before you register

## Why these evaluations go wrong

Four things make these studies harder than classic ML experiments: the model may have seen the test data during its training; small changes of the prompt move the score; the answers are free text and hard to score; and a hosted model can change without notice. The plan must deal with each one.

## Fix the system under test

Record for every model: the exact name and version or checkpoint hash, where it runs (local or a hosted service), the date, the decoding settings (temperature, top-p, maximum length, stop words), the system prompt, and the full prompt template. For a hosted model, record the date of every run: the same name may point to another model next month, and the paper must say so.

Runs with temperature above 0 are random. Repeat them and report the spread. Temperature 0 does not make a hosted model fully repeatable; check by running the same input twice.

## Contamination: has the model seen the test?

A benchmark that was public before the model's training cut-off may be in its training data. Then a high score shows memory, not ability.

- Compare the release date of the dataset with the training cut-off of each model, and put both in a table.
- Prefer test data from after the cut-off, or data that you build or change yourself: new questions, renamed entities, paraphrases.
- A simple probe: give the model the start of a test item and see whether it completes it word for word.
- If contamination cannot be ruled out, say so in the limits, and do not claim generalisation.

## Prompts are settings

A prompt is a setting like a learning rate. Choose it on validation data, never on the test set. Give every method the same effort in prompt writing, and say how many prompts were tried for each. Report the result for more than one wording if the budget allows; a gain that vanishes under a paraphrase of the prompt is not a gain. The number and choice of in-context examples, and their order, are settings too.

## Scoring the answers

| Way | Use when | Watch for |
|---|---|---|
| Exact match, F1 over tokens | Short factual answers | Correct answers in other words are counted wrong. Normalise case, punctuation, articles. |
| Multiple choice accuracy | The task has options | Sensitivity to the order of options. Shuffle and average. |
| A judge model | Long or open answers | The judge has its own errors and preferences. Validate it. |
| People | The measure that matters cannot be automated | Cost; agreement between raters must be reported. |

When a model is the judge:

- Validate it against people on a sample of at least 50 to 100 items, and report the agreement.
- Do not let a model judge its own answers or those of its own family where you can avoid it.
- Hide which system produced an answer, and swap the order in pairwise comparisons.
- Fix the judge model, its version and its prompt, and publish the prompt.
- Report the judge's score as the judge's score, not as "accuracy".

## Retrieval-augmented systems

Measure the parts and the whole. A system can retrieve well and answer badly, or the reverse.

| Part | Measures |
|---|---|
| Retrieval | Recall at k, mean reciprocal rank, nDCG, against known relevant passages |
| Answer, given the retrieved text | Correctness against the reference answer |
| Faithfulness | Is each statement of the answer supported by the retrieved text? |
| The whole | End-to-end correctness; cost and latency for each query |

- Always include the two plain baselines: the model **without retrieval**, and a **lexical retriever** such as BM25. A dense retriever that does not beat BM25 on your data is a finding.
- Fix and report the corpus version, the chunk size and overlap, the embedding model, the index type, k, and any reranker. Each one is a setting; tune it on validation queries.
- Check that the answer to a test question is in the corpus at all. Report the share of questions that can be answered from the corpus.
- Keep the test questions out of the corpus, and out of any data that the retriever was trained on.
- Split by document or by source when questions are written from documents, so that near copies do not sit on both sides.

## Agents and tools

Report the success rate over repeated attempts at each task, not the best attempt. Fix the tool versions and the environment. Count steps, tokens and cost. Describe how success is checked: a program that tests the end state is stronger evidence than a judge model reading the transcript. Keep every transcript.

## Cost and hardware

Run `arf machine` first. A small local model on a laptop GPU is slow and limited in size; a hosted model costs money for every call. Estimate the number of calls (items × methods × repeats × prompts), the tokens for each call and the price, and put the total in the budget before the researcher is asked to allow a run. Cache every model answer with its full input, so that a rerun of the scoring costs nothing.

## Check before you register

- [ ] Every model has its exact version, settings and date.
- [ ] Dataset dates and model cut-offs are compared, and contamination is discussed.
- [ ] Prompts were chosen on validation data, with the same effort for each method.
- [ ] The scoring method is named, and a judge model was validated against people.
- [ ] A retrieval study reports retrieval and answer quality separately, with the no-retrieval and BM25 baselines.
- [ ] Repeats, spread and intervals follow `arf guide statistics`.
- [ ] Cost was estimated and is inside the budget.
