# Coding by voice

Twelve add-ons for people who write code. All are off until you switch them on. An early version: they were tested against pretend windows and made-up output, and nobody has yet worked with them for a day in real editors and terminals. Speak English to them: other languages were not tried, and `code`, `terminal` and `trace` go by English words. When one does something odd, [open an issue](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).

## Switch them on

Say "open your settings", go to **Add-ons**, and switch on the ones you will use. Each says what it does and what it may do, and asks once more before it goes on. Leave the rest off: every one of them adds about a hundred words to what your brain reads, and a small local model feels that. When an update changes the files of one, it stays off until you switch it on again.

## A first ten minutes

Open a project of your own in VS Code, and switch on the add-on that stands behind each sentence. Only the fifth and the sixth do more than look or move the cursor.

1. "Go to line forty two." (`editor`)
2. "Where is parse config defined?" with a name from your own code (`codefind`)
3. "What did I change?" (`git`)
4. "Walk me through my changes." Then "next change" (`review`)
5. "Run the tests." It shows you the command first, and tells you when they are done (`build`)
6. "Camel case user name." Click where it should go before you say it. Ctrl+Z takes it out again (`code`)
7. "What would git reset dash dash hard do?" It only explains (`terminal`)
8. "What is on port three thousand?" (`ports`)

## What each is for

| Add-on | Try | It |
|---|---|---|
| `code` | "Camel case user name." "Code if x equals five colon." | types a name or one line where the cursor is |
| `snippets` | "New function parse config with path, returning a dict." | pastes a function, class, loop, test and more, in the language of the open file. It knows 14. "What code snippets do I have?" lists your own |
| `editor` | "Go to line forty two." | presses the keys of the editor in front: VS Code, Cursor, Windsurf, VSCodium, JetBrains IDEs, Visual Studio, Sublime Text and Notepad++ |
| `codefind` | "Where is parse config defined?" | finds code by how its name sounds. "Go to the definition of parse config" opens it in VS Code or one of its relatives |
| `trace` | "What went wrong?" with the error in the terminal in front | says what the error means and in which line of your code. "Take me to the line that crashed" opens it in VS Code or one of its relatives |
| `terminal` | "Git checkout dash b feature slash login." | writes that command into the terminal in front, after your yes. "Run npm run dev" also runs it. "What would git reset dash dash hard do?" only explains |
| `build` | "Run the tests." | runs the project's own tests, build, lint or type check in the background and tells you what failed |
| `git` | "What did I change?" "Which branch am I on?" | also commits, makes and switches branches, stashes, pulls, pushes, merges, and undoes the last commit while it is not pushed |
| `review` | "Walk me through my changes." Then "next change" | tells you a change at a time, and what is worth a look |
| `hub` | "Are there any pull requests waiting for me?" | GitHub: pull requests, what is assigned to you, checks and why they failed, reviews, comments, issues |
| `pair` | "What is Claude Code doing in the terminal?" | reads Claude Code, Codex, Gemini, Copilot, opencode and aider in a terminal, types a message to them, and tells you when one is finished, also after you hang up. It never brings a window to the front |
| `ports` | "What is on port three thousand?" | says which servers run on this PC and who can reach them, opens the local site, frees a port |

They go by the window in front: your editor or terminal says which project, file and language is meant. In a terminal only the prompt that waits now counts: if it names no folder, such as after `wsl`, you are asked which project. `git`, `build`, `codefind` and `review` also take a project by its name. With a web page in front, some of these sentences mean the page instead.

