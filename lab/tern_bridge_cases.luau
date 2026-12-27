-- From the repository root: lune run lab/tern_bridge_cases.luau
-- Only the bridge source is read. No real plugin, agent, clock or mailbox.
local luau = require("@lune/luau")
local serde = require("@lune/serde")
local source = require("@lune/fs").readFile("src/agent_connect/bridges/tern/window.luau")
local connection = string.rep("a", 32)
source = source:gsub("__TERPPILOT_CONNECTION__", connection)
local loaded = source
local files, events, fs = {}, {}, {}
local now, timer = 1700000000, nil

function fs.list(folder)
	assert(folder == "box")
	local names = {}
	for path in files do
		table.insert(names, assert(path:match("^box/([^/]+)$")))
	end
	table.sort(names)
	return names
end
function fs.exists(path) return files[path] ~= nil end
function fs.read(path, limit)
	local data = assert(if path == "plugin/window.luau" then loaded else files[path])
	assert(limit and #data <= limit)
	return data
end
function fs.write(path, data) files[path] = data end
function fs.remove(path)
	assert(files[path])
	files[path] = nil
end

local function encode(value) return serde.encode("json", value) end
local function decode(text) return serde.decode("json", text) end
local function digest(text) return serde.hash("sha256", text) end
local tern = {
	plugin = { data = "box", dir = "plugin" }, fs = fs, sha256 = digest,
	json = { encode = encode, decode = decode, array = function(rows) return rows end },
	on = function(name, fn) events[name] = fn end,
	timer = function(ms, fn)
		assert(ms > 0 and not timer)
		timer = fn
	end,
}
luau.load(source, {
	debugName = "window.luau", injectGlobals = false,
	environment = {
		tern = tern, os = { time = function() return now end },
		string = string, math = math, table = table, utf8 = utf8, type = type,
		tostring = tostring, tonumber = tonumber, error = error, pcall = pcall, assert = assert,
	},
})()

local agent = { pane = 7, pid = 42, state = "working", cwd = "C:/work", command = "claude", last_message = "Private reply" }
local pane = { title = "Build" }
local cx = { agents = {}, session = {}, layout = {} }
local calls, focused, status = {}, nil, "accepted"
local starts = {}
local agents = { agent, { pane = 8, pid = 91, state = "idle", title = "Elsewhere" } }
local notices = {}
function cx:notify(opts)
	table.insert(notices, opts)
	return true
end
function cx.agents:list() return agents end
function cx.session:pane(id) return id == agent.pane and pane or nil end
function cx.layout:focus(id) focused = id end
function cx.session:focused() return focused end
function cx.agents:try_ask(id, text)
	table.insert(calls, { id, text })
	if status == "throw" then error("Private failure") end
	return { status = status }
end
function cx.agents:start(opts)
	table.insert(starts, opts)
	if status == "throw" then error("Private failure") end
	return 8
end
local function tick()
	local fn = assert(timer)
	timer = nil
	fn(cx)
end
tick()
local card = "box/" .. fs.list("box")[1]
local first = decode(files[card])
assert(#first.agents == 1, "a pane in another window appeared here")
agents[2] = nil
local listed = first.agents[1]
assert(first.v == 2 and first.connection == connection and listed.pane == 7 and listed.pid == 42 and listed.revision == 1)
assert(not files[card]:find(agent.last_message, 1, true) and not files[card]:find(digest(agent.last_message), 1, true))
now += 5
tick()
assert(decode(files[card]).agents[1].revision == 1, "a heartbeat is not a reply")
agent.last_message = string.rep("é", 20001)
agent.delivery_error = "Private failure"
events.agent_state({}, cx)
local changed = decode(files[card]).agents[1]
assert(changed.failed and changed.revision == 2 and not files[card]:find("Private") and not changed.said)
agent.delivery_error = nil

local serial = 0
local function request(op, changes, stop)
	serial += 1
	local stem = "box/" .. first.window .. "." .. serial
	local msg = {
		v = 2, bridge = 2, connection = connection, window = first.window, at = now * 1000, ["until"] = now * 1000 + 5000, op = op,
		pane = listed.pane, pid = listed.pid, omp = listed.omp or "", tab = listed.title,
		command_hash = digest(listed.command or ""), cwd = listed.cwd, text = op == "send" and "Run tests" or "",
	}
	for key, value in changes or {} do msg[key] = value end
	files[stem .. ".msg"] = encode(msg)
	if stop then files[stem .. ".stop"] = "" end
	tick()
	local yes, no = files[stem .. ".yes"], files[stem .. ".no"]
	assert(not files[stem .. ".msg"] and ((yes == nil) ~= (no == nil)), "expected exactly one receipt for " .. op)
	return decode(yes or no), stem .. ".yes"
end

for _, result in { "accepted", "queued", "busy", "exited", "throw" } do
	status = result
	local before = #calls
	local reply = request("send")
	tick()
	assert(#calls == before + 1 and calls[#calls][1] == 7 and calls[#calls][2] == "Run tests")
	if status == "throw" then
		assert(reply.uncertain and not reply.status and not reply.why)
	elseif status == "busy" or status == "exited" then
		assert(reply.why and not reply.status)
	else
		assert(reply.status == status)
	end
end
status = "accepted"
local new = { text = "Check the build", command = "codex", cwd = "C:/work" }
assert(request("new", new, true).why and #starts == 0)
assert(request("new", new).pane == 8)
assert(starts[1].prompt == new.text and starts[1].command == new.command and starts[1].cwd == new.cwd and starts[1].how == "tab")
status = "throw"
local uncertain = request("new", new)
tick()
assert(uncertain.uncertain and not uncertain.pane and not uncertain.why and #starts == 2)
status = "accepted"
assert(request("show").shown and focused == 7 and #notices == 0)
assert(request("show", { notify = true }).notified and #notices == 1 and notices[1].pane == 7)
assert(not notices[1].sound and not notices[1].body and not notices[1].title:find("Build"))
focused = nil
local count = #calls
assert(request("send", nil, true).why)
assert(request("send", { at = (now - 31) * 1000 }).why)
assert(request("send", { ["until"] = now * 1000 - 1 }).why)
assert(request("send", { bridge = 1 }).why)
assert(request("send", { v = 1 }).why)
assert(request("send", { connection = string.rep("b", 32) }).why)
assert(request("send", { ["until"] = false }).why)
agent.state = "waiting_input"
assert(request("send").why)
agent.state = "working"
for _, op in { "read", "send", "show" } do
	for key, value in { window = "other", pane = 8, pid = 99, command_hash = digest("codex"),
		cwd = "C:/other", tab = "Other", omp = "other.jsonl" } do
		local reply = request(op, { [key] = value })
		assert(reply.why and not reply.said and not reply.status and not reply.shown, op .. " accepted changed " .. key)
	end
	agent.pid = nil
	assert(request(op, { pid = 0 }).why, op .. " without a verified process")
	agent.pid = 42
	agents[2] = table.clone(agent)
	assert(request(op).why, op .. " with an ambiguous pane")
	agents[2] = nil
	agent.state = "exited"
	assert(request(op).why, op .. " on an exited agent")
	agent.state = "working"
end
assert(#calls == count and focused == nil, "a refused request reached the agent or the layout")

local reply, path = request("read")
assert(reply.said == string.rep("é", 20000), "read must stop at a character boundary")
now += 31
tick()
assert(not files[path], "uncollected reply did not expire")
local _, pending = request("read")
assert(files[pending])
loaded = nil
tick()
assert(not files[pending] and not files[card])
loaded = source:gsub(connection, string.rep("b", 32))
events.agent_state(nil, cx)
assert(not files[card], "the previous connection survived reinstall")
loaded = source
tick()
assert(files[card])
events.unload()
assert(not files[card])
print("Tern bridge passed", serial, "mock requests")
