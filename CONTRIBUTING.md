# Help build TerpPilot

**Most useful right now**

- **Scores from local models.** [docs/LOCAL.md](docs/LOCAL.md#add-your-model-to-the-table) shows the two commands. A bad score is as useful as a good one.
- **Reports from other PCs.** It was built on one. Paste what `.venv\Scripts\python src\doctor.py` says into an [issue](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).
- **Short commands you say differently.** Add your words to [lab/commands_test.py](lab/commands_test.py), and open a pull request even if you cannot make them pass.
- **Add-ons.** [kit/GUIDE.md](kit/GUIDE.md) takes you, or your coding agent, from an idea to a tested one.

**Before a pull request**

```powershell
.venv\Scripts\python -m pip install -r lab\requirements.txt
.venv\Scripts\python lab\parts_test.py
.venv\Scripts\python lab\first_test.py
.venv\Scripts\python lab\head_test.py
.venv\Scripts\python lab\commands_test.py
.venv\Scripts\python lab\kit_test.py
.venv\Scripts\python lab\voice\rules.py
.venv\Scripts\python lab\voice\steer.py
```

These need no model and touch nothing on your screen. For changes to how it works in windows, also run `python lab/aside.py lab/quick.py`. It uses an invisible desktop.

- One thing per pull request, with a sentence on what was wrong or missing.
- What needs the user's yes is decided by code. A change there needs a test in `lab/voice/rules.py`, and will be looked at slowly.
- No keys, no real names, no recordings, nothing from `data/`.
- Written with an AI? Fine. Read it first, and say so.
