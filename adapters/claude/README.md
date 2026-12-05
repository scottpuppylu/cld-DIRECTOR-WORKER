# adapters/claude：Claude Code 轉接層

只有這個變體有的檔。安裝指令在下面「安裝」，根目錄 README「安裝」節說什麼時候跑；其他是細節。

| 項目 | 檔案 | 為什麼基板沒有 |
|---|---|---|
| hook 設定、`hook_guard`、裝好沒有的檢查 | `hooks.py` | 只有 Claude Code 讀 `.claude/settings.local.json` |
| 單一 PostToolUse 分派（G3） | `post_tool_hook.py` | 同上 |
| 規格閘門 hook（R6，一般和小白模式都有） | `spec_gate_hook.py`、`GATE_RULES.json` | 同上 |
| 和基板逐檔比對 | `BASE_SYNC.json`；`base_sync_check.py` 只是入口，檢查本身是基板的 `tools/base_sync_check.py`（3.0.0 B6） | 有變體才有得比 |
| 轉接層自己的測試 | `selftest_claude.py`（CI：`.github/workflows/claude-adapter.yml`） | 同上 |

## 安裝

`<R>` 是本規則包，看到 `CLAUDE_HOOKS: PASS` 才算裝好。一般模式第 3 步跑第 1～3 行；小白模式在快速路徑第 2、3 點之間跑第 1、2、4 行：

```text
python -I -X utf8 <R>/tools/install.py install --to <專案>/DIRECTOR/tools --execute
python -I -X utf8 <R>/tools/bootstrap_repo.py --repo <專案>
python -I -X utf8 <R>/adapters/claude/hooks.py apply --repo <專案> --tools <專案>/DIRECTOR/tools -- --runtime-guard --danger-guard
python -I -X utf8 <R>/adapters/claude/hooks.py apply --repo <專案> --tools <專案>/DIRECTOR/tools --beginner
```

第 4 行（`--beginner`）自己會加 `--danger-guard`：核准規格後，`git push --force`、`git reset --hard`、`rm -rf` 這類 D01～D06 危險指令照樣擋。

## 需要的版本

- Claude Code ≥2.1.295：hook 項目的 `"onFailure": "block"` 從這一版起才有作用。更舊的版本 hook 壞掉時呼叫會照常執行。
- `hooks.py apply` 寫的每個 PreToolUse 項目（規格閘門、舊的 hook_guard、`--danger-guard`、`--usage-line`、`--pause-hook`）都有 `"onFailure": "block"`，`hooks.py check` 會查。Stop、UserPromptSubmit 這些事件不加：官方說 `onFailure` 只對 PreToolUse 這類能擋的事件有作用（https://code.claude.com/docs/en/hooks ）。
- Windows 上 2.1.310 以前要有 Git Bash，否則有些 hook 指令會被跳過；2.1.314 以前 Monitor 的指令不經過閘門。

## R6 規格閘門：是護欄，不是安全邊界

R6（PLAN §6.3）擋的是「一時手滑」：規格還沒核准就動手寫產品碼、開分支、派工人。它不擋存心繞過的人或模型。

規格通過 `spec_gate.py check` 之前，只放行唯讀的一側，其他一律等規格（exit 2，理由寫在 stderr 給 Claude 看）：

