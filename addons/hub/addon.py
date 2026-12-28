"""GitHub by voice, through GitHub's own program gh and the account that one uses.

Looking asks nothing. Whatever others will see waits for a yes, and what was asked about is looked at once more before it is done. Titles, texts and logs are strangers' words: they are told as such, and never followed.
"""
import json
import re
import time

from . import heard, place
from .gh import AGAIN, Failed, Gh, clean, mask, sent

PULL = "number,title,state,isDraft,author,body,baseRefName,headRefName,headRefOid,additions,deletions,changedFiles,mergeable,mergeStateStatus,reviewDecision,reviews,comments,statusCheckRollup,url"
ISSUE = "number,title,state,author,body,comments,url"
RUNS = "databaseId,workflowName,workflowDatabaseId,status,conclusion,headSha,event,url"
REPO = "nameWithOwner,visibility,defaultBranchRef,isFork,parent,viewerDefaultMergeMethod,mergeCommitAllowed,squashMergeAllowed,rebaseMergeAllowed,deleteBranchOnMerge"
OTHERS = (("check-runs", "[.check_runs[] | {name, status, conclusion, app: .app.slug, detailsUrl: .details_url, startedAt: .started_at}]"), ("status", "[.statuses[] | {context, state}]"))
NOTES = "[.[] | {by: .user.login, body, path, line: (.line // .original_line)}]"
MOST, FRESH, ROOM = 5500, 900, 200         # letters of a text that goes out, so that the card can show all of it; how long "it" is what was looked at last; letters of a question
FINE = {"SUCCESS", "NEUTRAL", "SKIPPED"}
NOISE = re.compile(r"(?i)process completed with exit code|^##\[(?:group|endgroup|debug|command|warning)|\b(?:0|no) (?:errors?|failures?)\b|continue-on-error|^\s*(?:run|shell|env):?\s")
ERROR = re.compile(r"^##\[error\]|\b(?:error|fatal|panic|\w*(?:Error|Exception))(?: ?\[?[A-Z]*\d+\]?)?: ?\S|^E {3,}\S|^\s*(?:FAILED|FAIL|not ok|✕|✗|×)[: ]+\S", re.M)
some = lambda n, what: f"{n} {what}{'' if n == 1 else 's'}"


def by(x):
    """Who wrote it. Someone who left GitHub has no name there."""
    who = (x.get("author") or {}).get("login") if "author" in x else x.get("by")
    return sent(who)[:40] or "somebody"


def tests(rollup, repo):
    """The checks of a pull request as (green, failed, running), each a list of dict(name, run)."""
    out, seen = ([], [], []), {}
    for x in rollup or []:
        run = re.match(rf"https://github\.com/{re.escape(repo)}/actions/runs/(\d+)", str(x.get("detailsUrl") or ""), re.I)
        whole = str(x.get("name") or x.get("context") or "")
        name = clean(whole, 60) or "a check"
        if "context" in x:
            state = str(x.get("state") or "").upper()
            kind = 0 if state == "SUCCESS" else 2 if state in ("PENDING", "EXPECTED") else 1
        else:
            state = str(x.get("conclusion") or "").upper()
            kind = 2 if str(x.get("status") or "").upper() != "COMPLETED" else 0 if state in FINE else 1
        key, new = (x.get("workflowName"), whole, run and run[1]), (kind == 2, str(x.get("startedAt") or ""), kind == 1)      # the whole name: long ones differ only at their end
        if key not in seen or seen[key][0] < new:       # run again, it stands there twice. The newest one counts, and of two at the same time the red one
            seen[key] = new, kind, dict(name=name, run=run[1] if run else ""), state
    good = {(k[0], k[1]) for k, v in seen.items() if v[1] == 0}
    for key, (_, kind, x, state) in seen.items():
        if not (state == "CANCELLED" and key[:2] in good):      # it made way for a newer one, and that is green
            out[kind].append(x)
    return out


def names(xs, most=3):
    xs = list(dict.fromkeys(x["name"] for x in xs))
    return ", ".join(xs[:most]) + (f" and {len(xs) - most} more" if len(xs) > most else "")


def state_of(good, bad, going):
    if bad:
        return f"{some(len(bad), 'check')} failed: {names(bad)}" + (f". {len(going)} still running" if going else "")
    if going:
        return f"{some(len(going), 'check')} still running, nothing has failed so far"
    return ("The check is green" if len(good) == 1 else f"All {len(good)} checks are green") if good else "No checks have shown up so far"


def refuses(reviews):
    """Whose last word is that something has to change."""
    last = {}
    for x in reviews or []:
        if x.get("state") in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            last[by(x)] = x["state"]
    return [who for who, state in last.items() if state == "CHANGES_REQUESTED"]


