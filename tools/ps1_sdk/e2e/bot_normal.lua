-- E2E: Normal mode Up+Start -> manual Tower rival select -> 0-lag autonomous play + VSync scheduler check.
local ps1 = dofile(CTX.SDK .. 'lua/ps1_lib.lua')
local S = ps1.S

return ps1.job(14000, function()
  ps1.enter_1p_card('normal', true)
  ps1.wait_until(function()
    return ps1.find_task(S.FN.TOWER_TASK, function(t) return ps1.u16(t + 0x14) == 22 end) ~= nil
  end, 'Tower screen after Normal Up+Start', 1500)
  local bs = ps1.bot_state()
  ps1.assert(bs.active == 1, 'Normal Up+Start must enable PS1 bot')
  ps1.logf('Tower ready, active=%d; picking rival', bs.active)
  ps1.wait(80)
  ps1.tap('○', 8, 30)  -- manual pick rival on Tower screen
  local res = ps1.watch_battle(8, 7000)
  ps1.assert(res.lag == 0, string.format('expected 0 lag frames, got %d/%d', res.lag, res.frames))
  ps1.assert(res.slices > 0, 'expected VSync-idle Scratchpad slices > 0')
  ps1.screenshot('normal_bot.png')
  ps1.logf('PASS bot_normal: pieces=%d solved=%d lag=%d/%d slices=%d max_line=%d deadlines=%d',
    res.pieces, res.solved, res.lag, res.frames, res.slices, res.max_scanline, res.deadline_hits)
end)
