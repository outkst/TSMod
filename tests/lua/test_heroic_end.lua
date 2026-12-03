-- Stub-based tests for mods/landroi_heroic_end/src/battlebase_append.lua (Heroic End).
-- Each test gets a new world and a new copy of the mod (runner.lua). Thus the tests can run in all sequences.
-- Each test has a comment: summary, preconditions (pre), input, and the result that the test must get (exp).

local stubs = require("stubs")
local eq, ok = stubs.eq, stubs.ok

local T = {mod = "mods/landroi_heroic_end/src/battlebase_append.lua", cases = {}}
local function case(id, fn) T.cases[#T.cases + 1] = {id = id, fn = fn} end

local LANDROI = "UNIT_MASTER_CH_N008"
local SKILL = "BATTLE_ABILITY_POWER_SHOOT_N008P"
local SET_A = "BATTLE_ATTACKPARAM_HEROIC_END_A_N008P"
local SET_B = "BATTLE_ATTACKPARAM_HEROIC_END_B_N008P"

-- Gives a battle: Landroi (alive, HP 30) and 2 living allies in team A, 1 enemy in team B.
-- The skill was used (l_SelectedAttackInfo has the skill id).
local function battle(w)
  w.units[LANDROI] = {team = "A", loc = {X = 1, Y = 1}, hp = 30}
  w.units.ALLY1 = {team = "A", loc = {X = 2, Y = 1}, hp = 50}
  w.units.ALLY2 = {team = "A", loc = {X = 3, Y = 1}, hp = 50}
  w.units.ENEMY1 = {team = "B", loc = {X = 9, Y = 9}, hp = 50}
  w.env.l_SelectedAttackInfo = {InfoGopId = SKILL}
end

-- Gives the buff calls as a string "unit:set unit:set ...", in call sequence.
local function buffs(w)
  local out = {}
  for _, c in ipairs(stubs.calls_of(w, "AddBuffDebuffToUnit")) do
    out[#out + 1] = c.args[1] .. ":" .. (c.args[2] == SET_A and "A" or c.args[2] == SET_B and "B" or c.args[2])
  end
  return table.concat(out, " ")
end

-- Gives `true` if the test did nothing of Heroic End: no buffs, no damage, no KO calls, no log line.
local function untouched(w)
  return #stubs.calls_of(w, "AddBuffDebuffToUnit") == 0 and #stubs.calls_of(w, "ApplyDamage") == 0
    and #stubs.calls_of(w, "CheckHpZero") == 0 and #stubs.calls_of(w, "CheckTriggerHPZeroFromSlipDamage") == 0
    and #w.log == 0
end

---------------------------------------------------------------------------------------------------
-- The start condition
---------------------------------------------------------------------------------------------------

-- LUA-HE-1. Summary: a different unit uses the skill id. The wrapper does nothing and keeps the return value.
-- Pre: battle. Input: CheckTrapAndSlipAfterAction("ALLY1"). Exp: 7, no buffs, no damage, no log line.
case("LUA-HE-1", function(w)
  battle(w)
  eq(w.env.CheckTrapAndSlipAfterAction("ALLY1"), 7, "return value")
  ok(untouched(w), "no Heroic End action")
end)

-- LUA-HE-2. Summary: Landroi uses a different skill. The wrapper does nothing and keeps the return value.
-- Pre: battle, `InfoGopId = BATTLE_ABILITY_POWER_SHOOT_N008` (no P). Input: Landroi. Exp: 7, nothing occurs.
case("LUA-HE-2", function(w)
  battle(w)
  w.env.l_SelectedAttackInfo = {InfoGopId = "BATTLE_ABILITY_POWER_SHOOT_N008"}
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 7, "return value")
  ok(untouched(w), "no Heroic End action")
end)

-- LUA-HE-3. Summary: l_SelectedAttackInfo is nil. The wrapper does nothing, gives no error, and keeps the value.
-- Pre: battle, l_SelectedAttackInfo nil. Input: Landroi. Exp: 7, nothing occurs.
case("LUA-HE-3", function(w)
  battle(w)
  w.env.l_SelectedAttackInfo = nil
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 7, "return value")
  ok(untouched(w), "no Heroic End action")
end)

-- LUA-HE-4. Summary: the right unit and the right id. The wrapper returns 0, not the value of the game function.
-- Pre: battle, the game function returns 7. Input: Landroi. Exp: 0, the game function runs 1 time with Landroi.
case("LUA-HE-4", function(w)
  battle(w)
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 0, "return value")
  local calls = stubs.calls_of(w, "CheckTrapAndSlipAfterAction")
  eq(#calls, 1, "original calls")
  eq(calls[1].args[1], LANDROI, "original argument")
end)

