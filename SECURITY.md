# Security

TerpPilot clicks and types on your PC, so a hole in it matters. If you find one, please report it privately: on GitHub, **Security**, then **Report a vulnerability**. Not in a public issue.

Worth reporting: anything that gets a risky step done without the user's yes, a page or window that can give TerpPilot orders, another program getting in while "Let other agents use this PC" is off, a phone that gets in without being paired or that can say yes, or anything that leaks what is on the screen or in `data/`.

Known limits: a program that already runs under your Windows account can do most of what TerpPilot can. [docs/AGENTS.md](docs/AGENTS.md) says what the key for other agents does and does not protect from, and [docs/PHONE.md](docs/PHONE.md) says the same of a paired phone.

Only the newest release gets fixes. Setup, `update.cmd` and "update yourself" compare its ZIP with the checksum that was published beside it. That finds a damaged or swapped download, but it could not find a release made by somebody who got into the project's own GitHub account. A copy made with git gets its updates through git, without that ZIP. The owner's release command also compares each file in the published ZIP with the commit, before `main` moves up to it.

## Downloaded it somewhere else?

Only [github.com/OnlyTerp/TerpPilot](https://github.com/OnlyTerp/TerpPilot) and its [releases](https://github.com/OnlyTerp/TerpPilot/releases) are official. Windows downloads are called `TerpPilot-<version>.zip`, Mac ones `TerpPilot-Mac-<version>.dmg`; one early Mac preview was `TerpPilot-Mac-Onboarding-Preview.dmg`. We never offer a `.7z` or an `.exe`. Linux has no download of its own: it is installed from the source here. A copy of the project under another account is not checked by us, whatever its page says.

**You only downloaded it?** Delete it, and do not open it.

**You ran it on Windows?** We cannot tell you what it did, so treat the PC as unsafe until you have done this. At work, tell whoever manages the PC first.

1. Take the PC off the internet.
2. Open **Windows Security**, **Virus & threat protection**, **Manage settings**. Switch **Real-time protection** on if it is off. Under **Exclusions**, remove what you did not add yourself.
3. Under **Scan options**, run the **Microsoft Defender Antivirus (offline scan)**. It restarts the PC.
4. From another device, change the passwords you used on that PC, your email first, and sign out its other sessions.
5. A clean scan is no proof. If the program ran as administrator, protection had been switched off, or you are not sure, back up your documents and [reset Windows](https://support.microsoft.com/windows/reset-your-pc-0ef73740-b927-549b-b7c9-e6f2b48d275e).

**You ran it on a Mac?** Quit and delete it, take it out of the lists under **System Settings**, **Privacy & Security**, and change your passwords from another device.

**Found a copy that pretends to be us?** Use **Report repository** on its GitHub page, and [tell us](https://github.com/OnlyTerp/TerpPilot/issues). Name the account, but please do not link the download.
