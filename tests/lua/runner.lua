-- Test runner for the stub-based Lua tests of TSMod (Lua 5.1).
--
-- Command: `lua5.1 runner.lua TEST_FILE [CASE_ID|all|list] [MOD_FILE]`
--   `TEST_FILE`  a test file that returns `{mod = "mods/.../x.lua", cases = {{id = ..., fn = ...}, ...}}`
--   `CASE_ID`    1 test, or `all` (the default). `list` prints the ID of each test, 1 on each line, and runs no test.
--   `MOD_FILE`   the mod file to test. The default is `T.mod`, relative to the root of the repository.
-- The runner prints 1 line for each test: `PASS <id>` or `FAIL <id>: <message>`.
-- The exit code is 1 if a test is not satisfactory, or if the runner does not find the test. If not, it is 0.

local function tsmod_dir_of(path)
  return (string.gsub(path, "[/\\][^/\\]*$", ""))
end

local here = tsmod_dir_of(arg[0])
if here == arg[0] then here = "." end
package.path = here .. "/?.lua;" .. package.path

local stubs = require("stubs")

local test_file, want, mod_file = arg[1], arg[2] or "all", arg[3]
if test_file == nil then
  io.stderr:write("usage: lua5.1 runner.lua TEST_FILE [CASE_ID|all|list] [MOD_FILE]\n")
  os.exit(2)
end

local T = dofile(test_file)
mod_file = mod_file or (here .. "/../../" .. T.mod)

if want == "list" then
  for _, c in ipairs(T.cases) do print(c.id) end
  os.exit(0)
end

local failed, ran = 0, 0
for _, c in ipairs(T.cases) do
  if want == "all" or want == c.id then
    ran = ran + 1
    -- Setup: a new world and a new copy of the mod for each test.
    local w = stubs.new()
    local ok, err = pcall(function()
      stubs.load(w, mod_file)
      c.fn(w)
    end)
    -- Teardown: remove the data of the test.
    stubs.reset(w)
    if ok then
      print("PASS " .. c.id)
    else
      failed = failed + 1
      print("FAIL " .. c.id .. ": " .. tostring(err))
    end
  end
end

if ran == 0 then
  print("FAIL " .. want .. ": case not found in " .. test_file)
  os.exit(1)
end
os.exit(failed == 0 and 0 or 1)
