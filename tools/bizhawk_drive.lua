-- tools/bizhawk_drive.lua
-- Shared BizHawk Lua job driver for Saturn and PS1 SDKs (copied per run by bizhawk_sdk.py with __JOB__ substituted).
-- Job fields (all optional except FRAMES and PRESS):
--   FRAMES; PRESS = {{from, to, every, len, button}, ...}; POKES = {{from, to, every, addr, value, len, domain}, ...}
--   SHOT_EVERY, SHOT_FROM, SHOTS = {frame, ...}; SHOT_IF = {addr, value, every} (default dump domain byte == value)
--   LOAD / SAVE + SAVE_AT: savestate path prefixes (the tag is appended: <prefix>_<tag>.State)
--   AUTO = {addr, value, button, gap}: press button for 8 frames when the byte equals value (at most every gap frames)
--   DUMPS = {frame, ...} with DOMS = {domain, ...}: raw memory dumps next to the screenshots
--   EACH = function(frame): called after every frame
--   INPUT = function(frame): returns extra buttons for this frame or nil; PRESS is P1 only
-- Any Lua error is written to __JOB__.err and closes the emulator immediately.
local function main()
local job = dofile("__JOB__")
local out = job.OUT
local poke_dom = (CTX and CTX.POKE_DOM) or "Work Ram High"
local dump_dom = (CTX and CTX.DUMP_DOM) or "Work Ram High"
client.speedmode(6400)
if job.LOAD then savestate.load(job.LOAD .. "_" .. job.TAG .. ".State") end
local shots, dumps = {}, {}
for _, s in ipairs(job.SHOTS or {}) do shots[s] = true end
for _, d in ipairs(job.DUMPS or {}) do dumps[d] = true end
local last = -10000
for i = 1, job.FRAMES do
  local b = {}
  for _, p in ipairs(job.PRESS) do
    if i >= p[1] and i <= p[2] and (i - p[1]) % p[3] < p[4] then b["P1 " .. p[5]] = true end
  end
  if job.AUTO and memory.read_u8(job.AUTO[1], dump_dom) == job.AUTO[2] and i - last > job.AUTO[4] then last = i end
  if job.AUTO and i - last < 8 then b["P1 " .. job.AUTO[3]] = true end
  if job.INPUT then for k, v in pairs(job.INPUT(i) or {}) do b[k] = v end end
  joypad.set(b)
  for _, q in ipairs(job.POKES or {}) do
    if i >= q[1] and i <= q[2] and (i - q[1]) % q[3] == 0 then
      for k = 0, (q[6] or 1) - 1 do memory.write_u8(q[4] + k, q[5], q[7] or poke_dom) end
    end
  end
  emu.frameadvance()
  if job.EACH then job.EACH(i) end
  if job.SAVE_AT == i then savestate.save(job.SAVE .. "_" .. job.TAG .. ".State") end
  if job.SHOT_IF and i % job.SHOT_IF[3] == 0 and memory.read_u8(job.SHOT_IF[1], dump_dom) == job.SHOT_IF[2] then
    client.screenshot(out .. string.format("f%06d.png", i))
  end
  if shots[i] or (job.SHOT_EVERY and i >= (job.SHOT_FROM or 0) and i % job.SHOT_EVERY == 0) then
    client.screenshot(out .. string.format("f%05d.png", i))
  end
  if dumps[i] then
    for _, dom in ipairs(job.DOMS or {dump_dom}) do
      local f = io.open(out .. string.format("f%05d_%s.bin", i, dom:gsub(" ", "_")), "wb")
      local n = memory.getmemorydomainsize(dom)
      for a = 0, n - 1, 4096 do
        local t = memory.readbyterange(a, math.min(4096, n - a), dom); local s = {}
        for k = 0, math.min(4096, n - a) - 1 do s[#s + 1] = string.char(t[k] or 0) end
        f:write(table.concat(s))
      end
      f:close()
    end
  end
end
end
local ok, err = pcall(main)
if not ok then
  local f = io.open("__JOB__.err", "w"); f:write(tostring(err)); f:close()
end
io.open("__JOB__.done", "w"):close()
client.exit()
