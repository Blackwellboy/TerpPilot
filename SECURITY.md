# Security

TerpPilot clicks and types on your PC, so a hole in it matters. If you find one, please report it privately: on GitHub, **Security**, then **Report a vulnerability**. Not in a public issue.

Worth reporting: anything that gets a risky step done without the user's yes, a page or window that can give TerpPilot orders, another program getting in while "Let other agents use this PC" is off, a phone that gets in without being paired or that can say yes, or anything that leaks what is on the screen or in `data/`.

Known limits: a program that already runs under your Windows account can do most of what TerpPilot can. [docs/AGENTS.md](docs/AGENTS.md) says what the key for other agents does and does not protect from, and [docs/PHONE.md](docs/PHONE.md) says the same of a paired phone.

Only the newest release gets fixes. Setup, `update.cmd` and "update yourself" compare its ZIP with the checksum that was published beside it. That finds a damaged or swapped download, but it could not find a release made by somebody who got into the project's own GitHub account. A copy made with git gets its updates through git, without that ZIP. The owner's release command also compares each file in the published ZIP with the commit, before `main` moves up to it.
