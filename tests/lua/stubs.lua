-- Stub game environment (test doubles) for the `BattleBase` Lua hooks of TSMod.
--
-- Each test gets a new world from `stubs.new()`. A world has these fields:
--   `units`    `name -> {team = "A"|"B", hp, pct, dead, loc = {X, Y}|nil, sticky (status 34), gop (unit id)}`.
--   `target`   The return value of `GetAttackTargetCoordinate()`.
--   `damage`   The return value of `GetDamageInfo()`.
--   `returns`  The name of a game function -> its return value.
--   `raise`    The name of a stub -> an error message, or a `function(...)` that gives a message or `nil`.
--   `calls`    A list of `{name = ..., args = {...}}` for each stub call, in sequence.
--   `log`      A list of the `TSMOD_RLOG` lines (a space is between each 2 values).
--   `env`      The global table of the mod chunk (`load()` sets it with `setfenv`).
-- The stubs read the world when the mod calls them. Thus a test can change the world after `load()`.

local stubs = {}

-- The value of EStatusEffect DELAY_DAMAGE [read: exe enum]. `IsStatusEffectTriggered` reads `sticky` only for it.
stubs.DELAY_DAMAGE = 34

-- Gives the default values of a world. `reset()` and `new()` use it.
local function tsmod_fresh(w)
  w.units = {}
  w.target = nil
  w.damage = nil
  w.returns = {
    CheckTrapAndSlipAfterAction = 7,
    activationTrap = 2,
    AutoAttackImpl = 11,
    DamageUnitsTrigger = 12,
    OnPreStartActiveUnitCommandSelect = 13,
    OnEndActiveUnitTurn = 14,
    BeginPlaySequenceForBattle = 15,
    OnActiveUnit = 16,
  }
  w.raise = {}
  w.calls = {}
  w.log = {}
  w.slip_result = false   -- `CheckTriggerHPZeroFromSlipDamage`
  w.damage_kills = true   -- `ApplyDamage` sets `dead` when HP gets to 0
end