**What they need.** `git` needs Git 2.36 or newer, and `review` needs Git. `hub` needs [GitHub's own program gh](https://cli.github.com), signed in once with `gh auth login`. It never asks for a token.

## What asks first

- **Everything that goes into a terminal window**, with the whole line in the question. For a line that `terminal` knows can do harm, it first says what that would do and asks about that as well. A few it leaves out altogether, such as wiping a drive, or running a script straight from the internet.
- **`build`:** each run, with the command and the folder. A test runs whatever somebody wrote into that project, so look at the question in a project you do not know.
- **`git`:** everything but looking, also fetching. Taking a file back to the last commit puts a copy into the stash. The question says when hooks or other programs of the project run along, or can come with what is fetched.
- **`hub`:** comments, issues, new pull requests, approving, merging, and running checks again. For a comment, an issue or a new pull request the question says whether the repository is public.
- **`pair`:** each message to an agent, and once more before it is sent. Also stopping one.
- **`ports`:** ending a program. One with a window is asked to close, so that it can ask you about saving, and is ended by force only after a second yes. One without a window is ended by force at once, and what it had not saved is lost.
- **`editor`:** starting and stopping the debugger, renaming to a name you said, and anything it has to choose from the editor's list of commands.
- **`snippets`:** replacing text you have marked, replacing or deleting a saved snippet, and pasting more than one line when it cannot see where the cursor is, because in a terminal each line would run. VS Code and its relatives show it, most other editors do not.
- **`code`:** text with a new line in it.

Otherwise `code`, `snippets` and most keys of `editor` change your file without a question, as typing does. Ctrl+Z takes it back. In JetBrains editors and Visual Studio, `code` cannot see whether the cursor is in the built-in terminal: click into your file first.

## What they do not do

- `git` never forces a push, resets hard, cleans, rebases, rewrites a commit or deletes a branch. It pulls only when nothing has to be merged. It leaves files that look secret out of a commit unless you name them, and says so, but it goes by names and patterns: look at what you push.
- `terminal` knows many commands, not all. Read the line before you say yes. It works in Windows Terminal and the ordinary console window, not in a terminal inside an editor.
- `build` does one run at a time and ends it after 30 minutes, unless you name another limit.
- `pair` never answers an agent's question for you: a yes, a password or a choice is yours to give in its window. It types nothing to opencode, and stops only Claude Code, Codex and Gemini. While an agent is working it often cannot type to it or stop it, and says so. It sees console windows and the tab in front of Windows Terminal, not a terminal inside an editor. Leave that tab in front while you wait for the word that it is finished.
- `editor` presses the keys an editor comes with. If you changed yours, it presses the wrong ones. In Rider it can only go to a line, search and duplicate a line. Notepad++ cannot go to a file or a definition this way.
- `review` finds things by fixed rules, such as keys, leftovers and switched-off tests. It does not know whether your code is right.
- `trace` gives a likely cause, not a proven one, and only for an error that it can read in the window in front.
- `hub` works on github.com only and deletes nothing itself. A project can be set so that GitHub deletes a branch once it is merged; the question says so. It does not make pull requests from a fork.
- `ports` sees that a server listens, not that it answers. It cannot start one, and leaves alone what belongs to Windows, to Docker or to another user.
- Projects in WSL, over SSH or in a container are out of reach for `git`, `build`, `review` and `codefind`.

## What leaves your PC

None of the twelve asks a model by itself. Finding, explaining and reviewing go by fixed rules on this PC. But:

- **Your brain** plans what the add-ons do not understand by themselves, and gets the text of the window in front with it, as always. That can be your code or your terminal. What an add-on answered, such as a name, a file or a line of an error, is part of the talk that goes along with your next requests. So are the names of your saved snippets.
- **Your voice** gets what is said aloud. With the ChatGPT voice that is OpenAI.
- **GitHub** gets what `hub` asks and sends, through `gh` and your account there. **The project's own server** is reached by `git` when you fetch, pull or push. Your tests and builds connect to whatever the project makes them.

With [everything local](PRIVACY.md#everything-local) the first two stay on this PC. The third does not.

**What is kept,** under `data/addons-data/`: the folders of projects you used (`git`, `build`, `review`) or named (`codefind`), where you are in a review, with file names and the title of a commit but no code, and your saved snippets as plain text. "Delete everything you have on me." takes all of that, your snippets too. What the add-ons find stays out of TerpPilot's logs, except with `code`, `editor` and `snippets`, and what `build` and `pair` tell you by themselves when something is finished. What you say is logged as always, for 30 days.
