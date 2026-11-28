# CHANGELOG（clddw：DIRECTOR-WORK 的 Claude Code 版）

這是變體自己的紀錄。版號在 `VERSION`（變體版號＝上游版號＋`-cld.N`），帶著的基板版號在 `BASE_VERSION`，基板的完整 CHANGELOG 逐位元組放在 `CHANGELOG-upstream.md`。升級時兩份都讀：基板的「遷移」照做，再照這份做變體自己的步驟。版號規則（MAJOR／MINOR／PATCH）和基板相同。

## 3.0.0-cld.1 — 2026-11-28

起點＝DW 2.6.0 原封：這個 repo 原本的 `main`（commit 787f67b）就是 DW 2.6.0 本身，一個檔都沒改，算作 2.6.0-cld.1（不另打 tag）。這一版把它對齊到基板 3.0.0（分支 v3-base，含獨立審查第一階段的修正，commit 9460bdd），基板檔案逐位元組照抄，只加 Claude Code 的轉接層 `adapters/claude/`，外加登記過的轉接覆寫（第二批之後剩 `README.md`、`CHANGELOG.md`、`VERSION`，理由在 `adapters/claude/BASE_SYNC.json` 和 README）。

### 新增（只有這個變體有）

- `adapters/claude/hooks.py`：Claude Code 的 hook 設定一次裝好。`apply --repo <REPO> --tools <D>/tools [-- setup_project_settings 的選項]` 先把轉接層的檔複製到 `<D>/adapters/claude/`（驗 SHA-256），可順便跑一次基板的 `setup_project_settings.py --apply`，再把每個 worktree 的 `.claude/settings.local.json` 改成：PreToolUse 有 `hook_guard`（`--runtime-guard`）和規格閘門；PostToolUse／PostToolUseFailure 各只有一個分派 hook。改之前先備份到 git 共用資料夾的 `director-settings-backup/`；使用者自己的其他 hook 原樣保留；同一件事有兩個不同設定（例如兩個 log）是 `CONFLICT`，不猜。`check` 檢查設定，並真的餵假的 hook 輸入給規格閘門和分派 hook 看結果；也查會讓 Claude Code 根本不跑 hook 的情況（任一層 `disableAllHooks`、managed 的 `allowManagedHooksOnly`、Claude Code 版本）和部署副本的 SHA-256。看不出來的列 WARN，不給 PASS。最後一行 `CLAUDE_HOOKS: PASS|WARN|FAIL worktrees= problems= warnings=`，只有 PASS 是 exit 0。check 不實際叫 Claude Code 跑一次 hook。可以重跑，結果一樣。
- `adapters/claude/post_tool_hook.py`（G3）：一個 PostToolUse hook 做完三件事：`audit_log.py append`（每個事件一行，Bash 輸出裡的密鑰遮掉）、`inject_scan.py hook`（只看 PostToolUse、只看它原本的工具範圍）、`poll_hint.py`（只看 PostToolUse）。同一份輸入只讀一次，結果併成一個回覆。結束碼跟 audit 那一份走；inject 和 poll 出錯不影響。命令裡留著 `audit_log.py` 和 `--log "<LOG>"`，`doctor.py` 照樣找得到動作紀錄。
- `adapters/claude/spec_gate_hook.py`、`GATE_RULES.json`（R6，PLAN §6.3，一般模式和小白模式都有）：規格閘門的 PreToolUse hook。R6 是防手滑的護欄，不是安全邊界；已知的繞過方式列在 `adapters/claude/README.md`。初衷卡還沒過 `spec_gate.py check` 前，預設擋下，只放行唯讀的一側（清單在 `GATE_RULES.json`，可以自己加）：讀檔和查資料的工具、唯讀型 Agent、不寫檔的內建工具、整行都是唯讀命令又沒有輸出到檔案的 shell（`bash -c`、`powershell -Command` 這類包裝會拆開檢查，拆不開就擋）、名字是讀的 MCP 工具、`DIRECTOR/` 的狀態檔、checkout 最上層的 `CLAUDE.md` 和 `.gitignore`。其他一律擋（exit 2，原因給 Claude 看）：寫產品碼、開分支或 worktree、派工（Agent／Task 的非唯讀型、`claude -p`、`start_session`）、其他 MCP 工具、不認得的工具。核准後也一律擋：從 shell 跑 `spec_gate.py approve`（只有使用者自己核准），以及寫進 `DIRECTOR/tools`、`DIRECTOR/adapters`、快照資料夾、`.claude/settings*.json`。每次都重讀初衷卡，核准後又改卡（CHANGED）會立刻再關上。hook 程式出錯時，讀的工具照樣放行，其他的擋（exit 2）；hook 根本啟動不了時，要 Claude Code ≥2.1.295 和 `"onFailure": "block"` 才會擋。
- `adapters/claude/base_sync_check.py`（C7 的後半，基板延後到這一階段的項目）：變體和基板逐檔比對（用 `install.py` 的清單和略過規則，CRLF 當 LF）。和基板不同又沒登記的檔（`CHANGED`）、少了的檔（`MISSING`）、轉接層外多出來的檔（`EXTRA`）、登記了卻其實一樣的檔（`STALE`）、README 沒寫到的覆寫、`BASE_VERSION` 和基板 `VERSION` 不同、`CHANGELOG-upstream.md` 不是基板 CHANGELOG 的拷貝，都是 FAIL，不准發版。登記檔是 `adapters/claude/BASE_SYNC.json`（schema `dw-base-sync/1`）。每個覆寫記下審過的基板檔 SHA-256；基板之後改了那個檔，就是 `OVERRIDE_STALE`「覆寫已過期，要重新審」。CI（`.github/workflows/claude-adapter.yml`）跑 `selftest_claude.py`，再拿基板 tag `v<BASE_VERSION>` 跑這支。
- `adapters/claude/selftest_claude.py`：轉接層自己的測試（分派 hook、規格閘門、hooks.py、base_sync_check、版號檔）。基板的 `tools/selftest.py` 照跑，兩個都要過。

