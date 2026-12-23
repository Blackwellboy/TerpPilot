# What is different here

This branch, `qwen4-local`, is Blackwellboy's own modified version of [OnlyTerp/TerpPilot](https://github.com/OnlyTerp/TerpPilot). It is not the official one and not a release of its own. TerpPilot is OnlyTerp's work, under the Apache License 2.0; [LICENSE](LICENSE), [NOTICE](NOTICE) and all credits are unchanged. The changes were written with AI (Claude Code) and tested with a local Qwen model on one PC.

**Based on** upstream commit `903dd8b`.

| Change | Also offered upstream as |
|---|---|
| Open folders by name, make a no final, and prove Explorer steps | [#2](https://github.com/OnlyTerp/TerpPilot/pull/2) |
| Draw inside Paint | [#4](https://github.com/OnlyTerp/TerpPilot/pull/4) |
| Do all of a request that has two parts | [#3](https://github.com/OnlyTerp/TerpPilot/pull/3) |
| A local model draws without thinking first | [#5](https://github.com/OnlyTerp/TerpPilot/pull/5) |

Each change is one commit. `git log 903dd8b..` lists them.

## Bring in a new upstream version

```powershell
git fetch https://github.com/OnlyTerp/TerpPilot.git main
git switch -c try-new-upstream qwen4-local
git merge FETCH_HEAD
```

Where both changed the same thing, take upstream's unless ours measures better, and remove what upstream has taken over from the table. Then run the tests listed in [AGENTS.md](AGENTS.md) and try it. Only when nothing got worse does `qwen4-local` move there, and the commit above is updated.
