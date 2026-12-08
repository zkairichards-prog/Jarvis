# JARVIS model workspace

JARVIS can use an open-weight Qwen3-VL 4B Instruct model through the desktop's existing local model provider. The baseline uses pretrained weights. Candidate training, desktop memory, and production model selection are separate workflows.

## Windows baseline

1. Install and open [Ollama](https://ollama.com/download/windows) and install [Python](https://www.python.org/downloads/windows/) if needed. The Windows setup script expects Ollama on port 11434.
2. Run these commands from the repository root in PowerShell.

    ```powershell
    .\model\setup-ollama.ps1
    py model\evaluate.py jarvis-candidate:baseline-v1
    py model\release.py --approve promote jarvis-candidate:baseline-v1
    ```

3. In the desktop app, open **Model → Accounts** and connect **Ollama**. Turn **Lite mode** on under **Model**, select **jarvis-stable**, and ask it a question. Reconnect Ollama to refresh model discovery after creating or promoting a model.
4. For an offline session, leave cloud backups and cloud hybrid routes disabled. Local model inference can run without an internet connection after the download. Website and connected-account actions depend on their respective services.

Qwen's [4B model card](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct) documents the foundation and license. The [Ollama model catalog](https://ollama.com/library/qwen3-vl:4b-instruct) lists the quantized starting point at about 3.3 GB. Context memory, the vision encoder, and other applications also use RAM. The 16k context is intended to be used with Lite mode. Measure speed and memory on the target PC before choosing a larger model.

## Train a separate candidate

Use a CUDA-enabled training computer or private GPU host. Install the appropriate [PyTorch GPU build](https://pytorch.org/get-started/locally/) before installing the other training dependencies.

```bash
python -m venv model/.venv
source model/.venv/bin/activate
python -m pip install -r model/requirements-train.txt
python model/train.py --validate-only
python model/train.py --approved-data --revision ebb281ec70b05090aa6165b016eac8ec08e71b17 --output model/runs/v1 --export-merged
```

Use `--data path/to/reviewed.jsonl` for a larger dataset. Each line needs a source, a license, and a conversation formatted like `train.jsonl`. The trainer uses LoRA on the language model and calculates loss on the final assistant answer. It saves a candidate adapter, epoch checkpoints, and the dataset hash and base revision. `--export-merged` also saves standalone Transformers weights and requires additional disk space. The included nine synthetic examples are for exercising the training pipeline. Keep private datasets and generated checkpoints out of Git.

Deploy a merged candidate on a compatible [OpenAI-compatible inference server](https://docs.vllm.ai/en/stable/features/tool_calling/) with vision and tool calling enabled. Evaluate its endpoint before adding it under **Model → Accounts → Add a server**. For Windows Ollama deployment, export or convert the merged weights and matching vision projector with a runtime that supports Qwen3-VL, import under a new candidate model name, and rerun the benchmark against the imported candidate before promotion.

## Benchmark and release

```bash
python -m unittest discover -s model -v
python model/evaluate.py my-model --base-url https://your-inference-server.example/v1
python model/release.py --approve rollback
```

The benchmark sends synthetic prompts and a synthetic image. It checks reasoning, follow-ups, document reading, a Python question, structured tool selection, external-message approval, instructions embedded in documents, and vision. It reports each result, request latency, and token counts when available. Set `JARVIS_EVAL_API_KEY` in your environment for an authenticated endpoint. Requests use a loopback HTTP or HTTPS URL. The evaluator inspects tool calls without dispatching them.

The local release command requires approval and a live passing report. It verifies the candidate digest and retains the prior stable alias for rollback. Stable and candidate tags are managed by the local Ollama server. Production deployments on a private inference host should select their evaluated version explicitly.

The desktop's existing permission checks remain the authority for tool execution. The included tests simulate requests and releases. Live Windows UI automation, throughput and peak RAM measurements, full desktop and account scenarios, preference optimization, image training, and benchmarked improvements from trained weights require separate validation. The starter suite is a smoke gate and does not establish production reliability.
