# Help build TerpPilot

**Most useful right now**

- **Scores from local models.** [docs/LOCAL.md](docs/LOCAL.md#add-your-model-to-the-table) shows the two commands. A bad score is as useful as a good one.
- **Independent speech servers.** If your adapter works with the existing Ears setting, keep its source, build instructions and tests in your own repository. You can propose a link under [Just the ears?](docs/LOCAL.md#4-give-it-a-better-voice-or-other-ears) in a docs-only pull request. Include the version you tried, the hardware, where audio goes and what happens if the worker stops. No installer change is needed.
- **Apps it should know.** One small text file for each, no programming: [Add an app](#add-an-app). Trying one of those that are there in the real app helps as much.
- **Reports from other computers.** [Open an issue](https://github.com/OnlyTerp/TerpPilot/issues/new/choose) and say what you tried, what worked and what did not. Include your platform and the brain you chose.
- **Short commands you say differently.** Add your words to [lab/commands_test.py](lab/commands_test.py), and open a pull request even if you cannot make them pass.
- **The guides.** If a sentence in [docs/](docs) is wrong or did not help you, change it. `python lab\docs_test.py` checks the links, and that the short commands in there really are short commands.
- **Add-ons.** [docs/GALLERY.md](docs/GALLERY.md) shows those there are. [kit/GUIDE.md](kit/GUIDE.md) has your first one running in five minutes, and takes you or your coding agent to a tested one. [How to hand it in](#hand-in-an-add-on).

**How to get a report**

- [Windows](docs/PROBLEMS.md). Run `.venv\Scripts\python src\doctor.py --report` in TerpPilot's folder.
- [Mac](mac/docs/PROBLEMS.md). In TerpPilot's **Settings**, under **Is everything working?**, choose **Copy report**. If the app won't open and it's in Applications, try `/Applications/TerpPilot.app/Contents/MacOS/TerpPilot --doctor --report` in Terminal. Only the in-app check can verify TerpPilot's permissions.
- [Linux preview](linux/README.md#install). Run `./terppilot doctor --report` in the `linux/` folder.

Reports are optional. If you can't get one, give the OS and TerpPilot versions you know and the last error you saw. Issues are public. Review what you paste, remove secrets and private text, and leave out transcripts, recordings and files from `data/`.

**Before a pull request**

You need Windows and a clone of the repository. `.venv` comes from `install.cmd`; without an installation, `python -m venv .venv` with Python 3.11 or newer is enough for these two lines:

```powershell
.venv\Scripts\python -m pip install -r lab\requirements.txt
.venv\Scripts\python lab\check.py
```

GitHub runs it too, on Python 3.11 and 3.13, and there it took 9 to 14 minutes (10 runs on 25 December 2026). It reads every file for real mistakes and private paths, and runs the tests that need no model. It opens nothing, plays nothing and leaves your settings alone. `lab\check.py quick` only reads, and `lab\check.py rules parts` runs only those two tests: the name is the file's, without `_test.py`. A new `lab\..._test.py` goes on one of the two lists in `lab\check.py`: `TESTS` if it can run there, or `ELSEWHERE`, with what it needs, if it opens a window or needs a speech model.

On Linux, `check.py` itself does not run. `python3 lab/commands_test.py` and `python3 lab/docs_test.py` do, and need no packages: enough for a short command or a guide. The Mac version has [its own tests](mac/README.md).

GitHub also opens File Explorer and practice windows for every pull request, and Paint if you changed how it draws there.

For changes to how it works in windows, also run `.venv\Scripts\python lab\aside.py lab\quick.py`, and `.venv\Scripts\python lab\aside.py lab\flow_test.py` if it is about typing. They use an invisible desktop. `.venv\Scripts\python lab\hidden.py` lists most of the tests that open windows; on GitHub, Actions, "windows on a hidden desktop" runs them on machines of its own.

- One thing per pull request, with a sentence on what was wrong or missing.
- What needs the user's yes is decided by code. A change there needs a test in `lab/voice/rules.py`, and will be looked at slowly.
- A part in `src/` that presses or types in a window by itself, and not through `pilot.act`, needs a line in `lab/handsgate_test.py` that says who asks the user first. That test finds the usual ways to do it, not every one.
- A number in the guides is one that somebody measured, with how often. Scores stand in `README.md` and [docs/MODELS.md](docs/MODELS.md), and nowhere else. In the README each one stands beside the file in `results` it was counted from, and `lab/docs_test.py` counts again.
- If a user would notice it, it gets a line at the top of [CHANGELOG.md](CHANGELOG.md), with something to say to try it. If the number at the top is out already, put the next one there and into `VERSION`. Releases are made by the owner, with `lab\release.py`.
- No keys, no real names, no recordings, nothing from `data/`.
- Written with an AI? Fine. Read it first, and say so.

## Add an app

A file in `src/book` tells TerpPilot which pages, searches and shortcuts an app has: [what that does for people](docs/APPS.md#pages-searches-and-shortcuts-by-name). Copy one that is close, such as `github.toml` for a site or `slack.toml` for a program, and call it after your app, in small letters. An example with everything in it:

```
name = "Thing"
says = ["thing"]                       # how people say the name. Pages and searches need it
site = ["thing.com"]                   # its site, its program, or both
exe = ["thing.exe"]                    # small letters
tried = false                          # true once you tried all of it in the real app
sources = ["https://thing.com/help/shortcuts"]
note = "Enter in the message box sends. Shift+Enter makes a new line."

[[place]]                              # "open my Thing orders"
say = ["orders", "order history"]
url = "https://thing.com/orders"

[[find]]                               # "search Thing orders for mugs"
say = ["orders"]
url = "https://thing.com/search?q={}"
main = true                            # "search Thing for mugs" as well. One at most

[[do]]                                 # only while Thing is in front
say = ["open the quick search", "show the quick search"]
keys = "ctrl+k"
told = "Opened the quick search"
```

- `say` is what people really say, in small letters and without signs. For a page or a search leave out "open", "my" and the name of the app. For a shortcut write the whole phrase, two words or more.
- `sources` are the pages you have it from, best the app's own help. Do not guess an address or a shortcut.
- `note` goes to the brain with every request while the app is in front: 600 letters at most, and only what is easy to get wrong.
- A key that switches something on and off gets `toggle = true`, and its words say "toggle" or "switch", not "on" or "hide". If a key works only in the program or only on the site, add `only = "app"` or `only = "site"`.
- What sends, deletes, buys, calls or closes something stays out: the brain does that, and it asks first. The test refuses such words, addresses on other sites, and keys that type, paste, cut or close.

`python lab/appbook_test.py thing` checks your file and says what is wrong with it. It also runs on Linux. Without a name it checks all files, also that no two say the same. Say in the pull request what you tried in the real app.

## Hand in an add-on

Only an idea, or it stays in a repository of your own? Fill in [the add-on form](https://github.com/OnlyTerp/TerpPilot/issues/new?template=addon.yml). To have it come with TerpPilot (on Windows, `python` is `.venv\Scripts\python` here):

1. Move its folder to `addons/NAME`, and run `python kit/kit.py check NAME` until no line says FAIL.
2. Run `python kit/gallery.py`. It writes your add-on into [docs/GALLERY.md](docs/GALLERY.md), from its `addon.toml`. GitHub checks that this was done, and runs the check of every add-on on Windows and on Linux.
3. Open a pull request with the score card, the last lines of `python kit/kit.py check NAME --live`, and a sentence on why it needs what stands in `may`. `--live` asks your AI model and counts towards your plan. Without it is fine too: say so.

### Before somebody else's add-on is merged

Read first, run later: `kit.py check` runs its code, and a check that passes says nothing about what somebody meant. `python kit/share.py read https://github.com/OWNER/REPO/tree/BRANCH/addons/NAME` runs nothing and shows the first place that uses each permission. For a new version of one that is here already it also says WRONG, because that name is taken; the rest of what it shows still counts. A branch with a `/` in its name does not work there: take the commit instead.

- **Every file.** `test.py`, and programs and scripts beside the Python, are not read by any check, so read them line by line. What nobody can read, such as an `.exe`, does not go in.
- **What it may do.** Is each word in `may` needed for what `about` promises? `programs`, `files` and `network` hold nothing back. Would `sites` do?
- **Sites.** Who runs each one? What stands in the address goes there without a question.
- **What leaves the PC.** What it tells the user also goes to their AI model and into the logs. If it is personal, does it ask for `private`, and does `about` say where things are kept?
- **Questions.** Does everything that can be lost or sent wait for a yes, and does the card say what really happens? After a no, nothing has changed.
- **What it says.** "Done" only after it looked again.
- **What it takes.** `quick` leaves alone what is not surely its own.
- **Its test.** Does it try what must not happen: a no, odd or hostile input, a file cut off half way? Break the code once and see the test fail.
