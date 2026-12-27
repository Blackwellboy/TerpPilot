# Help build TerpPilot

**Most useful right now**

- **Scores from local models.** [docs/LOCAL.md](docs/LOCAL.md#add-your-model-to-the-table) shows the two commands. A bad score is as useful as a good one.
- **Reports from other computers.** [Open an issue](https://github.com/OnlyTerp/TerpPilot/issues/new/choose) and say what you tried, what worked and what did not. Include your platform and the brain you chose.
- **Short commands you say differently.** Add your words to [lab/commands_test.py](lab/commands_test.py), and open a pull request even if you cannot make them pass.
- **The guides.** If a sentence in [docs/](docs) is wrong or did not help you, change it. `python lab\docs_test.py` checks the links, and that the short commands in there really are short commands.
- **Add-ons.** [kit/GUIDE.md](kit/GUIDE.md) takes you, or your coding agent, from an idea to a tested one.

**How to get a report**

- [Windows](docs/PROBLEMS.md) — Run `.venv\Scripts\python src\doctor.py --report` in TerpPilot's folder.
- [Mac](mac/docs/PROBLEMS.md) — In TerpPilot's **Settings**, under **Is everything working?**, choose **Copy report**. If the app won't open and it's in Applications, try `/Applications/TerpPilot.app/Contents/MacOS/TerpPilot --doctor --report` in Terminal. Only the in-app check can verify TerpPilot's permissions.
- [Linux preview on `next`](https://github.com/OnlyTerp/TerpPilot/blob/next/linux/README.md#install) — Run `./terppilot doctor --report` in the `linux/` folder.

Reports are optional. If you can't get one, give the OS and TerpPilot versions you know and the last error you saw. Issues are public. Review what you paste, remove secrets and private text, and leave out transcripts, recordings and files from `data/`.

**Before a pull request**

```powershell
.venv\Scripts\python -m pip install -r lab\requirements.txt
.venv\Scripts\python lab\check.py
```

That is all GitHub runs as well. It reads every file for real mistakes and private paths, and runs the tests that need no model, in under three minutes. It opens nothing, plays nothing and leaves your settings alone. `lab\check.py quick` only reads, in a few seconds, and `lab\check.py rules parts` runs only those two tests. A new `lab\..._test.py` goes on the list at the top of that file.

For changes to how it works in windows, also run `python lab/aside.py lab/quick.py`, and `python lab/aside.py lab/flow_test.py` if it is about typing. They use an invisible desktop.

- One thing per pull request, with a sentence on what was wrong or missing.
- What needs the user's yes is decided by code. A change there needs a test in `lab/voice/rules.py`, and will be looked at slowly.
- A number in the guides is one that somebody measured, with how often. Scores stand in `README.md` and [docs/MODELS.md](docs/MODELS.md), and nowhere else. In the README each one stands beside the file in `results` it was counted from, and `lab/docs_test.py` counts again.
- If a user would notice it, it gets a line at the top of [CHANGELOG.md](CHANGELOG.md), with something to say to try it. If the number at the top is out already, put the next one there and into `VERSION`. Releases are made by the owner, with `lab\release.py`.
- No keys, no real names, no recordings, nothing from `data/`.
- Written with an AI? Fine. Read it first, and say so.