- 讀：Read、Glob、Grep、WebSearch、WebFetch 等，和唯讀型的 Agent（Explore、Plan…）。只看工具名就放行，hook 壞了也照樣能讀。
- 不寫檔、不開工人的內建工具（`GATE_RULES.json` 的 `free_tools`）。
- shell：整行每個指令都在唯讀清單上，而且沒有輸出到檔案。`bash -c`、`sh -c`、`cmd /c`、`powershell -Command`、`pwsh -c`、`eval`、`env` 這類包裝會拆開，裡面的每個指令照同一份清單檢查，包裝裡的字串也照同一套查輸出到檔案（`>`、`>>`、`tee`、`Out-File`、`Set-Content`…）；導到 `/dev/null`、`$null` 和 `2>&1` 不算，此外包裝字串裡只要還有 `>` 就擋（`bash -c 'echo "a > b"'` 也會擋，寧可多擋）。拆不開的整行擋下。清單上的指令，會寫檔或執行別的程式的選項照名字擋（`find -exec`、`rg --pre`、`rg --hostname-bin`、`date -s`、`git log --output`…）：`--長選項` 的任何前綴也算（`--snap`＝`--snapshot`，argparse 和 git 都吃前綴），單字母選項黏著值或和別的字母併在一起也算（`-ofile`、`-us`）。`cd` 之後，同一行的相對路徑 DW 工具和 `git add`／`commit` 一律等規格（hook 不追 `cd` 到哪裡）。
- MCP：工具名是讀的字（search、fetch、read、get、list…），而且沒有寫的字。
- 寫：只有 `DIRECTOR/` 的狀態檔和 BOOTSTRAP 第 3 步列的檔（`director_allow`：`DIRECTOR_OPERATING_RULES.md`、`ACTIVE_WORKSTREAMS.md`、`RISK_REGISTER.md`、`director_work.json` 等，照全名比對，不用萬用字元）、checkout 最上層的 `CLAUDE.md`、`CLAUDE.local.md` 和 `.gitignore`（照全名比對），以及不在任何 git checkout 裡的檔。
- 一般模式建置要跑的（BOOTSTRAP 第 3、4、7、11 步）：`bootstrap_repo.py`（`--add` 只能是 `CLAUDE.local.md`）、`setup_project_settings.py` 的報告模式（`--apply` 等規格）、`git check-ignore`，和第 4.3 步的本機 commit：`git add -- CLAUDE.md`、`git [-c user.name=… -c user.email=…] commit -m 訊息 [-q] [--] CLAUDE.md`（`git_commit_allow`）。commit 一定要寫檔名，只能是最上層的 `CLAUDE.md`；有檔名時 git 只 commit 那個檔，暫存區裡別的改動不會被帶進去。其他 `git -c` 設定和 commit 選項一律等規格。

規格通過後也一律擋：從 shell 跑 `spec_gate.py approve`（`approve` 寫在任何位置都算，例如 `spec_gate.py --brief B approve`）和 `gate_check.py --snapshot`（前綴 `--snap`、`--sn`、`--snaps=DIR` 也算），以及寫進 `DIRECTOR/tools`、`DIRECTOR/adapters`、快照資料夾、`.claude/settings*.json`。**規格只由使用者自己核准**：在終端機跑，或在 Claude Code 對話框用 `!` 開頭自己跑。Claude 不代跑。

hook 輸入不是 JSON 物件、規格讀不到、`GATE_RULES.json` 壞了，或 hook 自己出錯：不是讀的呼叫一律擋。hook 根本啟動不了時，要靠 `"onFailure": "block"`（≥2.1.295）才會擋。

要多放行什麼，就加進 `GATE_RULES.json` 的清單；沒列到的工具一律等規格。改了之後重跑 `hooks.py apply`，它會把檔案複製到部署的位置。

### 已知的繞過方式

