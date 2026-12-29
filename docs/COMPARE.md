# Next to other assistants

What each one is, as its maker's own pages described it on 25 December 2026. Some of those pages we could only read as a stored copy, a few days to two weeks old. We have not tried the others for this page, and where it says "not described", we did not find it on the pages linked here. There is [a test that any assistant can take](BENCHMARK.md), but no other one has taken it yet, so there are no speeds in here.

| | TerpPilot 0.5.0 | [ChatGPT Skydive][sky] | [Claude computer use][claude] | [Windows voice access][access] |
|---|---|---|---|---|
| **You tell it by** | Voice or typing, in your own words | Voice or typing, in your own words | Typing or [dictation][write], in your own words. You can also [talk to a Claude Code session][call], in beta; the pages do not say whether that reaches computer use | Voice, with [set phrases][list] and, in English, [shortcuts you make][loose]. On some Copilot+ PCs [in looser words too][loose] |
| **It answers with** | Its voice, and drawings on the screen | Text and drawings on the screen | Text in the chat, and [its voice][code] in a call with a Claude Code session | What it heard and whether it worked, as text |
| **It sees** | The names of buttons, fields and text. A picture where there are none | Live video of your screen | Screenshots | Names of buttons, and numbers or a grid over the screen |
| **Your mouse meanwhile** | Stays yours. A few programs take a click only from the real mouse: it borrows yours for a moment and puts it back. A drag with your mouse happens only if you say "use my mouse" | It has a cursor of its own. [Moving yours or typing can pause it][skyhelp] | Stays yours on macOS 15 and newer. On Windows, Claude Code sessions [can work in the background too][code] with Pro, Max or Ultra | There is only the one, and your voice moves it |
| **Before it sends or deletes** | Waits for your yes. No answer is a no. The main exception: [a message to your own AI apps](SAFETY.md#what-needs-your-yes), in your words | Asks you to look, and pauses a few seconds | Asks for each app, and checks with you before what your request does not clearly cover, such as sending a message | You give each command yourself |
| **Can run with nothing in the cloud** | Yes, with [a model on your PC](LOCAL.md), best on a 24 GB graphics card, and the local voice | No | No | Yes, without a graphics card for it, once the language is downloaded |
| **Languages it listens in** | [32 languages](LANGUAGES.md). Dictation corrections work in English. | Not described | [50 in voice mode][talk], all but English in beta | [English, Spanish, French and German][faq]; its [list of updates][loose] adds Chinese and Japanese |
| **Messages your other AI apps** | Claude, Codex, Antigravity, T3 Code and, once set up, [Hermes Agent](TEAM.md#hermes-agent), [OMP](TEAM.md#omp) and agents in [Tern](TEAM.md#tern) | Not described | [Other Claude Code sessions][code]. Other makers' apps are not described | No |
| **Works on** | Windows 11. On macOS 26 with Apple silicon, [an early version that does less](../mac/README.md). On Linux, [a preview](../linux/README.md), tested by us on virtual desktops only | Windows, macOS 26 | Windows, macOS 14 and newer | Windows 11, 22H2 and newer |
| **Cost** | Free. It uses a plan, a key or a card you have | ChatGPT Pro (not in the EEA, the UK or Switzerland) or Business Premium. The smallest Pro plan is enough for [about 5 hours a week][sky]. Until January 2, Plus gets [up to an hour a week][skyhelp] to try it, not in those regions either | Claude Pro, Max or Ultra. Team and Enterprise if the owner turns it on | Part of Windows 11 |
| **Open source** | Yes, Apache 2.0 | No | No | No |

## Two more

**[ChatGPT's Computer Use][cu]** is older than Skydive and something else. On Windows it takes over the mouse, the keyboard and the window in front, so you cannot work beside it there. On a Mac it can work in the background. It asks before it uses each app, and it does not work in terminals.

**[Raycast][ray]** is a launcher, not an assistant that works in all your apps, so it has no column. You open it with a key and type: apps, files, everything you copied, sums, and many extensions. That part is free, and its page says most of it works offline. For money there is AI, which can [fill in forms and open pages in your browser][raylog] and be shown a window. It has dictation: the sound [goes to ElevenLabs][raydic], and 2,000 words are free. [Plans with AI][rayprice] start at 10 dollars a month. We found nothing about it pressing buttons in ordinary Windows programs. TerpPilot and Raycast can run side by side.

## Take another one when

- **you cannot use your hands** and want every single step under your own control: Windows voice access was made for that. You can also [sign in to the PC with it][login], drag, hold keys, spell, and correct a word it got wrong. TerpPilot cannot be called by voice while the PC is locked.
- **the work is mostly picture**, such as video editing or 3D: Skydive watches the screen as live video, while TerpPilot looks at single pictures. Figma has not been tried with TerpPilot.
- **it should go on while your PC is off**, or you want to follow it from your phone: Claude Cowork [does both][cowork], though not for work in the apps on your PC. TerpPilot's routines need it open. A paired phone can [ask it for things and see what came of them](PHONE.md), but only in your own network, and a yes is given on the PC. Nobody has tried that with a real phone yet.
- **you want to find and open things by typing**: Raycast.
- **you want a finished assistant on a Mac**: [ours there](../mac/README.md) is new and does less than the one for Windows.
- **you want something that plays a game for you**: TerpPilot never presses anything in the window of a game, and plays only on web pages, such as 2048. Its [Minecraft teammate](MINECRAFT.md) is a second player, not you.
- **you work in remote desktops**: TerpPilot has not been tried there.
- **you want a big company behind it**: TerpPilot is young, was measured on few PCs, and [has gaps](../README.md#what-it-cannot-do-yet).

**Take TerpPilot when** you want to talk to your PC and hear it answer, keep your mouse while it works, have code and not a model decide what needs your yes, choose the model yourself or keep all of it at home, and be able to read how it works.

This page is about the Windows version, and we make TerpPilot, so check what matters to you on the pages linked here. Is a line wrong? [Say so](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).

[sky]: https://openai.com/index/meet-skydive/
[skyhelp]: https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows
[cu]: https://learn.chatgpt.com/docs/computer-use
[claude]: https://support.claude.com/en/articles/14128542-let-claude-use-your-computer
[write]: https://claude.com/changelog/dictate-with-quick-write
[call]: https://claude.com/changelog/voice-conversations-in-claude-code
[code]: https://code.claude.com/docs/en/desktop
[talk]: https://support.claude.com/en/articles/11101966-use-voice-mode
[cowork]: https://support.claude.com/en/articles/15520349-use-claude-cowork-on-web-desktop-and-mobile
[access]: https://support.microsoft.com/en-us/topic/get-started-with-voice-access-bd2aa2dc-46c2-486c-93ae-3d75f7d053a4
[loose]: https://support.microsoft.com/en-us/topic/history-of-voice-access-updates-f201d2a8-29e1-4101-8dca-31eb3eda0fc0
[list]: https://support.microsoft.com/en-us/topic/voice-access-command-list-dac0f091-87ce-454d-8d57-bef38d3d8563
[faq]: https://support.microsoft.com/en-US/accessibility/windows/voice-access/voice-access-frequently-asked-questions-faqs
[login]: https://support.microsoft.com/en-US/accessibility/windows/voice-access/use-voice-access-to-set-up-and-log-in-to-your-pc
[ray]: https://www.raycast.com/windows
[raylog]: https://raycast.com/changelog/windows
[raydic]: https://manual.raycast.com/ai/dictation
[rayprice]: https://www.raycast.com/pricing
