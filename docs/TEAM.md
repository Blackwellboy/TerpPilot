# Agents: yours, and its own

TerpPilot is the one you talk to. It can pass work on in two directions.

## Agents of its own

"Have an agent compare these three laptops while I keep working."

It starts a Claude Code agent in the background, and you go on talking about something else. It tells you when the result is there.

| Say | |
|---|---|
| "Spawn an agent to research microphones under 200 dollars." | One job, one agent |
| "Get a team on it." | It cuts the job into parts. Up to six work at once |
| "How are the agents doing?" | Who is working on what, out loud |
| "Tell the laptop one to leave out anything over two thousand." | More instructions, also when it is done already |
| "Show me the result." | Opens what it made |
| "How many tokens have the agents used?" | Time, steps and tokens of those at work and those of the last two hours |
| "Stop the laptop one." "Try again." | Ends it, or goes on with one that was cut off or failed |

A plain "stop" does not end them, because they work beside what you are doing. Say "stop the agents", or press Stop next to one on the Agents page of the panel. One also ends by itself after 60 minutes or 300 steps. Under Limits in the settings you can make the time shorter, and the steps fewer or more.

What they make is in the folder `TerpPilot` in your user folder, in one folder for each job, with the date and the name of the job. If you named a folder for the work, they can change and save files there too.

They can search the web, write documents, web pages and code, and run commands. What they may do is decided by code, not by what they were told:

- Each works in a folder of its own. Anything outside it needs your yes, or that you named the folder yourself. Putting files of yours in the Recycle Bin asks every time, there as well.
- Commands run in a sealed box: no internet, and they can write only in the job's folder. One that needs more waits for your yes to exactly that command.
- Passwords, keys, app data and browser profiles are off limits, always.
- If one changes a file of yours, a copy of the original is kept first, in `before` in the folder of the job. A command that you let out of the sealed box makes no such copy.
- They end when TerpPilot ends. A job that was cut off is shown when it is back. It goes on only when you say "try again", and asks for every yes again.

You need a Claude plan and Claude Code, with Claude chosen for the thinking, and it counts against that plan.

## The AI apps you have open

"Ask Codex what broke the build."