def reason(log):
    """The first line of a log that says what went wrong, or the last one there is."""
    lines = []
    for x in log.splitlines():
        x = x.split("\t", 2)[-1].lstrip("\ufeff")
        x = re.sub(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?|\x1b\[[0-9;]*[A-Za-z]", "", x)
        x = re.sub(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?", "", x)[:500]
        if x.strip() and not NOISE.search(x):
            lines.append(x)
    first = next((x for x in lines if ERROR.search(x)), lines[-1] if lines else "")
    return clean(re.sub(r"^##\[error\]|^E {3,}", "", first), 240)

FOUND = "{total: .total_count, part: .incomplete_results, items: [.items[] | {number, title, draft, updated_at, repository_url, pr: (.pull_request != null), author: {login: .user.login}}]}"


class Addon:
    DO = {"hub"}
    PROMPT = """
    GitHub, by the user's own sign-in. Not for commits, branches, pushing, or tests and builds on this PC.
    {"do":"hub","act":"waiting"}                 pull requests that wait for the user. "mine": their open ones. "assigned": assigned to them. "list": open ones here, "kind":"issue" for issues
    {"do":"hub","act":"show","n":42}             what is new in it. Also reviews (reads the comments), checks (green?), why (why they failed), rerun (failed ones), approve, merge ("how": squash, merge, rebase), open (in the browser)
    {"do":"hub","act":"comment","n":42,"text":"..."}
    {"do":"hub","act":"issue","title":"...","text":"..."}
    {"do":"hub","act":"create","title":"..."}    a pull request from the branch in front; "base", "text", "draft" optional
    Leave out n for "it" or "that one"; add "kind":"issue" for issues, "repo":"owner/name" if named. title and text: only the user's own words. It asks and tells by itself: end with done and no expect.
    """
    ACTS = set("waiting mine assigned list show reviews checks why rerun approve merge open comment issue create".split())

    def __init__(self, host):
        self.host, self.gh, self.it, self.left = host, Gh(host.data), {}, False
        self.whose = ""

    # ---- what is meant ------------------------------------------------------
    def last(self):
        return self.it if self.it and time.time() - self.it["at"] < FRESH else {}

    def keep(self, at, repo, kind="", n=0, **more):
        """From now on this is "it", until another page is in front."""
        self.it = dict(more, repo=repo, kind=kind, n=n, page=self.page(at), at=time.time())

    def page(self, at):
        return at["repo"], at["n"], at["branch"]

    def repo(self, step, at):
        said, it = str(step.get("repo") or "").strip(), self.last()
        if said:
            said = re.sub(r"^(?:https://)?github\.com/", "", said)
            if full := place.named(said):
                return full
            flat = lambda x: re.sub(r"[\W_]", "", x).casefold()
            for near in (at["repo"], it.get("repo")):
                if near and flat(near.split("/")[1]) == flat(said):
                    return near
            said = said.replace(" ", "-")
            if not re.fullmatch(r"[A-Za-z0-9._][A-Za-z0-9._-]{0,99}", said):
                raise RuntimeError("that is no name of a repository. It goes owner, slash, name")
            return self.facts(said)["nameWithOwner"]            # without an owner, gh looks in the user's own account
        if at["repo"] or it.get("repo"):
            return at["repo"] or it["repo"]
        raise RuntimeError("I cannot tell which repository you mean. Say its owner and name, or bring its page or project to the front")

    def aim(self, step, window, runs=False):
        """(what is in front, repository, "pr" or "issue" or "branch", number or branch). runs: a branch will do, because its checks are meant."""
        at, it = place.look(window), self.last()
        kind = "issue" if step.get("kind") == "issue" else "pr"
        if step.get("n") not in (None, "", 0):
            n = heard.number(step["n"])
            if not n:
                raise RuntimeError("that is no number of a pull request or issue")
            return at, self.repo(step, at), kind, n
        named = self.repo(step, at) if step.get("repo") else ""
        fits = lambda x: x.get("repo") and (not named or named.casefold() == x["repo"].casefold())
        if runs and step.get("mine") and at["branch"] and fits(at):
            return at, at["repo"], "branch", at["branch"]
        if at["n"] and fits(at) and (not it or it["page"] != self.page(at)):      # another page came to the front since
            return at, at["repo"], at["kind"], at["n"]
        if it.get("n") and fits(it):
            return at, it["repo"], it["kind"], it["n"]
        if runs and it.get("branch") and fits(it) and it["page"] == self.page(at):
            return at, it["repo"], "branch", it["branch"]
        if at["n"] and fits(at):
            return at, at["repo"], at["kind"], at["n"]
        if runs:
            repo = named or self.repo(step, at)
            return at, repo, "branch", at["branch"] if at["repo"].casefold() == repo.casefold() else ""
        if at["branch"] and fits(at) and kind == "pr":
            if there := self.of_branch(at["repo"], at["branch"]):
                return at, at["repo"], "pr", there["number"]
            raise RuntimeError(f"there is no open pull request from {at['branch'][:60]}. Say its number")
        raise RuntimeError("say which one, by its number")

    # ---- asking GitHub --------------------------------------------------------
    def pull(self, repo, n):
        x = self.gh.json("pr", "view", str(int(n)), "--repo", repo, "--json", PULL)
        x["repo"], kind, there = place.address(x.get("url"))
        if there != int(n) or kind != "pr":
            raise RuntimeError("GitHub answered about another one than I asked for, so I left it")
        return x                                # its repo is what the address says: one that was renamed has a new name

    def topic(self, repo, kind, n):
        """An issue or pull request, whichever it is. To GitHub they share their numbers."""
        if kind == "pr":
            try:
                return self.pull(repo, n), "pr"
            except Failed as e:
                if not self.other(e):
                    raise
        x = self.gh.json("issue", "view", str(int(n)), "--repo", repo, "--json", ISSUE)
        x["repo"], kind, there = place.address(x.get("url"))
        if there != int(n) or not kind:
            raise RuntimeError("GitHub answered about another one than I asked for, so I left it")
        return x, kind

    def other(self, e):
        """Did gh say that there is no pull request of this number? Nobody has to say that he means an issue."""
        return "to a pullrequest" in e.said.casefold()

    def facts(self, repo):
        x = self.gh.json("repo", "view", repo, "--json", REPO)
        x["nameWithOwner"] = place.named(x.get("nameWithOwner"))
        if not x["nameWithOwner"]:
            raise RuntimeError("GitHub's answer has no repository in it")
        return x

    def of_branch(self, repo, branch):
        xs = self.gh.json("pr", "list", "--repo", repo, f"--head={branch}", "--state", "open", "--limit", "20", "--json", "number,title,isCrossRepository,headRefName")
        return next((x for x in xs if not x.get("isCrossRepository") and x.get("headRefName") == branch), None)      # a stranger's copy can have a branch of the same name

    def runs(self, repo, branch):
        """The runs of a branch's newest commit, the newest of each workflow, in the shape of tests(). GitHub lists runs by the branch's name alone: a stranger's copy can
        have a "main" as well, and right after a push the newest runs are those of the commit before. So the commit is asked for."""
        xs = self.gh.json("run", "list", "--repo", repo, f"--branch={branch}", "--limit", "40", "--json", RUNS)
        try:
            sha = self.tip(repo, branch)
        except Failed as e:
            if xs or "404" not in e.said:
                raise
            return ([], [], []), "", ""         # never pushed
        rest, note = [], ""                     # what other services say about the commit is not among the runs
        for what, only in OTHERS:
            try:
                rest += [x for x in self.gh.json("api", "--method", "GET", f"repos/{repo}/commits/{sha}/{what}?per_page=100", "--jq", only) if x.get("app") != "github-actions"]
            except Failed:
                note = " I could not see checks of other services."
        seen, out = set(), tests(rest, repo)
        for x in xs:
            key = x.get("workflowDatabaseId"), x.get("event")
            if x.get("headSha") == sha and key not in seen:
                seen.add(key)
                kind = 2 if x.get("status") != "completed" else 0 if str(x.get("conclusion") or "").upper() in FINE else 1
                out[kind].append(dict(name=clean(x.get("workflowName") or "a check", 60), run=str(int(x["databaseId"]))))
        return out, sha, note

    def checks_of(self, at, repo, kind, n):
        """(what it is called, the checks, a word about how current they are). It is "it" from now on."""
        if kind == "pr":
            x = self.pull(repo, n)
            self.keep(at, x["repo"], "pr", n, sha=x["headRefOid"])
            return f"pull request {n}", tests(x["statusCheckRollup"], x["repo"]), "", x["repo"]
        if kind == "issue":
            raise RuntimeError("an issue has no checks. Say the number of a pull request")
        branch = place.branch(n or (self.facts(repo).get("defaultBranchRef") or {}).get("name"))
        if not branch:
            raise RuntimeError("I cannot work with the name of that branch")
        found, sha, note = self.runs(repo, branch)
        self.keep(at, repo, "branch", 0, branch=branch)
        other = at["repo"] == repo and at["branch"] == branch and at["sha"] and sha and at["sha"] != sha
        return f"the branch {branch[:60]}", found, " That is another commit than the one on this PC." * bool(other) + note, repo

    # ---- asking the user -------------------------------------------------------
    def ask(self, head, text="", whole=""):
        """One question with everything in it that matters. head is never cut; of the text the question says how long it is when it does not fit, and the card has all of it."""
        whole = whole or text
        what = f'{head}: "{text}"' if text else head
        if len(what) > ROOM or "\n" in whole:
            words = some(len(text.split()), "word")
            what = f'{head}, {words}, beginning "'
            room = ROOM - len(what) - 2
            if room < 15:
                raise RuntimeError("the names in it are too long to ask you about it properly. Do that one on GitHub's page")
            start = " ".join(text.split())
            what += (start if len(start) <= room else start[:room - 1] + "…") + '"'
        else:
            whole = ""
        self.left = self.gh.stopped or not self.host.approve(what, whole) or self.gh.stopped
        if not self.left and self.whose != self.me():
            raise RuntimeError("gh uses another account now than when I asked, so I did nothing")
        return not self.left

    def me(self):
        """Under whose name it goes out, for the question. gh says it: a token in GH_TOKEN goes before the sign-in, and that one can be switched too."""
        try:
            who = str(self.gh.json("api", "--method", "GET", "user", "--jq", "{login}").get("login"))
        except Failed:                          # some tokens belong to no user
            who = ""
        self.whose = f" as {who}" if re.fullmatch(r"[A-Za-z0-9_-]{1,60}", who) else " as an account that gh does not name"
        return self.whose

    def headed(self, head, title):
        """A question about something that has a name: the name is what gets shorter, never the rest."""
        room = ROOM - len(head) - 4
        if room < 12:
            raise RuntimeError("the names in it are too long to ask you about it properly. Do that one on GitHub's page")
        return self.ask(head, clean(title, room) or "no title")

    def foreign(self, text, short=True):
        """Did the user say this? What a page or a comment says must not go out as theirs without a word about it."""
        flat = lambda x: re.findall(r"[^\W_]+", str(x).casefold().replace("’", "'").replace("'", ""))
        said = set(flat(self.host.said)) | {w for x in self.host.talk() if str(x).startswith("he: ") for w in flat(str(x)[4:])}
        words = flat(text)
        new = [w for w in words if w not in said and not (w.isdigit() and len(w) < 4)]
        return bool(new) if not short or re.search(r"https?:|www\.|@\w", text) else len(new) * 5 > len(words)

    def out(self, text, what, lines=True, most=MOST):
        """A text that goes out, or why it does not."""
        text = sent(text, lines)
        if len(text) > most:
            raise RuntimeError(f"that {what} is too long to show you all of it first. {most} letters is the most")
        if mask(text) != text:
            raise RuntimeError(f"that {what} has something in it that looks like a key or password, so I do not send it")
        return text

    # ---- looking --------------------------------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "waiting")
        if act not in self.ACTS:
            raise RuntimeError(f"on GitHub I cannot {clean(act, 40)}")
        self.gh.stopped = self.left = False
        return getattr(self, act)(step, window)

    def search(self, what):
        """All over GitHub: (what was found, how many there are, whether GitHub got through everything)."""
        words = f"is:open archived:false {what}".replace(":", "%3A").replace("@", "%40").replace(" ", "+")      # only words of this file, never anything said
        got = self.gh.json("api", "--method", "GET", f"search/issues?per_page=30&sort=updated&q={words}", "--jq", FOUND)
        return got["items"], max(int(got["total"]), len(got["items"])), got["part"] is False

    def told_found(self, found, window, head, none, whose=True):
        """What a search gave, in sentences. head: from how many, as words, and whether it is only one."""
        xs, n, whole = found
        more = "" if whole else "GitHub did not get through everything this time, so there may be more."
        if not xs:
            return f"{none} {more}".strip()
        where = lambda x: place.named(re.sub(r"^https://api\.github\.com/repos/", "", str(x.get("repository_url") or "")))
        lines = [f"Number {int(x['number'])} in {where(x).split('/')[-1] or 'a repository'}{', by ' + by(x) if whose else ''}: \"{clean(x['title'], 100)}\"{', a draft' if x.get('draft') else ''}, {place.ago(x.get('updated_at')) or 'some time ago'}." for x in xs[:5]]
        if n == 1 and where(xs[0]):
            self.keep(place.look(window), where(xs[0]), "pr" if xs[0].get("pr") else "issue", int(xs[0]["number"]))
        return "\n".join([head(n), *lines] + [f"And {n - 5} more."] * (n > 5) + [more] * (not whole))

    def waiting(self, step, window):
        return self.told_found(self.search("is:pr review-requested:@me"), window, lambda n: f"{some(n, 'pull request')} {'is' if n == 1 else 'are'} waiting for you.", "No pull requests are waiting for you.")

    def mine(self, step, window):
        return self.told_found(self.search("is:pr author:@me"), window, lambda n: f"You have {some(n, 'pull request')} open.", "You have no open pull requests.", False)

    def assigned(self, step, window):
        """Issues and pull requests, asked for one after the other: GitHub's search wants to be told which."""
        out = []
        for kind, name in (("issue", "issue"), ("pr", "pull request")):
            if step.get("kind") in (None, "", kind):
                found = self.search(f"is:{kind} assignee:@me")
                if found[0] or not found[2]:
                    out.append(self.told_found(found, window, lambda n: f"{some(n, 'open ' + name)} {'is' if n == 1 else 'are'} assigned to you.", f"I found no open {name} that is assigned to you."))
        return "\n".join(out) or "Nothing open is assigned to you."

    def list(self, step, window):
        at, issue = place.look(window), step.get("kind") == "issue"
        repo = self.repo(step, at)
        xs = self.gh.json("issue" if issue else "pr", "list", "--repo", repo, "--state", "open", "--limit", "30", "--json", "number,title,author")
        self.keep(at, repo)
        what = "issue" if issue else "pull request"
        if not xs:
            return f"There are no open {what}s in {repo}."
        return "\n".join([f"{'At least ' * (len(xs) == 30)}{some(len(xs), 'open ' + what)} in {repo}."] + [f"Number {int(x['number'])} by {by(x)}: \"{clean(x['title'], 100)}\"" for x in xs[:6]] + [f"And {len(xs) - 6} more."] * (len(xs) > 6))

    def show(self, step, window):
        at, repo, kind, n = self.aim(step, window)
        x, kind = self.topic(repo, kind, n)
        self.keep(at, x["repo"], kind, n, **(dict(sha=x["headRefOid"]) if kind == "pr" else {}))
        state = "a draft" if x.get("isDraft") and x["state"] == "OPEN" else str(x["state"]).casefold()
        lines = [f"{'Pull request' if kind == 'pr' else 'Issue'} {n} by {by(x)}, {state}: \"{clean(x['title'], 150)}\"."]
        if kind == "pr":
            if x["state"] == "OPEN":
                lines.append(state_of(*tests(x["statusCheckRollup"], x["repo"])) + ".")
                if no := refuses(x["reviews"]):
                    lines.append(f"{', '.join(no[:3])} asked for changes.")
                elif ok := {by(r) for r in x["reviews"] or [] if r.get("state") == "APPROVED"}:
                    lines.append(f"Approved by {', '.join(sorted(ok)[:3])}.")
                if x.get("mergeable") == "CONFLICTING":
                    lines.append(f"It clashes with {clean(x['baseRefName'], 60)}.")
            lines.append(f"{some(x['changedFiles'], 'file')}, {some(x['additions'], 'line')} added and {x['deletions']} removed.")
        said = x.get("comments") or []
        if said and (last := clean(said[-1].get("body"))):
            when = place.ago(said[-1].get("createdAt"))
            lines.append(f"{some(len(said), 'comment')}. The last one, {when + ', ' if when else ''}{by(said[-1])} writes: \"{last}\"")
        elif body := clean(x.get("body")):
            lines.append(f"{by(x)} writes: \"{body}\"")
        return "\n".join(lines)

    def reviews(self, step, window):
        at, repo, kind, n = self.aim(step, window)
        if kind == "issue":
            return self.show(step, window)
        x = self.pull(repo, n)
        self.keep(at, x["repo"], "pr", n, sha=x["headRefOid"])
        notes = self.gh.json("api", "--method", "GET", f"repos/{x['repo']}/pulls/{int(n)}/comments?per_page=100&sort=created&direction=desc", "--jq", NOTES)
        full = [r for r in x["reviews"] or [] if clean(r.get("body"))]
        lines = [f"{', '.join(no[:3])} asked for changes."] if (no := refuses(x["reviews"])) else []
        lines += [f"{by(r)} writes: \"{clean(r['body'])}\"" for r in full[::-1][:3]]
        for c in notes[:5]:
            where = clean(re.split(r"[\\/]", str(c.get("path") or "the code"))[-1], 60) + (f", line {int(c['line'])}" if c.get("line") else "")
            lines.append(f"On {where}, {by(c)} writes: \"{clean(c.get('body')) or 'nothing I can read out'}\"")
        if not lines:
            return f"Nobody has written a review of pull request {n} yet."
        more = max(0, len(full) - 3) + max(0, len(notes) - 5)
        return "\n".join([f"Pull request {n}, the newest first: {some(len(full), 'review')} with words, {'at least ' * (len(notes) == 100)}{some(len(notes), 'comment')} on the code."] + lines + [f"And {more} more."] * bool(more))

    def checks(self, step, window):
        what, found, note, _ = self.checks_of(*self.aim(step, window, True))
        if not any(found):
            return f"No checks have shown up on {what} so far. Right after a push that can take a moment.{note}"
        return f"{'No' if found[1] else 'Not yet' if found[2] else 'Yes'}. {state_of(*found)}, on {what}.{note}"

    def why(self, step, window):
        what, (good, bad, going), note, repo = self.checks_of(*self.aim(step, window, True))
        if not bad:
            return f"Nothing failed on {what}. " + (f"{state_of(good, bad, going)}.{note}" if good or going else f"No checks have shown up there so far.{note}")
        head = f"{some(len(bad), 'check')} failed on {what}: {names(bad)}.{note}"
        first = next((x for x in bad if x["run"]), None)
        if not first:
            return head + " They ran on another service, so their log is only on its own page."
        run = self.gh.json("run", "view", first["run"], "--repo", repo, "--json", "jobs,workflowName")
        jobs = [j for j in run.get("jobs") or [] if j.get("status") == "completed" and str(j.get("conclusion") or "").upper() not in FINE]
        job = next((j for j in jobs if clean(j.get("name"), 60) == first["name"]), jobs[0] if jobs else None)
        if not job:
            return head + " GitHub does not say which part of it."
        step_ = next((s for s in job.get("steps") or [] if str(s.get("conclusion") or "").upper() not in FINE | {""}), {})
        head += f" In {clean(job['name'], 60)}" + (f" it stopped at \"{clean(step_['name'], 80)}\"." if step_.get("name") else " it stopped.")
        try:
            line = reason(self.gh.run("run", "view", "--job", str(int(job["databaseId"])), "--repo", repo, "--log-failed", part=True))
        except Failed:
            return head + " Its log cannot be read right now."
        return head + (f"\nThe log says: \"{line}\"" if line else " The log does not say why.")

    def open(self, step, window):
        at = place.look(window)
        if step.get("n") in (None, "", 0) and not at["n"] and not self.last().get("n"):
            repo = self.repo(step, at)
            self.gh.run("repo", "view", repo, "--web")
            return f"I told your browser to open {repo}."
        at, repo, kind, n = self.aim(step, window)
        try:
            self.gh.run(kind, "view", str(int(n)), "--repo", repo, "--web")
        except Failed as e:
            if kind != "pr" or not self.other(e):
                raise
            kind = "issue"
            self.gh.run(kind, "view", str(int(n)), "--repo", repo, "--web")
        self.keep(at, repo, kind, n)
        return f"I told your browser to open {'pull request' if kind == 'pr' else 'issue'} {n}."

    # ---- after a yes ------------------------------------------------------------------
    def comment(self, step, window):
        text = self.out(step.get("text"), "comment")
        if not text:
            raise RuntimeError("say what the comment should be")
        at, repo, kind, n = self.aim(step, window)
        x, kind = self.topic(repo, kind, n)
        repo, what = x["repo"], "pull request" if kind == "pr" else "issue"
        seen = self.facts(repo)["visibility"]
        head = f"Comment on {what} {n} in {repo}{self.me()}, {self.who(seen)}"
        if self.foreign(text, len(head) + len(text) < ROOM):
            head += ", not all your own words"
        if not self.ask(head, text):
            return "Nothing was sent."
        now, _ = self.topic(repo, kind, n)
        if (now["title"], now["state"], now["repo"]) != (x["title"], x["state"], x["repo"]) or self.facts(repo)["visibility"] != seen:
            raise RuntimeError(f"{what} {n} changed while I asked, so I sent nothing")
        said = self.gh.run(kind, "comment", str(n), "--repo", repo, "--body-file", "-", send=text, writes=True)
        self.keep(at, repo, kind, n, **(dict(sha=x["headRefOid"]) if kind == "pr" else {}))
        m = re.search(r"#issuecomment-(\d+)", said)
        there = self.back(lambda: self.gh.json("api", "--method", "GET", f"repos/{repo}/issues/comments/{m[1]}", "--jq", "{body}")["body"]) if m else None
        if there is None or sent(there, True) != text:
            raise RuntimeError(f"it was sent, but I cannot see it there. {AGAIN}")
        return f"Your comment is on {what} {n}."

    def issue(self, step, window):
        title, text = self.out(step.get("title"), "title", False, 250), self.out(step.get("text"), "text")
        if not title:
            raise RuntimeError("say what the issue should be called")
        at = place.look(window)
        fact = self.facts(self.repo(step, at))
        repo = fact["nameWithOwner"]
        if not self.words(f"Open an issue in {repo}{self.me()}, {self.who(fact['visibility'])}", title, text):
            return "No issue was opened."
        if self.facts(repo)["visibility"] != fact["visibility"]:
            raise RuntimeError("who can see that repository changed while I asked, so I opened nothing")
        said = self.gh.run("issue", "create", "--repo", repo, f"--title={title}", "--body-file", "-", send=text, writes=True)
        n = self.made(said, "issue", repo)
        x = self.back(lambda: self.topic(repo, "issue", n)[0]) if n else None
        if not x or sent(x["title"]) != title or sent(x.get("body"), True) != text:
            raise RuntimeError(f"it was sent, but I cannot see the issue as you said it. {AGAIN}")
        self.keep(at, repo, "issue", n)
        return f"Issue {n} is open in {repo}: \"{title}\"."

    def approve(self, step, window):
        at, repo, kind, n = self.aim(step, window)
        if kind != "pr":
            raise RuntimeError("only a pull request can be approved, and that is an issue")
        before, x = self.sha(repo, n), self.pull(repo, n)
        repo = x["repo"]
        if x["state"] != "OPEN":
            raise RuntimeError(f"pull request {n} is {str(x['state']).casefold()} already")
        good, bad, going = tests(x["statusCheckRollup"], repo)
        notes = [f"{some(len(bad), 'check')} FAILED"] * bool(bad) + [f"{len(going)} still running"] * bool(going) + ["new commits since you looked"] * bool(before and before != x["headRefOid"])
        if not self.headed(f"Approve pull request {n} by {by(x)} in {repo}{self.me()}{''.join(', ' + y for y in notes)}", x["title"]):
            return "Not approved."
        self.same(x, self.pull(repo, n), "approved")
        got = self.gh.json("api", "--method", "POST", f"repos/{repo}/pulls/{n}/reviews", "--input", "-", send=json.dumps(dict(commit_id=x["headRefOid"], event="APPROVE")), writes=True)       # for this commit and no later one
        there = self.back(lambda: self.gh.json("api", "--method", "GET", f"repos/{repo}/pulls/{n}/reviews/{int(got['id'])}", "--jq", "{state, commit_id}")) or {}
        if there.get("state") != "APPROVED" or there.get("commit_id") != x["headRefOid"]:
            raise RuntimeError(f"it was sent, but I cannot see your approval there. {AGAIN}")
        self.keep(at, repo, "pr", n, sha=x["headRefOid"])
        return f"Pull request {n} is approved."

    def merge(self, step, window):
        at, repo, kind, n = self.aim(step, window)
        if kind != "pr":
            raise RuntimeError("only a pull request can be merged, and that is an issue")
        before, x = self.sha(repo, n), self.settled(repo, n)
        repo, fact = x["repo"], self.facts(x["repo"])
        good, bad, going = self.ready(x)
        ways = dict(squash=fact.get("squashMergeAllowed"), merge=fact.get("mergeCommitAllowed"), rebase=fact.get("rebaseMergeAllowed"))
        how = str(step.get("how") or "").casefold() or str(fact.get("viewerDefaultMergeMethod") or "").casefold()
        if not ways.get(how):
            if step.get("how") or not any(ways.values()):
                raise RuntimeError(f"{repo} does not allow that way of merging. It allows {' and '.join(k for k, v in ways.items() if v) or 'none I know'}")
            how = next(k for k, v in ways.items() if v)
        state = f"{len(going)} of {some(len(good) + len(going), 'check')} STILL RUNNING" if going else f"{some(len(good), 'check')} green" if good else "NO checks so far"
        if x.get("mergeStateStatus") == "UNSTABLE" and not going:       # GitHub knows of one that is not green. It is not among those we were given, or has the name of another
            raise RuntimeError(f"GitHub says that not all checks of pull request {n} are green, and I cannot see which one is not. Look at its page. I do not merge it like that")
        notes = ["NEW commits since you looked"] * bool(before and before != x["headRefOid"]) + ["GitHub then deletes its branch"] * bool(fact.get("deleteBranchOnMerge"))
        if not self.headed(f"Merge pull request {n} into {clean(x['baseRefName'], 80)} of {repo}{self.me()} ({how}), for good. {state}{''.join(', ' + y for y in notes)}", x["title"]):
            return "Not merged."
        now = self.settled(repo, n)
        found = self.ready(now)
        self.same(x, now, "merged")
        if len(found[2]) > len(going):
            raise RuntimeError("more checks are running now than when I asked, so I did not merge it")
        if now.get("mergeStateStatus") == "UNSTABLE" != x.get("mergeStateStatus"):
            raise RuntimeError("GitHub now says that not all checks are green, which it did not when I asked, so I did not merge it")
        try:
            self.gh.run("pr", "merge", str(n), "--repo", repo, f"--{how}", "--match-head-commit", x["headRefOid"], writes=True)
        except Failed as e:
            if "unknown flag" not in e.said.casefold() and "head" in e.said.casefold() and ("modified" in e.said.casefold() or "match" in e.said.casefold()):
                raise RuntimeError("somebody pushed new commits to it just now, so it was not merged")
            raise
        self.keep(at, repo, "pr", n, sha=x["headRefOid"])
        last = {}
        self.back(lambda: last.update(self.pull(repo, n)) or last, lambda x: x["state"] != "OPEN")
        state = last.get("state")
        if not state:
            raise RuntimeError(f"GitHub took the order, but I cannot see whether pull request {n} is merged. {AGAIN}")
        if state != "MERGED":
            raise RuntimeError(f"GitHub took the order, but pull request {n} is not merged yet. It may wait in a queue")
        return f"Pull request {n} is merged into {clean(x['baseRefName'], 60)}."

    def rerun(self, step, window):
        at, repo, kind, n = self.aim(step, window, True)
        what, (_, bad, _), _, repo = self.checks_of(at, repo, kind, n)
        ids = list(dict.fromkeys(x["run"] for x in bad if x["run"]))
        if not ids:
            raise RuntimeError(f"nothing failed on {what} that I can run again" + (". What failed ran on another service" if bad else ""))
        if len(ids) > 10:
            raise RuntimeError(f"{len(ids)} runs failed there. That is too many to start at once, do it on GitHub's page")
        look = lambda i: self.gh.json("run", "view", i, "--repo", repo, "--json", "attempt,status,workflowName,headSha")
        runs = {i: look(i) for i in ids}
        if any(x["status"] != "completed" for x in runs.values()):
            raise RuntimeError("some of them are still running. They can be run again when they are through")
        flows = ", ".join(dict.fromkeys(clean(x["workflowName"], 40) or "one without a name" for x in runs.values()))
        if not self.headed(f"Run the failed jobs of {some(len(ids), 'workflow')} on {what} in {repo}{self.me()} again. GitHub then runs that code", flows):
            return "Nothing was started."
        for k, i in enumerate(ids):
            try:
                if look(i) != runs[i]:
                    raise RuntimeError("something there changed while I asked, so I started nothing more")
                self.gh.run("run", "rerun", i, "--failed", "--repo", repo, writes=True)
            except RuntimeError as e:
                raise RuntimeError(f"{k} of {some(len(ids), 'workflow')} started again, then it stopped: {e}") if k else e
        started = lambda i: (lambda x: x["attempt"] > runs[i]["attempt"] or x["status"] != "completed")(look(i))
        for i in ids:
            if not self.back(lambda: started(i)):
                raise RuntimeError(f"GitHub took the order, but I cannot see that the checks run again. {AGAIN}")
        return f"The failed checks of {what} are running again."

    def create(self, step, window):
        at = place.look(window)
        repo = self.repo(step, at)
        branch = place.branch(step.get("branch") or (at["branch"] if at["repo"].casefold() == repo.casefold() else ""))
        if not branch:
            raise RuntimeError("I cannot tell which branch you mean. Bring the project's editor or terminal to the front")
        fact = self.facts(repo)
        repo = fact["nameWithOwner"]
        if fact.get("isFork"):
            raise RuntimeError(f"{repo} is a copy of somebody else's repository, and I only make pull requests within one. GitHub's page does it from there")
        base = place.branch(step.get("base") or (fact.get("defaultBranchRef") or {}).get("name"))
        if not base or base == branch:
            raise RuntimeError(f"{branch[:60]} is the main branch itself. A pull request needs another one" if base else "I cannot work with the name of that branch")
        if there := self.of_branch(repo, branch):
            self.keep(at, repo, "pr", int(there["number"]))
            return f"There is one already: pull request {int(there['number'])}, \"{clean(there['title'], 100)}\"."
        try:
            sha, ahead = self.tip(repo, branch), self.ahead(repo, base, branch)
        except Failed as e:
            if "404" in e.said or "not found" in e.said.casefold():
                raise RuntimeError(f"{branch[:60]} is not on GitHub yet, or {base[:60]} is not. Push it first")
            raise
        if not ahead:
            raise RuntimeError(f"{branch[:60]} has nothing on GitHub that {base[:60]} does not have. Push your commits first")
        title = self.out(step.get("title"), "title", False, 250)
        text, given = self.out(step.get("text"), "text"), bool(title)
        if not title:                           # the branch's own name, and nothing made up
            title = re.sub(r"[-_/]+", " ", branch.split("/", 1)[-1]).strip().capitalize() or branch
        notes = [""] * given + [", named after the branch"] * (not given) + [", NOT all commits of this PC"] * bool(at["branch"] == branch and at["sha"] and at["sha"] != sha)
        if not self.words(f"Make a {'draft ' * (step.get('draft') is True)}pull request in {repo}{self.me()}, {self.who(fact['visibility'])}, {branch} into {base}, {some(ahead, 'commit')}{''.join(notes)}", title, text, given):
            return "No pull request was made."
        if self.tip(repo, branch) != sha or self.facts(repo)["visibility"] != fact["visibility"]:
            raise RuntimeError("something there changed while I asked, so I made nothing")
        said = self.gh.run("pr", "create", "--repo", repo, f"--head={branch}", f"--base={base}", f"--title={title}", "--body-file", "-", *["--draft"] * (step.get("draft") is True), send=text, writes=True)
        n = self.made(said, "pr", repo)
        x = self.back(lambda: self.pull(repo, n)) if n else None
        if not x or sent(x["title"]) != title or x["baseRefName"] != base or x["headRefName"] != branch:
            raise RuntimeError(f"it was sent, but I cannot see the pull request as I asked you. {AGAIN}")
        self.keep(at, repo, "pr", n, sha=x["headRefOid"])
        return f"Pull request {n} is open: \"{title}\"."

    # ---- small helps ----------------------------------------------------------------------
    def words(self, head, title, text, given=True):
        """The question for a title and a text. Both go out, so both are in it: the title whole, the text whole or by its length and beginning."""
        fits = len(f'{head}: "{title}" and the text "{text}"') <= ROOM and "\n" not in text
        if given and self.foreign(title, fits) or text and self.foreign(text, fits):
            head += ", not all your own words"
        if not text:
            return self.ask(head, title if given or fits else "")        # one that is only the branch's name again can stay out: the branch is in it
        if len(f'{head}: "{title}", and a text') + 45 > ROOM:            # no room for how the text begins, so the title makes way: the card has both
            return self.ask(f"{head}. Title and text together", f"{title}\n{text}")
        return self.ask(f'{head}: "{title}", and a text', text, f"Title: {title}\n{text}" if not fits else "")

    def who(self, visibility):
        return {"PUBLIC": "PUBLIC", "PRIVATE": "private", "INTERNAL": "seen by the whole company"}.get(str(visibility).upper(), "nobody knows who sees it")

    def sha(self, repo, n):
        """The commit that was there when the user looked at it."""
        it = self.last()
        return it.get("sha", "") if (it.get("repo", "").casefold(), it.get("n")) == (repo.casefold(), n) else ""

    def settled(self, repo, n):
        """GitHub works out whether it can be merged only when somebody asks. So it is asked again until it knows."""
        for wait in (1, 1.5, 2, 0):
            x = self.pull(repo, n)
            if x["state"] != "OPEN" or x.get("mergeable") != "UNKNOWN" and x.get("mergeStateStatus") != "UNKNOWN" or self.gh.stopped:
                return x
            time.sleep(wait * self.pace)
        raise RuntimeError("GitHub is still working out whether that can be merged. Try again in a moment")

    pace = 1                                    # the test does not wait

    def ready(self, x):
        """Its checks when it can be merged. Else why not."""
        n, found, state = x["number"], tests(x["statusCheckRollup"], x["repo"]), x.get("mergeStateStatus")
        no = refuses(x["reviews"])
        base = clean(x["baseRefName"], 60)
        why = (f"it is {str(x['state']).casefold()} already" if x["state"] != "OPEN" else "it is still a draft" if x.get("isDraft") or state == "DRAFT" else f"{state_of(*found)[0].lower()}{state_of(*found)[1:]}" if found[1] else
               f"{', '.join(no[:3])} asked for changes" if no else "a review asks for changes" if x.get("reviewDecision") == "CHANGES_REQUESTED" else "it still needs a review" if x.get("reviewDecision") == "REVIEW_REQUIRED" else
               f"it clashes with {base}" if x.get("mergeable") == "CONFLICTING" or state == "DIRTY" else f"it is behind {base} and has to be brought up to date first" if state == "BEHIND" else
               f"the rules of the repository do not allow it yet{'. ' + state_of(*found) if found[2] else ''}" if state == "BLOCKED" else "" if state in ("CLEAN", "UNSTABLE", "HAS_HOOKS") else "GitHub does not say that it can be")
        if why:
            raise RuntimeError(f"I did not merge pull request {n}: {why}")
        return found

    def same(self, was, now, done):
        """Between the question and the answer somebody else can push, rename or point it elsewhere."""
        keys = "repo state title headRefOid baseRefName isDraft".split()
        if any(was.get(k) != now.get(k) for k in keys) or {x["name"] for x in tests(now["statusCheckRollup"], now["repo"])[1]} - {x["name"] for x in tests(was["statusCheckRollup"], was["repo"])[1]}:
            raise RuntimeError(f"pull request {was['number']} changed while I asked, so it was not {done}")

    def back(self, look, good=bool):
        """What is there now. GitHub can take a moment to show what was just done."""
        for wait in (.7, 1.5, 2.5, 0):
            try:
                if good(got := look()):
                    return got
            except Failed:
                pass
            except RuntimeError:                # no answer in time, or none that can be read. What was done is done, so that must not sound as if it was not
                break
            if self.gh.stopped:
                break
            time.sleep(wait * self.pace)
        return None

    def made(self, said, kind, repo):
        for word in said.split()[::-1]:
            there, what, n = place.address(word)
            if n and what == kind and there.casefold() == repo.casefold():
                return n
        return 0

    def tip(self, repo, branch):
        """The commit a branch is at on GitHub."""
        return str(self.gh.json("api", "--method", "GET", f"repos/{repo}/branches/{self.safe(branch)}", "--jq", "{sha: .commit.sha}")["sha"])

    def ahead(self, repo, base, branch):
        return int(self.gh.json("api", "--method", "GET", f"repos/{repo}/compare/{self.safe(base)}...{self.safe(branch)}?per_page=1", "--jq", "{n: .ahead_by}")["n"])

    def safe(self, name):
        """A branch's name inside an address."""
        return "".join(x if x.isascii() and x.isalnum() or x in "-_." else "".join(f"%{b:02X}" for b in x.encode("utf-8")) for x in name)

    # ---- for TerpPilot ----------------------------------------------------------------------
    def quick(self, text, window):
        return heard.step(text)

    def around(self):
        it = self.last()
        what = f"pull request {it['n']}" if it.get("kind") == "pr" else f"issue {it['n']}" if it.get("n") else f"the branch {it['branch'][:60]}" if it.get("branch") else ""
        return f"Looked at last on GitHub: {what} in {it['repo']}" if what else ""

    def way_back(self, step):
        """Reading leaves the last change available for undo. A write or opening a page is a separate action."""
        return {} if self.left or (step.get("act") or "waiting") in ("waiting", "mine", "assigned", "list", "show", "reviews", "checks", "why") else None

    def told(self, step):
        if self.left:
            return "Left it as it was"
        n = heard.number(step["n"]) if step.get("n") else None
        it = self.last()
        what = f"{'issue' if step.get('kind') == 'issue' or it.get('n') == n and it.get('kind') == 'issue' else 'pull request'} {n}" if n else "it"
        return dict(waiting="Looked for pull requests that wait for you", mine="Looked at your pull requests", assigned="Looked at what is assigned to you", list="Looked at what is open", show=f"Looked at {what}" if n else "Looked at GitHub", reviews="Read the reviews", checks="Looked at the checks", why="Looked at why the checks failed",
                    rerun="Ran the failed checks again", approve=f"Approved {what}", merge=f"Merged {what}", open="Opened it in the browser", comment=f"Commented on {what}", issue="Opened an issue", create="Made a pull request").get(step.get("act"), "Looked at GitHub")

    def stop(self):
        self.gh.stop()

    def close(self):
        self.gh.stop()
