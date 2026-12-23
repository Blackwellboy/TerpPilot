# Run TerpPilot on your own models

With a local brain and the local voice, what you say and what is on your screen stay on your PC. No account, no key.

**Short version:** start your model server with a model that fits your card and a context of **32,768 tokens**, then run

```powershell
.\install.cmd -Brain local -Voice local
```

## 1. Pick a model

TerpPilot reads the names of the buttons and fields in a window and writes short JSON steps. So it needs a model that follows rules well. It does not need to see pictures.

| Model | Right | Wrong changes | First action | Whole task | Memory |
|---|---|---|---|---|---|
| **Qwen 3.8 27B, Q4_K_M, thinking off** | **53 of 55** | **0** | **0.7 s** | **1.4 s** | fills a 24 GB card (at 131k context) |
| Qwen 3.8 27B, Q4_K_M | 21 of 22 | 0 | 1.2 s | 2.3 s | the same |
| Gemma 4 12B, QAT Q4 | 10 of 11 | 1 | 8.8 s | 16 s | 10 GB at 32k context |
| Gemma 4 12B, QAT Q4, thinking off | 13 of 22 | 7 | 0.5 s | 2.0 s | 10 GB at 32k context |

Measured on 2026-12-22: Qwen on an RTX 4090 with llama.cpp and a small draft model (a community "uncensored" build, so the original may differ a little), Gemma on an RTX 5090 with Ollama 0.24. The tasks are in [MODELS.md](MODELS.md).

Reported by others: **Muse-Glimmer 1.5 30B, Q6**, `effort = "low"`, on an RTX PRO 4500 with llama.cpp: 32 of 33, 1 wrong change, 3.5 s for a whole task ([@ai-ag2026](https://github.com/OnlyTerp/TerpPilot/issues/1), who also found and fixed the bug that had it at 15 of 33). [Add yours](#add-your-model-to-the-table).

- **24 GB or more:** a 27B to 32B model at Q4. This is where it gets good.
- **12 to 16 GB:** a 12B to 14B model with thinking **on**. It gets most things right, and you wait for it.
- **Less than that:** nobody has measured it yet. Short commands such as "scroll down" or "open Discord" need no model and are quick on any PC.

Leave room for speech recognition: about 2.5 GB on the card, or use `-Gpu off` to hear on the processor.

**Thinking on or off?** It depends on the model, so measure it. With Qwen 3.8 27B, off is quicker and was at least as accurate, so the installer turns it off for Qwen 3 models of 27B to 32B. With Gemma 12B, off made it change the wrong thing in 7 of 22 tasks. It is one line in `data/setup.toml`: `effort = "none"`. Hard questions still get thought about either way.

## 2. Start your server

### Ollama

```powershell
winget install Ollama.Ollama
ollama pull MODEL
.\install.cmd -Brain local -Voice local -Model MODEL
```

Nothing else to set. Ollama gives a model only 4,000 tokens on cards under 24 GB and silently cuts off the rest, which here means the rules. So the installer makes a second name for your model, `terppilot-MODEL`, with room for 32,768. It uses the same files and takes no more disk space. `ollama rm terppilot-MODEL` removes it.

`ollama ps` should say `100% GPU`. If it does not, the model is too big for your card and will be slow.

### LM Studio

Load your model with a context length of 32768, then start the server in the Developer tab. Or:

```powershell
lms load MODEL --context-length 32768 --gpu max
lms server start --port 1234
.\install.cmd -Brain local -Voice local
```

### llama.cpp

```powershell
llama-server -m MODEL.gguf --ctx-size 32768 --n-gpu-layers all --parallel 1 --jinja --port 8080
.\install.cmd -Brain local -Voice local
```

`--parallel 1` matters: more slots share the context between them.

### vLLM, or anything else that speaks OpenAI's chat protocol

```powershell
.\install.cmd -Brain local -Voice local -Address http://127.0.0.1:8000/v1 -Model NAME
```

### A model on another PC

Start the server there so that your network can reach it (`--host 0.0.0.0` for llama.cpp, `OLLAMA_HOST=0.0.0.0` for Ollama), then point to it:

```powershell
.\install.cmd -Brain local -Voice local -Address http://OTHER-PC:8080/v1
```

The text of your windows then travels over your network without encryption, and these servers have no password. Do this only at home.

## 3. Check it

```powershell
.venv\Scripts\python src\doctor.py
```

It sends your model a request as long as a real one and checks that it saw the beginning. That catches the usual problem: a context that is too short.

## Fine-tuning the settings

Everything is in `data/setup.toml`:

```toml
[brain]                         # plans every step
use = "local"
address = "http://127.0.0.1:11434/v1"
model = "terppilot-gemma4-12b"
context = 32768                 # the same number as in your server
sees = false                    # true if the model can look at pictures
# effort = "none"               # sent as reasoning_effort: "none", "low", "medium", "high"
# extra = { temperature = 0.3 } # anything else your server understands. This one is already there

[thinker]                       # hard questions and diagrams. Leave this part out to use the brain for both
use = "local"
address = "http://127.0.0.1:8080/v1"
model = "a-bigger-one"

[voice]
use = "local"                   # or "none" for typing only
name = "Zira"                   # any voice from Windows Settings, Time and language, Speech

[ears]
use = "auto"                    # "large" is the most accurate, "small" and "tiny" are lighter
device = "auto"                 # "gpu" or "cpu"
```

You can mix. A local brain with ChatGPT's live voice sounds better and keeps your screen's text at home, except for what is said about it. A local brain with a Claude thinker is quick at home and strong on hard questions.

## When it does not work

| What you see | Why, and what to do |
|---|---|
| "only read a part of what I sent" | The context is too short. Ollama: run `install.cmd` again. LM Studio and llama.cpp: load the model again with 32768 |
| "Nothing answers at ..." | The server is not running, or on another port. `.venv\Scripts\python src\configure.py --servers` shows what it finds |
| Ten seconds before anything happens | The model thinks first, or part of it is on the processor. Check `ollama ps`, try `effort = "low"`, or use a smaller model |
| It says done, but it is not | Too small a model, or thinking is off and yours needs it. Delete the `effort` line, or go one size up |
| It mishears you | `install.cmd -Keep -Gpu on` with an NVIDIA card, or `use = "large"` under `[ears]` |
| It hears you slowly, and the graphics card is taken | `use = "parakeet"` under `[ears]`, then once `.venv\Scripts\python src\configure.py --ears cpu`. It runs on the processor and takes about 1.5 GB of memory |
| It starts in the middle of your sentence | After about a second of silence it takes your sentence as finished. Just go on: what you add counts as a change |
| Diagrams come out empty or odd | They are the hardest thing it does. Give `[thinker]` a bigger model |

## What you do without

Compared with Claude and the live voice: the voice is plainer, it cannot search the web by itself, background agents are off (they are Claude's own), and diagrams depend a lot on the model.

## Add your model to the table

```powershell
.venv\Scripts\python -m pip install -r lab\requirements.txt
.venv\Scripts\python lab\aside.py lab\suite.py local MODEL 2 all http://127.0.0.1:11434/v1
.venv\Scripts\python lab\aside.py lab\suite.py local MODEL 2 all http://127.0.0.1:11434/v1 effort=none
```

The second one is the same without thinking. It works on an invisible desktop, so you can go on using your PC. Open a pull request with the file it names, put into `results/`, and say which card and server you used.
