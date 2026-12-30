-- E2E: Tsuu Up+Start enables bot (active==1), then backing out via Save Select BACK -> Mode Select clears active==0.
local ps1 = dofile(CTX.SDK .. 'lua/ps1_lib.lua')
local S = ps1.S

return ps1.job(10000, function()
  ps1.enter_1p_card('tsuu', true)
  local bs1 = ps1.bot_state()
  ps1.assert(bs1.active == 1, 'Tsuu Up+Start must enable bot')

  -- Dismiss blank memory card notice, then select BACK (default cursor on Tsuu Save Select)
  ps1.wait(540)
  ps1.tap('○', 8, 120)
  ps1.tap('○', 8, 60)

  -- Backing out passes through State 0x0E (MODE_SELECT_INIT -> bot_on_attract) into State 0x10 (MODE_SELECT)
  ps1.wait_state(S.STATE.MODE_SELECT, 20, 1500)
  local bs2 = ps1.bot_state()
  ps1.assert(bs2.active == 0 and bs2.search_phase == 0,
    string.format('Returning to Mode Select must deactivate bot (active=%d phase=%d)', bs2.active, bs2.search_phase))
  ps1.logf('PASS bot_attract_off: active %d -> %d on Mode Select return', bs1.active, bs2.active)
end)
