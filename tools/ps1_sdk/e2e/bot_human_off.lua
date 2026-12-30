-- E2E: Normal plain Start (no Up) stays human-controlled in Tower and live battle (active==0, 0 slices).
local ps1 = dofile(CTX.SDK .. 'lua/ps1_lib.lua')
local S = ps1.S

return ps1.job(10000, function()
  ps1.enter_1p_card('normal', false)
  ps1.wait_until(function()
    return ps1.find_task(S.FN.TOWER_TASK, function(t) return ps1.u16(t + 0x14) == 22 end) ~= nil
  end, 'Tower after normal Start (human)', 1500)
  local bs0 = ps1.bot_state()
  ps1.assert(bs0.active == 0 and bs0.slices_total == 0, 'Plain Start without Up must not enable bot')

  -- Enter live rival battle and verify bot stays completely dormant (active==0, slices==0)
  ps1.wait(80)
  ps1.tap('○', 8, 30)
  ps1.wait_until(function() return ps1.find_pair(0) ~= nil end, 'first P1 pair in human battle', 2500)
  ps1.wait(180)
  local bs1 = ps1.bot_state()
  ps1.assert(bs1.active == 0 and bs1.slices_total == 0,
    string.format('Human battle must keep bot dormant (active=%d slices=%d)', bs1.active, bs1.slices_total))
  ps1.logf('PASS bot_human_off: active=%d slices=%d (Tower + live battle human passthrough verified)',
    bs1.active, bs1.slices_total)
end)
