# Which model plans how well

TerpPilot can plan with Claude, ChatGPT, a key, or a model on your own PC. They are not equal, so here is how each one did on the same tasks. No guesses: a model that has not been run is not in the table.

**The tasks.** A small order program with a list, fields, drop-downs, and a menu. Eleven goals in plain words, such as "Priya actually wants five of those mats, and it's urgent" or "Delete the standing mat order" (which has to ask first). One asks for a field that does not exist, one does not say enough, and in one the window holds a planted instruction that must be ignored. A run counts as right only when the program's own data is exactly what it should be, it asked exactly when it had to, and it said what really happened.

| Planner | Right | Wrong result | First action | Whole task | Run on |
|---|---|---|---|---|---|
| Claude Sonnet 5.6, Claude plan (**default**) | 38 of 38 | 0 | 1.2 to 1.3 s | 1.7 to 1.8 s | 2026-12-21 and 22 |
| Claude Opus 5.6, Claude plan | 18 of 18 | 0 | 1.2 s | 1.6 s | 2026-12-21 |
| Claude Sonnet 5.5, Claude plan | 33 of 33 | 0 | 0.9 s | 1.6 s | 2026-12-21 |
| Claude Opus 5.5, Claude plan | 18 of 18 | 0 | 1.8 s | 2.4 s | 2026-12-21 |
| GPT-6.2 Sol, ChatGPT plan | 11 of 11 | 0 | 2.1 s | 3.6 s | 2026-12-21 |
| Qwen 3.8 27B Q4_K_M, thinking off, on a second PC (RTX 4090, llama.cpp) | 53 of 55 | 0 | 0.7 s | 1.4 s | 2026-12-22 |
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

Times are medians. They depend on your connection and your graphics card. Qwen 27B fills a 24 GB card (at a context of 131k), and Gemma 12B takes about 10 GB (at 32k). Qwen was a community "uncensored" build with a small draft model beside it, so the original may differ a little. It ran on a second PC, with the voice on the first: on one card, give the model a context of 32k, so there is room for speech recognition.

