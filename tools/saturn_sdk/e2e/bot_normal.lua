-- E2E: Normal mode Up+Start -> manual Tower rival select -> 0-lag autonomous play.
local sat = dofile(CTX.SDK .. 'lua/saturn_lib.lua')
local S = sat.S

return sat.job(9000, function()
  sat.enter_1p_card('normal', true)
  sat.wait_state(S.STATE.TOWER, 60, 1200)
  local bs = sat.bot_state()
  sat.assert(bs.active == 1 and bs.slave == 1, 'Normal Up+Start must enable bot + Slave SH-2')
  sat.tap('C', 8, 30)  -- manual pick Skeleton-T on Tower screen
  local res = sat.watch_battle(8)
  sat.assert(res.lag == 0, string.format('expected 0 lag frames, got %d/%d', res.lag, res.frames))
  sat.logf('PASS bot_normal: pieces=%d solved=%d lag=%d/%d', res.pieces, res.solved, res.lag, res.frames)
end)