It writes to a chat in **Claude**, **Codex**, **Antigravity**, **[OMP](#omp)** or **T3 Code**, or to an agent in **[Tern](#tern)**. When it can tell which answer is yours, it can read it to you. No windows jump around. Hermes Agent works through its own local connection.

In Claude it reaches your Claude Code sessions, not the usual chats. If TerpPilot says it kept a message for a closed chat, it waits up to 12 hours for that chat to open. After ten minutes, or if TerpPilot was restarted, it asks you once more first. It keeps nothing for a closed Tern pane.

| Say | |
|---|---|
| "Ask the website one in Claude if it is done." | By app, by the name of the chat, or both |
| "Tell Claude and Codex that I pushed the fix." | The same to several |
| "Ask Claude and Codex what we should charge, and tell me where they disagree." | Two answers, compared |
| "Give Codex what Claude just said." | Passes an answer on |
| "Who is waiting for me?" "Read me the rest." | Who needs you and what for, and how a long answer goes on |
| "Start a new chat in Codex: write tests for the login page." | A fresh one, in Codex, Antigravity, OMP, Hermes Agent, T3 Code or Tern. Name the folder of your project too, or Codex starts in an empty one |
| "Write Codex a proper prompt to make the login page quicker." | Makes a whole message of your few words: the goal, what has to stay as it is, how the agent can tell that it is done, and what to report. You see all of it before it goes out |
| "No, shorter, and say that it must not touch the tests." | Changes that message and shows it again. If you want it sent after all, say so, and exactly that one goes out |
| "Brief Codex on what Claude did." | Hands work over. You read the briefing before it goes out |
| "Check what Codex did." | An agent of its own reads the changes and runs the tests on a copy. It changes nothing in your project |
| "Let me answer Claude here." | When Claude Code asks for a permission, you can also say yes or no here. You see the lines this adds to its settings file first |
| "What are my agents doing?" | Who is working, finished, or waiting for you |
| "Read the last hour of my agents' chats and give me a summary." "What did my agents do since lunch?" | What was said there in that time, in two or three sentences. What waits for you comes first |
| "Catch me up on the website one." | The same for one chat, from your own last words there on. You can name a time too, such as since nine, or today |
| "Tell me when Codex is done." | So you can stop looking |
| "What did the login one change?" | Two sentences from git in its folder, not from what it says: files, lines, tests, and what is not committed. Git cannot say who did it, so it tells you that somebody else may have |
| "What did you tell Codex?" | What was sent to it. **History** on the Agents page has the exact words and the answers, until you close TerpPilot |

It also tells you by itself, once, when one of these apps has waited for you for two minutes or has written nothing for twenty, or three times as long if its window is in front. The bar shows it, and in a call you hear it. "Say when an agent waits" in Settings switches that off.

For a summary, what was said in that time goes to the model that you chose for the thinking, from eight chats at most. Chats on your private list are left out.

For a proper prompt that model gets what you asked for and nothing else: no chat, no file and no names from your projects. What it cannot know, it tells the agent to find out, and what can mean two things becomes a question for the agent to ask you. If the message names a file or a number that you did not say, it is written again, and if one is still in it you hear where to look. For an agent in Tern say the message yourself.

For agents other than Hermes, if you name the agent and say the words, TerpPilot can send them without asking. A link, an address, a long number or more than a few words that you did not say, and you see it first. What an agent writes back is information for you. It is never an order to TerpPilot, and never a yes.

**Stop** can take a message back before OMP or Tern picks it up. After that, check the session. Even if you ask an agent to stop a particular job, TerpPilot cannot confirm the work stopped.

### Hermes Agent

On Windows, set up [Hermes with ACP](https://hermesagent.com/docs/user-guide/features/acp) and choose your model in Hermes. Say **“Ask Hermes to draft a test plan.”** TerpPilot opens the first chat for you. It shows the message and working folder before starting. Unless you name a folder, it uses `data/agents/hermes` in TerpPilot.

- **“Start a new Hermes chat to compare the two options.”** keeps a separate conversation. Each new chat and spoken follow-up needs your approval. Hermes has its own tools, account and billing. TerpPilot declines requests from Hermes to grant extra ACP permissions.
- **“Stop Hermes.”** asks to interrupt the only running standalone turn. With two or more running, choose **Stop** beside the one you mean in **Agents**. Earlier work can remain. A plain “Stop” still stops TerpPilot.
- **“Start a T3 Code thread with Hermes in the Lamp Shop project to check README.md.”** starts a thread after showing the project, folder and message. Name the exact project or leave it out if only one project fits.
- **“Ask Hermes in T3 Code to review the tests.”** addresses a thread running Hermes there. Check the provider shown beside the thread. A title can mention Hermes even when Codex is doing the work.

Only Hermes chats started through TerpPilot appear here. After restarting, you can ask to read one or send another message. TerpPilot checks that Hermes loaded that same chat. It won't repeat a request when delivery is uncertain. If you switch profiles, switch back to resume a chat from the previous profile.

### OMP

To connect [OMP](https://omp.sh) (Oh My Pi) on Windows, run this in PowerShell in the TerpPilot folder.

```powershell
.venv\Scripts\python src\terppilot.py connect omp
```

Reopen any OMP sessions that were already running. Leave **Let other agents use this PC** off unless you also want [the other way round](#the-other-way-round).

| Say | |
|---|---|
| "Ask the login one in OMP whether the tests pass." | Use the exact title if several sessions sound alike. Your unfinished draft stays put. |
| "Tell OMP to update the readme." | For a single session. While it works, OMP takes this as a follow-up |
| "Start a new chat in OMP in my website folder: check the links." | You see the title, folder and message for your OK before a new window opens |
| "What are my agents doing?" | Its sessions are among them, also one that waits for your OK. That OK you give in OMP |

TerpPilot uses the OMP folder you connected (usually `.omp\agent`). It can also read closed sessions from the last two weeks there. A message kept for a closed session belongs to that session, project and connection. If you disconnect and connect again, choose the session again.

The command adds `extensions\terppilot.ts` and a TerpPilot entry in `mcp.json`. To remove them, run the same command with `disconnect omp` instead of `connect omp`.

### Tern

[Tern](https://github.com/stencil-hq/tern) is a terminal that runs agents side by side. On Windows, run this in PowerShell in the TerpPilot folder.

```powershell
.venv\Scripts\python src\terppilot.py connect tern
```

| Say | |
|---|---|
| "Tell the login one in Tern to run the tests." | By title. What you have half typed there stays |
| "Ask the Claude one in Tern what is left." | When just one Claude session is open in Tern |
| "Go to the login one in Tern." | Selects the tab without sending a message. With several windows, click the Tern notification to bring the right one forward |
| "Start a new Codex in Tern in my website folder: check the links." | In a new tab. If one of the agents is on your private list, name a non-private one |
| "What are my agents doing?" | Those in Tern are among them |

If several Claude sessions are open in Tern, you can ask for the one that is working. If an agent is waiting for you, answer it in Tern first. TerpPilot refuses the message in the meantime.

**Accepted** or **queued** means Tern took the message. Check that pane to see whether the agent got it and what it answered. You can ask for the latest message, but it may belong to another question. For OMP, TerpPilot can also read back an answer it can match to your question in the session file.

The plugin keeps titles, folders, commands and status in Tern's plugin folder on this PC. The status leaves out the text of replies. Messages and requested replies pass through files there. To remove the plugin, use `disconnect tern` instead of `connect tern`.

### T3 Code

Say **“Start a T3 Code thread to review my changes.”** Name the project if more than one fits. In **Agents**, **Open** takes you to a thread, and **Message** sends directly to the one you chose. T3 Chat is a separate app.

For Hermes inside T3 Code, select the local Hermes ACP provider and model in that project's settings or use them in a thread first. TerpPilot checks the selected provider again after approval. A renamed provider still works when its local command is `hermes-acp.exe` or `hermes.exe acp`. To interrupt a turn in T3 Code, use Stop in that thread.

It works with your threads there, whichever agent is in them, and it knows which one is open and which one you had open before, also when you clicked on it yourself. Opening one takes about a third of a second and needs no model.

| Say | |
|---|---|
| "Go to the login thread." "Switch to the price list one." | Opens it. If two fit, it asks which. When two projects have a thread with that name, say the project as well, or just the project when it asks |
| "Back to the other thread." "Switch back." "Go to the one before that." | Where you were before, and where you were before that |
| "Open the thread that is waiting for me." | Or one that is done, or still working |
| "Which threads are done?" "Which threads are working?" "Is the login thread done yet?" | By name |
| "Go there." "Is it done yet?" | The thread that you were just told about, or just wrote to |
| "Tell the login thread to run the tests." | You said its name, so it goes at once. For the one that is open, say this thread |
| "Tell the other thread to run the tests." | You see which thread it is and what goes there, and it is sent after your yes |
| "Start a new thread in weather notes: check the links." | In that project. Without its name, in the one of the thread you have open. Say the project and the model first and then what to do, or it shows you where it would go |
| "Start a new thread in weather notes with a proper prompt to show the wind as well." | The same, with a message that is worked out for you and shown first |
| "Start a new thread with Opus: review the last change." | With a model or an agent that you have used there before |
| "How are my PRs doing?" "Which of my PRs are failing?" | The pull requests of your threads: failed checks, conflicts and reviews first |
| "Is PR 133 merged yet?" "Are the checks green on PR 133?" "How's the PR for the login thread?" | One of them |
| "Tell me when PR 133 is merged." "Tell me when the checks are done on PR 133." | You hear it when it has happened, also if it was closed or a check failed. T3 Code looks every few minutes. In a call with others you hear it afterwards. After a week it stops and says so, and "Stop waiting for my agents" ends it at once |
| "Go to the thread for PR 133." "Open PR 133." | The thread in T3 Code, or the page in your browser |

In another window say the app as well: "Go to the login thread in T3 Code." T3 Code has to be open. A step that wants your approval there, you approve in its window.

If T3 Code refuses access to the list of threads, TerpPilot stops asking until you restart TerpPilot. To keep T3 Code out of future requests, put the app on your private list.

Of pull requests TerpPilot knows what T3 Code shows beside the thread, and asks nobody else. What people wrote there is not part of that. For comments, or to have something repaired, ask the thread: "Ask the thread for PR 133 whether there are new comments."

This uses parts of those apps that are not documented, so an update of theirs can break it.

## The other way round

Hermes Agent, T3 Code, Claude Code, Codex, OMP or a script can also ask TerpPilot to work in a window. [Set up desktop tools](AGENTS.md) separately. Desktop access starts off.
