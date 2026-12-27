-- TerpPilot bridge for Tern. `python src/terppilot.py connect tern` puts it here, `disconnect tern` takes it away.
--
-- It tells TerpPilot which agents this window has and whether they work or wait for you, hands over the messages you
-- ask TerpPilot to send, brings an agent to the front and starts one. It types into no shell, answers no approval,
-- closes nothing and opens no port: both sides only use this plugin's data folder.
local BOX = tern.plugin.data
local EVERY, BEAT, FRESH, MOST = 400, 4, 30, 256 * 1024
local me = string.format("%d-%d", os.time(), math.random(1, 2 ^ 30))
local card = BOX .. "/" .. me .. ".json"
local shown, beat = "", 0

local function rows(cx)
	local out = {}
	for _, a in cx.agents:list() do
		local pane = cx.session:pane(a.pane)
		table.insert(out, {
			pane = a.pane,
			title = pane and pane.title or "",
			command = a.command,
			model = a.model,
			cwd = a.cwd,
			state = a.state,
			-- Only whether it is another text than before. The text itself goes out when it is asked for, and stays in no file.
			mark = a.last_message and string.sub(tern.sha256(a.last_message), 1, 16),
			pid = a.pid,
			omp = a.omp_session_file,
		})
	end
	return tern.json.array(out)
end

local function publish(cx)
	local list = rows(cx)
	local text = tern.json.encode(list)
	if text == shown and os.time() - beat < BEAT then
		return
	end
	tern.fs.write(card, tern.json.encode({ v = 1, window = me, at = os.time(), agents = list }))
	shown, beat = text, os.time()
end

local does = {}

function does.send(m, cx)
	local agent
	for _, a in cx.agents:list() do
		if a.pane == m.pane then
			agent = a
		end
	end
	if not agent or agent.state == "exited" then
		error("that agent is closed", 0)
	end
	-- A waiting question would take these words for its answer.
	if agent.state == "waiting_input" then
		error("it waits for you there. Answer that in Tern first", 0)
	end
	local got = cx.agents:try_ask(m.pane, m.text)
	if got.status == "busy" then
		error("it still has another message waiting", 0)
	elseif got.status ~= "accepted" and got.status ~= "queued" then
		error("that agent is closed", 0)
	end
	return { status = got.status }
end

function does.said(m, cx)
	for _, a in cx.agents:list() do
		if a.pane == m.pane then
			return { said = string.sub(a.last_message or "", 1, 100000) }
		end
	end
	error("that agent is closed", 0)
end

function does.show(m, cx)
	if not cx.session:pane(m.pane) then
		error("that agent is closed", 0)
	end
	cx.layout:focus(m.pane)
	return { shown = cx.session:focused() == m.pane }
end

function does.new(m, cx)
	return { pane = cx.agents:start({ prompt = m.text, cwd = m.cwd, command = m.command, how = "tab" }) }
end

local function collect(cx)
	for _, name in tern.fs.list(BOX) do
		if string.sub(name, 1, #me + 1) == me .. "." and string.sub(name, -4) == ".msg" then
			local file = BOX .. "/" .. name
			local read, raw = pcall(tern.fs.read, file, MOST)
			-- Whoever deletes it owns it. If the sender was quicker, it took the message back.
			if pcall(tern.fs.remove, file) and read then
				local ok, answer = pcall(function()
					local m = tern.json.decode(raw)
					if m.v ~= 1 or m.window ~= me or not does[m.op] then
						error("it was meant for another window", 0)
					elseif math.abs(os.time() - m.at / 1000) > FRESH then
						error("it was too old", 0)
					end
					return does[m.op](m, cx)
				end)
				local back = string.sub(file, 1, -5) .. (ok and ".yes" or ".no")
				tern.fs.write(back, tern.json.encode(ok and answer or { why = tostring(answer) }))
			end
		end
	end
end

local function tick(cx)
	tern.timer(EVERY, tick)
	if cx then
		collect(cx)
		publish(cx)
	end
end

tern.on("agent_state", function(_, cx)
	publish(cx)
end)
tern.on("unload", function()
	pcall(tern.fs.remove, card)
end)
tern.timer(EVERY, tick)
