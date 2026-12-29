-- E2E: Tsuu Up+Start -> blank memcard DATA 1 -> manual Tsuu char select -> 0-lag autonomous play.
local ps1 = dofile(CTX.SDK .. 'lua/ps1_lib.lua')
local S = ps1.S

return ps1.job(14000, function()
  ps1.enter_1p_card('tsuu', true)
  local bs = ps1.bot_state()
  ps1.assert(bs.active == 1, 'Tsuu Up+Start must enable PS1 bot')
  ps1.logf('Tsuu card confirmed, active=%d; waiting for memcard notice', bs.active)
  ps1.wait(540)
  ps1.tap('○', 8, 120)         -- dismiss blank memory card notice
  ps1.tap('D-Pad Down', 8, 60) -- move to DATA 1
  ps1.tap('○', 8, 60)          -- confirm DATA 1 new game
  ps1.wait_until(function() return ps1.find_task(S.FN.TSUU_SEL_TASK) ~= nil end, 'Tsuu char select', 2500)
  ps1.logf('Tsuu char select active; picking rival')
  ps1.wait(60)
  ps1.tap('○', 8, 30)          -- manual pick first Tsuu rival
  local res = ps1.watch_battle(6, 7000)
  ps1.assert(res.lag == 0, string.format('Tsuu lag=%d/%d', res.lag, res.frames))
  ps1.assert(res.slices > 0, 'expected VSync-idle slices > 0')
  ps1.screenshot('tsuu_bot.png')
  ps1.logf('PASS bot_tsuu: pieces=%d solved=%d lag=%d/%d slices=%d max_line=%d deadlines=%d',
    res.pieces, res.solved, res.lag, res.frames, res.slices, res.max_scanline, res.deadline_hits)
end)
