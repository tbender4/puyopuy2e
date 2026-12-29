-- tools/ps1_sdk/lua/ps1_lib.lua
-- Composable coroutine-based PS1 test library for BizHawk Nymashock (driven by hawk.py).
-- Uses System Bus physical addresses (S.PHYS.*) and DualShock button names.
local S = dofile(CTX.SDK .. 'lua/ps1_syms.lua')
local D = 'System Bus'

local ps1 = { S = S, frame = 0 }
local log = io.open(CTX.OUT .. 'log.txt', 'w')

function ps1.logf(fmt, ...)
  local line = string.format('[f=%05d] ' .. fmt, ps1.frame, ...)
  log:write(line .. '\n'); log:flush()
end

function ps1.u8(off)  return memory.read_u8(off, D) end
function ps1.u16(off) return memory.read_u16_le(off, D) end
function ps1.u32(off) return memory.read_u32_le(off, D) end
function ps1.state()  return ps1.u16(S.PHYS.GAME_STATE) end
function ps1.fc()     return ps1.u8(S.PHYS.FRAME_COUNTER) end

function ps1.assert(cond, msg)
  if not cond then error('ASSERT FAILED [f=' .. ps1.frame .. ']: ' .. tostring(msg), 2) end
end

function ps1.find_task(fn_addr, pred)
  for t = S.PHYS.TASK_POOL_START, S.PHYS.TASK_POOL_END - 0x80, 0x80 do
    if ps1.u32(t + 0x10) == fn_addr and (not pred or pred(t)) then
      return t
    end
  end
  return nil
end

function ps1.find_pair(player_id)
  player_id = player_id or 0
  return ps1.find_task(S.FN.PAIR_TASK, function(t) return ps1.u16(t + 0x7e) == player_id end)
end

-- Dynamically resolves g_master from BOT_ENTRY_TABLE[4] so recompiles never break offsets.
function ps1.bot_state()
  local magic = ps1.u32(S.PHYS.BOT_ENTRY_TABLE + 0x14)
  ps1.assert(magic == 0x50533142, string.format('PUYOBOT.BIN not loaded (magic=0x%08x)', magic))
  local ptr = ps1.u32(S.PHYS.BOT_ENTRY_TABLE + 0x10)
  ps1.assert(ptr >= 0x801F4000 and ptr < 0x801FE000, string.format('bad g_master ptr 0x%08x', ptr))
  local gm = ptr & 0x1FFFFF
  return {
    addr          = ptr,
    active        = ps1.u8(gm + 0),
    search_phase  = ps1.u8(gm + 1),
    plan_valid    = ps1.u8(gm + 4),
    plan_x        = ps1.u8(gm + 5),
    plan_rot      = ps1.u8(gm + 6),
    replanned     = ps1.u8(gm + 8),
    slices_total  = ps1.u32(gm + 0x24),
    max_scanline  = ps1.u32(gm + 0x28),
    deadline_hits = ps1.u32(gm + 0x2C),
  }
end

function ps1.step(buttons)
  coroutine.yield(buttons or {})
end

function ps1.wait(n)
  for _ = 1, n do ps1.step({}) end
end

function ps1.tap(btn, hold, after)
  hold = hold or 8
  local b = { ['P1 ' .. btn] = true }
  for _ = 1, hold do ps1.step(b) end
  if after and after > 0 then ps1.wait(after) end
end

function ps1.hold_tap(hold_btn, tap_btn, pre, tap_len, post)
  pre = pre or 10; tap_len = tap_len or 6; post = post or 2
  local bh = { ['P1 ' .. hold_btn] = true }
  local bb = { ['P1 ' .. hold_btn] = true, ['P1 ' .. tap_btn] = true }
  for _ = 1, pre do ps1.step(bh) end
  for _ = 1, tap_len do ps1.step(bb) end
  for _ = 1, post do ps1.step(bh) end
end

function ps1.wait_state(target, settle, timeout)
  settle = settle or 30; timeout = timeout or 4500
  local seen = 0
  for _ = 1, timeout do
    ps1.step({})
    if ps1.state() == target then
      seen = seen + 1
      if seen >= settle then return end
    else
      seen = 0
    end
  end
  error(string.format('timeout waiting for state 0x%04x (cur=0x%04x)', target, ps1.state()))
end

function ps1.wait_until(pred, desc, timeout)
  timeout = timeout or 4500
  for _ = 1, timeout do
    ps1.step({})
    if pred() then return end
  end
  error('timeout waiting for ' .. tostring(desc))
end

function ps1.screenshot(name)
  client.screenshot(CTX.OUT .. name)
end

-- Navigate from Title (state 0x02) -> Mode Select -> 1P 3-card screen -> card ('practice'|'normal'|'tsuu')
function ps1.enter_1p_card(card, up_start)
  ps1.wait_state(S.STATE.TITLE, 240, 4500)
  ps1.tap('Start', 8, 200)     -- Title -> Mode Select (1 PLAYER)
  ps1.wait_state(S.STATE.MODE_SELECT, 20, 1200)
  ps1.tap('○', 8, 120)         -- 1 PLAYER -> 3-card screen (opens on NORMAL)
  ps1.wait_state(S.STATE.CARD_3_WAIT, 30, 1200)
  if card == 'practice' then
    ps1.tap('D-Pad Left', 8, 40)
  elseif card == 'tsuu' then
    ps1.tap('D-Pad Right', 8, 40)
  end
  if up_start then
    ps1.hold_tap('D-Pad Up', 'Start')
  else
    ps1.tap('Start', 8, 20)
  end
  ps1.wait(30)
end

-- Watch autonomous P1 play for `target_pieces` pieces; returns {pieces, lag, frames, solved}.
function ps1.watch_battle(target_pieces, timeout)
  timeout = timeout or 4500
  ps1.wait_until(function() return ps1.find_pair(0) ~= nil end, 'first P1 falling pair', timeout)
  local pieces, lag, frames, solved_n = 0, 0, 0, 0
  local last_count, last_fc, solved = -1, nil, false
  for _ = 1, timeout do
    ps1.step({})
    local p = ps1.find_pair(0)
    local fc = ps1.fc()
    if p then
      frames = frames + 1
      if last_fc ~= nil and fc == last_fc then lag = lag + 1 end
      local cnt = ps1.u16(S.PHYS.PIECE_COUNT)
      if cnt ~= last_count then
        last_count = cnt; solved = false; pieces = pieces + 1
      end
      local bs = ps1.bot_state()
      if bs.plan_valid == 1 and not solved then
        solved = true; solved_n = solved_n + 1
      end
      if pieces >= target_pieces and solved then
        return {
          pieces = pieces, lag = lag, frames = frames, solved = solved_n,
          slices = bs.slices_total, max_scanline = bs.max_scanline, deadline_hits = bs.deadline_hits,
        }
      end
    end
    last_fc = fc
  end
  error(string.format('timeout watching battle (pieces=%d/%d lag=%d/%d)', pieces, target_pieces, lag, frames))
end

-- Wrap a coroutine script function into a standard BizHawk drive.lua job table.
function ps1.job(max_frames, fn)
  local co = coroutine.create(function()
    fn(ps1)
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
      ps1.frame = i
      if coroutine.status(co) == 'dead' then return {} end
      local ok, res = coroutine.resume(co)
      if not ok then error(res, 0) end
      if i == max_frames and coroutine.status(co) ~= 'dead' then
        error(string.format('ps1.job reached max_frames (%d) without finishing', max_frames), 0)
      end
      return res or {}
    end,
  }
end

return ps1