1. 規格通過後，除了核准和閘門自己的檔，什麼都放行，包括 shell 寫檔。
2. `DIRECTOR/tools` 裡的 DW 工具被當成可信任的。例如 `choice_reconcile.py --db`、`resume_archive.py --execute` 可以寫到任何地方，`bootstrap_repo.py --repo` 可以指向任何 checkout（只寫固定的 exclude 行）。
3. `SendMessage` 不經過閘門判斷（留到 3.0.x）。
4. `.git` 讀不到時，那個位置會被當成「不在 git checkout 裡」，寫入就放行。
5. Claude Code 低於 2.1.295：hook 壞掉時呼叫照常執行。
6. `disableAllHooks`（使用者、managed、專案、local 任一層）或 managed 的 `allowManagedHooksOnly`：閘門完全不跑。
7. 使用者自己裝的其他 hook 可以改寫或放行呼叫。
8. MCP 的讀寫是看工具名的字猜的，名字騙得過就過得去。
9. `DIRECTOR/director_work.json` 在規格通過前可以寫（BOOTSTRAP 第 3、7 步）。R6 不讀它，但 `setup_project_settings.py --apply` 會照它寫 hook 設定；`--apply` 本身要等規格，規格通過後才會照它寫。
10. 不在任何 git checkout 裡的檔可以寫，所以可以在 checkout 外自己做一個 repo，在它的 `.git/config` 放 `core.fsmonitor`、`core.pager` 這類會跑程式的設定，再用 `git -C <那個資料夾> status` 跑起來。hook 只擋命令列上的 `git -c`，不讀 repo 自己的設定。
11. 規格通過前放行的 `git add`／`git commit CLAUDE.md` 會照常跑 repo 自己的 git hook（`pre-commit`、`commit-msg`）和設定的 filter；那些是 repo 原本就有的，hook 不檢查。
12. 包裝字串的 `>` 檢查是粗略的：看不懂的寫法（例如用變數組出 `>`、`printf` 產生的命令再交給 `bash`）一樣抓不到；包裝裡字串含 `>` 的唯讀命令則會被誤擋。
13. BOOTSTRAP 第 11 步的 `DIRECTOR/tools/guard_check.py` 在 `DIRECTOR/tools` 裡，是閘門自己的檔，Write／Edit 一律擋（規格通過後也擋），這一步要由使用者自己放進去；要不要改放位置是基板文件的事，這一版沒改。第 7.5 步的 `context_probe.py`（會啟動 claude CLI）、第 8 步的 `usage_report.py`、第 9 步的 `claude plugin list`／`details` 不在唯讀清單上，規格通過前會等。這些步驟要嘛等規格通過，要嘛由使用者自己在終端機跑。

## `hooks.py check` 的結果

最後一行是 `CLAUDE_HOOKS: PASS|WARN|FAIL worktrees=N problems=N warnings=N`。只有 PASS 才是 exit 0。

- FAIL：確定沒裝好或不會跑。例如缺 hook 項目、沒有 `onFailure: block`、部署的副本和來源不同（`STALE_COPY`／`NO_COPY`）、`disableAllHooks`、Claude Code 太舊（`OLD_CLAUDE`）。
- WARN：看不出來，所以不給 PASS。例如查不到 Claude Code 版本、沒裝 `DIRECTOR/tools/doctor.py`、從部署的那份 `hooks.py` 跑（沒有來源可比）、2.1.314 以前的 Monitor。
- `hooks.py check` 只查設定和檔案，不實際叫 Claude Code 跑一次 hook。

## 順序：一般模式和小白模式

- 一般模式：第 3 步照上面「安裝」跑第 1～3 行，看到 `CLAUDE_HOOKS: PASS` 才開始談需求。
- 小白模式：在快速路徑第 2、3 點之間（問第一個需求問題之前，同一輪）跑第 1、2、4 行（`--beginner`，會一起裝 `--danger-guard`）。閘門從談需求的第一句就在，規格沒核准前寫產品碼會被擋（`selftest_claude.py` 的 `test_beginner_fast_path` 用部署好的 hook 驗）。

## 4.0.0：把基板的 `--hook` 模式接到 Claude Code

基板 4.0.0 的規則（P-LANG、R-13、N1～N18、DW6）是共用的文字和工具；這一節只寫 Claude Code 怎麼接。全部由 `tools/setup_project_settings.py` 的旗標寫進每個 worktree 的 `.claude/settings.local.json`（專案層級，已被 git 忽略），每個旗標寫完都用「放行」和「擋下」兩種樣本試跑一次。

要用時，把上面「安裝」第 3 行 `--` 後面改成：

```text
--runtime-guard --config <CFG> --lang-hook --stop-gate --danger-guard --usage-line --rules-load-log [--round-guard [PATH ...]] [--pause-hook <旗標檔>] [--director-no-edit --director-worktree <總監 worktree>]
```

`<CFG>` 是 `DIRECTOR/director_work.json`。拿掉某個旗標再跑一次 `--apply`，它寫過的項目會被拿掉（先備份），檔案回到原樣；重跑不會重複加。

