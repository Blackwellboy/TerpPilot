# Run TerpPilot on your own models

With a local brain and the local voice, what you say and what is on your screen stay on your PC. No account, no key.

**Short version:** start your model server with a model that fits your card and a context of **32,768 tokens**, then run

```powershell
.\install.cmd -Brain local -Voice local
```

**Nothing there yet?** Run that line all the same. It says what is missing: no program for models, Ollama that is not running, or Ollama without a model. It can start Ollama, and have it download one of the models that fit your card, after you chose it and saw the size. With `-Yes` it does neither, and only says what to do.

## 1. Pick a model

TerpPilot reads the names of the buttons and fields in a window and writes short JSON steps. So it needs a model that follows rules well. It does not need to see pictures.

**Four models of 26B to 35B have done well so far:** Qwen 3.8 27B, Muse-Glimmer 1.5 30B, Qwen4 35B A3B and Inkling 2 Mini 26B. In [the 48 harder jobs](BENCHMARK.md), the gaps between them can be luck. Each of them changed something wrong at times, and mostly said "done" all the same: Qwen4, the quickest, most often, and Inkling least often. Glimmer was the steadiest: it only ever missed the same two jobs. All four were community "uncensored" builds, so the originals may differ a little. [Every score is in MODELS.md](MODELS.md), and you can [add yours](#add-your-model-to-the-table).

- **24 GB or more:** a 27B to 32B model at Q4. This is where it gets good. Start with Qwen 3.8 27B: it is the one that was measured on a 24 GB card. The other three ran on 32 GB: Glimmer and Inkling are files of 19 to 20 GB and need more than that to run, and Qwen4 took about 24 GB with a context of 131k.
- **12 to 16 GB:** a 12B to 14B model with thinking **on**. Gemma 4 12B needs about 10 GB with a 32k context. It got most of the small order program right, and you wait for it. It has not been run on the harder jobs.
- **Less than that:** no model to recommend yet. Models under 7B fit, most of them in about 7 GB, but none of those measured can be trusted alone: they change things you did not ask for, or get stuck ([small-model results in MODELS.md](MODELS.md#small-models-under-7b-25-december-2026)). Short commands such as "scroll down" or "open Discord" need no model and are quick on any PC.

**A card from AMD or Intel?** Ollama, LM Studio and llama.cpp can use many of them, and what fits depends on the memory in the same way. The setup reads from Windows which card you have. The two models named here were measured on NVIDIA cards only, so nobody can say yet how quick yours is. The speech recognition of this PC uses only NVIDIA cards, from the GTX 10 series on, and the processor otherwise.

**Several cards?** Ollama puts a model on one of them if it fits there, and spreads it over all of them if not. The setup recommends a model for the biggest one, and counts all of them when it says that a model is too big.

**No such card, but a lot of shared memory:** Mistral 5 Nano 95B A7B (59 GB) ran on a mini PC with 128 GB. It did well in its one run of the harder jobs, but it is slow: several seconds before the first action.

On an NVIDIA card, leave room for speech recognition: about 2.5 GB, or use `-Gpu off` to hear on the processor. With a model on a card under 14 GB, a new setup does that by itself. A [better voice](#4-give-it-a-better-voice-or-other-ears) wants 1 to 3 GB more. The settings page says what is free on an NVIDIA card.

**Thinking on or off?** It depends on the model, so measure it. With Qwen 3.8 27B, off is quicker and was at least as accurate, so the installer turns it off for Qwen 3 models of 27B to 32B. With Gemma 12B, off made it change the wrong thing far too often. Glimmer 1.5, Qwen4 35B and Inkling 2 Mini were measured with a little thinking, `effort = "low"`, and with their usual amount: low was quicker, and what they got right hardly changed, so the installer and the settings page choose low for those three. For any other model you set it yourself. It is one line under `[brain]` in `data/setup.toml`: `effort = "none"` or `effort = "low"`, and what you wrote there yourself stays for that model. With `"none"`, hard questions still get thought about. `"low"` counts for them as well, unless `[thinker]` says something else.

**Help for smaller models.** TerpPilot looks at each step of a local model before it runs. It mends small slips, and asks which one you mean when two things fit. A model under 20 billion parameters also gets shorter rules. `rules = "full"` or `rules = "short"` under `[brain]` decides that yourself.

**The card need not be NVIDIA's.** TerpPilot only talks to your model server, so an AMD or Intel card is fine for the model if the server can use it. Hearing on the card is for NVIDIA only; with another one the processor does it, with a smaller speech model. None of our scores comes from an AMD or Intel card, so [yours would help](#add-your-model-to-the-table).

## 2. Start your server

### Ollama

```powershell
winget install Ollama.Ollama
.\install.cmd -Brain local -Voice local
```

If Ollama has no model yet, the setup offers those of the three below that fit your card, from 12 GB on. Nothing is downloaded before you choose one. If the only one is a model that runs in Ollama's cloud, it says so and asks before it takes it. All of this was tested with a pretend Ollama, not yet with real cards and downloads. To get it yourself:

| Your card | Command | Download |
|---|---|---|
| 32 GB or more | `ollama pull muse-glimmer-1.5:30b`, or the next one | 19 GB |
| 24 GB or more | `ollama pull qwen3.8:27b-q4_K_M` | 18 GB |
| 12 GB or more, but less than 24 | `ollama pull gemma4:12b-it-qat` | 7.2 GB |

Sizes from Ollama's library, December 2026. These are the models that were [measured](MODELS.md), Qwen and Glimmer as other builds than these files. Glimmer needs Ollama 0.40.25 or newer. For another model, `ollama pull MODEL`, and add `-Model MODEL` to the line above.

Nothing else to set. Ollama gives a model only 4,000 tokens on cards under 24 GB and silently cuts off the rest, which here means the rules. So the installer makes a second name for your model, with room for 32,768: `qwen3.8:27b` becomes `terppilot-qwen3.8-27b`. It uses the same files and takes no more disk space. Choosing the model on the settings page does the same. `ollama rm` with the second name removes it.

`ollama ps` should say `100% GPU`. If it does not, the model is too big for your card and will be slow.

### LM Studio

Load your model with a context length of 32768, then start the server in the Developer tab. Or:

```powershell
lms load MODEL --context-length 32768 --gpu max
lms server start --port 1234
.\install.cmd -Brain local -Voice local
```

LM Studio also lists models that are not loaded, and loads one when the first question comes (it calls that just-in-time loading). Then it takes the context length that is set for that model, which is often far less than 32768, and it takes the model out again after an hour without a question. So load it yourself as above, or set the context length for good: **My Models**, the gear beside the model. The setup tells you when the model you choose is not loaded or has too little room.

### llama.cpp

```powershell
llama-server -m MODEL.gguf --ctx-size 32768 --n-gpu-layers all --parallel 1 --jinja --port 8080
.\install.cmd -Brain local -Voice local
```

`--parallel 1` matters: more slots share the context between them.

### Basalt

Basalt gives a model 8,192 tokens if you do not say otherwise, and that is too few. In `basalt_config.json`, set `"max-context": 32768` for your model and start it again. Then:

```powershell
.\install.cmd -Brain local -Voice local
```

It has the same port as llama.cpp, 8080. The setup asks it which of the two it is.

### A server that wants a key

llama.cpp and vLLM want one when they were started with `--api-key`, Basalt with `--api-key` or `--api-key-file`. LM Studio and Jan can want one too. It stays a model of your own: nothing costs anything, and nothing goes out of your PC because of it.

1. Search Windows for *Edit environment variables for your account*. Add a variable, for example `LLAMA_API_KEY`, and put the key there. TerpPilot keeps only that name. Never type the key itself into the setup.
2. Run the setup. It finds the server, sees that it wants a key and asks for the name. Or say it at once:

```powershell
.\install.cmd -Brain local -Voice local -Key LLAMA_API_KEY
.\install.cmd -Brain local -Voice local -Address http://127.0.0.1:8080/v1 -Key LLAMA_API_KEY
```

If the variable is not there yet, the setup opens Windows' own window for it. In `data/setup.toml` it is the line `key = "LLAMA_API_KEY"` under `[brain]`. The key goes to that one address only, and only on this PC or in your own network. For an address on the internet use `-Brain api`: there a key usually costs money.

### vLLM, or anything else that speaks OpenAI's chat protocol

```powershell
.\install.cmd -Brain local -Voice local -Address http://127.0.0.1:8000/v1 -Model NAME
```

Or start it on any port you like and press **Look again** in **Settings**, under **Planning**. That asks every program on this PC that takes connections for its list of models, except those of Windows itself, and shows the ones that have chat models. Nothing you said is in that question, and it goes only to programs on this PC. If the one you choose is just a way to another PC or to a service, such as a gateway or a tunnel, what you ask goes there: TerpPilot cannot see that.

### A model on another PC

Start the server there so that your network can reach it (`--host 0.0.0.0` for llama.cpp, `OLLAMA_HOST=0.0.0.0` for Ollama), then point to it:

```powershell
.\install.cmd -Brain local -Voice local -Address http://OTHER-PC:8080/v1
```

Without a port, as in `-Address OTHER-PC`, it tries the usual ones. You can also type the address when the setup finds no model on this PC. If nothing answers, the firewall of the other PC may be in the way.

The text of your windows, and the key if the server wants one, then travel over your network without encryption. Without a key, everybody in that network can use the server. Do this only at home.

## 3. Check it

```powershell
.venv\Scripts\python src\doctor.py
```

It sends your model a request as long as a real one and checks that it saw the beginning. That catches the usual problem: a context that is too short.

**Going on a plane?** `.venv\Scripts\python src\doctor.py --offline` says which parts work without internet, and what is still missing. [On a plane](OFFLINE.md) has the rest.

## 4. Give it a better voice, or other ears

**Just the ears?** On Windows you can keep the voice you have. Start a server that answers like OpenAI's `/audio/transcriptions` endpoint. On Mac, Apple handles speech recognition by default. To send call audio to a server instead, see **Use your own speech server** in the [Mac manual](../mac/docs/MANUAL.md).

1. Open **Settings**, then **Ears**. If your server is missing, press **Look again**. If it still does not show up, type its address there and press **Find**. For Speaches on this PC that is usually `http://127.0.0.1:8000/v1`. TerpPilot adds `/audio/transcriptions` itself.
2. Pick the model if there is a list, or type its name if there is a box. Press **Try**. TerpPilot sends a sample sentence in a Windows voice and shows what the server wrote down. Without a Windows voice it sends silence and checks only that the server answers. You need not speak.
3. Click the row to use it from the next call. With ChatGPT's live voice, OpenAI still hears you too. To keep your voice here, run the speech server on this PC and choose **On this PC** under **Voice**.

An independently maintained adapter can use this same setting. Install it separately and follow its own setup instructions. For a server on this PC only, bind it to `127.0.0.1` and enter its base address, including `/v1` if the server uses it. Check where the adapter sends audio and whether it switches to a different engine if the first one fails.

Windows' own voice needs nothing and is quick, but plain. A voice model on your graphics card sounds better, and the small ones fit beside the model that plans. It runs in a program of its own, a speech server. Look under **Voice**, press **Hear it**, then click the row.

**KoboldCpp** is one file for Windows and needs no installation. Download `koboldcpp.exe` from [its releases](https://github.com/LostRuins/koboldcpp/releases) (`koboldcpp-nocuda.exe` for cards that are not NVIDIA's) and a voice from [its collection](https://huggingface.co/koboldcpp/tts/tree/main). Then:

```powershell
.\koboldcpp.exe --skiplauncher --quiet --host 127.0.0.1 --usecuda 0 --ttsgpu --ttsmodel supertonic-3-q8_0.gguf
```

Three voices from that collection on an RTX 5090, six sentences twice each, after the first one:

| Voice | One sentence is ready after | Room on the card |
|---|---|---|
| Supertonic 3 (`supertonic-3-q8_0.gguf`) | 0.11 s (0.08 to 0.16) | 1.2 GB |
| Chatterbox Turbo (`chatterbox-turbo-q8_0.gguf`) | 0.53 s (0.36 to 0.63) | 2.8 GB |
| Qwen3-TTS 0.6B (`qwen3-tts-0.6b-q8_0.gguf`, with `--ttswavtokenizer qwen3-tts-tokenizer-q8_0.gguf`) | 1.45 s (0.48 to 1.92) | 3.0 GB |

Without `--quiet` it writes all it is given into its window. The first sentence after the server starts can take 20 seconds. `--whispermodel` with a model from [this collection](https://huggingface.co/koboldcpp/whisper/tree/main) gives the same program ears, and `--model` a model that plans.

**Others that were tried:** [Kokoro-FastAPI](https://github.com/remsky/Kokoro-FastAPI) (voices, port 8880) and [Speaches](https://github.com/speaches-ai/speaches) (voices and ears, port 8000), both in Docker. Anything else that answers like OpenAI's `/v1/audio/speech` or `/v1/audio/transcriptions` should work, if it can send the voice as WAV.

**On another PC:** start it there so that your network can reach it, type its address on the settings page and press **Find**. What you say or hear then travels over your network without encryption, unless the address begins with https. What it writes down counts as your words, also as your yes: [who can say yes](SAFETY.md#what-needs-your-yes).

**If the server needs a key** (a Bearer token), open *Edit environment variables for your account* in Windows. Add a variable called `SPEECH_KEY` and put the key there. In `data/setup.toml`, give the server's full address and the variable's name under `[ears]` to have it listen, or under `[voice]` to have it talk. For both, put the two lines in both places.

```toml
[ears]                       # or [voice]
address = "https://speech.example.com/v1"
key = "SPEECH_KEY"
```

Never put the key itself in the file or the address. On another PC the server needs HTTPS for a key. On this PC `http://127.0.0.1:8000/v1` works too. Start TerpPilot again and open **Settings**. It uses that key to list the models and voices at that address. Press **Try** or **Hear it**, then choose the row. Choosing another address drops the key for that part.

**Without a server:** Kokoro and Piper are more natural English voices that run inside TerpPilot. This command says what it downloads and asks first. Then start TerpPilot again:

```powershell
.venv\Scripts\python src\configure.py --speaker kokoro
```

Or `--speaker piper`. With both on your PC, Kokoro talks, unless you write `engine = "piper"` under `[voice]`. `engine = "windows"` goes back to Windows' own voice.

**Names for the ears.** In a call a speech server on this PC gets short names from the window in front and from **Your words** to help it spell them. Nothing goes with the sound when a private window is in front or a yes is wanted. Servers that turn the names down get the same sound again without them.

On another PC or on the internet, the server gets no names unless you choose to share them. To do that, in `data/setup.toml` under `[ears]`, copy the whole line with `address`, change the copy to `names_at` and restart TerpPilot. For example, `names_at = "https://speech.example/v1"` works only for that exact address. With `http://` the names travel without encryption too. Remove the line and restart to stop sharing them.

**When your speech server is off,** this PC takes over with that very sentence if it has the speech model it needs. TerpPilot tells you if it cannot hear you. It looks every 20 seconds whether the server is back.

**In another language than English,** this PC's ears need one more model, and Windows a voice for it: [Other languages](LANGUAGES.md#hearing-you).

## Fine-tuning the settings

Everything is in `data/setup.toml`:

```toml
[brain]                         # plans every step
use = "local"
address = "http://127.0.0.1:11434/v1"
model = "terppilot-gemma4-12b"
context = 32768                 # the same number as in your server
# key = "LLAMA_API_KEY"         # only if your server wants a key: the name of the Windows variable that holds it
sees = false                    # true if the model can look at pictures
# effort = "none"               # sent as reasoning_effort: "none", "low", "medium", "high"
# rules = "short"               # or "full". Without it, models under 20 billion parameters get the short ones
# extra = { temperature = 0.3 } # anything else your server understands. This one is already there

[thinker]                       # hard questions and diagrams. Leave this part out to use the brain for both
use = "local"
address = "http://127.0.0.1:8080/v1"
model = "a-bigger-one"

[voice]
use = "local"                   # or "none" for typing only
name = "Zira"                   # any voice from Windows Settings, Time and language, Speech
# engine = "server"             # or a voice on a speech server: address, and model and speaker if it has several
# address = "http://127.0.0.1:5001/v1"

[ears]
use = "auto"                    # "large" is the most accurate, "small" and "tiny" are lighter. "server" with an address: a speech server. "elevenlabs" is not local
device = "auto"                 # "gpu" or "cpu"
```

**A small model for small jobs.** A part called `[helper]`, with the same settings as `[brain]`, gives a second model the jobs that are only about a piece of text: tidying up what you dictate, summing up a page, a document or a video, finding a place in one, the weather in your language, what your live chat is about. Everything else stays with the brain and the thinker. Without `[helper]` nothing changes.

```toml
[helper]
use = "local"
address = "http://127.0.0.1:11434/v1"
model = "a-small-one"
```

TerpPilot looks at what it answers. If nothing comes, the text is too long for it, or its answer changes a number in your dictation, the brain does that job. What it turns down is not put to another model. So with a brain in the cloud and a helper on this PC, most of those texts stay here, but not every one. With a helper somewhere else, they go there. Settings says which. There is no switch for it on the settings page yet: write it into `data/setup.toml` and start TerpPilot again. How well small models do these jobs has not been measured.

You can mix. A local brain with ChatGPT's live voice sounds better and keeps your screen's text at home, except for what is said about it and the title of the window in front. OpenAI also gets what you told it to remember: [the whole table](PRIVACY.md#what-goes-where). A local brain with a Claude thinker is quick at home and strong on hard questions.

## A second model that takes over

Your plan can reach its limit, and the internet can go. Name a model for that time in `data/setup.toml`, then start TerpPilot again:

```toml
[spare]                         # anything that [brain] can be: a model at home, your other plan, a key
use = "local"
address = "http://127.0.0.1:11434/v1"
model = "terppilot-gemma4-12b"
context = 32768
```

When the model that plans or the one that thinks cannot be reached, or its limit is used up, the request goes on with the spare, and what was done already is not done again. The bar says once who took over. The usual one gets its place back by itself, and always between two requests: TerpPilot looks for it after half a minute, or two at a limit, and then less and less often, or when your plan starts again, if the service said when that is.

- **Its server has to be running.** TerpPilot does not start it. It asks the model only when it is needed, so until then a server like Ollama keeps nothing in memory for it. The first answer takes longer, because the model is loaded then.
- **It is not asked** when a model turned your request down, when you said stop, or when you are signed out.
- **If the spare does not answer either,** it is as without one: TerpPilot waits up to ten minutes for the usual one, or tells you that the limit is reached.
- **At the start,** when neither the usual one nor the spare can be reached, only short commands work until one is back. A used-up limit does not keep TerpPilot from starting.
- **A spare that is not on this PC** gets what you ask while it stands in: [what goes where](PRIVACY.md#what-goes-where).

## When it does not work

| What you see | Why, and what to do |
|---|---|
| "No program for models runs on this PC" | Start your model server, or get Ollama: `winget install Ollama.Ollama` |
| "has no model" | Load a model in that server, then press Enter in the setup |
| "wants a key" | Put the key into a Windows variable and give its name: [a server that wants a key](#a-server-that-wants-a-key) |
| "does not accept the key in ..." | Put the right key into that variable, then run `install.cmd` again |
| "gives ... only ... tokens" | Start the server again with a context of 32,768 tokens. The setup says how for yours |
| "only read a part of what I sent" | The context is too short. Ollama: run `install.cmd` again. LM Studio and llama.cpp: load the model again with 32768 |
| "That was too much at once for ..." | The same: the server itself says that the context is too short |
| "has no model loaded" | LM Studio runs without a model. Load it there, then ask again |
| "is still loading" | It waits up to three minutes and goes on by itself. Say "stop" if you do not want to wait |
| "There is not enough memory" | Close what else uses the graphics card, such as a game, or pick a smaller model |
| "no model is asked at that address" | The server runs, but the address is not the one for questions. Most end in `/v1`: `http://127.0.0.1:1234/v1` |
| "is busy", "that is too much right now" | Another program uses the same server. It asks once more after a few seconds. If the server wants a longer wait, it tells you how long |
| "Ollama does not answer" (or another name), "Nothing answers at ..." | The server is not running, or on another port. Short commands work meanwhile, and the rest joins by itself once it runs. `.venv\Scripts\python src\configure.py --servers` shows what it finds |
| After a pause the first answer takes long | Ollama lets a model go five minutes after its last question. On this PC, TerpPilot keeps it loaded for half an hour after your last request, but not while you play a game. For longer, set `OLLAMA_KEEP_ALIVE` for Ollama |
| Ten seconds before anything happens | The model thinks first, or part of it is on the processor. Check `ollama ps`, try `effort = "low"`, or use a smaller model |
| It says done, but it is not | Too small a model, or thinking is off and yours needs it. Delete the `effort` line, or go one size up |
| It mishears you | `install.cmd -Keep -Gpu on` with an NVIDIA card (GTX 10 series or newer). Without one, write `use = "large"` under `[ears]` and run `install.cmd -Keep`, which downloads that model. It is more accurate, and slower |
| "Your speech server ... does not work" | The rest of that sentence says why. If this PC has no speech model, type your request instead. Start the server again, and it goes back by itself |
| The graphics card holds this PC's speech model as well | The start phrase, and "tell me when they say my name", listen all the time. That is always done here and never sent to a server. Once loaded for that, it stays until TerpPilot is started again |
| Your model server or speech server is not on the settings page | By itself it looks only at the usual ports. Press **Look again** to try other ports on this PC. A speech server can list its models under `/v1/models` and still be missed if TerpPilot does not recognise their names. Type its address there and press **Find** |
| It starts in the middle of your sentence | When the brain is ready, a good third of a second of quiet after a whole sentence is enough, otherwise it is half a second. When something is missing ("send the invoice") or more is likely to come it waits longer, up to three seconds, and after two long pauses it waits longer for you in general. Just go on: what you add counts as a change |
| Diagrams come out empty or odd | They are the hardest thing it does. Give `[thinker]` a bigger model |

## What you do without

Compared with Claude and the live voice: Windows' own voice is plainer (you can [give it a better one](#4-give-it-a-better-voice-or-other-ears)), it cannot search the web by itself, background agents are off (they are Claude's own), and diagrams depend a lot on the model.

## Add your model to the table

```powershell
.venv\Scripts\python -m pip install -r lab\requirements.txt
.venv\Scripts\python lab\aside.py lab\suite.py local MODEL 2 all http://127.0.0.1:11434/v1
.venv\Scripts\python lab\aside.py lab\suite.py local MODEL 2 all http://127.0.0.1:11434/v1 effort=none
```

The second one is the same without thinking. `effort=low` is a little of it. With Ollama, MODEL is the name that begins with `terppilot-`: the other one may have too little room. The test needs PowerShell 7 (`winget install Microsoft.PowerShell`). It works on an invisible desktop, so you can go on using your PC. Open a pull request with the file it names, put into `results/`, and say which card and server you used. [The 48 harder jobs](BENCHMARK.md#run-it-with-terppilot) tell good models apart better.