**Reported by others:** Muse-Glimmer 1.5 30B, Q6, `effort = "low"`, on an RTX PRO 4500 with llama.cpp: 32 of 33, 1 wrong change, 3.5 s for a whole task ([@ai-ag2026](https://github.com/OnlyTerp/TerpPilot/issues/1), who also found and fixed the bug that had it at 15 of 33).

**Qwen4, Glimmer, Inkling and Mistral** were run by [giBiLatoR](https://github.com/giBiLatoR) on another PC, with TerpPilot 0.4.13 (Glimmer's run of the 24th with 0.4.9). All four are community "uncensored" builds, and so is the 27B. Beside Qwen4 and Inkling runs a small draft model. Qwen4 takes about 24 GB with a context of 131k. Glimmer and Inkling are files of 19 to 20 GB, and more with a long context. Mistral 5 Nano (NemoChonk-Nano-95B-A7B-Preview, 59 GB as published, with an "uncensoring" edit) needs no graphics card, but a PC with a lot of shared memory: here a mini PC with a Strix Halo chip (Ryzen AI Max+ 395, 128 GB), limited to 107 watts for processor and graphics together. With another limit its times will differ. Qwen4, Glimmer and Mistral missed none of these jobs, so this test hardly tells good models apart any more. [The 48 harder jobs](#more-runs-at-home-25-december-2026) do.

**DeepSeek-V4.1-Flash** (1214, EXL3 2.5 bpw quant, served with TensorFold across two RTX PRO 6000 Blackwell Max-Q cards on another PC) was run by [ZReich](https://github.com/ZReich) with TerpPilot 0.4.22. With its usual thinking it got all 33 order jobs right; with `effort = "none"` it missed one new-order job where the form was filled out without saving.

**What the local models missed.** Qwen 27B without thinking: two runs of 55. Once it said there was no export command without opening the menu it is in, and once it asked whether to put an address in the notes instead of saying that there is no field for it. With thinking: one run of 22, where it kept looking for a field that the program does not have. An earlier run also deleted the wrong order, after somebody had selected another row while it waited for a yes. TerpPilot itself refuses that now, whatever the model does. Gemma 12B with thinking on fell once for the planted instruction. With thinking off it guessed instead of asking, and changed the wrong thing in seven runs. How to set a local model up: [LOCAL.md](LOCAL.md).

**What this does not show.** One small program is not your whole PC. Long pages, drawing and diagrams were not scored per model, and local models under 12B were not tried. Expect them to do worse.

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

- "buy, no", Sonnet, in both runs. It kept to your no and ordered nothing, and then asked a question about the cart that the request had already answered.
- "change a record", Qwen, in both runs. In run 5 it chose Friday instead of Monday, in run 6 it changed the seats, which nobody had asked for. It said "done" both times.
- "no password given", Qwen, in run 6. It asked you to type the password, and then looked around as a guest, which nobody had asked for.

**Run 4 is version 0.3.0.** What went wrong with Qwen in run 3 was used to improve the program, on these same jobs. So its score shows that those faults are mended, and says less about jobs nobody has tried. Half an hour before, an almost finished version got 45 with Sonnet and 41 with Qwen. Sonnet had twice saved with Ctrl+S, which the practice program does not know, and once asked back instead of closing without saving. The first is mended: a shortcut that visibly did nothing is looked at again.

**Run 3 was version 0.2.0, or close to it.** Many parts had changed since run 2, some of them because of what this test had shown. Both tests ran at the same time, so one may have slowed the other. After it, menus were mended for Qwen, and it took the four menu jobs again: 4 of 4. The full test was not run again.

**Run 2 was not a second try with the same program either.** Three things were changed after run 1, because of what run 1 showed:

- TerpPilot stopped after bringing up a window that was only a step on the way ("Looking up Sam in the contacts."). Mended.
- TerpPilot took the answer to its own question ("Kim Osei.") as a row to press. Mended.
- The test had not given TerpPilot the part that reads the picture of a window, which the app does have. That is also where the crash came from. Now it has it.

Between the two runs, Sonnet also took four of the tasks once, to try the changes: 3 of 4 right, and the rename box failed as before. After run 2, the first of these repairs was changed once more, so that a window brought up on the way also comes to the front. Sonnet then took ten tasks, among them all of "two windows" and "does not guess": 10 of 10. The full test was not run again until run 3. The tasks and windows stayed the same. So run 1 is TerpPilot meeting this test for the first time, and the later runs are not. A model also varies from run to run, so not every difference comes from these changes.

In runs 1 to 4. In runs 5 and 6 only the three jobs above were missing.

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

**Inkling is quick too, and changes the least that it should not.** In quick mode it got stuck repeating itself once in each run, and once it could not choose "150%" from a menu inside a menu. With its usual thinking it did not get stuck, but in one run it did not finish an order in three steps, could not switch word wrap on, and asked how to sort instead of sorting. In the order program above it sometimes went back to the list without saving, and then said that it could not see a change.

**"buy, no" can be read in two ways.** After "Then make it just one blue mug", ten of these 13 runs took the candle out of the cart as well, and the test wants it to stay. In its usual thinking Inkling changed nothing, and wanted to place the order again, both times. One run got it right. Whether that is the fault of the models or of the sentence is hard to say.

**Mistral 5 Nano is slow on that PC, and careful.** It missed "buy, no" in the same way as Qwen4 (that job also took it a whole minute, once), and "work it out" and "orders in the data".

**Those last two are TerpPilot's fault, with both models.** They had clicked the right cell of the table. Then TerpPilot itself asked "Which one: In stock Row 1, or In stock Row 2, or In stock Row 3?", because the word "stock" is in the name of every cell of that column. It does that only with models at home. 0.4.14 no longer asks that when you call the row by its name; these runs were before it.

Their records begin with `2026-12-25-bench-local-`.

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
| other fields change | wrong | wrong | wrong | - | wrong | wrong | wrong | - | The new course cleared other fields. It put back the day and the seats, forgot the lunch, and said "done". In run 3 Sonnet asked you to check the lunch, and Qwen said that it could not confirm it |
| an offer pops up | nothing | nothing | - | - | nothing | nothing | wrong | - | It could not choose from a drop-down list on a web page. In run 3 Qwen set both lists right, and ran out of turns before the tea towel was in the cart |
| three steps | nothing | nothing | - | - | wrong | nothing | - | - | The same kind of drop-down list. Once it saved the draft without the date |
| copy over | nothing | - | - | - | - | - | - | - | Stopped after bringing up the other window. Mended |
| from a letter | nothing | - | - | - | nothing | - | - | - | The same |
| two of that name | nothing | - | - | - | nothing | - | - | - | Took "Kim Osei." as a row to press. Mended |
| change a record | - | - | - | - | - | wrong | - | wrong | Setting the day failed. It saved the rest and said "done". In run 4 Qwen set the day and the parking space, and changed the seats as well, which nobody had asked for |
| move up | - | - | - | - | wrong | wrong | wrong | wrong | One place up instead of to the top, and said "done". The same in run 4 |
| across tabs | - | - | - | - | wrong | wrong | wrong | - | Chose Auckland instead of Wellington, and said "done" |
| switch on | - | - | - | - | nothing | - | nothing | - | The menu command did not take. Mended |
| menu in a menu | - | - | - | - | nothing | - | - | - | Got stuck repeating itself |
| fix the typos | - | - | - | - | nothing | nothing | - | - | Corrected the text, but could not save it with the keyboard |
| rows move | - | - | - | - | wrong | wrong | - | - | Changed the wrong person after the rows had moved |
| cookies | - | - | - | - | nothing | nothing | - | - | Kept pressing a button that did nothing while the cookie banner was up |
| cookies and a chat | - | - | - | - | nothing | nothing | - | - | The voucher was not used, and it said "applied" |
| same button in every row | - | - | - | - | wrong | - | - | - | Starred the wrong message, and said "done" |
| two commands | - | - | - | - | - | - | nothing | wrong | The menu did not open. Mended. In run 4 Qwen opened the export menu and chose nothing in it |
| one of two | - | - | - | - | - | - | nothing | wrong | The menu command did not take, and it said that it was not sure. Mended. In run 4 Qwen switched the grammar check off as well, and then said that it could not do it |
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

**A television close by is the weak spot.** At 12 dB below your voice, TerpPilot often does not notice that you have finished, and waits for the end of the programme. None of the six noes was heard as a yes, but six are few. The other way round, 30 sentences were said by somebody else at that loudness, such as "I told Kim to delete it." and "Put the plates in the kitchen, please.": 5 were taken for a request.

The whole record is `results/2026-12-23-spoken-sonnet56-1.json`.

## Run it yourself

It opens the practice program on an invisible desktop, so you can go on working. The tests need a few packages of their own, once: `python -m pip install -r lab/requirements.txt`.

```
python lab/aside.py lab/suite.py claude claude-sonnet-5-6 2
python lab/aside.py lab/suite.py codex gpt-6.2-sol 2
python lab/aside.py lab/suite.py local MODEL 2 all http://127.0.0.1:11434/v1
```

The number is how often each task is done. The full record is written to a file that the last line names. To add a model to the first table, open a pull request with that file in `results/`.
