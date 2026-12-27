// Node 22.13+: node --no-warnings lab/omp_bridge_cases.cjs
// Execute the shipped TypeScript with a synthetic OMP API, clock and in-memory files.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { stripTypeScriptTypes } = require("node:module");
const { Script } = require("node:vm");

const extension = "/extensions/terppilot.ts";
const link = "a".repeat(32);
const source = fs.readFileSync(path.join(__dirname, "../src/agent_connect/bridges/omp.ts"), "utf8")
	.replace("__TERPPILOT_CONNECTION__", link);
const script = new Script(stripTypeScriptTypes(source)
	.replace(/^import .*;/gm, "")
	.replaceAll("import.meta.dir", '"/extensions"')
	.replaceAll("import.meta.path", JSON.stringify(extension))
	.replace("export default function terppilot", "function terppilot") + "\nterppilot;");

async function trial(test) {
	const files = new Map([[extension, source]]);
	const hooks = {}, sent = [], timers = new Set();
	const slow = ["long turn", "no event", "renamed", "raw", "pending disconnect"].includes(test);
	const frame = "[From TerpPilot, on their behalf; ref=" + "c".repeat(32) + "]\ntest";
	let time = 123000, serial = 0, poll, settle;
	let id = "session", title = "Login", file = "/log/one", idle = slow;
	const ticket = "/terppilot/session.71.ticket";
	const card = "/terppilot/session.71.json";
	let busy = false;
	function read(name) {
		if (name === extension && busy && test !== "busy card") throw Object.assign(Error("busy"), { code: "EBUSY" });
		if (name === card && busy && test === "busy card") throw Object.assign(Error("busy"), { code: "EBUSY" });
		if (!files.has(name)) throw Object.assign(Error("missing"), { code: "ENOENT" });
		return files.get(name);
	}
	function remove(name) {
		if (!files.delete(name)) throw Error("missing");
		if (name !== ticket + ".msg") return;
		if (test === "late stop") files.set(ticket + ".stop", "stop");
		if (test === "late expiry") time += 7000;
	}
	const bridge = script.runInNewContext({
		process: { pid: 71, uptime: () => 1 }, Date: { now: () => time },
		randomUUID: () => (++serial).toString().padStart(32, "0"), join: path.posix.join,
		mkdirSync() {}, existsSync: name => files.has(name),
		readdirSync: dir => [...files.keys()].filter(n => path.posix.dirname(n) === dir).map(n => path.posix.basename(n)),
		readFileSync: read, unlinkSync: remove, writeFileSync: (name, value) => files.set(name, value),
		renameSync(a, b) { files.set(b, read(a)); remove(a); },
	});
	const ctx = {
		cwd: "/work", isIdle: () => idle, agent: { kind: "main" }, mode: "tui",
		setInterval(fn) {
			const handle = { callback: fn };
			timers.add(handle);
			poll = fn;
			return handle;
		},
		clearTimer(handle) { assert(timers.delete(handle), "clear only the active timer"); },
		sessionManager: { getSessionId: () => id, getSessionFile: () => file },
	};
	bridge({
		on(name, fn) { assert(!hooks[name]); hooks[name] = fn; },
		getSessionName: () => title,
		async setSessionName(value) {
			title = value.replace(/[\u0000-\u001f\u007f-\u009f]/g, " ").replace(/ +/g, " ").trim();
			if (test === "switch") id = "other";
			if (test === "disconnect") files.delete(extension);
			if (test === "restart in rename") {
				hooks.session_shutdown({}, ctx);
				hooks.session_start({}, ctx);
				files.set(ticket + ".msg", JSON.stringify({ ...message, title: "", target: JSON.parse(read(card)).target }));
			}
			if (test === "withdraw") files.delete(ticket + ".msg");
		},
		async sendUserMessage(text, how) {
			assert.equal(how.attribution, "agent");
			if (slow && idle) {
				sent.push([text, how.deliverAs]);
				idle = false;
				hooks.agent_start({}, ctx);
				return new Promise((resolve, reject) => {
					settle = () => test === "long turn" ? reject(Error("late failure")) : resolve();
				});
			}
			await Promise.resolve();
			if (test === "error") throw Error("private provider detail");
			sent.push([text, how.deliverAs]);
		},
	});
	hooks.session_start({}, ctx);
	const row = JSON.parse(read(card));
	const { pid, began, connection, target, changed } = row;
	const message = {
		v: 1, id, pid, began, connection, target, changed, text: "test", at: time,
		until: time + (test === "expired" ? -1 : 5000),
		now: ["steer", "idle", "resumed"].includes(test),
		title: ["name", "switch", "disconnect", "withdraw", "restart in rename"].includes(test) ? "New  \ntitle" : "",
	};
	if (slow && test !== "raw") message.text = frame;
	files.set(ticket + ".msg", JSON.stringify(message));
	if (test === "resumed") { hooks.agent_end({}, ctx); hooks.agent_start({}, ctx); }
	if (test === "stop") files.set(ticket + ".stop", "stop");
	if (test === "title") title = "Private";
	if (test === "file") file = "/log/other";
	if (test === "cwd") ctx.cwd = "/other";
	if (test === "idle") idle = true;
	if (test === "missing card") files.delete(card);
	if (test === "busy card") {
		const prior = read(card);
		busy = true;
		hooks.agent_end({}, ctx);
		await poll();
		assert.equal(files.get(card), prior);
		assert(files.has(ticket + ".msg") && !sent.length);
		busy = false;
	}
	if (test === "restart in rename") {
		await poll();
		assert(!sent.length && files.has(ticket + ".msg"));
		assert.equal(JSON.parse(read(ticket + ".msg")).target, JSON.parse(read(card)).target);
		assert.equal(timers.size, 1);
	}
	if (["reconnect", "new target", "replaced during poll"].includes(test)) {
		const next = test === "reconnect" ? "b".repeat(32) : link;
		const replacement = JSON.stringify({ ...row, connection: next, target: "e".repeat(32) });
		files.set(card, replacement);
		if (test === "reconnect") files.set(extension, source.replace(link, next));
		else if (test === "new target") {
			hooks.session_shutdown({}, ctx);
			assert.equal(files.get(card), replacement, "a late shutdown cannot remove the replacement target");
		}
		await poll(); // A callback already queued before retirement.
		assert.equal(files.get(card), replacement, "old bridge must leave the replacement card alone");
		assert.equal(timers.size, 0);
		assert.deepEqual(sent, []);
		assert(files.has(ticket + ".msg") && !files.has(ticket + ".yes") && !files.has(ticket + ".no"));
		console.log("ok", test);
		return;
	}
	if (test === "shutdown" || test === "old callback") {
		const stale = poll;
		hooks.session_shutdown({}, ctx);
		assert(!files.has(card));
		if (test === "shutdown") {
			hooks.session_switch({}, ctx);
			await stale();
			assert(!files.has(card), "a switch or late tick cannot reopen a stopped bridge");
			assert.equal(timers.size, 0);
			assert(files.has(ticket + ".msg") && !sent.length);
			console.log("ok", test);
			return;
		}
		hooks.session_start({}, ctx);
		message.target = JSON.parse(read(card)).target;
		assert.notEqual(message.target, target);
		files.set(ticket + ".msg", JSON.stringify(message));
		await stale();
		assert(files.has(ticket + ".msg") && !sent.length, "old poll claimed the new bridge's letter");
		assert.equal(timers.size, 1);
	}
	// An unresolved idle turn must never hold the polling lock. Fail if the
	// isolated fixture would otherwise exit with a promise still pending.
	const tick = () => Promise.race([poll(), new Promise((_, reject) =>
		setImmediate(() => reject(Error("poll blocked by " + test))))]);
	if (test === "transient read") {
		busy = true;
		await tick();
		assert(!sent.length && !files.has(ticket + ".yes") && timers.size === 1);
		files.delete(ticket + ".msg"); // The sender withdrew it and will select the recovered session again.
		busy = false;
		await tick();
		message.target = JSON.parse(read(card)).target;
		files.set(ticket + ".msg", JSON.stringify(message));
	}
	await tick();
	if (slow) {
		assert.deepEqual(sent, [[message.text, undefined]]);
		const user = { role: "user", attribution: "agent", content: [{ type: "text", text: frame }] };
		const start = (fields, context = ctx) => hooks.message_start({ message: { ...user, ...fields } }, context);
		start({ attribution: "user" });
		start({ role: "assistant" });
		start({ content: frame.replace("ccc", "bbb") });
		start({}, { ...ctx, agent: { kind: "child" } });
		assert(!files.has(ticket + ".yes") && !files.has(ticket + ".no"));
		if (test === "renamed") title = "Other";
		if (test === "pending disconnect") files.delete(extension);
		else if (test !== "no event") start({});
		const accepted = test === "long turn";
		assert.equal(files.has(ticket + ".yes"), accepted);
		if (test !== "pending disconnect") time += 6000; // Disconnect must settle before the deadline.
		await tick();
		const receipt = ticket + (accepted ? ".yes" : ".no");
		assert.equal(JSON.parse(read(receipt))[accepted ? "ok" : "uncertain"], true);
		if (test === "pending disconnect") assert(!files.has(card) && timers.size === 0);
		files.delete(receipt);
		if (accepted) {
			const live = JSON.parse(read(card));
			assert.equal(live.state, "working");
			const stop = frame.replace("ccc", "ddd").replace("test", "stop");
			const next = { ...message, text: stop, now: true, changed: live.changed, at: time, until: time + 5000 };
			files.set(ticket + "2.msg", JSON.stringify(next));
			await tick();
			assert.deepEqual(sent, [[frame, undefined], [stop, "steer"]]);
			assert.equal(JSON.parse(read(ticket + "2.yes")).ok, true);
		}
		settle();
		start({});
		await tick();
		assert.equal(sent.length, accepted ? 2 : 1);
		assert(!files.has(ticket + ".yes") && !files.has(ticket + ".no"), "only one receipt for " + test);
		console.log("ok", test);
		return;
	}
	await poll(); // No message can be sent twice.
	const accepted = ["usual", "steer", "name", "old callback", "transient read", "missing card", "busy card", "restart in rename"].includes(test);
	assert.deepEqual(sent, accepted ? [["test", test === "steer" ? "steer" : "followUp"]] : [], test);
	assert.equal(files.has(ticket + ".yes"), accepted, test);
	if (accepted) assert.equal(JSON.parse(read(ticket + ".yes")).ok, true);
	if (test === "name") assert.equal(title, "New title");
	assert(!files.has(ticket + ".stop"), test);
	if (!accepted && test !== "withdraw") {
		assert.equal(JSON.parse(read(ticket + ".no")).uncertain, test === "error", test);
	}
	assert(!JSON.stringify([...files.values()]).includes("private provider detail"), test);
	console.log("ok", test);
}

(async () => {
	for (const test of ["long turn", "no event", "renamed", "raw", "usual", "steer", "name", "title", "file", "cwd", "switch", "idle", "disconnect",
		"withdraw", "reconnect", "error", "resumed", "expired", "late expiry", "late stop", "stop", "new target", "shutdown",
		"old callback", "pending disconnect", "transient read", "busy card", "restart in rename", "replaced during poll", "missing card"]) await trial(test);
})().catch(error => { console.error(error); process.exitCode = 1; });