-- LUA-HE-5. Summary: the game function runs before the buffs (the skill resolves first).
-- Pre: battle. Input: Landroi. Exp: the call to the game function comes before the first AddBuffDebuffToUnit call.
case("LUA-HE-5", function(w)
  battle(w)
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  ok(stubs.first_index(w, "CheckTrapAndSlipAfterAction") < stubs.first_index(w, "AddBuffDebuffToUnit"),
    "the original runs first")
end)

---------------------------------------------------------------------------------------------------
-- The buffs
---------------------------------------------------------------------------------------------------

-- LUA-HE-6. Summary: each living ally gets the 2 buff sets, set A then set B.
-- Pre: battle (ALLY1, ALLY2 alive). Input: Landroi. Exp: ALLY1:A ALLY1:B ALLY2:A ALLY2:B.
case("LUA-HE-6", function(w)
  battle(w)
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  eq(buffs(w), "ALLY1:A ALLY1:B ALLY2:A ALLY2:B", "buff calls")
  ok(stubs.logged(w, "heroic end: buffs applied"), "buff log line")
end)

-- LUA-HE-7. Summary: a dead ally gets no buffs.
-- Pre: battle, ALLY2 dead. Input: Landroi. Exp: ALLY1:A ALLY1:B only.
case("LUA-HE-7", function(w)
  battle(w)
  w.units.ALLY2.dead = true
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  eq(buffs(w), "ALLY1:A ALLY1:B", "buff calls")
end)

-- LUA-HE-8. Summary: Landroi gets no buffs, also when he is alive in the team A list.
-- Pre: battle with no other allies, Landroi alive. Input: Landroi. Exp: no buff calls.
case("LUA-HE-8", function(w)
  battle(w)
  w.units.ALLY1, w.units.ALLY2 = nil, nil
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  eq(buffs(w), "", "buff calls")
end)

-- LUA-HE-9. Summary: enemies (team B) get no buffs.
-- Pre: battle. Input: Landroi. Exp: no buff call for ENEMY1.
case("LUA-HE-9", function(w)
  battle(w)
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  ok(not string.find(buffs(w), "ENEMY1", 1, true), "no buff on ENEMY1")
end)

