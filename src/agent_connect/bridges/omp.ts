// TerpPilot bridge for OMP. `python src/terppilot.py connect omp` puts it here, `disconnect omp` takes it away.
//
// It tells TerpPilot which sessions are open and whether they work or wait for you, and hands over the messages
// you ask TerpPilot to send. It never answers an approval or a question, reads no keys, and opens no port:
// both sides only use the folder "terppilot" beside this one.
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, unlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const DIR = join(import.meta.dir, "..", "terppilot");
const MOST = 256 * 1024;
const FRESH = 30_000; // the sender takes back what nobody picked up long before this

export default function terppilot(pi: any): void {
	const began = Date.now() - Math.round(process.uptime() * 1000);
	const waiting = new Set<string>();
	let id = "";
	let working = false;
	let changed = 0;
	let shown = "";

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

	const publish = (ctx: any) => {
		const now = ctx.sessionManager.getSessionId();
		if (now !== id) {
			if (id) gone(card());
			id = now;
			shown = "";
			waiting.clear();
			working = !ctx.isIdle();
			changed = Date.now();
		}
		const row = {
			v: 1,
			id,
			pid: process.pid,
			began,
			title: pi.getSessionName() ?? "",
			cwd: ctx.cwd,
			file: ctx.sessionManager.getSessionFile() ?? "",
			state: waiting.size ? "waiting" : working ? "working" : "idle",
			changed,
		};
		const text = JSON.stringify(row);
		if (text === shown) return;
		mkdirSync(DIR, { recursive: true });
		put(card(), row);
		shown = text;
	};

	const collect = async (ctx: any) => {
		for (const name of readdirSync(DIR)) {
			if (!name.startsWith(`${id}.${process.pid}.`) || !name.endsWith(".msg")) continue;
			const file = join(DIR, name);
			let raw = "";
			try {
				raw = readFileSync(file, "utf8");
			} catch {
				continue;
			}
			// Whoever deletes it owns it. If the sender was quicker, it took the message back.
			if (!gone(file)) continue;
			try {
				const m = JSON.parse(raw);
				if (raw.length > MOST || m.v !== 1 || m.id !== id || m.pid !== process.pid || m.began !== began) throw new Error("it was meant for another session");
				if (typeof m.text !== "string" || !m.text.trim()) throw new Error("it was empty");
				if (!(Math.abs(Date.now() - m.at) < FRESH)) throw new Error("it was too old");
				if (typeof m.title === "string" && m.title.trim()) await pi.setSessionName(m.title.trim());
				const how = ctx.isIdle() ? {} : { deliverAs: m.now === true ? "steer" : "followUp" };
				pi.sendUserMessage(m.text, { ...how, attribution: "agent" });
			} catch (error) {
				put(join(DIR, name.replace(/\.msg$/, ".no")), { why: error instanceof Error ? error.message : "OMP refused it" });
			}
		}
	};

	const mark = (ctx: any, change: () => void) => {
		if (!mine(ctx) || !id) return;
		const before = `${waiting.size > 0}${working}`;
		change();
		if (before !== `${waiting.size > 0}${working}`) changed = Date.now();
		publish(ctx);
	};

	pi.on("session_start", (_event: any, ctx: any) => {
		if (!mine(ctx)) return;
		publish(ctx);
		const timer = ctx.setInterval(async () => {
			// "disconnect omp" takes this file away, and that counts for sessions that are open too.
			if (!existsSync(import.meta.path)) {
				ctx.clearTimer(timer);
				gone(card());
				id = "";
				return;
			}
			publish(ctx);
			await collect(ctx);
		}, 250);
	});
	pi.on("session_switch", (_event: any, ctx: any) => mine(ctx) && id && publish(ctx));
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
		if (mine(ctx) && id) gone(card());
	});
}
