-- Stub-based tests for mods/d_hooks/src/battlebase_append.lua (Puppet Master of Idore: the side of the summons).
-- Each test gets a new world and a new copy of the mod (runner.lua). Thus the tests can run in all sequences.
-- Each test has a comment: summary, preconditions (pre), input, and the result that the test must get (exp).

local stubs = require("stubs")
local eq = stubs.eq

local T = {mod = "mods/d_hooks/src/battlebase_append.lua", cases = {}}
local function case(id, fn) T.cases[#T.cases + 1] = {id = id, fn = fn} end

local IDORE = "UNIT_MASTER_CH_N206"
local PUPPET = "BATTLE_ABILITY_PUPPET_SUMMON_N206P"
local STRINGS = "BATTLE_ABILITY_PULL_STRINGS"
local QUIETUS = "BATTLE_ORDER_TEST_X"
local SUMMON_ID = "UNIT_MASTER_CH_N201P"
local ACTION, ORDER = 0, 4   -- the category of l_SelectedAttackInfo: a move, a Quietus

local function unit(w, name, team, gop)
  w.units[name] = {team = team, gop = gop or name, loc = {X = 1, Y = 1}, hp = 50}
end

-- Starts the sequence of a move or a Quietus.
local function begin(w, name, category, gop)
  w.env.l_SelectedAttackInfo = {InfoGopId = gop, Category = category}
  return w.env.BeginPlaySequenceForBattle(name, 0, category, gop)
end

-- A battle with Idore, 1 enemy, and the Hierophant that Idore summoned and that the hook moved to team A.
local function summoned(w)
  unit(w, IDORE, "A")
  unit(w, "E1", "B")
  begin(w, IDORE, ACTION, PUPPET)
  unit(w, "HIERO", "B", SUMMON_ID)
  w.env.CheckTrapAndSlipAfterAction(IDORE)
end

-- LUA-PM-1. Summary: Puppet Master moves the new Hierophant to team A. The wrappers keep the return values.
-- Pre: Idore and enemy E1. Input: Puppet Master, and HIERO appears in team B.
-- Exp: HIERO is in team A, E1 stays in team B, the wrappers return 15 and 7.
case("LUA-PM-1", function(w)
  unit(w, IDORE, "A")
  unit(w, "E1", "B")
  eq(begin(w, IDORE, ACTION, PUPPET), 15, "return value of the start")
  unit(w, "HIERO", "B", SUMMON_ID)
  eq(w.env.CheckTrapAndSlipAfterAction(IDORE), 7, "return value of the end")
  eq(w.units.HIERO.team, "A", "team of HIERO")
  eq(w.units.E1.team, "B", "team of E1")
end)

-- LUA-PM-2. Summary: a puppet of the summoned Hierophant goes to team A.
-- Pre: HIERO is in team A. Input: a move of HIERO, and PUP appears in team B. Exp: PUP is in team A.
case("LUA-PM-2", function(w)
  summoned(w)
  begin(w, "HIERO", ACTION, STRINGS)
  unit(w, "PUP", "B")
  w.env.CheckTrapAndSlipAfterAction("HIERO")
  eq(w.units.PUP.team, "A", "team of PUP")
end)

-- LUA-PM-3. Summary: a Quietus in the turn of the Hierophant does not move later enemies to team A.
-- Pre: HIERO is in team A. Input: HIERO uses a Quietus (no CheckTrapAndSlipAfterAction). Then the enemies REINF
-- appear, and E1 does an action. Exp: REINF stays in team B.
case("LUA-PM-3", function(w)
  summoned(w)
  begin(w, "HIERO", ORDER, QUIETUS)
  unit(w, "REINF", "B")
  begin(w, "E1", ACTION, "BATTLE_ABILITY_X")
  w.env.CheckTrapAndSlipAfterAction("E1")
  eq(w.units.REINF.team, "B", "team of REINF")
end)

-- LUA-PM-4. Summary: a Quietus and then a move in the same turn. The puppet of the move goes to team A.
-- Pre: HIERO is in team A. Input: HIERO uses a Quietus, then a move, and PUP appears. Exp: PUP is in team A.
case("LUA-PM-4", function(w)
  summoned(w)
  begin(w, "HIERO", ORDER, QUIETUS)
  begin(w, "HIERO", ACTION, STRINGS)
  unit(w, "PUP", "B")
  w.env.CheckTrapAndSlipAfterAction("HIERO")
  eq(w.units.PUP.team, "A", "team of PUP")
end)

-- LUA-PM-5. Summary: after a resumed battle (new Lua state), the puppets of the Hierophant of the player go to team A.
-- Pre: a new copy of the mod, HIERO (UNIT_MASTER_CH_N201P) is in team A. Input: a move of HIERO, and PUP appears.
-- Exp: PUP is in team A.
case("LUA-PM-5", function(w)
  unit(w, "HIERO", "A", SUMMON_ID)
  begin(w, "HIERO", ACTION, STRINGS)
  unit(w, "PUP", "B")
  w.env.CheckTrapAndSlipAfterAction("HIERO")
  eq(w.units.PUP.team, "A", "team of PUP")
end)

-- LUA-PM-6. Summary: the puppets of an enemy Hierophant stay enemies. This includes the unit id of the summon in team B.
-- Pre: BOSS (UNIT_MASTER_CH_N201_2) and COPY (UNIT_MASTER_CH_N201P) are in team B. Input: a move of each, and 1 new
-- unit after each. Exp: the new units stay in team B.
case("LUA-PM-6", function(w)
  unit(w, "BOSS", "B", "UNIT_MASTER_CH_N201_2")
  unit(w, "COPY", "B", SUMMON_ID)
  for i, name in ipairs({"BOSS", "COPY"}) do
    begin(w, name, ACTION, STRINGS)
    unit(w, "PUP" .. i, "B")
    w.env.CheckTrapAndSlipAfterAction(name)
    eq(w.units["PUP" .. i].team, "B", "team of PUP" .. i)
  end
end)

-- LUA-PM-7. Summary: a different unit in team A does an action. New enemies stay enemies.
-- Pre: ally A1 in team A. Input: a move of A1, and REINF appears. Exp: REINF stays in team B.
case("LUA-PM-7", function(w)
  unit(w, "A1", "A")
  begin(w, "A1", ACTION, "BATTLE_ABILITY_X")
  unit(w, "REINF", "B")
  w.env.CheckTrapAndSlipAfterAction("A1")
  eq(w.units.REINF.team, "B", "team of REINF")
end)

-- LUA-PM-8. Summary: an error in the read of the team does not go to the game.
-- Pre: HIERO is in team A, new Lua state. Input: GetTeamId gives the error "boom", a move of HIERO.
-- Exp: the return values are 15 and 7.
case("LUA-PM-8", function(w)
  unit(w, "HIERO", "A", SUMMON_ID)
  w.raise.GetTeamId = "boom"
  eq(begin(w, "HIERO", ACTION, STRINGS), 15, "return value of the start")
  eq(w.env.CheckTrapAndSlipAfterAction("HIERO"), 7, "return value of the end")
end)

-- LUA-PM-9. Summary: a second Hierophant with the unit name of the first one goes to team A too.
-- Pre: HIERO is in team A. Then she falls and is not in the unit list. Input: Puppet Master again, and a new unit HIERO
-- appears in team B. Exp: HIERO is in team A.
case("LUA-PM-9", function(w)
  summoned(w)
  w.units.HIERO = nil
  begin(w, IDORE, ACTION, PUPPET)
  unit(w, "HIERO", "B", SUMMON_ID)
  w.env.CheckTrapAndSlipAfterAction(IDORE)
  eq(w.units.HIERO.team, "A", "team of the second HIERO")
end)

-- LUA-PM-10. Summary: the hook does not call ChangeUnitFriendlyType again for a unit that is in team A.
-- Pre: HIERO is in team A. Input: she is not in the unit list at the start of Puppet Master, and she is in it at the end.
-- Exp: 1 call for HIERO in the battle (the first Puppet Master).
case("LUA-PM-10", function(w)
  summoned(w)
  local hiero = w.units.HIERO
  w.units.HIERO = nil
  begin(w, IDORE, ACTION, PUPPET)
  w.units.HIERO = hiero
  w.env.CheckTrapAndSlipAfterAction(IDORE)
  eq(#stubs.calls_of(w, "ChangeUnitFriendlyType"), 1, "calls")
end)

return T