-- LUA-HE-10. Summary: nil-location guard. An ally without a tile gets the buffs, but no effect, and no error occurs.
-- Pre: battle, ALLY1 location nil. Input: Landroi.
-- Exp: ALLY1 gets 2 buff sets, 1 SpawnEffectMapGridCoord call (ALLY2 only), no error log line.
case("LUA-HE-10", function(w)
  battle(w)
  w.units.ALLY1.loc = nil
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  eq(buffs(w), "ALLY1:A ALLY1:B ALLY2:A ALLY2:B", "buff calls")
  eq(#stubs.calls_of(w, "SpawnEffectMapGridCoord"), 1, "effect calls")
  ok(not stubs.logged(w, "error"), "no error log line")
end)

-- LUA-HE-11. Summary: the effect call gives an error. The buffs and the KO continue.
-- Pre: battle, SpawnEffectMapGridCoord gives the error "boom". Input: Landroi.
-- Exp: 4 buff calls, ApplyDamage on Landroi, no error log line.
case("LUA-HE-11", function(w)
  battle(w)
  w.raise.SpawnEffectMapGridCoord = "boom"
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  eq(buffs(w), "ALLY1:A ALLY1:B ALLY2:A ALLY2:B", "buff calls")
  eq(#stubs.calls_of(w, "ApplyDamage"), 1, "ApplyDamage calls")
  ok(not stubs.logged(w, "error"), "no error log line")
end)

-- LUA-HE-12. Summary: GetUnitNameList gives nil. No buffs, but the KO of Landroi continues.
-- Pre: battle, GetUnitNameList gives no error and gives nil. Input: Landroi.
-- Exp: no buff calls, ApplyDamage(Landroi, 30), the return value is 0.
case("LUA-HE-12", function(w)
  battle(w)
  w.env.GetUnitNameList = function() return nil end
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 0, "return value")
  eq(buffs(w), "", "buff calls")
  eq(#stubs.calls_of(w, "ApplyDamage"), 1, "ApplyDamage calls")
end)

---------------------------------------------------------------------------------------------------
-- Landroi: KO by the attack of the skill, or the fallback KO
---------------------------------------------------------------------------------------------------

-- LUA-HE-13. Summary: Landroi is dead after the attack of the skill. The hook logs it and does no fallback.
-- Pre: battle, Landroi dead with HP 0. Input: Landroi.
-- Exp: log line "fell from the attack of the skill", no ApplyDamage, no RequestUpdatePlayerInfo, no CheckHpZero.
case("LUA-HE-13", function(w)
  battle(w)
  w.units[LANDROI].dead, w.units[LANDROI].hp = true, 0
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 0, "return value")
  ok(stubs.logged(w, "heroic end: Landroi fell from the attack of the skill"), "fall log line")
  eq(#stubs.calls_of(w, "ApplyDamage"), 0, "ApplyDamage calls")
  eq(#stubs.calls_of(w, "RequestUpdatePlayerInfo"), 0, "RequestUpdatePlayerInfo calls")
  eq(#stubs.calls_of(w, "CheckHpZero"), 0, "CheckHpZero calls")
  ok(not stubs.logged(w, "Landroi is down"), "no fallback log line")
end)

-- LUA-HE-14. Summary: Landroi is alive. The fallback deals damage equal to his current HP.
-- Pre: battle, Landroi alive with HP 30. Input: Landroi. Exp: 1 call ApplyDamage(Landroi, 30).
case("LUA-HE-14", function(w)
  battle(w)
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  local calls = stubs.calls_of(w, "ApplyDamage")
  eq(#calls, 1, "ApplyDamage calls")
  eq(calls[1].args[1], LANDROI, "damage target")
  eq(calls[1].args[2], 30, "damage amount")
end)

-- LUA-HE-15. Summary: HP 1 (boundary: lowest HP for the fallback damage). The fallback deals 1 damage.
-- Pre: battle, Landroi alive with HP 1. Input: Landroi. Exp: ApplyDamage(Landroi, 1).
case("LUA-HE-15", function(w)
  battle(w)
  w.units[LANDROI].hp = 1
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  local calls = stubs.calls_of(w, "ApplyDamage")
  eq(#calls, 1, "ApplyDamage calls")
  eq(calls[1].args[2], 1, "damage amount")
end)

-- LUA-HE-16. Summary: HP 0 but not dead (boundary). No damage call, and the hook logs that he is alive.
-- Pre: battle, Landroi not dead, HP 0. Input: Landroi.
-- Exp: no ApplyDamage, log line "Landroi is alive after the damage", no CheckHpZero.
case("LUA-HE-16", function(w)
  battle(w)
  w.units[LANDROI].hp = 0
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  eq(#stubs.calls_of(w, "ApplyDamage"), 0, "ApplyDamage calls")
  ok(stubs.logged(w, "heroic end: Landroi is alive after the damage"), "alive log line")
  eq(#stubs.calls_of(w, "CheckHpZero"), 0, "CheckHpZero calls")
end)

-- LUA-HE-17. Summary: GetUnitStatus gives nil. No damage call and no error.
-- Pre: battle, Landroi alive, no status (hp nil). Input: Landroi.
-- Exp: no ApplyDamage, no error log line, the return value is 0.
case("LUA-HE-17", function(w)
  battle(w)
  w.units[LANDROI].hp = nil
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 0, "return value")
  eq(#stubs.calls_of(w, "ApplyDamage"), 0, "ApplyDamage calls")
  ok(not stubs.logged(w, "error"), "no error log line")
end)

-- LUA-HE-18. Summary: the fallback KO goes through the game path. CheckTriggerHPZeroFromSlipDamage gives `false`,
-- thus CheckHpZero runs.
-- Pre: battle, ApplyDamage kills, CheckTriggerHPZeroFromSlipDamage gives `false`. Input: Landroi.
-- Exp: log line "Landroi is down", RequestUpdatePlayerInfo 1 time, CheckHpZero(Landroi) 1 time.
case("LUA-HE-18", function(w)
  battle(w)
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  ok(stubs.logged(w, "heroic end: Landroi is down"), "down log line")
  eq(#stubs.calls_of(w, "RequestUpdatePlayerInfo"), 1, "RequestUpdatePlayerInfo calls")
  local slip = stubs.calls_of(w, "CheckTriggerHPZeroFromSlipDamage")
  eq(#slip, 1, "slip check calls")
  eq(slip[1].args[1], LANDROI, "slip check argument")
  local hz = stubs.calls_of(w, "CheckHpZero")
  eq(#hz, 1, "CheckHpZero calls")
  eq(hz[1].args[1], LANDROI, "CheckHpZero argument")
end)

-- LUA-HE-19. Summary: CheckTriggerHPZeroFromSlipDamage gives `true`. CheckHpZero does not run.
-- Pre: battle, ApplyDamage kills, CheckTriggerHPZeroFromSlipDamage gives `true`. Input: Landroi.
-- Exp: no CheckHpZero call.
case("LUA-HE-19", function(w)
  battle(w)
  w.slip_result = true
  w.env.CheckTrapAndSlipAfterAction(LANDROI)
  eq(#stubs.calls_of(w, "CheckTriggerHPZeroFromSlipDamage"), 1, "slip check calls")
  eq(#stubs.calls_of(w, "CheckHpZero"), 0, "CheckHpZero calls")
end)

-- LUA-HE-20. Summary: Landroi is alive after the fallback damage. The hook logs it and does no KO calls.
-- Pre: battle, ApplyDamage does not kill. Input: Landroi.
-- Exp: log line "Landroi is alive after the damage", no CheckHpZero, the return value is 0.
case("LUA-HE-20", function(w)
  battle(w)
  w.damage_kills = false
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 0, "return value")
  ok(stubs.logged(w, "heroic end: Landroi is alive after the damage"), "alive log line")
  eq(#stubs.calls_of(w, "CheckHpZero"), 0, "CheckHpZero calls")
end)

---------------------------------------------------------------------------------------------------
-- Errors and the release log
---------------------------------------------------------------------------------------------------

-- LUA-HE-21. Summary: AddBuffDebuffToUnit gives an error. The hook logs it and returns 0.
-- Pre: battle, AddBuffDebuffToUnit gives the error "boom". Input: Landroi.
-- Exp: the return value is 0, log line "heroic end: error boom".
case("LUA-HE-21", function(w)
  battle(w)
  w.raise.AddBuffDebuffToUnit = "boom"
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 0, "return value")
  ok(stubs.logged(w, "heroic end: error boom"), "error log line")
end)

-- LUA-HE-22. Summary: ApplyDamage gives an error. The hook logs it and returns 0.
-- Pre: battle, ApplyDamage gives the error "boom". Input: Landroi.
-- Exp: the return value is 0, log line "heroic end: error boom", no CheckHpZero.
case("LUA-HE-22", function(w)
  battle(w)
  w.raise.ApplyDamage = "boom"
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 0, "return value")
  ok(stubs.logged(w, "heroic end: error boom"), "error log line")
  eq(#stubs.calls_of(w, "CheckHpZero"), 0, "CheckHpZero calls")
end)

-- LUA-HE-23. Summary: TSMOD_RLOG is missing. The hook does its work without an error.
-- Pre: battle, TSMOD_RLOG nil. Input: Landroi. Exp: 0, 4 buff calls, CheckHpZero 1 time.
case("LUA-HE-23", function(w)
  battle(w)
  w.env.TSMOD_RLOG = nil
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 0, "return value")
  eq(#stubs.calls_of(w, "AddBuffDebuffToUnit"), 4, "buff calls")
  eq(#stubs.calls_of(w, "CheckHpZero"), 1, "CheckHpZero calls")
end)

-- LUA-HE-24. Summary: TSMOD_RLOG gives an error. The error does not stop the hook.
-- Pre: battle, TSMOD_RLOG gives the error "log down". Input: Landroi.
-- Exp: 0, 4 buff calls, CheckHpZero 1 time, the hook called TSMOD_RLOG.
case("LUA-HE-24", function(w)
  battle(w)
  w.raise.TSMOD_RLOG = "log down"
  eq(w.env.CheckTrapAndSlipAfterAction(LANDROI), 0, "return value")
  eq(#stubs.calls_of(w, "AddBuffDebuffToUnit"), 4, "buff calls")
  eq(#stubs.calls_of(w, "CheckHpZero"), 1, "CheckHpZero calls")
  ok(#stubs.calls_of(w, "TSMOD_RLOG") >= 1, "TSMOD_RLOG calls")
end)

-- LUA-HE-25. Summary: the game function gives an error. The wrapper does not hide the error of the game.
-- Pre: battle, the game function CheckTrapAndSlipAfterAction gives "orig". Input: Landroi.
-- Exp: the call gives the error "orig", and no buffs occur.
case("LUA-HE-25", function(w)
  battle(w)
  w.raise.CheckTrapAndSlipAfterAction = "orig"
  local good, err = pcall(w.env.CheckTrapAndSlipAfterAction, LANDROI)
  ok(not good, "the call raises")
  eq(err, "orig", "error")
  eq(#stubs.calls_of(w, "AddBuffDebuffToUnit"), 0, "buff calls")
end)

return T
