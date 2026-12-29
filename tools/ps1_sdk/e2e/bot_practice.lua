-- E2E: Practice Up+Start -> manual Beginner course pick (CARD_SET==3 keeps bot ON) -> 0-lag autonomous play.
local ps1 = dofile(CTX.SDK .. 'lua/ps1_lib.lua')
local S = ps1.S

return ps1.job(10000, function()
  ps1.enter_1p_card('practice', true)
  local bs1 = ps1.bot_state()
  ps1.assert(bs1.active == 1, 'Practice Up+Start must enable PS1 bot')
  ps1.wait(90)
  ps1.tap('D-Pad Left', 8, 30) -- Beginner course
  ps1.tap('○', 8, 30)          -- normal confirm on course sub-screen must keep bot active
  local bs2 = ps1.bot_state()
  ps1.assert(bs2.active == 1, 'Course confirm (CARD_SET==3) must preserve bot active state')
  local res = ps1.watch_battle(6, 5000)
  ps1.assert(res.lag == 0, string.format('Practice lag=%d/%d', res.lag, res.frames))
  ps1.assert(res.slices > 0, 'expected VSync-idle slices > 0')
  ps1.screenshot('practice_bot.png')
  ps1.logf('PASS bot_practice: pieces=%d solved=%d lag=%d/%d slices=%d max_line=%d deadlines=%d',
    res.pieces, res.solved, res.lag, res.frames, res.slices, res.max_scanline, res.deadline_hits)
end)
