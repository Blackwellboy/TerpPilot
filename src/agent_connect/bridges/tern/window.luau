-- TerpPilot bridge for Tern. `python src/terppilot.py connect tern` puts it here, `disconnect tern` takes it away.
--
-- It tells TerpPilot which agents this window has and whether they work or wait for you, hands over the messages you
-- ask TerpPilot to send, brings an agent to the front and starts one. It types into no shell, answers no approval,
-- closes nothing and opens no port: both sides only use this plugin's data folder.
local BOX = tern.plugin.data
local CONNECTION = "__TERPPILOT_CONNECTION__"
local EVERY, BEAT, FRESH, MOST = 400, 4, 30, 256 * 1024
local me = string.format("%d-%d", os.time(), math.random(1, 2 ^ 30))
local card = BOX .. "/" .. me .. ".json"
local shown, beat = "", 0
local revisions = {}
local reads = {}
local path = tern.plugin.dir .. "/window.luau"
local function installed()
	local ok, source = pcall(tern.fs.read, path, MOST)
	return ok and #CONNECTION == 32 and string.match(CONNECTION, "^[a-f0-9]+$") ~= nil
		and string.find(source, 'local CONNECTION = "' .. CONNECTION .. '"', 1, true) ~= nil
end

local function retire()
	for reply in reads do
		pcall(tern.fs.remove, reply)
		reads[reply] = nil
	end
	pcall(tern.fs.remove, card)
	shown, beat = "", 0
end

local function rows(cx)
	local out, current = {}, {}
	for _, a in cx.agents:list() do
		local pane = cx.session:pane(a.pane)
		-- agents:list() spans sessions. Only advertise panes this window can select.
		if not pane then
			continue
		end
		-- Keep the comparison in this VM. The shared card needs only a change counter.
		local old = revisions[a.pane]
		local digest = tern.sha256(a.last_message or "")
		local revision = old and old.revision or 0
		if not old or old.digest ~= digest then
			revision += 1
		end
		current[a.pane] = { digest = digest, revision = revision }
		table.insert(out, {
			pane = a.pane,
			title = pane.title or "",
			command = a.command,
			model = a.model,
			cwd = a.cwd,
			state = a.state,
			revision = revision,
			failed = a.delivery_error ~= nil,
			pid = a.pid,
			omp = a.omp_session_file,
		})
	end
	revisions = current
	return tern.json.array(out)
end

local function publish(cx)
	if not installed() then
		retire()
		return
	end
	local list = rows(cx)
	local text = tern.json.encode(list)
	if text == shown and os.time() - beat < BEAT then
		return
	end
	tern.fs.write(card, tern.json.encode({ v = 2, connection = CONNECTION, window = me, at = os.time(), agents = list }))
	shown, beat = text, os.time()
end

local does = {}

local function recipient(m, cx)
	local agent
	for _, a in cx.agents:list() do
		if a.pane == m.pane then
			if agent then
				error("that pane is ambiguous", 0)
			end
			agent = a
		end
	end
	if not agent or agent.state == "exited" then
		error("that agent is closed", 0)
	end
	local pane = cx.session:pane(m.pane)
	if not pane or not agent.pid or agent.pid <= 0 or agent.pid ~= m.pid
		or (agent.omp_session_file or "") ~= m.omp or (agent.cwd or "") ~= m.cwd
		or (pane.title or "") ~= m.tab or tern.sha256(agent.command or "") ~= m.command_hash then
		error("that agent changed", 0)
	end
	return agent
end

function does.read(m, cx)
	local text = recipient(m, cx).last_message or ""
	local cut = utf8.offset(text, 20001)
	return { said = cut and string.sub(text, 1, cut - 1) or text }
end

function does.send(m, cx)
	local agent = recipient(m, cx)
	-- A waiting question would take these words for its answer.
	if agent.state == "waiting_input" then
		error("it waits for you there. Answer that in Tern first", 0)
	end
	local ok, got = pcall(function()
		return cx.agents:try_ask(m.pane, m.text)
	end)
	if not ok then
		return { uncertain = true }
	elseif got.status == "busy" then
		error("it still has another message waiting", 0)
	elseif got.status == "exited" then
		error("that agent is closed", 0)
	elseif got.status ~= "accepted" and got.status ~= "queued" then
		return { uncertain = true }
	end
	return { status = got.status }
end

function does.show(m, cx)
	recipient(m, cx)
	cx.layout:focus(m.pane)
	local shownHere = cx.session:focused() == m.pane
	local notified = false
	if shownHere and m.notify then
		-- A click targets this pane. No window title or message in an OS notification.
		local ok, posted = pcall(function()
			return cx:notify({ title = "Open the selected Tern tab", pane = m.pane, sound = false })
		end)
		notified = ok and posted == true
	end
	return { shown = shownHere, notified = notified }
end

function does.new(m, cx)
	local ok, pane = pcall(function()
		return cx.agents:start({ prompt = m.text, cwd = m.cwd, command = m.command, how = "tab" })
	end)
	return ok and { pane = pane } or { uncertain = true }
end

local function collect(cx)
	-- The reader deletes its reply. Expire uncollected text if it went away.
	for path, expires in reads do
		if os.time() >= expires then
			pcall(tern.fs.remove, path)
			reads[path] = nil
		end
	end
	for _, name in tern.fs.list(BOX) do
		if string.sub(name, 1, #me + 1) == me .. "." and string.sub(name, -4) == ".msg" then
			local file = BOX .. "/" .. name
			local read, raw = pcall(tern.fs.read, file, MOST)
			-- Whoever deletes it owns it. If the sender was quicker, it took the message back.
			if read and tern.fs.exists(file) and pcall(tern.fs.remove, file) then
				local stem = string.sub(file, 1, -5)
				local ok, answer = pcall(function()
					local m = tern.json.decode(raw)
					if m.v ~= 2 or m.bridge ~= 2 or m.connection ~= CONNECTION or not installed() or m.window ~= me or not does[m.op] then
						error("it was meant for another window", 0)
					elseif type(m.at) ~= "number" or type(m["until"]) ~= "number"
						or math.abs(os.time() - m.at / 1000) > FRESH or os.time() * 1000 >= m["until"] then
						error("it was too old", 0)
					elseif tern.fs.exists(stem .. ".stop") then
						error("stopped before dispatch", 0)
					end
					return does[m.op](m, cx)
				end)
				local back = stem .. (ok and ".yes" or ".no")
				if ok and answer.said then
					reads[back] = os.time() + FRESH
				end
				tern.fs.write(back, tern.json.encode(ok and answer or { why = tostring(answer) }))
			end
		end
	end
end

local function tick(cx)
	tern.timer(EVERY, tick)
	if not installed() then
		retire()
	elseif cx then
		collect(cx)
		publish(cx)
	end
end

tern.on("agent_state", function(_, cx)
	publish(cx)
end)
tern.on("unload", retire)
tern.timer(EVERY, tick)
