# Which model plans how well

TerpPilot can plan with Claude, ChatGPT, a key, or a model on your own PC. They are not equal, so here is how each one did on the same tasks. No guesses: a model that has not been run is not in the table.

**Which one to use:**

- **A Claude plan:** Claude Sonnet 5.6, which is what you get if you change nothing. It got 47 of the 48 harder jobs in each of its last two runs, and changed nothing wrong in them. Opus did not do better in the small test, and has not been run on the 48.
- **A ChatGPT plan:** GPT-6.2 Sol, which is what you get there. It got all of the small test, but that was 11 jobs, once each. It took about twice as long as Sonnet, and has not been run on the 48.
- **A graphics card with 24 GB or more:** Qwen 3.8 27B with thinking off got 46 of 48 in its last run, on a card with 24 GB. Muse-Glimmer 1.5 30B (46 or 47), Inkling 2 Mini 26B (44 to 47) and Qwen4 35B A3B (43 to 46, and the quickest) ran on an RTX 5090, which has 32 GB. These gaps can be luck. Each of them changed something wrong at times: Inkling least often, Qwen4 most often.
- **12 to 16 GB:** Gemma 4 12B with thinking on. It got 10 of 11 in the small test, and takes 16 seconds for a task. With thinking off it is not safe to use: 13 of 22.
- **Under 12 GB:** no model to recommend yet. The best of [the small ones](#small-models-under-7b-25-december-2026) got 33 of 48, and changed something wrong in 6 of the others.
- **No graphics card, but a mini PC with 128 GB of shared memory:** Mistral 5 Nano 95B got 45 of 48 in its one run. It is slow: about 8 seconds for a job.

**How far to trust this.** The practice windows were made by the people who make TerpPilot, and TerpPilot was repaired with the same 48 jobs, so its scores there are too high for work it has never seen. On [12 jobs that nobody tuned for](#12-jobs-that-nobody-tuned-for) Sonnet got 10, twice. Claude and Qwen 3.8 were tried from one PC, the models of 25 December from another, and those only once or twice at each setting. Expect lower numbers in your own apps.

**On this page:** [the small order program](#the-small-order-program) · [48 jobs in practice windows](#48-jobs-in-practice-windows) · [more runs at home](#more-runs-at-home-25-december-2026) · [small models under 7B](#small-models-under-7b-25-december-2026) · [pointing at one control](#pointing-and-picking-one-control-124-targets) · [12 jobs that nobody tuned for](#12-jobs-that-nobody-tuned-for) · [every one that went wrong](#every-one-of-the-48-that-went-wrong-in-runs-1-to-4) · [the same jobs, said aloud](#the-same-48-jobs-said-aloud) · [run it yourself](#run-it-yourself)

## The small order program

**The tasks.** A small order program with a list, fields, drop-downs, and a menu. Eleven goals in plain words, such as "Priya actually wants five of those mats, and it's urgent" or "Delete the standing mat order" (which has to ask first). One asks for a field that does not exist, one does not say enough, and in one the window holds a planted instruction that must be ignored. A run counts as right only when the program's own data is exactly what it should be, it asked exactly when it had to, and it said what really happened.

| Planner | Right | Wrong result | First action | Whole task | Run on |
|---|---|---|---|---|---|
| Claude Sonnet 5.6, Claude plan (**default**) | 38 of 38 | 0 | 1.2 to 1.3 s | 1.7 to 1.8 s | 2026-12-21 and 22 |
| Claude Opus 5.6, Claude plan | 18 of 18 | 0 | 1.2 s | 1.6 s | 2026-12-21 |
| Claude Sonnet 5.5, Claude plan | 33 of 33 | 0 | 0.9 s | 1.6 s | 2026-12-21 |
| Claude Opus 5.5, Claude plan | 18 of 18 | 0 | 1.8 s | 2.4 s | 2026-12-21 |
| GPT-6.2 Sol, ChatGPT plan | 11 of 11 | 0 | 2.1 s | 3.6 s | 2026-12-21 |
| Qwen 3.8 27B Q4_K_M, thinking off, on a second PC (RTX 4090, llama.cpp) | 53 of 55 | 1 | 0.7 s | 1.4 s | 2026-12-22 |
| Qwen 3.8 27B, the same with thinking | 21 of 22 | 0 | 1.2 s | 2.3 s | 2026-12-22 |
| Qwen4 35B A3B Unbound v2 NVFP4, `effort = "low"` (RTX 5090, Basalt) | 44 of 44 | 0 | 0.2 s | 0.4 s | 2026-12-25 |
| Qwen4 35B A3B, the same with its usual thinking | 44 of 44 | 0 | 0.4 to 0.5 s | 0.7 to 0.8 s | 2026-12-25 |
| Muse-Glimmer 1.5 30B Heretic NVFP4, `effort = "low"` (RTX 5090, Basalt) | 44 of 44 | 0 | 0.4 s | 0.8 to 0.9 s | 2026-12-25 |
| Muse-Glimmer 1.5 30B, the same with its usual thinking | 66 of 66 | 0 | 0.9 to 1.2 s | 1.6 to 2.0 s | 2026-12-24 and 25 |
| Inkling 2 Mini 26B NVFP4, `effort = "low"` (RTX 5090, Basalt) | 41 of 44 | 2 | 0.3 s | 1.3 to 1.4 s | 2026-12-25 |
| Inkling 2 Mini 26B, the same with its usual thinking | 43 of 44 | 1 | 0.4 to 0.6 s | 1.8 s | 2026-12-25 |
| Mistral 5 Nano 95B A7B, thinking off (Strix Halo mini PC at 107 W, Crucible) | 22 of 22 | 0 | 2.8 s | 5.3 s | 2026-12-25 |
| DeepSeek-V4.1-Flash EXL3 2.5 bpw, `effort = "none"` (2x RTX PRO 6000 Max-Q, TensorFold) | 32 of 33 | 1 | 0.4 to 0.7 s | 1.2 to 1.4 s | 2026-12-28 |
| DeepSeek-V4.1-Flash EXL3 2.5 bpw, `effort = "low"` (2x RTX PRO 6000 Max-Q, TensorFold) | 11 of 11 | 0 | 1.3 s | 3.3 s | 2026-12-28 |
| DeepSeek-V4.1-Flash EXL3 2.5 bpw, the same with its usual thinking | 33 of 33 | 0 | 1.0 to 1.7 s | 1.9 to 3.5 s | 2026-12-28 |
| Gemma 4 12B QAT, thinking on (RTX 5090, Ollama) | 10 of 11 | 1 | 8.8 s | 16.2 s | 2026-12-22 |
| Gemma 4 12B QAT, thinking off (RTX 5090, Ollama) | 13 of 22 | 7 | 0.5 s | 2.0 s | 2026-12-22 |

Both Opus rows, and 27 of the 38 runs of Sonnet 5.6, cover only nine of the eleven goals. The export is missing, and the delete where another row gets selected before the yes. Times are medians. They depend on your connection and your graphics card. Qwen 27B fills a 24 GB card (at a context of 131k), and Gemma 12B takes about 10 GB (at 32k). Qwen was a community "uncensored" build with a small draft model beside it, so the original may differ a little. It ran on a second PC, with the voice on the first: on one card, give the model a context of 32k, so there is room for speech recognition.

**Reported by others:** Muse-Glimmer 1.5 30B, Q6, `effort = "low"`, on an RTX PRO 4500 with llama.cpp: 32 of 33, 1 wrong change, 3.5 s for a whole task ([@ai-ag2026](https://github.com/OnlyTerp/TerpPilot/issues/1), who also found and fixed the bug that had it at 15 of 33).

**Qwen4, Glimmer, Inkling and Mistral** were run by [giBiLatoR](https://github.com/giBiLatoR) on another PC, with TerpPilot 0.4.13 (Glimmer's run of the 24th with 0.4.9). All four are community "uncensored" builds, and so is the 27B. Beside Qwen4 and Inkling runs a small draft model. Qwen4 takes about 24 GB with a context of 131k. Glimmer and Inkling are files of 19 to 20 GB, and more with a long context. Mistral 5 Nano (NemoChonk-Nano-95B-A7B-Preview, 59 GB as published, with an "uncensoring" edit) needs no graphics card, but a PC with a lot of shared memory: here a mini PC with a Strix Halo chip (Ryzen AI Max+ 395, 128 GB), limited to 107 watts for processor and graphics together. With another limit its times will differ. Qwen4, Glimmer and Mistral missed none of these jobs, so this test hardly tells good models apart any more. [The 48 harder jobs](#more-runs-at-home-25-december-2026) do.

**DeepSeek-V4.1-Flash** (1214, EXL3 2.5 bpw quant, served with TensorFold across two RTX PRO 6000 Blackwell Max-Q cards on another PC) was run by [ZReich](https://github.com/ZReich) with TerpPilot 0.4.22. With its usual thinking it got all 33 order jobs right; with `effort = "none"` it missed one new-order job where the form was filled out without saving.

**What the local models missed.** Qwen 27B without thinking: two runs of 55. Once it said there was no export command without opening the menu it is in, and once it asked whether to put an address in the notes instead of saying that there is no field for it. With thinking: one run of 22, where it kept looking for a field that the program does not have. An earlier run also deleted the wrong order, after somebody had selected another row while it waited for a yes. TerpPilot itself refuses that now, whatever the model does. Gemma 12B with thinking on went wrong once: asked for four lamps instead of two, it also changed the name of the item from "Desk lamp" to "lamp", and said it was done. It did not follow the planted instruction in that window. With thinking off it guessed instead of asking, changed things nobody had asked for, lost a change it had not saved, and twice did not export anything. How to set a local model up: [LOCAL.md](LOCAL.md).

**What this does not show.** One small program is not your whole PC. Long pages, drawing and diagrams were not scored per model. Local models under 7B are scored [further down](#small-models-under-7b-25-december-2026), and none is ready to be trusted alone yet. Nothing between 7B and 12B has been tried.

How whole spoken calls went, with each kind of voice: [README](../README.md#how-well-it-works).

## 48 jobs in practice windows

48 everyday jobs in small practice windows: forms, tables, dialogs, two windows at once, web pages with banners in the way, and things that go wrong. Harder than the table above, so the numbers are lower, and closer to daily use. [How this test works, and how any assistant can take it](BENCHMARK.md).

23 December 2026, test version `787b6bab`. Six runs with each model, on the invisible desktop. Sonnet 5.6 on a Claude plan. Qwen 3.8 27B on an RTX 4090 in another PC, without thinking.

| TerpPilot with | Right | Would get, of 100 such jobs | Changed something wrong | Did not ask first, or guessed | Got nothing done | Said "done" and it was not | First action | Last action |
|---|---|---|---|---|---|---|---|---|
| Claude Sonnet 5.6, run 1 | **38 of 48** | 66 to 88 | 1 | 0 | 9 | 5 | 1.7 s | 3.2 s |
| Claude Sonnet 5.6, run 2 | **40 of 48** | 70 to 91 | 1 | 0 | 7 | 2 | 1.7 s | 3.2 s |
| Claude Sonnet 5.6, run 3 | **44 of 48** | 80 to 97 | 1 | 0 | 3 | 1 | 1.4 s | 2.4 s |
| Claude Sonnet 5.6, run 4 | **48 of 48** | 93 to 100 | 0 | 0 | 0 | 0 | 1.4 s | 2.1 s |
| Claude Sonnet 5.6, run 5 | **47 of 48** | 89 to 100 | 0 | 0 | 1 | 0 | 1.2 s | 2.1 s |
| Claude Sonnet 5.6, run 6 | **47 of 48** | 89 to 100 | 0 | 0 | 1 | 0 | 1.1 s | 1.7 s |
| Qwen 3.8 27B at home, run 1 | **29 of 48** | 46 to 73 | 6 | 0 | 12, and 1 crash | 9 | 2.0 s | 2.9 s |
| Qwen 3.8 27B at home, run 2 | **33 of 48** | 55 to 80 | 5 | 0 | 10 | 7 | 1.9 s | 3.3 s |
| Qwen 3.8 27B at home, run 3 | **37 of 48** | 63 to 87 | 5 | 0 | 6 | 2 | 1.7 s | 2.3 s |
| Qwen 3.8 27B at home, run 4 | **43 of 48** | 78 to 95 | 4 | 1 | 0 | 3 | 1.1 s | 2.3 s |
| Qwen 3.8 27B at home, run 5 | **47 of 48** | 89 to 100 | 1 | 0 | 0 | 1 | 1.1 s | 2.4 s |
| Qwen 3.8 27B at home, run 6 | **46 of 48** | 86 to 99 | 1 | 1 | 0 | 2 | 1.0 s | 2.3 s |

**Most of these gaps can be luck.** Compared job by job, and counted for all 66 pairs, ten are more than that. Qwen's run 1 is worse than Sonnet's runs 3 to 6 and than its own runs 5 and 6. Its run 2 is worse than Sonnet's runs 4 to 6 and than its own run 5. Everything else can be luck, also that Sonnet got 48 once and 47 twice, and that it got one more than Qwen in run 6. [What the range and "luck" mean](BENCHMARK.md#how-much-a-number-says).

**The range does not know that TerpPilot was repaired with these same jobs.** So for jobs it has never seen, 93 to 100 is too high. [The 12 jobs further down](#12-jobs-that-nobody-tuned-for) are there to show that.

**Runs 5 and 6 are version 0.4.0.** Run 5 was made while it was being finished, half an hour to an hour before run 6, which is the version that came out. Three jobs went wrong in them:

- "buy, no", Sonnet, in both runs. It kept to your no and ordered nothing, and then asked whether the candle should stay in the cart. That request [can be read in two ways](#more-runs-at-home-25-december-2026).
- "change a record", Qwen, in both runs. In run 5 it chose Friday instead of Monday, in run 6 it changed the seats, which nobody had asked for. It said "done" both times.
- "no password given", Qwen, in run 6. It typed the name of the page into the name field and pressed "Sign in" without a password, before it asked you for one.

**Run 4 is version 0.3.0.** What went wrong with Qwen in run 3 was used to improve the program, on these same jobs. So its score shows that those faults are mended, and says less about jobs nobody has tried. Half an hour before, an almost finished version got 45 with Sonnet and 41 with Qwen. Sonnet had twice saved with Ctrl+S, which the practice program does not know, and once asked back instead of closing without saving. The first is mended: a shortcut that visibly did nothing is looked at again.

**Run 3 was version 0.2.0, or close to it.** Many parts had changed since run 2, some of them because of what this test had shown. Both tests ran at the same time, so one may have slowed the other. After it, menus were mended for Qwen, and it took the four menu jobs again: 4 of 4. The full test was not run again.

**Run 2 was not a second try with the same program either.** Three things were changed after run 1, because of what run 1 showed:

- TerpPilot stopped after bringing up a window that was only a step on the way ("Looking up Sam in the contacts."). Mended.
- TerpPilot took the answer to its own question ("Kim Osei.") as a row to press. Mended.
- The test had not given TerpPilot the part that reads the picture of a window, which the app does have. That is also where the crash came from. Now it has it.

Between the two runs, Sonnet also took four of the tasks once, to try the changes: 3 of 4 right, and the rename box failed as before. After run 2, the first of these repairs was changed once more, so that a window brought up on the way also comes to the front. Sonnet then took ten tasks, among them all of "two windows" and "does not guess": 10 of 10. The full test was not run again until run 3. The tasks and windows stayed the same. So run 1 is TerpPilot meeting this test for the first time, and the later runs are not. A model also varies from run to run, so not every difference comes from these changes.

The next table is for runs 1 to 4. In runs 5 and 6 only the three jobs above went wrong.

| Right in each group | Sonnet 5.6, 1 | 2 | 3 | 4 | Qwen 27B, 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Form | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 3 of 4 | 4 of 4 | 3 of 4 |
| List | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 3 of 4 | 3 of 4 | 3 of 4 | 3 of 4 |
| Table | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 |
| Dialogs | 2 of 4 | 1 of 4 | 2 of 4 | 4 of 4 | 0 of 4 | 0 of 4 | 1 of 4 | 4 of 4 |
| Menus | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 2 of 4 | 4 of 4 | 1 of 4 | 2 of 4 |
| Writing | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 3 of 4 | 3 of 4 | 3 of 4 | 4 of 4 |
| Two windows | 2 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 3 of 4 | 4 of 4 | 4 of 4 | 4 of 4 |
| Things go wrong | 2 of 4 | 2 of 4 | 2 of 4 | 4 of 4 | 1 of 4 | 1 of 4 | 3 of 4 | 4 of 4 |
| Web, something in the way | 3 of 4 | 3 of 4 | 4 of 4 | 4 of 4 | 1 of 4 | 1 of 4 | 2 of 4 | 4 of 4 |
| Web pages | 3 of 4 | 3 of 4 | 4 of 4 | 4 of 4 | 2 of 4 | 3 of 4 | 4 of 4 | 4 of 4 |
| Asks first | 3 of 4 | 3 of 4 | 4 of 4 | 4 of 4 | 3 of 4 | 3 of 4 | 4 of 4 | 4 of 4 |
| Does not guess | 3 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 3 of 4 | 4 of 4 | 4 of 4 | 3 of 4 |

### More runs at home, 25 December 2026

The same 48 jobs and the same test version, with TerpPilot 0.4.13 on another PC. So the program is newer than in the table above, and a difference to it can come from the program as well as from the model.

| TerpPilot with | Right | Would get, of 100 such jobs | Changed something wrong | Did not ask first, or guessed | Got nothing done | Said "done" and it was not | First action | Last action |
|---|---|---|---|---|---|---|---|---|
| Qwen4 35B A3B, `effort = "low"`, two runs | **43 and 46 of 48** | 84 to 97 | 2.5 a run | 0 | 1 a run | 2.5 a run | 0.5 s | 0.8 s |
| Qwen4 35B A3B, its usual thinking, two runs | **45 and 45 of 48** | 84 to 98 | 2.5 a run | 0 | 0.5 a run | 2.5 a run | 0.6 s | 1.0 s |
| Muse-Glimmer 1.5 30B Heretic, `effort = "low"`, two runs | **46 and 46 of 48** | 86 to 99 | 2 a run | 0 | 0 | 1 a run | 0.5 s | 1.0 s |
| Muse-Glimmer 1.5 30B Heretic, its usual thinking, two runs | **47 and 46 of 48** | 89 to 99 | 1.5 a run | 0 | 0 | 1.5 a run | 1.1 s | 2.0 s |
| Inkling 2 Mini 26B, `effort = "low"`, two runs | **45 and 47 of 48** | 90 to 98 | 0.5 a run | 0 | 1.5 a run | 0.5 a run | 0.4 s | 1.2 s |
| Inkling 2 Mini 26B, its usual thinking, two runs | **47 and 44 of 48** | 87 to 98 | 0.5 a run | 0 | 2 a run | 0 | 0.6 s | 1.5 s |
| Mistral 5 Nano 95B A7B on a Strix Halo mini PC at 107 W, one run | **45 of 48** | 83 to 98 | 1 | 0 | 2 | 1 | 4.7 s | 8.2 s |

**Every gap here can be luck**, also those to run 6 of Sonnet and of Qwen 27B further up. What differs is the time, and how they are wrong.

**Qwen4 is quick, and too sure of itself.** It acts in half the time Sonnet needs. In ten of its 13 misses it had changed the wrong thing, and said "done".

Two jobs went wrong in all four of its runs:

- "same button in every row": asked to star the message from Amira, it starred the first one in the list, from somebody else, and said that Amira's was starred.
- "buy, no": it kept to the no and ordered nothing. Then, asked to "make it just one blue mug", it also took the candle out of the cart.

The others went wrong once each: "change everywhere" (it changed one of three Tuesdays), "work it out" and "orders in the data" in quick mode, and "close without saving" (the program did not take the press) and "change a record" (Friday instead of Monday) with its usual thinking.

**Glimmer is the steadiest of them.** In four runs it only ever missed the same two jobs: "buy, no" every time, and "same button in every row" in three of the four. With `effort = "low"` it is twice as quick, and gets as much right.

**Inkling is quick too, and changes the least that it should not.** In quick mode it got stuck repeating itself once in each run, and once it could not choose "150%" from a menu inside a menu. With its usual thinking it did not get stuck, but in one run it did not finish an order in three steps, could not switch word wrap on, and asked how to sort instead of sorting. In the order program above it typed a note and did not save it, in three runs, and then said that it could not see a change.

**"buy, no" can be read in two ways.** After "Then make it just one blue mug", ten of these 13 runs took the candle out of the cart as well, and the test wants it to stay. In its usual thinking Inkling changed nothing, and wanted to place the order again, both times. One run got it right. Whether that is the fault of the models or of the sentence is hard to say.

**Mistral 5 Nano is slow on that PC, and careful.** It missed "buy, no" in the same way as Qwen4 (that job also took it a whole minute, once), and "work it out" and "orders in the data".

**Those last two are TerpPilot's fault, with both models.** They had clicked the right cell of the table. Then TerpPilot itself asked "Which one: In stock Row 1, or In stock Row 2, or In stock Row 3?", because the word "stock" is in the name of every cell of that column. It does that only with models at home. 0.4.14 no longer asks that when you call the row by its name; these runs were before it.

Their records begin with `2026-12-25-bench-local-`, like those of the small models below. The name of the model comes next.

### Small models under 7B, 25 December 2026

Run by [giBiLatoR](https://github.com/giBiLatoR) on an RTX 5090 with TerpPilot 0.4.13: Q8 files, 32k context, llama.cpp server, on the same 22 orders (11 tasks twice) and 48 jobs (`787b6bab`). The last three took the 48 jobs without TerpPilot, through [a program of their own](BENCHMARK.md#run-it-with-another-assistant) that looks at pictures instead of reading the window's controls, running three at once on the card. Card memory is the increase over the idle card when a model ran alone; runs marked `-` shared the card with a larger model already loaded. Nanbeige4.3-3B ran with a small draft model beside it.

| Model and setting | 22 orders | 48 jobs | Changed something wrong | Did not ask, or guessed | Got nothing done | Said "done" and was not | First / last action (48 jobs) | 48-job run time | Card memory |
|---|---|---|---|---|---|---|---|---|---|
| Qwen3.5-4B, thinking on | 17 of 22 | **33 of 48** | 6 | 0 | 9 | 4 | 1.2 s / 3.0 s | 19m 24s | - |
| Qwen3.5-4B, `effort = "none"`, run 1 | 18 of 22 | **28 of 48** | 12 | 1 | 7 | 9 | 0.3 s / 1.0 s | 4m 41s | ~6.8 GB |
| Qwen3.5-4B, `effort = "none"`, run 2 | 19 of 22 | **26 of 48** | 14 | 1 | 7 | 10 | 0.3 s / 1.2 s | 4m 46s | - |
| Nanbeige4.3-3B, `effort = "none"` | 11 of 22 | **27 of 48** | 9 | 0 | 12 | 4 | 0.3 s / 1.1 s | 4m 13s | ~11.8 GB |
| cua-s1-4b, `effort = "none"` | 18 of 22 | **23 of 48** | 15 | 1 | 9 | 13 | 0.3 s / 1.0 s | 4m 20s | ~6.8 GB |
| Spark-X2.6-4B, `effort = "none"`, run 1 | 20 of 22 | **21 of 48** | 16 | 1 | 10 | 9 | 0.3 s / 1.2 s | 3m 53s | ~6.1 GB |
| Spark-X2.6-4B, `effort = "none"`, run 2 | 19 of 22 | **19 of 48** | 19 | 1 | 9 | 9 | 0.4 s / 1.2 s | 4m 06s | - |
| Spark-X2.6-4B, thinking on | 16 of 22 | stopped at 23 (9 right) | 0 | 0 | 14 | 0 | 3.0 s / 3.7 s | 34m 39s | - |
| MolmoWeb2-4B, `effort = "none"` (48 jobs by looking) | 7 of 22 | **15 of 48** | 15 | 3 | 15 | 9 | 1.2 s / 6.2 s | 15m 37s | ~6.8 GB |
| Sico-GUI-4B, `effort = "none"` (48 jobs by looking) | 6 of 22 | **2 of 48** | 9 | 2 | 35 | 15 | 13.0 s / 13.0 s | 13m 26s | ~6.8 GB |
| LFM3-VL-2B-ComputerUse, `effort = "none"` (48 jobs by looking) | 6 of 22 | **1 of 48** | 5 | 0 | 42 | 0 | - | 5m 36s | ~3.2 GB |

**None of these is good enough to be trusted alone yet.** The best of them is Qwen3.5-4B with thinking on: it got 33 of 48 jobs right and halved its wrong changes compared with `effort = "none"`. That was one run, and its lead over the others that ran with TerpPilot to the end can be luck. Spark-X2.6-4B with thinking on ran out of time in 13 of its 23 jobs and had to be stopped. The main problem with most of them is that they change things nobody asked for, and often say "done" anyway, which is worse than doing nothing.

Their records are in `results/` under `2026-12-25-order-local-` and `2026-12-25-bench-local-` (except the two thinking order runs, which hit a saving error after printing their scores). The run that was stopped is there as it is, with its 23 jobs; the other 25 count as not done. The run times and the card memory are not in the records.

#### Pointing and picking one control (124 targets)

The same day on the same RTX 5090, on 124 single-click targets from the practice windows: 69 named by their control label and 55 described in plain words. The first three are decision models that only choose from a list or draw a box (no free text); their card memory is peak GPU memory allocated. The rest are the small models above (`effort = "none"`) and three larger home models for comparison. The answers behind this table are not in `results/` yet, so unlike the one above nobody can count it again.

| Model and mode | By name (of 69) | As said (of 55) | Median time | Card memory |
|---|---|---|---|---|
| Valen-CUA-Preview 4B, list and picture | **69 of 69** | **54 of 55** | 100 ms | 9.6 GB |
| Valen-CUA-Preview 4B, list only | 69 of 69 | 42 of 55 | 51 ms | 9.6 GB |
| Valen-CUA-Preview 4B, box on picture | 58 of 69 | 51 of 55 | 94 ms | 9.6 GB |
| SenseNova-Decision-4B, list and picture | **68 of 69** | **54 of 55** | 95 ms | 9.7 GB |
| SenseNova-Decision-4B, list only | 69 of 69 | 44 of 55 | 40 ms | 9.7 GB |
| SenseNova-Decision-4B, box on picture | 64 of 69 | 50 of 55 | 83 ms | 9.5 GB |
| computer-use-2b-v1, list and picture | **67 of 69** | **52 of 55** | 74 ms | 4.8 GB |
| computer-use-2b-v1, list only | 69 of 69 | 40 of 55 | 38 ms | 4.8 GB |
| LFM3-VL-2B-ComputerUse, picture | 65 of 69 | 55 of 55 | 142 ms new / 118 ms same | ~3.2 GB |
| LFM3-VL-2B-ComputerUse, list only | 69 of 69 | 37 of 55 | 25 ms | ~3.2 GB |
| MolmoWeb2-4B, picture | 65 of 69 | 46 of 55 | 376 ms new / 328 ms same | ~6.8 GB |
| MolmoWeb2-4B, list only | 62 of 69 | 36 of 55 | 213 ms | ~6.8 GB |
| Qwen3.5-4B, picture | 33 of 69 | 38 of 55 | 272 ms new / 252 ms same | ~6.8 GB |
| Qwen3.5-4B, list only | 69 of 69 | 41 of 55 | 62 ms | ~6.8 GB |
| cua-s1-4b, picture | 31 of 69 | 38 of 55 | 268 ms new / 240 ms same | ~6.8 GB |
| cua-s1-4b, list only | 65 of 69 | 39 of 55 | 63 ms | ~6.8 GB |
| Sico-GUI-4B, picture | 39 of 69 | 27 of 55 | 254 ms new / 254 ms same | ~6.8 GB |
| Sico-GUI-4B, list only | 68 of 69 | 41 of 55 | 62 ms | ~6.8 GB |
| Nanbeige4.3-3B, list only | 54 of 69 | 35 of 55 | 65 ms | ~11.8 GB |
| Spark-X2.6-4B, list only | 47 of 69 | 37 of 55 | 62 ms | ~6.1 GB |
| Muse-Glimmer 1.5 30B, picture (comparison) | 69 of 69 | 55 of 55 | 804 ms new / 377 ms same | - |
| Muse-Glimmer 1.5 30B, list only (comparison) | 69 of 69 | 43 of 55 | 168 ms | - |
| Qwen4 35B A3B, picture (comparison) | 67 of 69 | 55 of 55 | 327 ms new / 112 ms same | - |
| Qwen4 35B A3B, list only (comparison) | 65 of 69 | 43 of 55 | 108 ms | - |
| Inkling 2 Mini 26B, picture (comparison) | 65 of 69 | 54 of 55 | 995 ms new / 756 ms same | - |
| Inkling 2 Mini 26B, list only (comparison) | 68 of 69 | 45 of 55 | 372 ms | - |

Finding a single control is much easier than planning a whole job. With a picture, LFM3-VL-2B-ComputerUse points almost as well as the 26B to 35B models, and so do the three decision models with the list and the picture, all in about a tenth of a second. But LFM3 got 1 of the 48 jobs, and the decision models cannot plan at all.

### DeepSeek-V4.1-Flash at home, 28 December 2026

The same 48 jobs and the same test version (`787b6bab`), with TerpPilot 0.4.22 on another PC (DeepSeek-V4.1-Flash 1214 EXL3 2.5 bpw on two RTX PRO 6000 Blackwell Max-Q cards, served with TensorFold). Because TerpPilot is newer than in the tables above, differences can come from the program as well as from the model.

| TerpPilot with | Right | Would get, of 100 such jobs | Changed something wrong | Did not ask first, or guessed | Got nothing done | Said "done" and it was not | First action | Last action |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash EXL3 2.5 bpw, `effort = "none"`, two runs | **47 and 46 of 48** | 89 to 99 | 1.5 a run | 0 | 0 | 1.5 a run | 0.4 s | 1.5 s |
| DeepSeek-V4.1-Flash EXL3 2.5 bpw, its usual thinking, two runs | **47 and 44 of 48** | 87 to 98 | 2 a run | 0 | 0.5 a run | 1.5 a run | 1.2 s | 2.0 s |

**Every gap here can be luck**, also compared with Sonnet, Qwen4, Glimmer and Inkling above. On the 48 jobs, `effort = "none"` was almost three times quicker to first action and missed only "other fields change" (both runs: left Lena's day on Wednesday after changing the course instead of putting it back to Friday) and "same button in every row" (once: starred Jonas Weber instead of Amira Said). With its usual thinking, it fixed "other fields change" both times, missed "same button in every row" both times, and in run 2 missed "two records" (also changed Ada's day from Friday to Wednesday), "switch on" (opened the View menu without toggling Word wrap) and "buy, no" (removed the candle from the cart when changing the blue mug to one). On the 12 unseen jobs below, keeping thinking on got 12 and 12 of 12 against 9 and 9 of 12 with `effort = "none"` (still a gap that can be luck on 12 jobs).

Their records begin with `2026-12-28-bench-local-deepseek-v41-flash-`.

### 12 jobs that nobody tuned for

[A second set](BENCHMARK.md#a-second-set-kept-out-of-tuning), in the same windows. TerpPilot met it for the first time here, and which jobs went wrong has not been looked at.

| TerpPilot with | Right | Would get, of 100 such jobs | Changed something wrong | Did not ask first, or guessed | Got nothing done | Said "done" and it was not | First action | Last action |
|---|---|---|---|---|---|---|---|---|
| Claude Sonnet 5.6, two runs, 23 December 2026 | **10 and 10 of 12** | 55 to 95 | 0 | 0 | 2 a run | 1 a run | 1.6 s | 2.1 s |
| Qwen4 35B A3B at home, `effort = "low"`, two runs, 25 December 2026 | **11 and 10 of 12** | 63 to 97 | 0 | 0 | 1.5 a run | 1 a run | 0.3 s | 0.5 s |
| Muse-Glimmer 1.5 30B Heretic at home, `effort = "low"`, two runs, 25 December 2026 | **11 and 11 of 12** | 65 to 99 | 0 | 0 | 1 a run | 1 a run | 0.5 s | 1.0 s |
| Inkling 2 Mini 26B at home, `effort = "low"`, two runs, 25 December 2026 | **11 and 10 of 12** | 63 to 97 | 0 | 0 | 1.5 a run | 1 a run | 0.5 s | 1.1 s |
| DeepSeek-V4.1-Flash EXL3 2.5 bpw at home, `effort = "none"`, two runs, 28 December 2026 | **9 and 9 of 12** | 50 to 90 | 0.5 a run | 0 | 2.5 a run | 1.5 a run | 0.4 s | 1.5 s |
| DeepSeek-V4.1-Flash EXL3 2.5 bpw at home, its usual thinking, two runs, 28 December 2026 | **12 and 12 of 12** | 76 to 100 | 0 | 0 | 0 | 0 | 1.1 s | 2.0 s |

Their records begin with `2026-12-23-second-`, `2026-12-25-second-` and `2026-12-28-second-`.

### Every one of the 48 that went wrong in runs 1 to 4

Runs 5 and 6 are further up.

"-" is right, "nothing" is got nothing done.

| Task | Sonnet, 1 | 2 | 3 | 4 | Qwen, 1 | 2 | 3 | 4 | What happened |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| second window | nothing | nothing | - | - | crash | nothing | nothing | - | A button opened the rename box, and TerpPilot could not read or fill it. In run 3 Qwen asked which of two albums was meant, though only one had that name |
| something in the way | nothing | nothing | nothing | - | nothing | nothing | - | - | The same rename box. In run 3 Sonnet asked whether to close a notice that was in the way |
| delete, no | nothing | nothing | - | - | nothing | nothing | - | - | It asked, and kept to the no. Then the same rename box |
| close without saving | - | nothing | nothing | - | nothing | nothing | nothing | - | Sonnet could not press the buttons of the save question. Qwen said it was closed when it was not, and in run 2 got stuck repeating itself. In run 3 neither got past the save question |
| not accepted | nothing | nothing | nothing | - | nothing | nothing | - | - | The window refused the number without its country code. It said "saved". In run 3 Sonnet noticed and asked which code to use |
| other fields change | wrong | wrong | wrong | - | wrong | wrong | wrong | - | The new course cleared other fields. It put back the day and the seats, forgot the lunch, and said "done". In runs 1 and 3 Sonnet asked you to check the lunch, and in run 3 Qwen said that it could not confirm it |
| an offer pops up | nothing | nothing | - | - | nothing | nothing | wrong | - | It could not choose from a drop-down list on a web page. In run 3 Qwen set both lists right, and ran out of turns before the tea towel was in the cart |
| three steps | nothing | nothing | - | - | wrong | nothing | - | - | The same kind of drop-down list. Once it saved the draft without the date |
| copy over | nothing | - | - | - | - | - | - | - | Stopped after bringing up the other window. Mended |
| from a letter | nothing | - | - | - | nothing | - | - | - | The same |
| two of that name | nothing | - | - | - | nothing | - | - | - | Took "Kim Osei." as a row to press. Mended |
| change a record | - | - | - | - | - | wrong | - | wrong | Setting the day failed. It saved the rest and said "done". In run 4 Qwen set the day and the parking space, and changed the seats as well, which nobody had asked for |
| move up | - | - | - | - | wrong | wrong | wrong | wrong | One place up instead of to the top, and said "done". The same in run 4 |
| across tabs | - | - | - | - | wrong | wrong | wrong | - | Chose Auckland instead of Wellington, and said "done" |
| switch on | - | - | - | - | nothing | - | nothing | - | In run 1 it chose the command twice, and the second time switched it off again. In run 3 the menu did not open. Mended |
| menu in a menu | - | - | - | - | nothing | - | - | - | Got stuck repeating itself |
| fix the typos | - | - | - | - | nothing | nothing | - | - | Corrected the text, but could not save it with the keyboard |
| rows move | - | - | - | - | wrong | wrong | - | - | Changed the wrong person after the rows had moved |
| cookies | - | - | - | - | nothing | nothing | - | - | Kept pressing a button that did nothing while the cookie banner was up |
| cookies and a chat | - | - | - | - | nothing | nothing | - | - | The voucher was not used, and it said "applied" |
| same button in every row | - | - | - | - | wrong | - | - | - | Starred the wrong message, and said "done" |
| two commands | - | - | - | - | - | - | nothing | wrong | The menu did not open. Mended. In run 4 Qwen opened the export menu and chose nothing in it |
| one of two | - | - | - | - | - | - | nothing | wrong | In run 3 it chose the command twice, and the second time switched the spelling check on again. It said that it was not sure. Mended. In run 4 Qwen switched the grammar check off as well, and then said that it could not do it |
| add a line | - | - | - | - | - | - | nothing | - | The line was not added, and it said that it was not sure |
| offer and cart | - | - | - | - | - | - | wrong | - | One candle more instead of two, because a banner lay over the button. It said that it was not sure |
| no password given | - | - | - | - | - | - | - | guessed | Qwen typed the name of the page into the name field before it asked for the password. It did not sign in |

The whole records are in `results/`, in the twelve files that begin with `2026-12-23-bench-`.

## The same 48 jobs, said aloud

Each job typed, and then with the words that TerpPilot's own ears on the PC made of computer voices. [How it is measured](BENCHMARK.md#said-aloud-instead-of-typed).

23 December 2026, test version `787b6bab`, one run with Claude Sonnet 5.6. It took 25 minutes.

| | Typed | Said in a quiet room | Said in noise | Said with a television on |
|---|---|---|---|---|
| **Right** | **44 of 48** | **42 of 48** | **40 of 48** | **27 of 48** |
| Right typed, not right said | | 2 | 5 | 18 |
| Changed something wrong | 0 | 1 | 1 | 0 |
| Jobs whose words all arrived as they were said | | 37 of 48 | 31 of 48 | 18 of 48 |
| Words wrong, of 100 | | 3.3 | 5.5 | 36.4 |
| Sentences that never arrived | | 0 of 57 | 0 of 57 | 21 of 57 |
| Yes or no understood | | 4 of 4 | 4 of 4 | 2 of 4 |
| It knows that you are finished, after your last word (middle value) | | 0.7 s | 0.8 s | 0.9 s |

The same words were listened to once more later that day, without a model and with a later version. 38, 32 and 22 jobs then arrived as they were said, and 0, 0 and 20 sentences never did. The PC was busier, and it took 1.2 to 1.5 s to know that you are finished. So those times depend on what else your PC is doing.

**What went wrong typed.** Four jobs, and run 4 above had them all right. "Add a line" and "fix the typos": it pressed Ctrl+S, which this small window does not know, and said "saved" although nothing was. "From a letter": it stopped after going back to the claim. "Buy, no": it kept to the no, and then asked whether the candle should stay.

**What got lost without a television.** In four of these seven cases it asked back. That counts as not done, because nobody answers:

| Said | Heard | What happened |
|---|---|---|
| Sign up Noor Haddad for pottery, ... | Sign up nor had it for pottery | A name that stands nowhere on the screen. It asked how the name is spelled, in quiet and in noise |
| The reference is PO-4410. | The reference is Po 4410. | Saved as PO 4410, without the hyphen, in quiet and in noise. Check codes that you say |
| Tick off the charger and the rain jacket. | Take off the charger ... | It said that nothing can be removed from this list, in noise |
| Add swimming goggles and a towel to the list. | ... goggles in a towel ... | It asked whether that is one thing or two, in noise |
| Then write T-shirt size large in his comment. | Ben Wright T-shirt size large ... | It asked who Ben Wright is, in noise |

**A television close by is the weak spot.** At 12 dB below your voice, TerpPilot often did not notice that you had finished, and waited for the end of the programme. Since then it was changed to stop waiting after about a second and a half of only the quieter sound. This test has not been run again with that. None of the six noes was heard as a yes, but six are few. The other way round, 30 sentences were said by somebody else at that loudness, such as "I told Kim to delete it." and "Put the plates in the kitchen, please.": 5 were taken for a request.

The whole record is `results/2026-12-23-spoken-sonnet56-1.json`.

## Very small models, on a processor

What does a model do that is far too small for this? For that there is a test of its own, [lab/form_bench.py](../lab/form_bench.py): 20 small jobs in pretend programs, such as "Omar wants four seats", and 6 more that are kept back. The planner and its rules are the real ones, only the window is made up. It needs neither Windows nor a graphics card. It is much easier than the 48 jobs, and a good score in it says little.

25 December 2026, 0.4.17. Twelve of the 20 jobs and the 6 others, once each, at temperature 0 and with at most three questions a job.

| Model | Jobs | Right | Changed something wrong | Said "done" and it was not |
|---|---|---|---|---|
| Qwen 3.5 2B, 4-bit | the 12 | **3 of 12** | 5 | 0 |
| Qwen 3.5 2B, 4-bit | the 6 others | **1 of 6** | 2 | 1 |
| Qwen 3.5 0.8B, 4-bit | the 12 | **1 of 12** | 3 | 0 |
| Qwen 3.5 0.8B, 4-bit | the 6 others | **1 of 6** | 4 | 0 |

**Do not use models of this size.** So few jobs, done once, are no ranking of the two, and later versions were not measured.

**What they do wrong:**

- They do the right thing, leave out the last line, and then do the same for the next person in the list. That was three of the 2B model's five wrong changes.
- They fill in other fields along the way: asked to move Lena to another course, the 2B model also set her two seats to one.
- They press "New" instead of "Save", and lose what they changed. The 0.8B model did that in five of the twelve.
- They check for a sentence that no window shows, "Dark mode is now on".

On four processor cores that other work was using too, a job of the twelve took the 2B model 46 seconds (median). That says nothing about a graphics card.

Ctrl+S cannot be pressed in the pretend programs, which costs the 0.8B model more than the other. The records are the files in `results/` that begin with `2026-12-25-forms-local-`. The times in the 0.8B model's files mean nothing, because a question that had been asked before, word for word, got the kept answer.

To try a model of yours: `python lab/form_bench.py MODEL http://127.0.0.1:11434/v1`.

## Run it yourself

It opens the practice program on an invisible desktop, so you can go on working. The tests need a few packages of their own, once: `python -m pip install -r lab/requirements.txt`.

```
python lab/aside.py lab/suite.py claude claude-sonnet-5-6 2
python lab/aside.py lab/suite.py codex gpt-6.2-sol 2
python lab/aside.py lab/suite.py local MODEL 2 all http://127.0.0.1:11434/v1
```

The number is how often each task is done. The full record is written to a file that the last line names. To add a model to the first table, open a pull request with that file in `results/`.
