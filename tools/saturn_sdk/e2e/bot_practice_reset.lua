-- E2E: Practice Up+Start (0 lag) -> live A+B+C+Start soft reset -> reboot clean -> normal Start stays off.
local sat = dofile(CTX.SDK .. 'lua/saturn_lib.lua')
local S = sat.S

return sat.job(12000, function()
  -- 1. Practice Up+Start -> autonomous 0-lag play
  sat.enter_1p_card('practice', true)
  local bs = sat.bot_state()
  sat.assert(bs.active == 1 and bs.slave == 1, 'Practice Up+Start must enable bot + Slave SH-2')
  local res = sat.watch_battle(6)
  sat.assert(res.lag == 0, string.format('Practice lag=%d/%d', res.lag, res.frames))

  -- 2. Live A+B+C+Start soft reset mid-battle -> boot_stub SSHOFF cleans up safely
  sat.soft_reset()
  local bs_sr = sat.bot_state()
  sat.assert(bs_sr.active == 0 and bs_sr.slave == 0, 'Soft reset must leave bot inactive & Slave off')

  -- 3. Re-enter Normal with normal Start (NO Up) -> must stay human-controlled
  sat.enter_1p_card('normal', false)
  sat.wait_state(S.STATE.TOWER, 40, 1200)
  local bs_hum = sat.bot_state()
  sat.assert(bs_hum.active == 0 and bs_hum.slave == 0, 'Normal Start without Up must not enable bot')
  sat.logf('PASS bot_practice_reset: practice=%d pieces lag=0/%d + soft-reset + human-mode verified',
    res.pieces, res.frames)
end)