### 行為改變

- 用 `hooks.py apply` 裝好之後，PostToolUse 合併成一個 hook（原本兩到三個：照基板裝的是兩個，另外手動裝了 `poll_hint` 的是三個）；另加一個 PreToolUse 閘門 hook，規格過關前後每次呼叫都會跑。之後如果又單獨跑了基板的 `setup_project_settings.py --apply`，它會把三個舊式項目放回去；再跑一次 `hooks.py apply` 就會收回成一個，動作紀錄不會寫兩次。`setup_project_settings.py` 只回報時會說 PostToolUse 的項目不是它認得的樣子，以 `hooks.py check` 為準。
- 小白模式也裝規格閘門（`hooks.py apply --beginner`）：小白模式不要求 `hook_guard`，但規格閘門照裝，不用問。順序是快速路徑第 2 點之後、問第一個需求問題之前，同一輪裝好工具和 hook（README「新增」節第 1、2、4 行；`BOOTSTRAP.md` 是基板檔沒改，這條變體規則記在 `BASE_SYNC.json` 的 `variant_rules`）。它擋使用者還沒確認的動手，不擋談需求。

### 審查修正（第二階段獨立審查，總監裁示）

- P1-5：閘門先只用 json 讀工具名；讀的工具在任何錯誤下都放行，其他工具載入失敗或出錯一律 exit 2，不再 traceback。
- P1-4：checkout 最上層的 `CLAUDE.md`、`.gitignore` 照全名放行（BOOTSTRAP 第 4、7 步）。
- P1-3：`DIRECTOR/` 只放行狀態檔；`tools/`、`adapters/`、快照資料夾擋；shell 跑 `spec_gate.py approve`、`gate_check.py --snapshot` 一律擋。
- P1-1、P1-2：shell 只放行唯讀命令清單，有輸出到檔案就擋；包裝命令遞迴拆開，拆不開就擋；MCP 看名字的讀寫字，都不像就擋。
- P1-6：`hooks.py check` 查 `disableAllHooks`（使用者、managed、專案、local）、`allowManagedHooksOnly`、Claude Code 版本和部署副本的 SHA-256；看不出來是 WARN。
- P1-7：小白快速路徑先裝工具和 hook 再談需求；`test_beginner_fast_path` 用部署好的 hook 驗：規格過關前寫產品檔被擋。
- P1-8：覆寫記 `base_sha256`，基板改了就 `OVERRIDE_STALE`。
- 跟著修的 P2：開分支的其他寫法（`switch -cX`、`--track`、`stash branch`、`git -c alias.*`、`git config alias.*`）；沒有 cwd 又是相對路徑就擋；核准前擋 `start_session` 和 `claude -p`／`--print`；`post_tool_hook.py` 的 audit 載入移進 try（audit 壞了注入警告照樣出）；selftest_claude 兩個不會失敗的檢查改成真的會失敗；README 小白模式的安裝行分開寫；CI 跑 `selftest_claude.py` 和 `base_sync_check.py`；本節和上面說得太滿的話。

