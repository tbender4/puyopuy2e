-- E2E: Verify OPTION 1 loads cleanly with bot inactive and capture screenshot for version check.
local sat = dofile(CTX.SDK .. 'lua/saturn_lib.lua')
local S = sat.S

return sat.job(5000, function()
  sat.wait_state(S.STATE.TITLE, 120, 4000)
  local bs = sat.bot_state()
  sat.assert(bs.active == 0 and bs.slave == 0, 'bot must be inactive at boot')
  sat.tap('Start', 8, 220)   -- Mode Select
  sat.tap('Right', 8, 30)
  sat.tap('Right', 8, 30)
  sat.tap('C', 8, 30)        -- OPTIONS
  sat.wait_state(S.STATE.OPTION1, 30, 600)
  sat.screenshot('option1.png')
  sat.logf('PASS option_version: OPTION 1 state=0x%04x active=%d slave=%d', sat.state(), bs.active, bs.slave)
end)