-- Records a call, and gives the error that the world sets, if there is one.
local function tsmod_enter(w, name, ...)
  w.calls[#w.calls + 1] = {name = name, args = {...}}
  local r = w.raise[name]
  if type(r) == "function" then r = r(...) end
  if r ~= nil then error(r, 0) end
end

-- Makes the global table of the mod chunk. Other names go to the Lua globals (`pairs`, `math`, `pcall`, and so on).
local function tsmod_make_env(w)
  local env = setmetatable({}, {__index = _G})
  local function def(name, impl)
    env[name] = function(...)
      tsmod_enter(w, name, ...)
      return impl(...)
    end
  end
  local function unit(u) return w.units[u] end

  env.ETeamIdTEAM_A = "A"
  env.ETeamIdTEAM_B = "B"
  env.l_SelectedAttackInfo = nil

  def("GetUnitNameList", function(team)
    local names = {}
    for name, m in pairs(w.units) do
      if m.team == team then names[#names + 1] = name end
    end
    table.sort(names)
    return names
  end)
  def("GetActorMapGridLocation", function(u)
    local m = unit(u)
    if m == nil or m.loc == nil then return nil end
    return {X = m.loc.X, Y = m.loc.Y}
  end)
  def("IsBattleUnitDead", function(u)
    local m = unit(u)
    return m ~= nil and m.dead == true
  end)
  def("GetUnitStatus", function(u)
    local m = unit(u)
    if m == nil or m.hp == nil then return nil end
    return {Hp = m.hp, PercentHp = m.pct or 100}
  end)
  -- Only status 34 (`DELAY_DAMAGE`) reads the `sticky` field. Each other status is `false`.
  def("IsStatusEffectTriggered", function(u, status)
    local m = unit(u)
    return status == stubs.DELAY_DAMAGE and m ~= nil and m.sticky == true
  end)
  def("GetUnitNameListAllIncludeDecoyAndTurret", function()
    local names = {}
    for name, _ in pairs(w.units) do names[#names + 1] = name end
    table.sort(names)
    return names
  end)
  def("GetTeamId", function(u)
    local m = unit(u)
    return m ~= nil and m.team or nil
  end)
  def("GetUnitGopId", function(u)
    local m = unit(u)
    return m ~= nil and (m.gop or u) or nil
  end)
  def("GetAIType", function() return 0 end)
  -- `true` moves the unit to team A. `false` changes nothing [tested in game, see mods/d_hooks].
  def("ChangeUnitFriendlyType", function(u, friendly)
    local m = unit(u)
    if m ~= nil and friendly then m.team = "A" end
  end)
  def("GetAttackTargetCoordinate", function() return w.target end)
  def("GetDamageInfo", function() return w.damage end)
  def("ApplyDamage", function(u, amount)
    local m = unit(u)
    if m ~= nil and m.hp ~= nil then
      m.hp = m.hp - amount
      if m.hp <= 0 and w.damage_kills then m.hp = 0; m.dead = true end
    end
  end)
  def("StartFire", function() end)
  def("StartPuddle", function() end)
  def("StartFreeze", function() end)
  def("SpawnEffectMapGridCoord", function() end)
  def("AddBuffDebuffToUnit", function() end)
  def("RequestUpdatePlayerInfo", function() end)
  def("CheckTriggerHPZeroFromSlipDamage", function() return w.slip_result end)
  def("CheckHpZero", function() end)
  for name, _ in pairs(w.returns) do
    def(name, function() return w.returns[name] end)
  end

  -- The release log of `mods/release_log`. A test sets `env.TSMOD_RLOG = nil` to remove it.
  env.TSMOD_RLOG = function(...)
    tsmod_enter(w, "TSMOD_RLOG", ...)
    local out = {}
    for i = 1, select("#", ...) do out[#out + 1] = tostring((select(i, ...))) end
    w.log[#w.log + 1] = table.concat(out, " ")
  end
  return env
end

-- Sets the world to the clean condition of the start (setup). It removes the previous `env` and its mod globals.
function stubs.reset(w)
  tsmod_fresh(w)
  w.env = tsmod_make_env(w)
  return w
end

-- Gives a new clean world.
function stubs.new()
  return stubs.reset({})
end

-- Loads the mod file into the env of the world. Each world has different globals (`setfenv`).
function stubs.load(w, path)
  local chunk, err = loadfile(path)
  if chunk == nil then error("cannot load " .. tostring(path) .. ": " .. tostring(err), 0) end
  setfenv(chunk, w.env)
  chunk()
  -- Remove the load calls (for example `GetUnitNameList` at load time, if a mod has it).
  w.calls = {}
  return w
end

-- Gives the calls of 1 stub, in sequence.
function stubs.calls_of(w, name)
  local out = {}
  for _, c in ipairs(w.calls) do
    if c.name == name then out[#out + 1] = c end
  end
  return out
end

-- Gives the position of the first call of a stub in `w.calls`, or `nil`.
function stubs.first_index(w, name)
  for i, c in ipairs(w.calls) do
    if c.name == name then return i end
  end
  return nil
end

-- Gives `true` if a log line contains the text (the text is not a pattern).
function stubs.logged(w, text)
  for _, line in ipairs(w.log) do
    if string.find(line, text, 1, true) then return true end
  end
  return false
end

-- Assertions. Each one gives an error with a clear message.
function stubs.eq(actual, expected, what)
  if actual ~= expected then
    error((what or "value") .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
  end
end

function stubs.ok(cond, what)
  if not cond then error(what or "condition is false", 2) end
end

-- Gives the tiles of the `StartFire` calls as a sorted string, for example `"1,2 2,2"`.
function stubs.fire_tiles(w)
  local tiles = {}
  for _, c in ipairs(stubs.calls_of(w, "StartFire")) do
    tiles[#tiles + 1] = c.args[1] .. "," .. c.args[2]
  end
  table.sort(tiles)
  return table.concat(tiles, " ")
end

-- The 5 tiles of a blast at (x, y): the tile and its 4 neighbors, sorted as `fire_tiles()` sorts them.
function stubs.cross(x, y)
  local tiles = {}
  for _, d in ipairs({{0, 0}, {1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
    tiles[#tiles + 1] = (x + d[1]) .. "," .. (y + d[2])
  end
  table.sort(tiles)
  return table.concat(tiles, " ")
end

return stubs