### 審查修正（300 cld 獨立審查「二、新發現」）

- L1（N1）：`gate_check.py --snap`、`--sn`、`--snaps=DIR` 這類 argparse 前綴，和 `spec_gate.py --brief B approve`（approve 不在第一個位置）以前能過；現在擋下的選項一律照前綴比對（`option_hit`），`approve` 出現在任何位置都算，拆不開的行也用同一套粗比對。
- L2（N2）：一般模式 BOOTSTRAP 第 3、4、7、11 步會寫的檔以前在規格前被擋，建置卡死。改成照全名放行：`DIRECTOR_OPERATING_RULES.md`、`ACTIVE_WORKSTREAMS.md`、`RISK_REGISTER.md`、`director_work.json`、最上層的 `CLAUDE.local.md`；`bootstrap_repo.py`（`--add` 只能是 `CLAUDE.local.md`）、`setup_project_settings.py` 報告模式、`git check-ignore`；第 4.3 步的 `git add -- CLAUDE.md`、`git [-c user.name/email] commit -m … -- CLAUDE.md`（`git_commit_allow`，一定要寫檔名，別的暫存改動不會被帶進去）。沒有萬用字元，`tools/`、`adapters/`、快照資料夾不放；第 11 步的 `DIRECTOR/tools/guard_check.py` 照樣擋（列進 README 已知限制）。
- L3（N4）：`bash -c '…'`、`cmd /c`、`powershell -Command`、`eval` 裡的重導向以前沒檢查；現在包裝字串跑同一套輸出到檔案的檢查，再加一道粗查：去掉導到 null 和 `2>&1` 之後還有 `>` 就擋。
- L4（N3）：唯讀清單上會寫檔或跑程式的選項補上：`date -s`／`--set`、`rg --hostname-bin`、`gate_check.py --out`；單字母選項黏值或併字母也算（`-us`），`date -Iseconds` 這類帶值字母照樣放行（`short_values`）。`sort`、`tree`、`git grep` 本來就不在清單上，補了測試。
- 跟著修：`cd` 之後同一行的相對路徑 DW 工具和 `git add`／`commit` 一律等規格（以前會照呼叫的 cwd 解析，`cd` 到別處就能跑別的資料夾裡同名的腳本）；`git -c` 只放行 `user.name`／`user.email`（第 4.3 步的身分；其他設定照舊擋）。`selftest_claude.py` 加 `test_general_walk`（照 BOOTSTRAP 一般模式真的走一遍並 commit）和對應的反例、mutant。

### 併入基板 3.0.0 第二批（B1–B19，總監裁示，基板 commit 9b10371）

- 基板 B6 把 `base_sync_check.py` 搬進 `tools/`：`adapters/claude/base_sync_check.py` 改成入口，只補 `--variant`（這個 checkout）和 `--registry`（旁邊的 `BASE_SYNC.json`），檢查本身跑基板那一份；舊指令照樣能用。
- 基板 B16 的掛點讀 `BASE_VERSION`／`CHANGELOG-upstream.md`：`tools/selftest.py` 不再覆寫，和基板逐位元組相同，登記的覆寫剩 `README.md`、`CHANGELOG.md`、`VERSION` 三個。
- README 照基板 B7 補齊（所屬系列、新增、沿用上游、拿掉、跨變體借用、安裝、換手提示詞、版號規則、CHANGELOG、致謝），`readme_check.py` PASS。為了放進 24 KB（B19），安裝的四行指令搬到 `adapters/claude/README.md`「安裝」（裝的時候才讀），根目錄 README「安裝」節只寫順序；跨變體借用寫「無」（ds／agy／cdx 的做法已併進基板）。CRLF 量：小白鏈＋`CLAUDE.md` 的 DW 段落 24,350 bytes（上限 24,576），一般鏈更小。
- 小白快速路徑的變體規則（`BASE_SYNC.json` 的 `variant_rules`）改成：README「安裝」給順序，指令在 `adapters/claude/README.md`「安裝」；`test_beginner_fast_path` 兩邊都查。
- 基板 B18 的 effort `off`：Claude Code 沒有關掉思考的等級，派工時 `off` 用 low。