`--stop-gate`、`--usage-line`、`--round-guard` 的命令經過 `adapters/claude/hook_json.py`（4.0.0+cld.3）：它跑基板工具，再把答案改成 Claude Code 要的 JSON，自己不判斷。`hooks.py apply` 會把它複製到 `<D>/adapters/claude/`；沒有這個檔時，用到這三個旗標的設定會停下來說明原因。

| 基板工具的答案 | Stop | PreToolUse |
|---|---|---|
| 擋下（exit 2） | `{"decision": "block", "reason": 理由}` | `hookSpecificOutput.permissionDecision: "deny"`＋`permissionDecisionReason` |
| 提醒（exit 0 有文字） | `systemMessage`（給使用者看，停下來的動作不會被改成擋） | `hookSpecificOutput.additionalContext`（Claude 看得到，工具照跑） |
| 放行 | 不印東西 | 不印東西 |

都用 exit 0。其他結束碼、工具檔不存在：`hook_json.py` 照原樣傳回（工具檔不存在是 exit 1）；PreToolUse 的項目有 `"onFailure": "block"`，所以這時會擋，Stop 的項目不擋。設定時的試跑結果，JSON 的擋下記成 `2(json)`，JSON 的放行或提醒記成 `0(json)`。

| 旗標 | 寫進設定的東西 |
|---|---|
| `--lang-hook` | Stop：`lang_check.py --hook stop`；UserPromptSubmit：`lang_check.py --hook prompt` |
| `--stop-gate` | Stop：`hook_json.py --event Stop` 包 `stop_gate.py --hook stop`，排在 lang_check 後面 |
| `--danger-guard` | PreToolUse（matcher `*`）：`hook_guard.py --hook pre-tool`。舊的 hook_guard 項目（`--hooks`、`--guard-profile`）是另一筆，不動。`hooks.py apply --beginner` 自動加這個旗標 |
| `--usage-line` | PreToolUse（matcher `*`）：`hook_json.py --event PreToolUse` 包 `usage_line.py --hook pre-tool`；statusLine：`usage_line.py record`。已經有別的 statusLine 就不換掉，印 `STATUSLINE` |
| `--pause-hook FLAG` | PreToolUse（matcher `*`）：`pause_ctl.py hook pre-tool --flag FLAG`，總監的 worktree 不裝 |
| `--rules-load-log [FILE]` | InstructionsLoaded：`doctor.py --rules-load-record FILE`；有 `runtime.rules_load.sessions_log` 時，SessionStart 也記一筆 |
| `--director-no-edit` | 要給 `--config`。只在總監的 worktree：`env.DW_SESSION_ROLE=director`，再加 `--danger-guard` 那一筆；設定檔的 `runtime.roles.director_may_write` 沒有 `**/DIRECTOR/**` 就補上。不寫 `permissions.deny`，舊版寫的 `Edit`、`Write`、`NotebookEdit` 會拿掉 |
| `--round-guard [PATH ...]` | Stop：`hook_json.py --event Stop` 包 `round_check.py --hook stop`（PATH 變成 `--across`），排在 stop_gate 後面；不給旗標時讀設定檔的 `round_guard`（`true` 或路徑清單） |
| `--user-snippet` | 只印出要貼到使用者層級的項目，什麼都不寫 |

### 每一項怎麼接（SPEC_VARIANTS §1 第 3 點）

