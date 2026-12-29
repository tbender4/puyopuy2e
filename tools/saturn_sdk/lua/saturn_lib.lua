-- tools/saturn_sdk/lua/saturn_lib.lua
-- Composable coroutine-based Saturn test library for BizHawk (driven by hawk.py).
-- Eliminates hardcoded cold-boot frame guesses, duplicate RAM helpers, and stale g_master offsets.
local S = dofile(CTX.SDK .. 'lua/saturn_syms.lua')
local D = 'Work Ram High'

local sat = { S = S, frame = 0 }
local log = io.open(CTX.OUT .. 'log.txt', 'w')

function sat.logf(fmt, ...)
  local line = string.format('[f=%05d] ' .. fmt, sat.frame, ...)
  log:write(line .. '\n'); log:flush()
end

function sat.u8(off)  return memory.read_u8(off, D) end
function sat.u16(off) return memory.read_u16_be(off, D) end
function sat.u32(off) return memory.read_u32_be(off, D) end
function sat.state()  return sat.u16(S.WRH.GAME_STATE) end
function sat.fc()     return sat.u8(S.WRH.FRAME_COUNTER) end

function sat.assert(cond, msg)
  if not cond then error('ASSERT FAILED [f=' .. sat.frame .. ']: ' .. tostring(msg), 2) end
end

function sat.find_pair(player_id)
  player_id = player_id or 0
  for t = S.WRH.TASK_POOL_START, S.WRH.TASK_POOL_END - 0x80, 0x80 do
    if sat.u32(t + 0x10) == S.FN.PAIR_TASK and sat.u8(t + 0x1c) == player_id then
      return t
    end
  end
  return nil
end

-- Dynamically resolves g_master from BOT_ENTRY_TABLE[3] (0x060D803C) so recompiles never break offsets.
function sat.bot_state()
  local ptr = sat.u32(S.WRH.BOT_ENTRY_TABLE + 0x0C)
  sat.assert(ptr >= 0x060D8030 and ptr < 0x060E3000, string.format('bad g_master ptr 0x%08x', ptr))
  local gm = ptr - 0x06000000
  return {
    addr       = ptr,
    active     = sat.u8(gm + 0),
    slave      = sat.u8(gm + 1),
    plan_valid = sat.u8(gm + 4),
    plan_x     = sat.u8(gm + 5),
    plan_rot   = sat.u8(gm + 6),
    replanned  = sat.u8(gm + 8),
  }
end

function sat.step(buttons)
  coroutine.yield(buttons or {})
end

function sat.wait(n)
  for _ = 1, n do sat.step({}) end
end

function sat.tap(btn, hold, after)
  hold = hold or 8
  local b = { ['P1 ' .. btn] = true }
  for _ = 1, hold do sat.step(b) end
  if after and after > 0 then sat.wait(after) end
end

function sat.hold_tap(hold_btn, tap_btn, pre, tap_len, post)
  pre = pre or 10; tap_len = tap_len or 6; post = post or 2
  local bh = { ['P1 ' .. hold_btn] = true }
  local bb = { ['P1 ' .. hold_btn] = true, ['P1 ' .. tap_btn] = true }
  for _ = 1, pre do sat.step(bh) end
  for _ = 1, tap_len do sat.step(bb) end
  for _ = 1, post do sat.step(bh) end
end

function sat.wait_state(target, settle, timeout)
  settle = settle or 30; timeout = timeout or 3600
  local seen = 0
  for _ = 1, timeout do
    sat.step({})
    if sat.state() == target then
      seen = seen + 1
      if seen >= settle then return end
    else
      seen = 0
    end
  end
  error(string.format('timeout waiting for state 0x%04x (cur=0x%04x)', target, sat.state()))
end

function sat.wait_until(pred, desc, timeout)
  timeout = timeout or 3600
  for _ = 1, timeout do
    sat.step({})
    if pred() then return end
  end
  error('timeout waiting for ' .. tostring(desc))
end

function sat.screenshot(name)
  client.screenshot(CTX.OUT .. name)
end

-- Navigate from Title (state 0x02) -> Mode Select -> 1P 3-card screen -> card ('practice'|'normal'|'tsuu')
function sat.enter_1p_card(card, up_start)
  sat.wait_state(S.STATE.TITLE, 120, 4000)
  sat.tap('Start', 8, 220)   -- Title -> Mode Select (1 PLAYER)
  sat.tap('C', 8, 200)       -- 1 PLAYER -> 3-card screen (opens on NORMAL)
  if card == 'practice' then
    sat.tap('Left', 8, 40)
  elseif card == 'tsuu' then
    sat.tap('Right', 8, 40)
  end
  if up_start then
    sat.hold_tap('Up', 'Start')
  else
    sat.tap('Start', 8, 20)
  end
  sat.wait(30)
end

-- Trigger Saturn A+B+C+Start soft reset and wait until Title (state 0x02) comes back cleanly.
function sat.soft_reset()
  local combo = { ['P1 A'] = true, ['P1 B'] = true, ['P1 C'] = true, ['P1 Start'] = true }
  for _ = 1, 12 do sat.step(combo) end
  sat.wait(120)
  sat.wait_state(S.STATE.TITLE, 120, 3600)
end

-- Watch autonomous P1 play for `target_pieces` pieces; returns {pieces, lag, frames, solved}.
function sat.watch_battle(target_pieces, timeout)
  timeout = timeout or 4500
  sat.wait_until(function() return sat.find_pair(0) ~= nil end, 'first P1 falling pair', timeout)
  local pieces, lag, frames, solved_n = 0, 0, 0, 0
  local last_task, last_fc, solved = 0, nil, false
  for _ = 1, timeout do
    sat.step({})
    local p = sat.find_pair(0)
    local fc = sat.fc()
    if p then
      frames = frames + 1
      if last_fc ~= nil and fc == last_fc then lag = lag + 1 end
      if p ~= last_task then
        last_task = p; solved = false; pieces = pieces + 1
      end
      local bs = sat.bot_state()
      if bs.plan_valid == 1 and not solved then
        solved = true; solved_n = solved_n + 1
      end
      if pieces >= target_pieces and solved then
        return { pieces = pieces, lag = lag, frames = frames, solved = solved_n }
      end
    else
      last_task = 0  -- Saturn first-fit allocator immediately reuses freed task slots (Invariant #5)
    end
    last_fc = fc
  end
  error(string.format('timeout watching battle (pieces=%d/%d lag=%d/%d)', pieces, target_pieces, lag, frames))
end

-- Wrap a coroutine script function into a standard BizHawk drive.lua job table.
function sat.job(max_frames, fn)
  local co = coroutine.create(function()
    fn(sat)
    log:flush()
    if CTX.DONE then
      local df = io.open(CTX.DONE, 'w')
      if df then df:close() end
    end
    client.exit()
  end)
  return {
    FRAMES = max_frames,
    PRESS = {},
    INPUT = function(i)
      sat.frame = i
      if coroutine.status(co) == 'dead' then return {} end
      local ok, res = coroutine.resume(co)
      if not ok then error(res, 0) end
      if i == max_frames and coroutine.status(co) ~= 'dead' then
        error(string.format('sat.job reached max_frames (%d) without finishing', max_frames), 0)
      end
      return res or {}
    end,
  }
end

return sat
