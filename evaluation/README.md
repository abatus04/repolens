# Evaluating RepoLens

The [30 cases](questions.json) contain eight answerable and two unsupported questions per repository. Each positive example has a manually chosen file, one reference line, an expected answer and a keyword or number pattern. The runtime does not read these labels to choose an answer.

## Retrieval

A hit requires the correct file and a chunk whose inclusive line interval contains the reference line. Ties keep the input order. Both methods use the same snapshots, parser and repository filter.

| Search | First result | First two | First five |
| --- | ---: | ---: | ---: |
| BM25 | 17/24 | 24/24 | 24/24 |
| BM25 + MiniLM | 19/24 | 24/24 | 24/24 |

The hybrid gain is two first-place results. Both methods put the same number of correct spans in the two-passage generation budget. The benchmark does not establish that hybrid search improves answer quality.

## Generation

The [recorded run](results.json) used the Q4_K_M Qwen2.5-Coder 1.5B Instruct model on CPU, one llama.cpp slot, an eight-thread configuration, temperature zero, seed 42 and a 120-token generation limit. The median across all 30 questions was 2.587 s. This includes cheap early abstentions, retrieval and any quote retries. Model startup, indexing and the two comparison searches are excluded. Timing and generated wording can change between runs.

| Check | Observed |
| --- | ---: |
| Exact cited line matches reference | 20/24 |
| Answer pattern and reference chunk both match | 17/24 |
| Fully correct and complete after reading the source | 16/24 |
| Correct abstentions on unsupported questions | 6/6 |
| False abstentions on answerable questions | 4/24 |

The automated pass flag in [run.py](run.py) checks a normalized regex and a chunk containing the reference line, or abstention on an unsupported case. It is a rough diagnostic. Read the actual outputs before quoting a result. The qualitative review below was done with AI assistance against each source line, without an independent human grader.

| Case | Review |
| --- | --- |
| 12 | Correct paraphrase of weighted A*. The formula regex missed it. |
| 13 | Partial. The depth guard also returns Infinite. |
| 15 | Misleading. The next item is a container, not another truck. |
| 18 | Incorrect. The earlier cost must be less than or equal to the candidate cost. The generated sentence reverses the comparison. |
| 21, 23, 24, 25 | False abstentions. All four valid AccessForge answers were retrieved but failed quote validation. |
| 27 | Incomplete. It says per IP but omits the limit of 40. |

The complete count includes case 12 and the other fifteen answerable cases outside the table. All six negative cases were rejected by simple lexical or missing-term checks. This does not measure a model's ability to recognize uncertainty on its own.

## What changed during development

An early attempt accepted the word “graph” as evidence of CUDA support. A stricter experiment forced the model to select an entire line and sometimes picked a neighboring constant. The recorded version asks for a short quote, checks it against actual source lines and retries a malformed quote once. An acronym filter catches absent names like CUDA. It can also reject legitimate synonyms.

These are development results. The examples were reused while improving the pipeline. A stronger follow-up would freeze the pipeline and use new paraphrases, multi-file questions and unsupported requests that share terminology with real features. Keep retrieval, answer completeness and abstention scores separate.

## Reproduction

After the [local setup](../README.md#run-locally), run `python -m evaluation.check` to compare links and excerpts against Git. Run `python -m evaluation.run` to generate a fresh set at `.cache/rerun.json`. Review notes in the committed file describe only the published run.