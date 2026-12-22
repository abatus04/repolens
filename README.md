# RepoLens

Ask a question about a codebase, then jump to the exact Git revision that backs the answer. RepoLens searches three public projects and runs a small language model on your own computer.

[**Explore the 30 recorded questions**](https://abatus04.github.io/repolens/) · [Evaluation and failure cases](evaluation/README.md) · [Source snapshots](lens/corpus.py) · [CI](https://github.com/abatus04/repolens/actions/workflows/verify.yml)

![Local RepoLens showing the SyncWave diagnostics window and its source line](docs/local.png)

## Try it in a minute

1. In the [browser replay](https://abatus04.github.io/repolens/), select **SyncWave**. Look up the diagnostics window and open the source to see `WINDOW_MS = 100`.
2. Choose **StackShift** and open question 18. The model reverses the cost comparison even though it found the right line. Read the review beside the answer.
3. Select **AccessForge** and filter for **SMS**. The system declines to name a provider it cannot substantiate.

GitHub Pages serves the saved evaluation. The local app adds a question box for fresh inference. The model has no tools, file editing or code execution. Questions stay on the local machine.

## Run locally

Use Python 3.12, Git, Docker with Compose and a running Linux container engine. The first setup downloads public Git snapshots, a quantized MiniLM encoder and a 1.12 GB Qwen file. It verifies the model files against SHA-256 digests. No API key or GPU is required.

```sh
git clone https://github.com/abatus04/repolens.git
cd repolens
python -m venv .venv
```

Activate the virtual environment with `source .venv/bin/activate` on Linux or macOS, or `.\.venv\Scripts\Activate.ps1` in PowerShell. Then run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python -m lens.setup
docker compose up -d --wait
python -m uvicorn lens.api:app --host 127.0.0.1 --port 8000
```

Open [localhost:8000](http://127.0.0.1:8000) or the [interactive API](http://127.0.0.1:8000/docs). Choose SyncWave and try **What is the diagnostics WINDOW_MS value?** The first request loads the encoder. For a 503 response, check `docker compose ps`, [model health](http://127.0.0.1:18629/health) and the local index. Stop Uvicorn with Ctrl+C and run `docker compose down`. Keep the model service bound to loopback.

## How it works

| Stage | Implementation | Design choice |
| --- | --- | --- |
| Read | [Git objects and Tree-sitter](lens/corpus.py) | Read allowlisted implementation files at pinned revisions. Split around declarations and window long bodies with up to five lines of overlap. |
| Index | [MiniLM on ONNX Runtime](lens/search.py) | Tokenize identifier boundaries, pool token embeddings using the attention mask, then normalize each 384-dimensional vector. Store all 425 chunks locally. |
| Rank | [BM25 and cosine similarity](lens/search.py) | Filter by repository. Combine normalized BM25 and dense scores at 55/45. Remove heavily overlapping spans and send two passages. A direct matrix scan suffices at this size. |
| Generate | [Qwen2.5-Coder 1.5B via llama.cpp](lens/answer.py) | Skip weak lexical matches and missing acronyms. Request a quote and an answer as JSON. Retry a malformed quote once using stripped source lines. |
| Cite | [FastAPI](lens/api.py) | Resolve an exact source substring with at least two distinct alphanumeric tokens. Show the full matching line and link to the surrounding chunk at its commit SHA. Abstain if validation fails. |

The indexed snapshots cover [SyncWave](https://github.com/abatus04/syncwave), [StackShift](https://github.com/abatus04/stackshift) and [AccessForge](https://github.com/abatus04/accessforge). The application searches one at a time. It reads selected JS, JSX, TS, TSX, C++ and header files. It cannot answer questions about unindexed infrastructure or track future changes automatically.

## Results and limits

On 24 answerable development questions, the first retrieved chunk contained the reference line **19 times with hybrid search** and **17 times with BM25**. Both methods found all 24 within two results. The local model returned 20 citations and abstained on four answerable cases and all six unsupported cases. Reviewing the answers against the code found **16 complete answers**, two incomplete answers and two misleading ones.

The set is small and was used during development. It includes many direct lookups. The code validates quote existence, while factual correctness still needs review. See the [question set](evaluation/questions.json), [unedited model answers with separate review notes](evaluation/results.json) and [scoring rules](evaluation/README.md).

```sh
python -m unittest discover -s tests
python -m evaluation.check
python -m evaluation.run
python -m lens.site
```

The tests use small fixtures. The citation check fetches the pinned Git objects. The evaluation needs the index and running model, and writes a new run to `.cache/rerun.json`. The site exporter uses the committed run. CI checks the recorded evidence before publishing.

### Model sources

[MiniLM-L6-v2 ONNX](https://huggingface.co/Xenova/all-MiniLM-L6-v2) · [Qwen2.5-Coder-1.5B-Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) · [llama.cpp](https://github.com/ggml-org/llama.cpp). Model weights and repository clones are excluded from Git.