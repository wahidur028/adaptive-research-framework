# Experimental review packet

The researcher is an author. They request a general pre-submission review of their own manuscript. No target venue or PDF was supplied. This packet is fictional.

## Manuscript excerpt

**Title.** Improved ranking with a second retrieval pass.

**Abstract.** A second retrieval pass significantly improves recall on text collections. The gain is three percentage points.

**1 Introduction.** An added retrieval pass can recover documents missed in the first pass. We introduce this approach to question answering.

**2 Methods.** Both methods used the same validation tuning budget and five paired seeds. The protocol fixes recall@10 on the held-out ToyText evaluation set as the primary endpoint.

**3 Results, Table 2.** The paired recall@10 difference is +0.03 on ToyText, with a 95% interval of −0.01 to +0.07. The table gives the variant mean as 0.64 and the baseline mean as 0.61.

**3 Results, Figure 2 caption.** Improvement on long queries. This subgroup was selected after the primary analysis. The rendered figure is absent from this packet.

**4 Discussion.** The added retrieval pass is effective across retrieval datasets.

**5 References.** The bibliography is unavailable in this packet.

## Result record

The protocol allows a claim of improvement when the primary interval excludes zero in favor of the variant. The checked results file reports the interval reproduced in Table 2. The claim audit marks the improvement claim inconclusive. The subgroup comparison is exploratory. No other dataset was tested. The article has no AI disclosure in the excerpt. How the author wrote the article is unspecified.
