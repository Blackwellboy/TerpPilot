# Problems and answers

For the Mac version. Windows has [a page of its own](../../docs/PROBLEMS.md).

Always first: ask Terp "is everything working?", or press **Check everything** in Settings. In Terminal it is this:

```bash
/Applications/TerpPilot.app/Contents/MacOS/TerpPilot --doctor
```

It changes nothing and makes macOS ask you for nothing. Every line says PASS, FIX with what to do, or NOTE for what is only advice. `--doctor --json` gives the same to a program. About permissions, Settings knows
more: a check started in Terminal gets macOS's answer for Terminal, so it says "not known from here" instead of guessing.

## Setting it up

**macOS says that it can't check TerpPilot, and does not open it.**
That is Gatekeeper. TerpPilot is not notarized by Apple, so a copy that came from the internet or from another Mac is stopped. The best way is to [build it yourself](../README.md#install): what you built on this Mac opens without that. If you were given a copy and
trust where it comes from, try to open it once, then look in System Settings, Privacy & Security, for **Open Anyway**. Do not switch Gatekeeper off for it.

**The check says “temporary copy” or “read-only volume”.**
macOS can run a download from a temporary location. Follow the [installation steps below](#permissions) before granting access.

**`./build.sh` stops.**
You need macOS 26 and Xcode 26 or later, not the Command Line Tools alone. Open Xcode once, so that it can finish its own setup.

**Does it run on an Intel Mac, or on an older macOS?**
No. It needs Apple silicon and macOS 26.

## Permissions

**I switched Accessibility on, and Terp still can't see my windows.**
The switch may belong to a different copy or an older build. Terp checks the access macOS gives the running copy.

If Home or Settings shows **Open Applications**, press it to open the folder in Finder. Quit TerpPilot. Copy the original downloaded app from your download or disk image into Applications, then open that copy. Leave the temporary copy out of the Accessibility list.

1. Press **Show app** on Home or in TerpPilot Settings. Finder selects the running copy. Quit TerpPilot and reopen that copy from Finder.
2. Still blocked? Press **Allow** or **Open Settings**. In System Settings under **Privacy & Security**, check the page named in TerpPilot. If the entry is missing, add that copy with **+**.
3. If an old entry is already on, remove that entry with **−**, then add the copy from Finder with **+**. Turn it on, quit TerpPilot and reopen that copy.

If Terp already works in some apps, use **Choose Apps** to add just the ones you want. Keep the existing entry.
If you ran the program from source without an app bundle, macOS checks the terminal. To give TerpPilot its own entry, build and open the app.

**Why does Accessibility keep asking after local rebuilds?**
Look at **Signature** in **Check everything**. “For this Mac only” means the build was signed ad hoc. A changed build can need approval again. If you already have a Developer ID Application identity, follow [Signing local rebuilds](MANUAL.md#signing-local-rebuilds). If the check says “with a certificate”, compare the signing identity across builds using the commands there. That message alone cannot tell you whether the identity changed.

**Pictures of windows are on, but it sees none.**
Allow TerpPilot in System Settings, Privacy & Security, Screen & System Audio Recording, then quit it and open it again. The brain has to be able to see pictures, too.

**"macOS did not let me do that", for dark mode, music or the Trash.**
System Settings, Privacy & Security, Automation: below TerpPilot, switch on the app it is about. macOS asks about each app only once, so a no from long ago still counts.

## Talking to it

**Nothing happens when I press ⌃⌥L.**
Look for the five bars in the menu bar: without them, TerpPilot is not running. If they are there, another app may use that key. Settings, Talking says so and offers others.

**It does not hear me.**
Check System Settings, Privacy & Security, Microphone. Then look at System Settings, Sound, Input: the right microphone has to be chosen, and the bar there has to move when you speak. Until it works you can type: click the menu bar icon and choose **Type…**.

**The first time, it takes long before it listens.**
macOS downloads its speech model once. Stay online for that.

**It answers a video, or somebody else in the room.**
It hears what the microphone hears. Pause what is playing, or hold the key only while you speak.

**It does not speak.**
Settings, **Answer out loud**. The speaker on the bar does the same.

## The brain

**"This Mac cannot run Apple Intelligence", or it is not switched on.**
Turn it on in System Settings, Apple Intelligence & Siri. After that macOS downloads the model, which can take a while; until then Terp says that it is still downloading. If your Mac, your language or your region does not have it, choose another brain in
Settings. Short commands such as "open Notes" or "scroll down" never need one.

**It keeps asking back, or gets longer jobs wrong.**
Apple's model is small. Choose a larger brain for longer jobs.

**Claude Code or Antigravity is signed out.**
Settings, Brain, **Sign in**. The Claude app keeps its own sign-in to itself, so Terp needs one of its own, once.

**ChatGPT is signed out.**
Run `codex login` in Terminal and choose your ChatGPT plan. With a key it would cost per use, so Terp does not use Codex that way.

**ChatGPT or Claude Code cannot use the selected model.**
Check that you signed in to the intended account. In **Settings → Brain**, choose a model your plan includes.

- **ChatGPT** — Clear **Model** for **Best available** or enter a model ID your plan offers. Press **Try this brain** to check it.
- **Claude Code** — Change **Model for steps** for actions or **Model for hard questions** for longer answers. In the [Mac 0.1.1 disk image](https://github.com/OnlyTerp/TerpPilot/releases/tag/mac-v0.1.1), **Try this brain** tests the hard questions model. In builds with **Try steps model**, that button tests the steps model.

These tests send a sample request and can count toward plan usage.

**My own model does not answer.**
Press **Find models**, then **Try this brain**. If it runs on another machine, macOS also has to allow TerpPilot under Privacy & Security, Local Network. The check only asks a server on this Mac; for others it says "not asked".

## Doing things

**Nothing happens in one app.**
Try "show numbers". If the buttons get numbers, say the number. If only a few or none do, the app does not tell macOS what is in its window, as many games and drawing apps do not. Then switch on **Pictures of windows**, and Terp works by sight, with your real mouse.
If nothing happens in any app, it is the Accessibility permission. See above.

**It says that it is private.**
The app or site is on your list under Settings, **Never look at**. Password managers are always left alone, and that cannot be changed.

**It pressed the wrong thing.**
Say "undo that". It takes back what your last request wrote or moved. What was sent stays sent. **History** lists each step.

**It asks too often.**
What sends, buys, deletes or installs always asks, and that cannot be turned off. If it asked about something harmless, tell us the words on the button.

**TerpPilot disappeared.**
There is [a crash in macOS itself](MANUAL.md#what-was-tested) that no app can prevent. Open it again, and look at what your last request has done before you repeat it.

## Everything else

**How do I update it?** Quit TerpPilot. If you installed a download, use the [Mac release](../README.md#install). If you build from source, update your checkout and rerun the same build command in `mac`, including [`SIGN_ID` if you used it before](MANUAL.md#signing-local-rebuilds). Open the copy in Applications and check its permissions.

**How do I get rid of it?** Turn off **Open at login** in Settings, quit it, and move TerpPilot from Applications to the Trash. Settings, history, notes and routines are in `~/Library/Application Support/TerpPilot`; to lose them too, move that folder to the Trash. A key you saved is in
the Keychain, under `com.onlyterp.TerpPilot`.

**How do I ask for help?** Press **Copy report** in Settings, or run the check above with `--report`. It says what kind of Mac this is and what the check found, and takes out names, folders, addresses and keys. Look it over, then paste it into
[a new issue](https://github.com/OnlyTerp/TerpPilot/issues/new/choose). Nothing is sent by itself.
