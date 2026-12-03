-- Stub-based tests for mods/dragan_trap/src/battlebase_append.lua (Blasting Charge and `Sticky Charge`).
-- Each test gets a new world and a new copy of the mod (runner.lua). Thus the tests can run in all sequences.
-- Each test has a comment: summary, preconditions (pre), input, and the result that the test must get (exp).

local stubs = require("stubs")
local eq, ok = stubs.eq, stubs.ok

local T = {mod = "mods/dragan_trap/src/battlebase_append.lua", cases = {}}
local function case(id, fn) T.cases[#T.cases + 1] = {id = id, fn = fn} end

local DRAGAN = "UNIT_MASTER_CH_N105"
local BC = "BATTLE_ABILITY_BLASTING_CHARGE_N105P"
local SC = "BATTLE_ABILITY_BOOBY_TRAP_N105P"

local function unit(w, name, team, x, y, hp, pct)
  w.units[name] = {team = team, loc = (x ~= nil) and {X = x, Y = y} or nil, hp = hp or 50, pct = pct or 100}
  return w.units[name]
end

-- Puts 1 Blasting Charge trap on the tile (x, y), and an enemy stepper on the same tile.
local function armed_trap(w, x, y)
  w.env.TSMOD_BOMB_TRAPS = {{X = x, Y = y}}
  return unit(w, "STEP", "B", x, y, 50, 100)
end

-- Gives the names of the ApplyDamage targets as a sorted string.
local function damaged(w)
  local names = {}
  for _, c in ipairs(stubs.calls_of(w, "ApplyDamage")) do names[#names + 1] = c.args[1] end
  table.sort(names)
  return table.concat(names, " ")
end

-- Puts a `Sticky Charge` mark on 1 unit, as tsmod_sc_mark_targets() does.
local function marked(w, name, x, y, hp)
  local m = unit(w, name, "B", x, y, hp, 100)
  m.sticky = true
  w.env.TSMOD_STICKY = {[name] = {X = x, Y = y, Hp = hp}}
  return m
end

local function count(t)
  local n = 0
  for _ in pairs(t) do n = n + 1 end
  return n
end

---------------------------------------------------------------------------------------------------
-- Blasting Charge: record of the trap (CheckTrapAndSlipAfterAction)
---------------------------------------------------------------------------------------------------

-- LUA-DT-1. Summary: Dragan uses Blasting Charge, and the hook records the trap on the target tile.
-- Pre: no traps. Input: active unit Dragan, skill BC, target (3, 4).
-- Exp: TSMOD_BOMB_TRAPS has 1 entry at (3, 4). A log line tells about the record.
case("LUA-DT-1", function(w)
  w.env.l_SelectedAttackInfo = {InfoGopId = BC}
  w.target = {X = 3, Y = 4}
  w.env.CheckTrapAndSlipAfterAction(DRAGAN)
  eq(#w.env.TSMOD_BOMB_TRAPS, 1, "trap count")
  eq(w.env.TSMOD_BOMB_TRAPS[1].X, 3, "trap X")
  eq(w.env.TSMOD_BOMB_TRAPS[1].Y, 4, "trap Y")
  ok(stubs.logged(w, "dragan: trap recorded at 3 4"), "record log line")
end)

-- LUA-DT-2. Summary: the wrapper keeps the return value of the game function CheckTrapAndSlipAfterAction.
-- Pre: the game function returns 7. Input: Dragan, skill BC, target (3, 4).
-- Exp: the wrapper returns 7. The game function runs 1 time with the active unit.
case("LUA-DT-2", function(w)
  w.env.l_SelectedAttackInfo = {InfoGopId = BC}
  w.target = {X = 3, Y = 4}
  eq(w.env.CheckTrapAndSlipAfterAction(DRAGAN), 7, "return value")
  local calls = stubs.calls_of(w, "CheckTrapAndSlipAfterAction")
  eq(#calls, 1, "original calls")
  eq(calls[1].args[1], DRAGAN, "original argument")
end)

-- LUA-DT-3. Summary: a different unit uses the BC skill id. The hook records no trap.
-- Pre: no traps. Input: active unit UNIT_OTHER, skill BC, target (3, 4).
-- Exp: no trap, the return value is 7.
case("LUA-DT-3", function(w)
  w.env.l_SelectedAttackInfo = {InfoGopId = BC}
  w.target = {X = 3, Y = 4}
  eq(w.env.CheckTrapAndSlipAfterAction("UNIT_OTHER"), 7, "return value")
  eq(#w.env.TSMOD_BOMB_TRAPS, 0, "trap count")
end)

-- LUA-DT-4. Summary: l_SelectedAttackInfo is nil. The hook records no trap and writes no error to the log.
-- Pre: no traps. Input: Dragan, l_SelectedAttackInfo nil.
-- Exp: no trap, no log line, the return value is 7.
case("LUA-DT-4", function(w)
  w.env.l_SelectedAttackInfo = nil
  w.target = {X = 3, Y = 4}
  eq(w.env.CheckTrapAndSlipAfterAction(DRAGAN), 7, "return value")
  eq(#w.env.TSMOD_BOMB_TRAPS, 0, "trap count")
  eq(#w.log, 0, "log lines")
end)

-- LUA-DT-5. Summary: the target tile is nil. The hook records no trap.
-- Pre: no traps. Input: Dragan, skill BC, GetAttackTargetCoordinate() gives nil.
-- Exp: no trap, no error log line.
case("LUA-DT-5", function(w)
  w.env.l_SelectedAttackInfo = {InfoGopId = BC}
  w.target = nil
  w.env.CheckTrapAndSlipAfterAction(DRAGAN)
  eq(#w.env.TSMOD_BOMB_TRAPS, 0, "trap count")
  ok(not stubs.logged(w, "error"), "no error log line")
end)

-- LUA-DT-6. Summary: GetAttackTargetCoordinate gives an error. The hook writes it to the log, and the turn continues.
-- Pre: no traps. Input: Dragan, skill BC, GetAttackTargetCoordinate gives the error "boom".
-- Exp: log line "dragan: error in the trap record", the game function runs, the return value is 7.
case("LUA-DT-6", function(w)
  w.env.l_SelectedAttackInfo = {InfoGopId = BC}
  w.raise.GetAttackTargetCoordinate = "boom"
  eq(w.env.CheckTrapAndSlipAfterAction(DRAGAN), 7, "return value")
  ok(stubs.logged(w, "dragan: error in the trap record boom"), "error log line")
  eq(#stubs.calls_of(w, "CheckTrapAndSlipAfterAction"), 1, "original calls")
end)

---------------------------------------------------------------------------------------------------
-- Blasting Charge: blast (activationTrap)
---------------------------------------------------------------------------------------------------

-- LUA-DT-7. Summary: a unit steps on a recorded trap. The blast lights the tile and its 4 neighbors.
-- Pre: trap at (3, 4), stepper STEP at (3, 4). Input: activationTrap("STEP").
-- Exp: StartFire on (3,4) (4,4) (2,4) (3,5) (3,3), and on no other tile. The trap is removed.
case("LUA-DT-7", function(w)
  armed_trap(w, 3, 4)
  w.env.activationTrap("STEP")
  eq(stubs.fire_tiles(w), stubs.cross(3, 4), "fire tiles")
  eq(#w.env.TSMOD_BOMB_TRAPS, 0, "trap count")
  ok(stubs.logged(w, "dragan: trap blast at 3 4"), "blast log line")
end)

-- LUA-DT-8. Summary: a unit steps on a tile without a recorded trap. No blast occurs.
-- Pre: trap at (3, 4), stepper at (6, 6). Input: activationTrap("STEP").
-- Exp: no StartFire, no ApplyDamage, the trap stays, the return value is 2 (the value of the game function).
case("LUA-DT-8", function(w)
  armed_trap(w, 3, 4)
  w.units.STEP.loc = {X = 6, Y = 6}
  eq(w.env.activationTrap("STEP"), 2, "return value")
  eq(#stubs.calls_of(w, "StartFire"), 0, "StartFire calls")
  eq(#stubs.calls_of(w, "ApplyDamage"), 0, "ApplyDamage calls")
  eq(#w.env.TSMOD_BOMB_TRAPS, 1, "trap count")
end)

-- LUA-DT-9. Summary: nil-location guard. The tile of the stepper is nil. No blast and no error occur.
-- Pre: trap at (3, 4), GetActorMapGridLocation("STEP") gives nil. Input: activationTrap("STEP").
-- Exp: the return value is 2, no StartFire, no error log line, the trap stays.
case("LUA-DT-9", function(w)
  armed_trap(w, 3, 4)
  w.units.STEP.loc = nil
  eq(w.env.activationTrap("STEP"), 2, "return value")
  eq(#stubs.calls_of(w, "StartFire"), 0, "StartFire calls")
  ok(not stubs.logged(w, "error"), "no error log line")
  eq(#w.env.TSMOD_BOMB_TRAPS, 1, "trap count")
end)

-- LUA-DT-10. Summary: the read of the stepper tile gives an error. The trap function of the game continues to run.
-- Pre: trap at (3, 4). Input: activationTrap("STEP"), GetActorMapGridLocation gives the error "boom".
-- Exp: the return value is 2, the activationTrap function of the game runs 1 time, no StartFire.
case("LUA-DT-10", function(w)
  armed_trap(w, 3, 4)
  w.raise.GetActorMapGridLocation = "boom"
  eq(w.env.activationTrap("STEP"), 2, "return value")
  eq(#stubs.calls_of(w, "activationTrap"), 1, "original calls")
  eq(#stubs.calls_of(w, "StartFire"), 0, "StartFire calls")
end)

-- LUA-DT-11. Summary: the blast damage is 15% of the max HP of the enemy.
-- Pre: trap at (3, 4), stepper with Hp 50 and PercentHp 50 (max HP 100). Input: activationTrap("STEP").
-- Exp: ApplyDamage("STEP", 15).
case("LUA-DT-11", function(w)
  local s = armed_trap(w, 3, 4)
  s.hp, s.pct = 50, 50
  w.env.activationTrap("STEP")
  local calls = stubs.calls_of(w, "ApplyDamage")
  eq(#calls, 1, "ApplyDamage calls")
  eq(calls[1].args[1], "STEP", "damage target")
  eq(calls[1].args[2], 15, "damage amount")
end)

-- LUA-DT-12. Summary: the blast area boundary. Distance 1 is in the area. Distance 2 is not.
-- Pre: trap at (3, 4). Enemies: STEP (3,4) d=0, E1 (4,4) d=1, E2 (5,4) d=2, E3 (4,5) d=2 (diagonal).
-- Input: activationTrap("STEP"). Exp: ApplyDamage on STEP and E1 only.
case("LUA-DT-12", function(w)
  armed_trap(w, 3, 4)
  unit(w, "E1", "B", 4, 4)
  unit(w, "E2", "B", 5, 4)
  unit(w, "E3", "B", 4, 5)
  w.env.activationTrap("STEP")
  eq(damaged(w), "E1 STEP", "damaged units")
end)

-- LUA-DT-13. Summary: a dead enemy in the blast area gets no damage.
-- Pre: trap at (3, 4), dead enemy E1 at (4, 4). Input: activationTrap("STEP").
-- Exp: ApplyDamage on STEP only.
case("LUA-DT-13", function(w)
  armed_trap(w, 3, 4)
  unit(w, "E1", "B", 4, 4).dead = true
  w.env.activationTrap("STEP")
  eq(damaged(w), "STEP", "damaged units")
end)

-- LUA-DT-14. Summary: the blast damage is a minimum of 1 (boundary of the floor).
-- Pre: stepper with max HP 5 (15% = 0.75). Input: activationTrap("STEP").
-- Exp: ApplyDamage("STEP", 1).
case("LUA-DT-14", function(w)
  local s = armed_trap(w, 3, 4)
  s.hp, s.pct = 5, 100
  w.env.activationTrap("STEP")
  eq(stubs.calls_of(w, "ApplyDamage")[1].args[2], 1, "damage amount")
end)

-- LUA-DT-15. Summary: PercentHp 0 gives no division error and no damage.
-- Pre: stepper with Hp 0 and PercentHp 0. Input: activationTrap("STEP").
-- Exp: no ApplyDamage, the 5 fire tiles, no error log line.
case("LUA-DT-15", function(w)
  local s = armed_trap(w, 3, 4)
  s.hp, s.pct = 0, 0
  w.env.activationTrap("STEP")
  eq(#stubs.calls_of(w, "ApplyDamage"), 0, "ApplyDamage calls")
  eq(stubs.fire_tiles(w), stubs.cross(3, 4), "fire tiles")
  ok(not stubs.logged(w, "error"), "no error log line")
end)

-- LUA-DT-16. Summary: an error in 1 damage call does not stop the blast.
-- Pre: trap at (3, 4), enemy E1 at (4, 4). ApplyDamage gives the error "boom" for STEP.
-- Input: activationTrap("STEP"). Exp: E1 gets damage, the 5 fire tiles, no error log line.
case("LUA-DT-16", function(w)
  armed_trap(w, 3, 4)
  unit(w, "E1", "B", 4, 4)
  w.raise.ApplyDamage = function(u) if u == "STEP" then return "boom" end end
  w.env.activationTrap("STEP")
  eq(damaged(w), "E1 STEP", "damage calls (STEP raised)")
  eq(stubs.fire_tiles(w), stubs.cross(3, 4), "fire tiles")
  ok(not stubs.logged(w, "error"), "no error log line")
end)

-- LUA-DT-17. Summary: a trap blasts 1 time only. A second step on the tile gives no blast.
-- Pre: trap at (3, 4). Input: activationTrap("STEP") 2 times.
-- Exp: 5 StartFire calls in total.
case("LUA-DT-17", function(w)
  armed_trap(w, 3, 4)
  w.env.activationTrap("STEP")
  w.env.activationTrap("STEP")
  eq(#stubs.calls_of(w, "StartFire"), 5, "StartFire calls")
end)

-- LUA-DT-18. Summary: GetUnitStatus gives an error in the blast. The hook writes it to the log and returns
-- the value of the game function.
-- Pre: trap at (3, 4). Input: activationTrap("STEP"), GetUnitStatus gives the error "boom".
-- Exp: the return value is 2, log line "dragan: error in the trap blast".
case("LUA-DT-18", function(w)
  armed_trap(w, 3, 4)
  w.raise.GetUnitStatus = "boom"
  eq(w.env.activationTrap("STEP"), 2, "return value")
  ok(stubs.logged(w, "dragan: error in the trap blast boom"), "error log line")
end)

---------------------------------------------------------------------------------------------------
-- `Sticky Charge`: mark (CheckTrapAndSlipAfterAction with the SC skill)
---------------------------------------------------------------------------------------------------

-- LUA-DT-19. Summary: a living unit on the target tile with the status gets a mark with its tile and HP.
-- Pre: enemy E1 at (2, 2), HP 40, with the status. Input: Dragan, skill SC, target (2, 2).
-- Exp: TSMOD_STICKY.E1 = {X 2, Y 2, Hp 40}, log line `"dragan: sticky charge on E1"`.
case("LUA-DT-19", function(w)
  unit(w, "E1", "B", 2, 2, 40).sticky = true
  w.env.l_SelectedAttackInfo = {InfoGopId = SC}
  w.target = {X = 2, Y = 2}
  w.env.CheckTrapAndSlipAfterAction(DRAGAN)
  local m = w.env.TSMOD_STICKY.E1
  ok(m ~= nil, "E1 is marked")
  eq(m.X, 2, "mark X")
  eq(m.Y, 2, "mark Y")
  eq(m.Hp, 40, "mark Hp")
  ok(stubs.logged(w, "dragan: sticky charge on E1"), "mark log line")
end)

-- LUA-DT-20. Summary: a unit on the target tile without the status gets no mark.
-- Pre: enemy E1 at (2, 2), no status. Input: Dragan, skill SC, target (2, 2).
-- Exp: TSMOD_STICKY is empty.
case("LUA-DT-20", function(w)
  unit(w, "E1", "B", 2, 2, 40)
  w.env.l_SelectedAttackInfo = {InfoGopId = SC}
  w.target = {X = 2, Y = 2}
  w.env.CheckTrapAndSlipAfterAction(DRAGAN)
  eq(count(w.env.TSMOD_STICKY), 0, "marks")
end)

-- LUA-DT-21. Summary: a dead unit with the status gets no mark.
-- Pre: dead enemy E1 at (2, 2), with the status. Input: Dragan, skill SC, target (2, 2).
-- Exp: TSMOD_STICKY is empty.
case("LUA-DT-21", function(w)
  local e = unit(w, "E1", "B", 2, 2, 40)
  e.sticky, e.dead = true, true
  w.env.l_SelectedAttackInfo = {InfoGopId = SC}
  w.target = {X = 2, Y = 2}
  w.env.CheckTrapAndSlipAfterAction(DRAGAN)
  eq(count(w.env.TSMOD_STICKY), 0, "marks")
end)

-- LUA-DT-22. Summary: a unit in GetDamageInfo() gets a mark, also when it is not on the target tile.
-- Pre: ally A1 at (7, 7), with the status, GetDamageInfo() = {A1 = ...}. Input: Dragan, skill SC, target nil.
-- Exp: TSMOD_STICKY.A1 at (7, 7).
case("LUA-DT-22", function(w)
  unit(w, "A1", "A", 7, 7, 30).sticky = true
  w.damage = {A1 = {}}
  w.env.l_SelectedAttackInfo = {InfoGopId = SC}
  w.env.CheckTrapAndSlipAfterAction(DRAGAN)
  local m = w.env.TSMOD_STICKY.A1
  ok(m ~= nil and m.X == 7 and m.Y == 7, "A1 is marked at (7, 7)")
end)

-- LUA-DT-23. Summary: a different unit uses the SC skill id. No mark occurs.
-- Pre: enemy E1 at (2, 2) with the status. Input: active unit UNIT_OTHER, skill SC, target (2, 2).
-- Exp: TSMOD_STICKY is empty, the return value is 7.
case("LUA-DT-23", function(w)
  unit(w, "E1", "B", 2, 2, 40).sticky = true
  w.env.l_SelectedAttackInfo = {InfoGopId = SC}
  w.target = {X = 2, Y = 2}
  eq(w.env.CheckTrapAndSlipAfterAction("UNIT_OTHER"), 7, "return value")
  eq(count(w.env.TSMOD_STICKY), 0, "marks")
end)

---------------------------------------------------------------------------------------------------
-- `Sticky Charge`: check (TSModStickyCheck)
---------------------------------------------------------------------------------------------------

-- LUA-DT-24. Summary: the unit has the status. The mark stays and follows the unit and its HP.
-- Pre: E1 has a mark at (2, 2) HP 40. E1 moved to (5, 1) and has HP 35 and the status. Input: TSModStickyCheck().
-- Exp: the mark is at (5, 1) with Hp 35, Err 0, no StartFire.
case("LUA-DT-24", function(w)
  local e = marked(w, "E1", 2, 2, 40)
  e.loc, e.hp = {X = 5, Y = 1}, 35
  w.env.TSModStickyCheck()
  local m = w.env.TSMOD_STICKY.E1
  ok(m ~= nil, "mark stays")
  eq(m.X, 5, "mark X")
  eq(m.Y, 1, "mark Y")
  eq(m.Hp, 35, "mark Hp")
  eq(m.Err, 0, "error count")
  eq(#stubs.calls_of(w, "StartFire"), 0, "StartFire calls")
end)

-- LUA-DT-25. Summary: detonation. The status is gone and the HP decreased. Fire on the 5 tiles of the mark.
-- Pre: E1 has a mark at (2, 2) HP 40. Input: status gone, HP 39 (boundary: 1 less), TSModStickyCheck().
-- Exp: StartFire on the 5 tiles around (2, 2), the mark is removed.
case("LUA-DT-25", function(w)
  local e = marked(w, "E1", 2, 2, 40)
  e.sticky, e.hp = false, 39
  w.env.TSModStickyCheck()
  eq(stubs.fire_tiles(w), stubs.cross(2, 2), "fire tiles")
  eq(w.env.TSMOD_STICKY.E1, nil, "mark")
end)

-- LUA-DT-26. Summary: defuse. The status is gone and the HP is equal (boundary). No fire.
-- Pre: E1 has a mark at (2, 2) HP 40. Input: status gone, HP 40, TSModStickyCheck().
-- Exp: no StartFire, log line `"dragan: sticky charge defused on E1"`, the mark is removed.
case("LUA-DT-26", function(w)
  local e = marked(w, "E1", 2, 2, 40)
  e.sticky = false
  w.env.TSModStickyCheck()
  eq(#stubs.calls_of(w, "StartFire"), 0, "StartFire calls")
  ok(stubs.logged(w, "dragan: sticky charge defused on E1"), "defuse log line")
  eq(w.env.TSMOD_STICKY.E1, nil, "mark")
end)

-- LUA-DT-27. Summary: defuse. The status is gone and the HP increased (a heal). No fire.
-- Pre: E1 has a mark, HP 40. Input: status gone, HP 45, TSModStickyCheck().
-- Exp: no StartFire, a defuse log line.
case("LUA-DT-27", function(w)
  local e = marked(w, "E1", 2, 2, 40)
  e.sticky, e.hp = false, 45
  w.env.TSModStickyCheck()
  eq(#stubs.calls_of(w, "StartFire"), 0, "StartFire calls")
  ok(stubs.logged(w, "dragan: sticky charge defused on E1"), "defuse log line")
end)

-- LUA-DT-28. Summary: detonation. The unit is dead. Fire on the last known tile, also when the tile is nil.
-- Pre: E1 has a mark at (2, 2). Input: E1 dead, location nil, TSModStickyCheck().
-- Exp: StartFire on the 5 tiles around (2, 2), the mark is removed.
case("LUA-DT-28", function(w)
  local e = marked(w, "E1", 2, 2, 40)
  e.dead, e.loc = true, nil
  w.env.TSModStickyCheck()
  eq(stubs.fire_tiles(w), stubs.cross(2, 2), "fire tiles")
  eq(w.env.TSMOD_STICKY.E1, nil, "mark")
end)

-- LUA-DT-29. Summary: nil-location guard. The unit has the status, and the tile is nil. The mark keeps its last tile.
-- Pre: E1 has a mark at (2, 2). Input: location nil, with the status, TSModStickyCheck().
-- Exp: the mark stays at (2, 2), Err 0, no error log line.
case("LUA-DT-29", function(w)
  local e = marked(w, "E1", 2, 2, 40)
  e.loc = nil
  w.env.TSModStickyCheck()
  local m = w.env.TSMOD_STICKY.E1
  ok(m ~= nil, "mark stays")
  eq(m.X, 2, "mark X")
  eq(m.Y, 2, "mark Y")
  eq(m.Err, 0, "error count")
  ok(not stubs.logged(w, "error"), "no error log line")
end)

-- Makes the tile read of E1 give an error, and runs the check n times.
local function failing_checks(w, n)
  marked(w, "E1", 2, 2, 40)
  w.raise.GetActorMapGridLocation = "boom"
  for _ = 1, n do w.env.TSModStickyCheck() end
end

-- LUA-DT-30. Summary: error count 1 (a value in the range of "keep"). The mark stays.
-- Pre: E1 has a mark, the tile read gives an error. Input: TSModStickyCheck() 1 time.
-- Exp: the mark stays with Err 1, no log line.
case("LUA-DT-30", function(w)
  failing_checks(w, 1)
  local m = w.env.TSMOD_STICKY.E1
  ok(m ~= nil, "mark stays")
  eq(m.Err, 1, "error count")
  eq(#w.log, 0, "log lines")
end)

-- LUA-DT-31. Summary: error count 2 (boundary: last value of "keep"). The mark stays.
-- Pre: E1 has a mark, the tile read gives an error. Input: TSModStickyCheck() 2 times.
-- Exp: the mark stays with Err 2, no log line.
case("LUA-DT-31", function(w)
  failing_checks(w, 2)
  local m = w.env.TSMOD_STICKY.E1
  ok(m ~= nil, "mark stays")
  eq(m.Err, 2, "error count")
  eq(#w.log, 0, "log lines")
end)

-- LUA-DT-32. Summary: error count 3 (boundary: first value of "remove"). The check removes the mark.
-- Pre: E1 has a mark, the tile read gives an error. Input: TSModStickyCheck() 3 times.
-- Exp: the mark is removed, 1 log line `"error in the sticky charge check, unit removed: E1 boom"`.
case("LUA-DT-32", function(w)
  failing_checks(w, 3)
  eq(w.env.TSMOD_STICKY.E1, nil, "mark")
  eq(#w.log, 1, "log lines")
  ok(stubs.logged(w, "dragan: error in the sticky charge check, unit removed: E1 boom"), "removal log line")
end)

-- LUA-DT-33. Summary: a check without an error sets the count to 0. Only errors in sequence count.
-- Pre: E1 has a mark. Input: 2 checks with an error, 1 good check, 2 checks with an error.
-- Exp: the mark stays with Err 2.
case("LUA-DT-33", function(w)
  failing_checks(w, 2)
  w.raise.GetActorMapGridLocation = nil
  w.env.TSModStickyCheck()
  w.raise.GetActorMapGridLocation = "boom"
  w.env.TSModStickyCheck()
  w.env.TSModStickyCheck()
  local m = w.env.TSMOD_STICKY.E1
  ok(m ~= nil, "mark stays")
  eq(m.Err, 2, "error count")
end)

-- LUA-DT-34. Summary: an error for 1 unit does not stop the check of a different unit.
-- Pre: E1 and E2 have marks. The tile read of E1 gives an error. E2 has no status, and its HP decreased.
-- Input: TSModStickyCheck(). Exp: fire around the tile of E2, the E2 mark is removed, the E1 mark stays with Err 1.
case("LUA-DT-34", function(w)
  marked(w, "E1", 2, 2, 40)
  unit(w, "E2", "B", 8, 8, 10)
  w.env.TSMOD_STICKY.E2 = {X = 8, Y = 8, Hp = 20}
  w.raise.GetActorMapGridLocation = function(u) if u == "E1" then return "boom" end end
  w.env.TSModStickyCheck()
  eq(stubs.fire_tiles(w), stubs.cross(8, 8), "fire tiles")
  eq(w.env.TSMOD_STICKY.E2, nil, "E2 mark")
  eq(w.env.TSMOD_STICKY.E1.Err, 1, "E1 error count")
end)

-- LUA-DT-35. Summary: an error in the status read counts as an error. The mark stays (Err 1).
-- Requirement: "An error does not remove the entry immediately" (comment above TSModStickyCheck).
-- Pre: E1 has a mark, HP 40, with the status, HP the same.
-- Input: IsStatusEffectTriggered gives the error "boom", 1 check.
-- Exp: the mark stays with Err 1, no defuse log line.
-- (DEFECT-LUA-1 is repaired. Before the repair, the check removed the mark as defused.)
case("LUA-DT-35", function(w)
  marked(w, "E1", 2, 2, 40)
  w.raise.IsStatusEffectTriggered = "boom"
  w.env.TSModStickyCheck()
  ok(not stubs.logged(w, "defused"), "no defuse log line")
  local m = w.env.TSMOD_STICKY.E1
  ok(m ~= nil, "mark stays")
  eq(m.Err, 1, "error count")
end)

-- Makes the status read of E1 give an error, and runs the check n times. The HP of E1 decreased, thus a status read
-- that gives "status gone" causes an incorrect fire.
local function failing_status_checks(w, n)
  local e = marked(w, "E1", 2, 2, 40)
  e.hp = 30
  w.raise.IsStatusEffectTriggered = "boom"
  for _ = 1, n do w.env.TSModStickyCheck() end
  return e
end

-- LUA-DT-44. Summary: 3 status-read errors in sequence (boundary: first value of "remove"). The check removes the
-- mark without a fire.
-- Pre: E1 has a mark at (2, 2) HP 40, and the HP decreased to 30.
-- Input: IsStatusEffectTriggered gives the error "boom", 3 checks.
-- Exp: the mark is removed, 1 log line `"error in the sticky charge check, unit removed: E1 boom"`, no StartFire,
-- no defuse log line.
case("LUA-DT-44", function(w)
  failing_status_checks(w, 3)
  eq(w.env.TSMOD_STICKY.E1, nil, "mark")
  eq(#w.log, 1, "log lines")
  ok(stubs.logged(w, "dragan: error in the sticky charge check, unit removed: E1 boom"), "removal log line")
  eq(#stubs.calls_of(w, "StartFire"), 0, "StartFire calls")
end)

-- LUA-DT-45. Summary: 2 status-read errors (boundary: last value of "keep"), then a good read. The mark stays.
-- Pre: E1 has a mark at (2, 2) HP 40, and the HP decreased to 30.
-- Input: 2 checks with an error, then 1 check with the status.
-- Exp: the mark stays with Err 0 and Hp 30, no StartFire, no log line.
case("LUA-DT-45", function(w)
  failing_status_checks(w, 2)
  eq(w.env.TSMOD_STICKY.E1.Err, 2, "error count after 2 errors")
  w.raise.IsStatusEffectTriggered = nil
  w.env.TSModStickyCheck()
  local m = w.env.TSMOD_STICKY.E1
  ok(m ~= nil, "mark stays")
  eq(m.Err, 0, "error count")
  eq(m.Hp, 30, "mark Hp")
  eq(#stubs.calls_of(w, "StartFire"), 0, "StartFire calls")
  eq(#w.log, 0, "log lines")
end)

-- LUA-DT-46. Summary: the mark and the check examine only status 34 (DELAY_DAMAGE) (mock: call record).
-- Pre: E1 at (2, 2) with the status. Input: Dragan, skill SC, target (2, 2), then TSModStickyCheck().
-- Exp: E1 gets a mark. Each IsStatusEffectTriggered call has the arguments E1 and 34. There are 2 calls or more.
case("LUA-DT-46", function(w)
  unit(w, "E1", "B", 2, 2, 40).sticky = true
  w.env.l_SelectedAttackInfo = {InfoGopId = SC}
  w.target = {X = 2, Y = 2}
  w.env.CheckTrapAndSlipAfterAction(DRAGAN)
  w.env.TSModStickyCheck()
  ok(w.env.TSMOD_STICKY.E1 ~= nil, "E1 is marked")
  local calls = stubs.calls_of(w, "IsStatusEffectTriggered")
  ok(#calls >= 2, "IsStatusEffectTriggered calls (mark and check): " .. #calls)
  for i, c in ipairs(calls) do
    eq(c.args[1], "E1", "unit of call " .. i)
    eq(c.args[2], stubs.DELAY_DAMAGE, "status of call " .. i)
  end
end)

-- LUA-DT-47. Summary: an error in the status read at the mark. The unit gets no mark, and no error goes to the game.
-- Pre: enemy E1 at (2, 2) with the status. Input: Dragan, skill SC, target (2, 2), IsStatusEffectTriggered
-- gives the error "boom".
-- Exp: the return value is 7, TSMOD_STICKY is empty, no error log line.
case("LUA-DT-47", function(w)
  unit(w, "E1", "B", 2, 2, 40).sticky = true
  w.env.l_SelectedAttackInfo = {InfoGopId = SC}
  w.target = {X = 2, Y = 2}
  w.raise.IsStatusEffectTriggered = "boom"
  eq(w.env.CheckTrapAndSlipAfterAction(DRAGAN), 7, "return value")
  eq(count(w.env.TSMOD_STICKY), 0, "marks")
  ok(not stubs.logged(w, "error"), "no error log line")
  eq(#stubs.calls_of(w, "IsStatusEffectTriggered"), 1, "status reads")
end)

---------------------------------------------------------------------------------------------------
-- `Sticky Charge`: the wrappers of the turn flow
---------------------------------------------------------------------------------------------------

-- Gives a test: the wrapper keeps the return value of the game function. The check runs after the game function.
local function wrapper_case(id, name, args, expected)
  case(id, function(w)
    local e = marked(w, "E1", 2, 2, 40)
    e.sticky, e.hp = false, 30
    eq(w.env[name](unpack(args)), expected, "return value")
    local orig = stubs.calls_of(w, name)
    eq(#orig, 1, "original calls")
    for i, a in ipairs(args) do eq(orig[1].args[i], a, "original argument " .. i) end
    ok(stubs.first_index(w, name) < stubs.first_index(w, "StartFire"), "the check runs after the original")
  end)
end

-- LUA-DT-36. Summary: AutoAttackImpl keeps the return value (11) and its argument, then runs the check.
-- Pre: the mark of E1 detonated. Input: AutoAttackImpl("U1"). Exp: 11, fire after the game function.
wrapper_case("LUA-DT-36", "AutoAttackImpl", {"U1"}, 11)

-- LUA-DT-37. Summary: DamageUnitsTrigger keeps the return value (12) and its 2 arguments, then runs the check.
-- Pre: the mark of E1 detonated. Input: DamageUnitsTrigger("U1", "LIST"). Exp: 12, fire after the game function.
wrapper_case("LUA-DT-37", "DamageUnitsTrigger", {"U1", "LIST"}, 12)

-- LUA-DT-38. Summary: OnPreStartActiveUnitCommandSelect keeps the return value (13), then runs the check.
-- Pre: the mark of E1 detonated. Input: OnPreStartActiveUnitCommandSelect(). Exp: 13, fire after the game function.
wrapper_case("LUA-DT-38", "OnPreStartActiveUnitCommandSelect", {}, 13)

-- LUA-DT-39. Summary: OnEndActiveUnitTurn keeps the return value (14), then runs the check.
-- Pre: the mark of E1 detonated. Input: OnEndActiveUnitTurn(). Exp: 14, fire after the game function.
wrapper_case("LUA-DT-39", "OnEndActiveUnitTurn", {}, 14)

-- LUA-DT-40. Summary: CheckTrapAndSlipAfterAction keeps the return value (7), then runs the check.
-- Pre: the mark of E1 detonated. Input: CheckTrapAndSlipAfterAction("U1"). Exp: 7, fire after the game function.
wrapper_case("LUA-DT-40", "CheckTrapAndSlipAfterAction", {"U1"}, 7)

---------------------------------------------------------------------------------------------------
-- Release log (TSMOD_RLOG)
---------------------------------------------------------------------------------------------------

-- LUA-DT-41. Summary: TSMOD_RLOG is missing (no release_log mod). The blast occurs without an error.
-- Pre: trap at (3, 4), TSMOD_RLOG nil. Input: activationTrap("STEP").
-- Exp: the return value is 2, the 5 fire tiles.
case("LUA-DT-41", function(w)
  w.env.TSMOD_RLOG = nil
  armed_trap(w, 3, 4)
  eq(w.env.activationTrap("STEP"), 2, "return value")
  eq(stubs.fire_tiles(w), stubs.cross(3, 4), "fire tiles")
end)

-- LUA-DT-42. Summary: TSMOD_RLOG gives an error. The error does not go to the game.
-- Pre: trap at (3, 4), TSMOD_RLOG gives the error "log down". Input: activationTrap("STEP").
-- Exp: the return value is 2, the 5 fire tiles, the hook called TSMOD_RLOG.
case("LUA-DT-42", function(w)
  w.raise.TSMOD_RLOG = "log down"
  armed_trap(w, 3, 4)
  eq(w.env.activationTrap("STEP"), 2, "return value")
  eq(stubs.fire_tiles(w), stubs.cross(3, 4), "fire tiles")
  ok(#stubs.calls_of(w, "TSMOD_RLOG") >= 1, "TSMOD_RLOG calls")
end)

-- LUA-DT-43. Summary: TSMOD_RLOG is a global of a different env (metatable), not of the mod env. The hook ignores it.
-- Pre: the mod env has no TSMOD_RLOG, _G has one. Input: activationTrap("STEP") on a trap.
-- Exp: the global function of _G gets no call (rawget does not read through __index).
case("LUA-DT-43", function(w)
  local hits = 0
  w.env.TSMOD_RLOG = nil
  rawset(_G, "TSMOD_RLOG", function() hits = hits + 1 end)
  armed_trap(w, 3, 4)
  w.env.activationTrap("STEP")
  rawset(_G, "TSMOD_RLOG", nil)
  eq(hits, 0, "calls of the _G logger")
end)

return T
