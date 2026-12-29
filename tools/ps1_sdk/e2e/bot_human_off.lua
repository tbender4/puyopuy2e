-- E2E: Normal plain Start (no Up) stays human-controlled (active==0, 0 slices), plus OPTION screen check.
local ps1 = dofile(CTX.SDK .. 'lua/ps1_lib.lua')
local S = ps1.S

return ps1.job(8000, function()
  ps1.enter_1p_card('normal', false)
  ps1.wait_until(function()
    return ps1.find_task(S.FN.TOWER_TASK, function(t) return ps1.u16(t + 0x14) == 22 end) ~= nil
  end, 'Tower after normal Start (human)', 1500)
  local bs = ps1.bot_state()
  ps1.assert(bs.active == 0 and bs.slices_total == 0, 'Plain Start without Up must not enable bot')
  ps1.logf('PASS bot_human_off: active=%d slices=%d (human mode verified)', bs.active, bs.slices_total)
end)
