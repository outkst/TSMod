
-- [TSMod] Landroi: Heroic End (user, 2026-11-19; mods/landroi_last_breath_proposal.md).
-- A 0-TP self-cast weapon skill (BATTLE_ABILITY_POWER_SHOOT_N008P). The attack of the skill hits Landroi for 100% of
-- his max HP. Thus the game usually KOs him through the usual damage path. After the skill resolves:
--   1. every living ally (team A, not Landroi) gets two buff sets via AddBuffDebuffToUnit(unit, attackParamId)
--      [read: +ed40b0 applies that AttackParam's BuffEffectAtk]: STR/INT/DEF/MDF and DEX/AGI/LUK/SPD, level II, 2 turns;
--   2. If Landroi is still alive, he takes damage equal to his current HP (ApplyDamage). This is only a fallback.
--      The fallback KO goes through the game's own
--      "fell on his own turn" path (CheckTriggerHPZeroFromSlipDamage, else CheckHpZero; as OnPreStartActiveUnitCommandSelect).
-- Returns 0 so the action loop ends his turn. Each result goes to TSMod_log.txt (mods/release_log): the buffs, the
-- KO by the attack of the skill, the fallback KO, and each error.
local TSMOD_HE_IDS = {["BATTLE_ABILITY_POWER_SHOOT_N008P"] = true}
local TSMOD_HE_UNIT = "UNIT_MASTER_CH_N008"
local TSMOD_HE_SETS = {"BATTLE_ATTACKPARAM_HEROIC_END_A_N008P", "BATTLE_ATTACKPARAM_HEROIC_END_B_N008P"}
local tsmod_he_env = getfenv(1)

-- Writes a line to the release log (mods/release_log). Does nothing if that mod is not in the build.
local function tsmod_he_log(...)
  local f = rawget(tsmod_he_env, "TSMOD_RLOG")
  if type(f) == "function" then pcall(f, ...) end
end

local function tsmod_he_resolve()
  for _, u in pairs(GetUnitNameList(ETeamIdTEAM_A) or {}) do
    if u ~= TSMOD_HE_UNIT and IsBattleUnitDead(u) == false then
      for _, ap in ipairs(TSMOD_HE_SETS) do
        AddBuffDebuffToUnit(u, ap)
      end
      local ok, p = pcall(GetActorMapGridLocation, u)
      if ok and p ~= nil then pcall(SpawnEffectMapGridCoord, "Buff000", p.X, p.Y, 0, 0, 1.0) end
    end
  end
  tsmod_he_log("heroic end: buffs applied")
  -- The attack of the skill can KO Landroi through the usual damage path. Then the game does the KO procedure.
  if IsBattleUnitDead(TSMOD_HE_UNIT) == true then
    tsmod_he_log("heroic end: Landroi fell from the attack of the skill")
    return
  end
  local st = GetUnitStatus(TSMOD_HE_UNIT)
  if st ~= nil and st.Hp ~= nil and st.Hp > 0 then
    ApplyDamage(TSMOD_HE_UNIT, st.Hp)
  end
  if IsBattleUnitDead(TSMOD_HE_UNIT) == true then
    tsmod_he_log("heroic end: Landroi is down")
    RequestUpdatePlayerInfo()
    if CheckTriggerHPZeroFromSlipDamage(TSMOD_HE_UNIT) == false then
      CheckHpZero(TSMOD_HE_UNIT)
    end
  else
    tsmod_he_log("heroic end: Landroi is alive after the damage")
  end
end

local tsmod_he_orig_after = CheckTrapAndSlipAfterAction
function CheckTrapAndSlipAfterAction(activeUnit)
  local fire = activeUnit == TSMOD_HE_UNIT and l_SelectedAttackInfo ~= nil and TSMOD_HE_IDS[l_SelectedAttackInfo.InfoGopId] == true
  local r = tsmod_he_orig_after(activeUnit)
  if fire then
    local ok, err = pcall(tsmod_he_resolve)
    if not ok then tsmod_he_log("heroic end: error", err) end
    return 0
  end
  return r
end