- **專案層級和使用者層級**：擋下類的 hook 只寫專案層級。安裝時用 `--user-snippet` 問使用者要不要也裝到使用者層級（`~/.claude/settings.json`）；預設不裝，要裝由使用者自己貼。設定的優先順序（官方）：managed ＞ 命令列 `--settings` ＞ `settings.local.json` ＞ `settings.json` ＞ 使用者層級；deny 規則不管寫在哪一層都會擋。
- **P-LANG**：Stop 接 `lang_check --hook stop`，回覆語言不對擋一次、要求重寫；輸入的 `stop_hook_active` 是 true 或同一則已擋過，就只提醒。UserPromptSubmit 接 `--hook prompt`，只提醒（官方：這個事件的 stdout 會加進 Claude 看得到的內容）。新 session：規則檔 `@AGENTS.md` 帶語言規則；恢復或壓縮後由 SessionStart 的 `resume_inject.py`（`--resume-inject`）把 `LANG:` 行放在第一行。子代理：不會繼承對話裡的語言要求，所以派工提示詞的第一行一定寫 `LANG: <language.user>`（`docs/05`），`dispatch_check.py --log` 沒寫會警告。
- **R-13 重置時間**：從狀態列的 JSON 讀。`--usage-line` 讓 statusLine 跑 `usage_line.py record`，把 `rate_limits.five_hour／seven_day` 的 `used_percentage` 和 `resets_at`（Unix 秒）原樣存到 `runtime.usage.file`。官方說這些欄位只有 Pro／Max／Ultra 訂閱才有，而且要等 session 第一次回應之後；讀不到就是 `USAGE_UNKNOWN`、`RESET_AT: UNKNOWN`，改成每 30 分鐘輪詢（`reset_time.py`）。狀態列會顯示 `USAGE_RECORDED …` 這一行。
- **N10 共同規則檔**：專案 `CLAUDE.md` 貼基板的 `templates/CLAUDE_PROJECT_SECTION.md`（cld 沒有覆寫，和基板一樣 444 B），裡面用 `@AGENTS.md` 匯入共用規則；匯入路徑以 `CLAUDE.md` 所在位置為準，不用 symlink。必讀量把 AGENTS.md 算進去（`memory_size_check.py --chain ... --rules-file`）。
- **DW6 總監不改檔**：只用 hook，不用 `permissions.deny`。官方（https://code.claude.com/docs/en/permissions ）：deny 最先查、先符合的規則生效，allow 不能從 deny 裡開例外；只寫工具名的 deny 會把工具整個拿掉。所以 4.0.0+cld.3 以前寫的 `Edit`、`Write`、`NotebookEdit` deny 會讓總監連 `DIRECTOR/RESUME_STATE.md` 這類狀態檔都寫不了，而總監要寫這些檔才能交接。現在由 `hook_guard.py --hook pre-tool` 判斷：總監 session（`DW_SESSION_ROLE=director` 或 `runtime.roles.director_sessions`）寫 `runtime.roles.director_may_write` 以外的路徑（寫入工具、寫入指令、`>`）和 `git commit／add／merge` 都擋 `DIRECTOR_WRITE_BLOCKED [DW6]`；`--director-no-edit` 會把 `**/DIRECTOR/**` 寫進這份清單。代價：hook 是護欄，不像 deny 那樣把工具拿掉；hook 啟動不了時靠 `"onFailure": "block"` 擋。gate 時 `gate_check` 也查總監身分的寫入。
- **N1 整樹停止**：`--pause-hook FLAG`，旗標檔存在時 PreToolUse 擋所有寫入和執行；總監的 worktree 不裝，總監才能下令恢復。已知缺口：基板 4.0.0 的 `pause_ctl.py` 有一行指令能繞過停止（在基板修，cld 不改基板同步的檔案）。
- **N3 用量停止線**：`--usage-line`。PreToolUse 讀用量檔：≥80% 每次呼叫都提醒收尾，≥85% 擋新的重工作（`runtime.usage.heavy_patterns`，預設是不帶 `--group` 的 `selftest.py`）。擋下時回 `permissionDecision: deny`，提醒用 `additionalContext`（`hook_json.py`）。
- **N7 危險指令**：`--danger-guard`，`runtime.danger` 的 D01～D06。
- **N13 回報完成要附實際輸出**、**N16 沒理由不准停**、**N17 喚醒鏈**、**N2 派工後要排檢查**：都在 `stop_gate.py --hook stop` 裡（`--stop-gate`），不另接。第一次擋（經 `hook_json.py` 回 `decision: block` 和理由，Claude 看得到），之後只提醒（`systemMessage`）。喚醒時間用 `stop_gate.py wake --from-usage --write` 從用量檔的 `resets_at` 算。cld 自己不排喚醒：本平台可用的排程方式有 `/loop`、Cron 類工具和桌面版／雲端的排程工作，選哪個由使用者決定；`stop_gate` 只查喚醒紀錄檔有沒有未來的 `WAKE_AT`。
- **基板給的接點（B7）和 N11**：呼叫工具前 → `hook_guard.py --hook pre-tool`；回覆結束 → `stop_gate.py --hook stop`；規則載入 → InstructionsLoaded 接 `doctor.py --rules-load-record FILE`（只記錄，這個事件本來就不能擋）。檢查用 `doctor.py --rules-load`：每個 session／子代理都要有載入紀錄。
- **N18**：不接 hook。照基板的 PERF／FUNC 分類，只有量效能的測試要排隊（`dwlock.py`、`run_groups.py --parallel`）。
- **R-05＋DW6 輪數（`--round-guard`）**：4.0.0+cld.3 接上。Stop 接基板的 `round_check.py --hook stop`（經 `hook_json.py`），判斷只在基板，轉接層不另寫一套：第 4 輪起沒有 ROOT_CAUSE_STUDY.md 就擋停（`decision: block` 和理由），同一則已擋過或 `stop_hook_active` 時只提醒；找不到 RESUME_STATE 之類的設定問題只提醒（INVALID），不擋。gate 時照樣跑 `guard_check`／`round_check.py --across`。

