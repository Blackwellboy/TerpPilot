// TerpPilot bridge for OMP. `python src/terppilot.py connect omp` puts it here, `disconnect omp` takes it away.
//
// It tells TerpPilot which sessions are open and whether they work or wait for you, and hands over the messages
// you ask TerpPilot to send. It never answers an approval or a question, reads no keys, and opens no port:
// both sides only use the folder "terppilot" beside this one.
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, unlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { randomUUID } from "node:crypto";

const CONNECTION = "__TERPPILOT_CONNECTION__";
const DIR = join(import.meta.dir, "..", "terppilot");
const MOST = 256 * 1024;
const FRESH = 30_000; // the sender takes back what nobody picked up long before this
const ADMISSION = 4_000; // within the sender's five-second receipt window
const reference = (text: string) => /^\[From [^\]\r\n]*; ref=([0-9a-f]{32})\]\n/.exec(text)?.[1];
type Delivery = { file: string; target: string; ref?: string; until: number };

export default function terppilot(pi: any): void {
	const began = Date.now() - Math.round(process.uptime() * 1000);
	const waiting = new Set<string>();
	const pending = new Set<Delivery>();
	let id = "";
	let working = false;
	let changed = 0;
	let shown = "";
	let identity = "";
	let target = "";
	let stopPolling: (() => void) | undefined;
	const source = readFileSync(import.meta.path, "utf8");
	const installed = () => {
		try {
			return /^[a-f0-9]{32}$/.test(CONNECTION) && source.includes(`const CONNECTION = "${CONNECTION}";`) &&
				readFileSync(import.meta.path, "utf8") === source;
		} catch (error: any) {
			// A busy file is not proof that this installation was removed.
			return error?.code === "ENOENT" ? false : undefined;
		}
	};

	const mine = (ctx: any) => ctx.mode === "tui" && ctx.agent?.kind === "main";
	const card = (session = id) => join(DIR, `${session}.${process.pid}.json`);
	const gone = (file: string) => {
		try {
			unlinkSync(file);
			return true;
		} catch {
			return false;
		}
	};
	const put = (file: string, value: unknown) => {
		writeFileSync(`${file}.tmp`, JSON.stringify(value));
		renameSync(`${file}.tmp`, file);
	};

	const cardState = () => {
		try {
			const row = JSON.parse(readFileSync(card(), "utf8"));
			return row.connection === CONNECTION && row.target === target ? "ours" : "other";
		} catch (error: any) {
			return error?.code === "ENOENT" ? "missing" : "unreadable";
		}
	};
	const settle = (delivery: Delivery, accepted?: any) => {
		if (!pending.delete(delivery)) return;
		try {
			const ok = accepted && Date.now() <= delivery.until && delivery.target === target && installed() && cardState() === "ours" &&
				JSON.stringify(destination(accepted)) === identity;
			if (ok) put(delivery.file.replace(/\.msg$/, ".yes"), { ok: true });
			else put(delivery.file.replace(/\.msg$/, ".no"), { why: "OMP could not confirm this delivery", uncertain: true });
		} catch { /* An unreadable destination or missing receipt remains unconfirmed. Never resend. */ }
	};
	const retire = () => {
		for (const delivery of pending) settle(delivery);
		if (!id) return;
		if (cardState() === "ours") gone(card());
		id = shown = identity = target = "";
	};
	const destination = (ctx: any) => ({
		id: ctx.sessionManager.getSessionId(),
		title: pi.getSessionName() ?? "",
		cwd: ctx.cwd,
		file: ctx.sessionManager.getSessionFile() ?? "",
	});
	const fresh = (m: any) => Number.isSafeInteger(m.at) && Number.isSafeInteger(m.until) &&
		Math.abs(Date.now() - m.at) < FRESH && Date.now() <= m.until;
	const publish = (ctx: any) => {
		if (!stopPolling) return false;
		const present = installed();
		const state = shown ? cardState() : "missing";
		if (present === false || state === "other") stopPolling();
		if (!present || !stopPolling || state === "unreadable") return false;
		const now = ctx.sessionManager.getSessionId();
		if (now !== id) {
			retire();
			id = now;
			shown = "";
			waiting.clear();
			working = !ctx.isIdle();
			changed = Date.now();
		}
		const details = destination(ctx);
		const current = JSON.stringify(details);
		if (current !== identity) {
			for (const delivery of pending) settle(delivery);
			identity = current;
			target = randomUUID().replaceAll("-", "");
		}
		const row = {
			v: 1,
			...details,
			connection: CONNECTION,
			target,
			pid: process.pid,
			began,
			state: waiting.size ? "waiting" : working ? "working" : "idle",
			changed,
		};
		const text = JSON.stringify(row);
		if (text === shown && state === "ours") return true;
		mkdirSync(DIR, { recursive: true });
		put(card(), row);
		shown = text;
		return true;
	};

	// Busy sends resolve when queued. An idle send may resolve only at the end of
	// the turn. Its own user-message event proves admission earlier. Keep polling
	// for Stop either way, and never acknowledge just because a promise exists.
	pi.on("message_start", (event: any, ctx: any) => {
		const msg = event.message;
		if (!pending.size || !mine(ctx) || msg?.role !== "user" || msg.attribution !== "agent") return;
		const text = Array.isArray(msg.content) ? msg.content.find((part: any) => part?.type === "text")?.text : msg.content;
		const ref = typeof text === "string" && reference(text);
		if (ref) for (const delivery of pending) if (delivery.ref === ref) settle(delivery, ctx);
	});
	const dispatch = (file: string, text: string, how: object, ctx: any) => {
		const delivery = { file, target, ref: reference(text), until: Date.now() + ADMISSION };
		pending.add(delivery);
		try {
			const result = pi.sendUserMessage(text, { ...how, attribution: "agent" });
			if (typeof result?.then === "function") {
				void result.then(() => settle(delivery, ctx), () => settle(delivery));
			}
		} catch {
			settle(delivery);
		}
	};

	const collect = async (ctx: any, owner: () => void) => {
		for (const name of readdirSync(DIR)) {
			if (stopPolling !== owner || cardState() !== "ours") return;
			if (!name.startsWith(`${id}.${process.pid}.`) || !name.endsWith(".msg")) continue;
			const file = join(DIR, name);
			const stop = file.replace(/\.msg$/, ".stop");
			let raw = "";
			try {
				raw = readFileSync(file, "utf8");
			} catch {
				continue;
			}
			let claimed = false;
			try {
				const m = JSON.parse(raw);
				if (raw.length > MOST || m.v !== 1 || m.id !== id || m.pid !== process.pid || m.began !== began ||
					m.connection !== CONNECTION || m.target !== target || !installed() || JSON.stringify(destination(ctx)) !== identity)
					throw new Error("it was meant for another session");
				if (typeof m.text !== "string" || !m.text.trim()) throw new Error("it was empty");
				if (!fresh(m) || existsSync(stop)) throw new Error("it was withdrawn");
				const expected = destination(ctx);
				if (typeof m.title === "string" && m.title.trim()) {
					expected.title = m.title.replace(/[\u0000-\u001f\u007f-\u009f]/g, " ").replace(/ +/g, " ").trim();
					if (!expected.title) throw new Error("it had no title");
					await pi.setSessionName(expected.title);
				}
				// Stop can take back the letter even while the new chat is being named.
				if (stopPolling !== owner || cardState() !== "ours") return;
				if (m.target !== target || !installed() || JSON.stringify(destination(ctx)) !== JSON.stringify(expected) ||
					!fresh(m) || existsSync(stop) || (m.now && (!working || ctx.isIdle() || waiting.size || m.changed !== changed)))
					throw new Error("the session changed");
				if (m.title) {
					// This one title change belongs to the approved new chat.
					identity = JSON.stringify(expected);
					publish(ctx);
					if (target !== m.target) throw new Error("the session changed");
				}
				const how = ctx.isIdle() ? {} : { deliverAs: m.now === true ? "steer" : "followUp" };
				if (!gone(file)) continue;
				claimed = true;
				if (!installed() || !fresh(m) || existsSync(stop)) throw new Error("the connection expired");
				dispatch(file, m.text, how, ctx);
			} catch {
				if (stopPolling !== owner) return;
				if (claimed || gone(file)) {
					gone(stop);
					put(file.replace(/\.msg$/, ".no"), { why: "OMP could not confirm this delivery", uncertain: false });
				}
			}
		}
	};

	const mark = (ctx: any, change: () => void) => {
		if (!mine(ctx) || !id) return;
		const before = `${waiting.size > 0}${working}`;
		change();
		if (before !== `${waiting.size > 0}${working}`) changed = Math.max(changed + 1, Date.now());
		publish(ctx);
	};

	pi.on("session_start", (_event: any, ctx: any) => {
		if (!mine(ctx)) return;
		stopPolling?.();
		let collecting = false;
		const stop = () => {
			if (stopPolling !== stop) return;
			stopPolling = undefined;
			ctx.clearTimer(timer);
			retire();
		};
		// A timer callback can already be queued when shutdown clears its handle.
		// Each start owns its own callback, collection lock and delivery receipts.
		const timer = ctx.setInterval(async () => {
			if (stopPolling !== stop) return;
			for (const delivery of pending) if (Date.now() >= delivery.until) settle(delivery);
			if (collecting) return;
			collecting = true;
			try {
				if (publish(ctx)) await collect(ctx, stop);
			} finally {
				collecting = false;
			}
		}, 250);
		stopPolling = stop;
		publish(ctx);
	});
	pi.on("session_switch", (_event: any, ctx: any) => { if (mine(ctx)) publish(ctx); });
	pi.on("agent_start", (_event: any, ctx: any) => mark(ctx, () => { working = true; }));
	pi.on("agent_end", (event: any, ctx: any) => mark(ctx, () => {
		if (event.willContinue) return;
		working = false;
		waiting.clear();
	}));
	pi.on("tool_call", (event: any, ctx: any) => {
		if (event.toolName === "ask") mark(ctx, () => waiting.add(`ask ${event.toolCallId}`));
	});
	pi.on("tool_result", (event: any, ctx: any) => {
		if (event.toolName === "ask") mark(ctx, () => waiting.delete(`ask ${event.toolCallId}`));
	});
	pi.on("tool_approval_requested", (event: any, ctx: any) => mark(ctx, () => waiting.add(`tool ${event.approvalId}`)));
	pi.on("tool_approval_resolved", (event: any, ctx: any) => mark(ctx, () => waiting.delete(`tool ${event.approvalId}`)));
	pi.on("plan_review_requested", (event: any, ctx: any) => mark(ctx, () => waiting.add(`plan ${event.reviewId}`)));
	pi.on("plan_review_resolved", (event: any, ctx: any) => mark(ctx, () => waiting.delete(`plan ${event.reviewId}`)));
	pi.on("session_shutdown", (_event: any, ctx: any) => {
		if (mine(ctx)) stopPolling?.();
	});
}
