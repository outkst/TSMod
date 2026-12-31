-- Stub-based tests for mods/b2_hooks/src/battlebase_append.lua, only the part for Winter's Touch (Plinius).
-- Each test gets a new world and a new copy of the mod (runner.lua). Thus the tests can run in all sequences.
-- Each test has a comment: summary, preconditions (pre), input, and the result that the test must get (exp).

local stubs = require("stubs")
local eq = stubs.eq

local T = {mod = "mods/b2_hooks/src/battlebase_append.lua", cases = {}}
local function case(id, fn) T.cases[#T.cases + 1] = {id = id, fn = fn} end

local PLINIUS = "UNIT_MASTER_CH_M103"
local WINTER = "BATTLE_ABILITY_ICE_MAGIC_M103P"

-- The end of an action of a unit at (5, 5). `InfoGopId` is the move that the game keeps.
local function after(w, name, gop, move)
  w.units[name] = {team = "A", gop = gop, loc = {X = 5, Y = 5}, hp = 50}
  w.env.l_SelectedAttackInfo = {InfoGopId = move}
  eq(w.env.CheckTrapAndSlipAfterAction(name), 7, "return value")
end

-- LUA-WT-1. Summary: Winter's Touch makes water and ice on the 13 squares at a distance of 0 to 2 from Plinius.
-- Pre: Plinius at (5, 5). Input: the end of Winter's Touch. Exp: 13 StartPuddle and 13 StartFreeze calls in the circle.
case("LUA-WT-1", function(w)
  after(w, PLINIUS, PLINIUS, WINTER)
  eq(#stubs.calls_of(w, "StartPuddle"), 13, "squares with water")
  local ice = stubs.calls_of(w, "StartFreeze")
  eq(#ice, 13, "squares with ice")
  for _, c in ipairs(ice) do
    stubs.ok(math.abs(c.args[1] - 5) + math.abs(c.args[2] - 5) <= 2, "a square is not in the circle")
  end
end)

-- LUA-WT-2. Summary: the end of an action of a different unit makes no ice, although the game keeps the move of Plinius.
-- Pre: enemy E1. Input: CheckTrapAndSlipAfterAction for E1, `InfoGopId` is Winter's Touch. Exp: no water, no ice.
case("LUA-WT-2", function(w)
  after(w, "E1", "UNIT_MASTER_CH_E001", WINTER)
  eq(#stubs.calls_of(w, "StartPuddle") + #stubs.calls_of(w, "StartFreeze"), 0, "squares")
end)

-- LUA-WT-3. Summary: the effect also starts if the battle gives Plinius a different unit name.
-- Pre: unit "UNIT_7" with the unit ID of Plinius. Input: the end of Winter's Touch. Exp: 13 squares with ice.
case("LUA-WT-3", function(w)
  after(w, "UNIT_7", PLINIUS, WINTER)
  eq(#stubs.calls_of(w, "StartFreeze"), 13, "squares with ice")
end)

-- LUA-WT-4. Summary: an error in the read of the unit ID does not go to the game.
-- Pre: enemy E1, GetUnitGopId gives the error "boom". Input: as LUA-WT-2. Exp: no ice, the return value is 7.
case("LUA-WT-4", function(w)
  w.raise.GetUnitGopId = "boom"
  after(w, "E1", "UNIT_MASTER_CH_E001", WINTER)
  eq(#stubs.calls_of(w, "StartFreeze"), 0, "squares with ice")
end)

return T
