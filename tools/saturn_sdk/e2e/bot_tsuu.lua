-- E2E: Tsuu mode Up+Start -> manual Save File Select -> manual Character Select -> 0-lag Tsuu battle.
local sat = dofile(CTX.SDK .. 'lua/saturn_lib.lua')
local S = sat.S

return sat.job(10000, function()
  sat.enter_1p_card('tsuu', true)
  local bs = sat.bot_state()
  sat.assert(bs.active == 1 and bs.slave == 1, 'Tsuu Up+Start must enable bot + Slave SH-2')

  -- Manual Save File Select (opens on BACK after fade-in -> Down to DATA 1 -> C)
  sat.wait_state(S.STATE.TSUU_SAVE, 180, 1200)
  sat.tap('Down', 8, 50)
  sat.tap('C', 8, 30)

  -- Manual Character Select (CHAR_SELECT == 2)
  sat.wait_until(function() return sat.u8(S.WRH.CHAR_SELECT) == 2 end, 'Tsuu char select', 1800)
  sat.wait(120)
  sat.tap('C', 8, 30)

  local res = sat.watch_battle(6)
  sat.assert(res.lag == 0, string.format('Tsuu lag=%d/%d', res.lag, res.frames))
  sat.logf('PASS bot_tsuu: pieces=%d solved=%d lag=%d/%d', res.pieces, res.solved, res.lag, res.frames)
end)