### 已知限制／留到 3.0.x

- `SendMessage` 派工：給既有 worker 下新工作不經過閘門判斷。要先定「哪些訊息算派工」，不然會擋到一般回報。
- W3（`tools/selftest.py` 整檔覆寫）：已解決，基板 B16 加了掛點，覆寫拿掉。
- P2-3（別的 repo 一律擋、repo 外一律放）：要把「目前專案」傳進閘門，改動安裝參數，先不動。
- P2-5（`\\?\` 長路徑前綴的 DIRECTOR 路徑）：只會誤擋、不會誤放。
- P2-7（命令綁 `sys.executable`）：換一個 Python 跑 check 會報 MISSING，再 apply 一次就好；要改比對方式，連帶改 doctor 的找法。
- P2-8（shlex 解析失敗時使用者的 hook 可能被換掉）：要改成 CONFLICT，需要一組新的設定讀法測試。
- P2-9（worktree.py 開的 worktree 沒有 settings.local.json）：要加 `apply --worktree`，和基板 worktree.py 一起定。
- P2-11（inject matcher 用 fullmatch，和 Claude Code 的比對語意未確認）：要先查清楚 Claude Code 的 matcher 語意再改。
- P2-13（base_sync 比的是工作樹，沒有釘基板 commit）：CI 用 tag 比對可以擋大部分；改成 `git show <commit>:<path>` 留到 3.0.1 搬進基板時做。
- P1-6 建議的 `--live` 探測（真的叫 Claude Code 跑一次 hook）：要登入和額度，CI 跑不了，先不做；`hooks.py check` 只查設定和檔案。

### 遷移

- 從 2.6.0（787f67b）升上來：先照 `CHANGELOG-upstream.md` 的 3.0.0「遷移」做完，再用基板的 `install.py install --to <D>/tools --execute` 裝工具，最後跑 `python -I -X utf8 <這個 repo>/adapters/claude/hooks.py apply --repo <REPO> --tools <D>/tools -- --runtime-guard`，看到 `CLAUDE_HOOKS: PASS` 才算完成。初衷卡要先過 `spec_gate.py approve`，不然寫產品程式、開分支、派工都會被擋（這就是 R6 要的）。

### 跟上游的紀錄（基板 3.0.0）

沿用＝基板檔逐位元組照抄，`base_sync_check.py` 驗過；改寫＝在 `adapters/claude/` 或登記的覆寫裡改；不做＝這個變體沒有。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| `tools/_common.py`（G1） | 沿用 | 平台無關；轉接層的 hook 也用它的 `find_repo` |
| `_common.exit_code_from`／`gate_status`（G2） | 沿用 | 平台無關 |
| `tools/bootstrap_repo.py`（D6） | 沿用 | `hooks.py` 遇到 `NOT_IGNORED` 時照樣提示用它 |
| `memory_size_check --chain`（D4） | 沿用 | 變體 README 加了三節，仍用它量必讀鏈（≤24 KB） |
| `_common.usage_*`（D7） | 沿用 | 平台無關 |
| `usage_report`、`usage_mix`（D7） | 沿用 | 平台無關 |
| selftest `test_usage_partial_300` | 沿用 | 照跑 |
| `tools/safety_gate.py`（D1） | 沿用 | 平台無關 |
| `gate_check --order`／`--match`（D1） | 沿用 | 平台無關 |
| `setup_check`（D1） | 沿用 | 平台無關 |
| `templates/WORK_ORDER.md`（D1） | 沿用 | 平台無關 |
| selftest `test_safety_gate_300` | 沿用 | 照跑 |
| selftest `test_gate_fail_closed_300`（G2） | 沿用 | 照跑；轉接層的 hook 也照這條硬線（拿不到結果就擋） |
| `tools/spec_gate.py`（R6、R7、C1） | 沿用＋改寫 | 工具照抄；Claude Code 上另加 `spec_gate_hook.py`，規格過關前預設擋、只放行唯讀的一側，一般和小白模式都裝 |
| `templates/BRIEF.md` | 沿用 | 平台無關 |
| selftest `test_spec_gate_300` | 沿用 | 照跑；hook 的部分在 `selftest_claude.py` |
| selftest `test_director_in_project_300`（R3、G4） | 沿用 | 照跑 |
| `tools/handoff.py`（R5、C3） | 沿用 | 這一版用它跑 15 題換手測試 |
| `templates/DIRECTOR_HANDOFF.md`（R5、C10） | 沿用 | 平台無關 |
| selftest `test_handoff_300` | 沿用 | 照跑 |
| `tools/delivery.py`（C2、C4） | 沿用 | 平台無關 |
| selftest `test_delivery_300` | 沿用 | 照跑 |
| `tools/worktree.py`（D3、G6） | 沿用 | 規格閘門把 `worktree.py open` 當成開分支 |
| `tools/install.py`（C7） | 沿用 | 基板工具用它裝；轉接層的檔由 `hooks.py apply` 另外複製並驗雜湊 |
| `templates/VARIANT_README.md`（D8、G8） | 沿用 | 這個變體的 README 照它寫 |
| selftest `test_worktree_300` 等其餘新測試 | 沿用 | 照跑 |
| `docs/13`、`docs/14`（G5） | 沿用 | 平台無關 |
| 「隔離要能驗證」（C8） | 沿用 | 文字照抄；Claude 的隔離檢查留在專案自己的工具 |
| `gate_check --final` 跑 `delivery.py check`（C2） | 沿用 | 平台無關 |
| `setup_project_settings` 的 `NOT_IGNORED`（D6） | 沿用 | `hooks.py` 也先查同一件事，沒忽略就不改設定 |
| agy adapter（G2） | 不做 | 那是另一個變體的轉接層，不在這個 repo |
| `gate_check --final` 要真的跑完（D2） | 沿用 | 平台無關 |
| Standard／Strict 工單要 `TESTS_LOCKED`（D1） | 沿用 | 平台無關 |
| `line_brief` 丟掉被截斷的第一行（G1） | 沿用 | 平台無關 |
| `line_brief --log-lines 0`（G1） | 沿用 | 平台無關 |
| `gate_check --hash` 先過規格閘門（R6） | 沿用 | 和 `spec_gate_hook.py` 是同一條規則的兩道關 |
| `dispatch_check --log`（R6） | 沿用 | 同上 |
| 總監資料夾進專案、不進 git（R3、G4） | 沿用 | 規格閘門不擋寫 `DIRECTOR/` |
| `loop_guard` 的 `wait_tools`（D5） | 沿用 | 平台無關 |
| `transcript_audit` 的 `lines`（C9） | 沿用 | 平台無關 |
| 必讀瘦身（G5、R4、D9） | 沿用 | README 加的三節算在必讀鏈裡，量過仍在 24 KB 內 |
| `release.py` 的變體版號（plan 6.9-3） | 沿用 | 這個變體的版號 `3.0.0-cld.1` 就照它比較 |
| G2 硬線（閘門拿不到結果不能是 PASS） | 沿用 | 轉接層三個 hook 也照做 |
| 遷移：最終驗收（C2、C4） | 沿用 | 照做 |
| 遷移：安裝（C7） | 沿用＋改寫 | 多一步 `hooks.py apply` |
| 遷移：讀法（G5） | 沿用 | 照做 |
| 遷移：換總監（R5） | 沿用 | 照做 |
| 遷移：初衷卡（R6） | 沿用 | 照做；沒做完時 hook 會擋動手 |
| 遷移：總監資料夾（R3） | 沿用 | 照做 |
| 遷移：`delete_guard` 沒給範圍是 exit 2 | 沿用 | 平台無關 |
| 遷移：Standard／Strict 工單（D1） | 沿用 | 照做 |
| 遷移：空的紀錄檔不算通過 | 沿用 | 平台無關 |
| 遷移：`memory_size_check` 的 `INVALID` | 沿用 | 平台無關 |
| 遷移：`evidence/E2E/` 的 `EXIT_CODE:` | 沿用 | 照做 |
| 延後：換手測試的真實跨平台路線 | 改寫（部分） | 這一版只做 Claude Code 上的換手測試（新子代理只讀換手提示詞和清單，15 題）；換到別的平台留給那些變體 |
| 審查第一階段修正：`spec_gate` 重新核准與 `INCOMPLETE_SPEC`、`worktree.py open` 先過閘門、`delivery.py`、`handoff.py`、`safety_gate`、`gate_check --hash`、`bootstrap_repo.py` | 沿用 | 平台無關；`spec_gate_hook.py` 呼叫同一個 `spec_gate.py check`，內容空的卡一樣擋 |
| 小白必讀鏈拆出 `docs/12a_before_brief.md`（審查 5-2） | 沿用＋改寫 | 文件照抄；變體 README 縮短，小白鏈量過仍在 24 KB 內 |
| `tools/privacy_scan.py`、`tools/privacy_allow.txt`、`release.py` 的 privacy 步驟 | 沿用 | 平台無關；這個 repo 發版前一樣要 CLEAN |
| 基板「留到 3.0.x」的審查 P2 | 沿用 | 跟基板同一個排程 |
| 延後：`base_sync_check.py` | 沿用＋改寫 | 基板 B6 已搬進 `tools/`；`adapters/claude/` 只留入口 |
| 延後：CI 收據（C5） | 不做 | 基板也延後到 3.0.x |
| 延後：整合試跑（C6） | 不做 | 基板也延後到 3.0.x |
| 第二批 B1 `scope_check --candidate` | 沿用 | 平台無關 |
| 第二批 B2 E2E 失敗字樣 | 沿用 | 平台無關 |
| 第二批 B3 `release.py` 只推驗過的 SHA | 沿用 | 平台無關 |
| 第二批 B4 `scope_check` 大小上限與保護測試 | 沿用 | 平台無關；工單沒寫就不查 |
| 第二批 B5 `release.py` describe | 沿用 | 沒有 `gh` 就 SKIP |
| 第二批 B6 `readme_check.py`、`tools/base_sync_check.py` | 沿用＋改寫 | 檢查用基板那一份；`adapters/claude/base_sync_check.py` 只留入口 |
| 第二批 B7 README 系列表等各節 | 改寫 | 變體 README 照範本寫；安裝指令放 `adapters/claude/README.md` |
| 第二批 B8 `gate_check --report-skeleton` | 沿用 | 平台無關 |
| 第二批 B9 release 呼叫 `privacy_scan.py` | 沿用 | 平台無關 |
| 第二批 B10 `status_gen` LOOPS 段 | 沿用 | 平台無關 |
| 第二批 B11 Claude 專用工具標選用 | 沿用 | 這個變體就是 Claude，照常安裝，不加 `--skip-optional` |
| 第二批 B12 E2E 舊紀錄開關 | 沿用 | 預設照舊嚴格 |
| 第二批 B13 `bootstrap_repo.py --add` 相對路徑 | 沿用 | 平台無關 |
| 第二批 B14 release 版號序號 | 沿用 | `3.0.0-cld.1` 是這個基板版號的第一版 |
| 第二批 B15 變體預設強度掛點 | 沿用 | 這個變體不設，用基板預設 |
| 第二批 B16 selftest 版號掛點 | 沿用 | 拿掉 `tools/selftest.py` 覆寫 |
| 第二批 B17 `loop_guard` 兩條細判斷 | 沿用 | 平台無關 |
| 第二批 B18 effort `off` | 沿用 | Claude Code 上用 low |
| 第二批 B19 必讀量算規則檔段落 | 沿用 | 量 `templates/CLAUDE_PROJECT_SECTION.md` 的 DW 段落；變體不設 `rules_section` |
| 第二批小修（`report_vs_audit` 說明、`CH-xx` 一題一號、`--help` 編碼） | 沿用 | 平台無關 |

對齊初衷：
1. 幫到誰：用 Claude Code 的總監和 PO。規格沒確認就不能動手，這條除了工具事後檢查，多了一道 PreToolUse 護欄：規格過關前預設擋，只放行唯讀的一側，小白模式也一樣（防手滑，不是安全邊界）；PostToolUse 合併成一個 hook；基板和變體有沒有偷偷分岔、覆寫有沒有過期，一個指令就看得出來。依據：PLAN §6.3（R6）和 G3、C7、D8。
2. Desktop：hook 設定在專案的 `.claude/settings.local.json`，Claude Code 的桌面版和命令列版都讀同一份；沒有新的每輪步驟。
3. 服務的初衷：先談清楚再動手；硬線靠工具，不靠文字；一個基板加轉接層，不各自分岔。

## 2.6.0-cld.1 — 2026-11-22

起點＝DW 2.6.0 原封（commit 787f67b），內容見 `CHANGELOG-upstream.md` 的 2.6.0。這個變體當時還沒有自己的檔案，不另打 tag。

對齊初衷：和基板 2.6.0 相同（見 `CHANGELOG-upstream.md`）。