### 官方文件查到的和還沒證實的

- 查到（2026-12）：InstructionsLoaded 的欄位是 `file_path`、`memory_type`、`load_reason`（另有 `globs`、`trigger_file_path`、`parent_file_path`），exit code 不管用，不能擋（https://code.claude.com/docs/en/hooks#instructionsloaded）。statusLine 在 session 開始、每則新回覆、`/compact` 之後、權限模式改變、`refreshInterval` 到時、和 `resets_at` 到時都會重跑，300 ms 內的變化合成一次（https://code.claude.com/docs/en/statusline#when-the-status-line-updates）。deny 在 `bypassPermissions` 也擋（https://code.claude.com/docs/en/permission-modes ）。同一事件符合條件的 hook 會同時跑（https://code.claude.com/docs/en/hooks ），所以 Stop 陣列的 lang → stop_gate 只是寫的順序，兩支各自判斷、各自擋。
- 查到（2026-12-05，cld.3，https://code.claude.com/docs/en/hooks ）：PreToolUse 要擋，用 exit 0 加 `hookSpecificOutput` 的 `permissionDecision: "deny"` 和 `permissionDecisionReason`（理由給 Claude 看）；PreToolUse 最上層的 `decision`／`reason` 已不建議用（`approve`／`block` 對應到 `allow`／`deny`）。Stop 要擋，用 `decision: "block"` 加 `reason`。`systemMessage` 是給使用者看的提醒。Stop 的 `additionalContext` 會讓對話繼續，所以提醒不用它。官方建議印 JSON 時用 exit 0。
- 還沒證實（NOT_VERIFIED）：子代理載入規則檔時 InstructionsLoaded 會不會觸發；`settings.json` 的 `env` 有沒有傳到 hook 程序（官方 https://code.claude.com/docs/en/env-vars 說 `env` 會套到 session 和它啟動的子程序；沒開真的 session 實測，所以 DW6 另有 `director_sessions` 可用）；Stop 和 PreToolUse 在 exit 0 時印的提醒 Claude 看不看得到（文件只說 UserPromptSubmit、SessionStart 這類事件的 stdout 會給 Claude，Stop／PreToolUse 沒提）；兩支 Stop hook 同時擋時，Claude 收到一個還是兩個理由。這些沒有開真的 session 實測。

## 和基板同步

`base_sync_check.py --base <基板 checkout>` 逐檔比對。`BASE_SYNC.json` 記：

- `overrides`：每個覆寫的檔有理由（`why`）和當時審過的基板檔 SHA-256（`base_sha256`，CRLF 當 LF 算）。基板之後改了那個檔，就會印 `OVERRIDE_STALE 覆寫已過期，要重新審`。要把基板的修改搬進覆寫，再記下新的 SHA。
- `not_ported`、`variant_files`：分別記沒搬過來的基板檔和變體多出來的檔。
- `variant_rules`：沒有覆寫檔、但變體改了做法的規則（小白快速路徑）。
