# adapters/claude：Claude Code 轉接層

只有這個變體有的檔。安裝指令在下面「安裝」，根目錄 `START.md` 第 2 節說什麼時候跑；其他是細節。

| 項目 | 檔案 | 為什麼基板沒有 |
|---|---|---|
| hook 設定、`hook_guard`、裝好沒有的檢查 | `hooks.py` | 只有 Claude Code 讀 `.claude/settings.local.json` |
| 單一 PostToolUse 分派（G3） | `post_tool_hook.py` | 同上 |
| 寄出的訊息有沒有送達（6.0.0 KI-424） | `sent_mail.py`（規格閘門、`post_tool_hook.py`、`hook_json.py` 叫它） | 只有它懂 Claude Code 的對話紀錄和名單 |
| 規格閘門 hook（R6，一般和小白模式都有） | `spec_gate_hook.py`、`GATE_RULES.json` | 同上 |
| 對話裡核准規格、開關閘門 | `approval_hook.py`（規格閘門叫它核對；總監用它的 `switch` 記下使用者要關或開；也掛在 UserPromptSubmit，對話紀錄讀不到、或沒寫每一則是誰送的時，留下使用者打的原句；同時帶出信箱和別的對話裡還有效的同意） | 這道閘門只有 cld 有 |
| 退回上一版後 hook 還能用（6.0.0 KI-422） | `pairing.py`（四支 hook 叫它；見「退回上一版」） | `install.py rollback` 只管 `DIRECTOR/tools` |
| BOOTSTRAP 第 11 步的 `guard_check.py`（5.0.0 起用基板的） | `<D>/tools/guard_check.py` 是基板的（`install.py` 放），cld 不另加一層（C4S KI-263）：`settings` 項讀 `VARIANT.json` 的 `settings_replaced`，cld 的 hooks 檢查是 `GUARDS.md` 的一列 | C4V 的 cld 包一層 `<D>/adapters/claude/guard_check.py` 已拿掉；舊安裝留下的那支 `hooks.py apply` 標 UNUSED、不刪 |
| 和基板逐檔比對 | `BASE_SYNC.json`；`base_sync_check.py` 只是入口，檢查本身是基板的 `tools/base_sync_check.py`（3.0.0 B6） | 有變體才有得比 |
| 轉接層自己的測試 | `selftest_claude.py`，登記在 `REGRESSIONS.json`，6.0.0 新的在 `selftest_claude_600.py`（跑前者就一起跑；CI：`.github/workflows/claude-adapter.yml`） | 同上 |

## 安裝

`<R>` 是本規則包，看到 `CLAUDE_HOOKS: PASS` 才算裝好。一般模式第 3 步跑第 1～3 行；小白模式在快速路徑第 2、3 點之間跑第 1、2、4 行：

```text
python -I -X utf8 <R>/tools/install.py install --to <專案>/DIRECTOR/tools --execute
python -I -X utf8 <R>/tools/bootstrap_repo.py --repo <專案>
python -I -X utf8 <R>/adapters/claude/hooks.py apply --repo <專案> --tools <專案>/DIRECTOR/tools -- --runtime-guard --danger-guard
python -I -X utf8 <R>/adapters/claude/hooks.py apply --repo <專案> --tools <專案>/DIRECTOR/tools --beginner
```

第 4 行（`--beginner`）自己會加 `--danger-guard`：核准規格後，`git push --force`、會丟東西的 `git reset --hard`、`rm -rf` 這類 D01～D06 危險指令照樣擋。

這些都由代理自己跑，不用使用者開終端機。裝好後總監看一次專案的程式：開關（功能要不要打開）寫在哪些檔，就把樣式填進 `director_work.json` 的 `requests.switch_patterns`（基板 KI-374；沒填時 `request_ledger.py` 會說它沒查什麼）。`hooks.py apply` 另外做三件事（5.0.1+cld.5；第 3 件 5.0.0）：

- BOOTSTRAP 第 11 步：`<專案>/DIRECTOR/tools/guard_check.py` 是基板的（5.0.0 起由 `install.py` 放）；`hooks.py apply` 只在它不在、或還是舊的 cld 版（帶 `# dw-cld-guard-check` 標記）時放基板的進去。沒有標記的（基板的或專案自己的）不動。5.0.0 C4S（KI-263）起 cld 不再包一層：基板的 `settings` 項讀 `VARIANT.json` 的 `settings_replaced`（cld 把 PostToolUse／PostToolUseFailure 收進 `post_tool_hook.py`，不算缺）；`hooks.py apply` 在 `<D>/GUARDS.md` 寫一列「cld hooks（hooks.py check）」（只留一列），`run:` 是 `hooks.py check --guard-row`，`guard_check.py all` 會跑它。`--beginner` 而且有 `director_work.json` 時 apply 在裡面寫 `danger_guard: true`（CONFIG），之後基板的 `settings` 項就知道要 danger guard；沒有 `director_work.json` 時印 NO_CONFIG，`settings` 會把 danger_guard 列成 (not wanted)，這是已知限制。cld 工具會讀、但基板 `setup_check.py` 不認得的 `director_work.json` key 列在 `VARIANT.json` 的 `config_keys`（KI-273），`setup` 項不會把它們當打錯。閘門照舊一律擋 Claude 用 Write／Edit 寫 `DIRECTOR/tools`；放檔的是受信任的安裝工具，和 `install.py` 一樣。
- 在 UserPromptSubmit 裝 `approval_hook.py`（6.0.0 改法，KI-285、KI-372）：它不判斷使用者的話是什麼意思。使用者說話時，它帶出信箱裡的提醒，和他在別的對話給過、還有效的同意（KI-496；有 `--lang-hook` 時由那一筆說，不說兩次；不要就在 `director_work.json` 寫 `"tools_not_used": {"heard": "原因"}`）。只有 Claude Code 指名的對話紀錄讀不到，或裡面沒有一則使用者訊息寫明是誰送的（KI-018），才把使用者打的原句、時間和卡片當時要做的事存在 `<D>/adapters/claude/typed/`（git 不收，代理不能寫）。紀錄讀得到又有寫明了，就自動拿掉。
- 寫 git 的 `post-checkout` hook（`<git 共用資料夾>/hooks/post-checkout`，標記 `dw-cld-worktree-hooks`，5.0.0 P2-9）：之後才開的 worktree（`worktree.py open`、Claude Code 自己開的、直接打 `git worktree add`）一開好，git 就照同樣的 `--tools`／`--brief`／`--beginner`／`--` 選項替它跑 `hooks.py apply`，新 worktree 一樣有閘門。這個 hook 永遠不讓 checkout 失敗。專案自己的 `post-checkout`（沒有標記）不換掉，設了 `core.hooksPath` 也不寫，兩種都印 WARN：開完 worktree 要再跑一次 `hooks.py apply`。

## 需要的版本

- Claude Code ≥2.1.295：hook 項目的 `"onFailure": "block"` 從這一版起才有作用。更舊的版本 hook 壞掉時呼叫會照常執行。
- `hooks.py apply` 寫的每個 PreToolUse 項目（規格閘門、舊的 hook_guard、`--danger-guard`、`--usage-line`、`--pause-hook`）都有 `"onFailure": "block"`，`hooks.py check` 會查。Stop、UserPromptSubmit 這些事件不加：官方說 `onFailure` 只對 PreToolUse 這類能擋的事件有作用（https://code.claude.com/docs/en/hooks ）。
- 每個 hook 都寫明時限（6.0.0，KI-432）：設定裡的 `"timeout"` 單位是秒，守門（`spec_gate_hook.py`、`safe_hook_guard.py`）90，其他 60（`stop_gate.py` 由 `hook_json.py` 轉一手，算 60）；沒寫時 Claude Code 等 600 秒（UserPromptSubmit 是 30 秒）。安裝和升級都跑的 `hooks.py apply` 會寫進去，舊設定也補，只補 DW 自己的項目（只跑 `setup_project_settings.py --apply` 也一樣會寫，KI-476）；`hooks.py check` 把沒寫的列成 `hook timeout (KI-432)`。使用者自己的 hook、自己改過的時限都不動。
- 超過時限：會擋動作的項目有 `onFailure: "block"`，逾時照擋，和檢查壞掉一樣；守門在每一種模式都有這個欄位（6.1.0，KI-556；以前「只提醒」的模式沒有，但它照樣要停下六件事）。2.1.295 以前沒有這個欄位，逾時會放行（規格閘門自己先擋，不受影響）。`adapters/claude/` 裡的 hook 早 10 秒自己收尾，說「電腦忙，再跑一次」。基板的守門（`safe_hook_guard.py`）40 秒就自己收尾，從程式被啟動那一刻算起（6.1.0，KI-556）；`adapters/claude/` 裡的 hook 也從那一刻算起。`lang_check.py`、`resume_inject.py` 做不到自己收尾：逾時的訊息由 Claude Code 印，只有 `timed out`，看到時同一個動作再跑一次就好。
- Windows 上 2.1.310 以前要有 Git Bash，否則有些 hook 指令會被跳過；2.1.314 以前 Monitor 的指令不經過閘門。
- 對話裡核准規格（5.0.1+cld.5）：對話紀錄（`<CLAUDE_CONFIG_DIR 或 ~/.claude>/projects/…/<session>.jsonl`）裡使用者自己打的訊息有 `origin.kind: "human"`，工作中途送出的訊息和選項卡的回答也認得（6.0.0，照基板 `consent.py` 的 `spoken`）。在 claude-desktop 2.1.309～2.1.334 的紀錄裡看到過；CLI 只從 2.1.317 執行檔的字串確認有寫這個欄位。5.0.0 起（KI-018），整份對話紀錄裡沒有任何一則使用者訊息帶 `origin` 的版本改走降級核對（見下面 R6 一節），不再一律拒絕；只要紀錄裡有任何一則帶 `origin`，就照嚴格規則。
- 使用者怎麼說都行（5.1.0 KI-310，6.0.0 KI-372）：不用打固定的句子，也沒有字數限制。意思由總監讀，程式只核對那句話是不是使用者本人說的、什麼時候說的、之後他還說了什麼。

## 寄出不等於收到（6.0.0 KI-424）

寄給 `local_…` 對話編號的訊息，對方正在忙時要等它整輪做完才會收到，寄的人卻以為已經在做。

- **寄之前**：收件人是 `local_…` 編號就停，告訴你現在的名字，改用名字寄。真的可以等，就在訊息裡寫「等整輪結束再讀」。子代理編號、名字、uds 位址照過。只看收件人欄位和這一句約定，不看內容。
- **寄之後**：記進 `DIRECTOR/.dw_state/sent_messages.json`，只有指紋、收件人、時間、狀態，沒有內容。再到對方的對話紀錄（只讀）查有沒有真的交給它；排進佇列不算。

| 狀態 | 意思 |
|---|---|
| 已寄 | 還不到 10 分鐘，還沒看到 |
| 已送達 | 對方的紀錄裡有這一則 |
| 沒送達 | 過了 10 分鐘，從寄出那時讀起都沒有。之後送到了會自動改 |
| 沒查 | 找不到紀錄、格式看不懂、紀錄沒有蓋到寄出的時間，或寄出後 10 分鐘內對方就壓縮、而且剛壓縮完。不算送到，也不算沒送到 |

- **提醒**：停下時使用者看到「N 則沒送達」，Claude 在下一次呼叫工具時收到同一段；沒裝 `--stop-gate` 的專案由動作後的 hook 帶出，最多晚 10 分鐘。只列，不擋，也不叫醒。`sent_mail.py list` 看全部，`sent_mail.py drop <編號> --why <原因>` 拿掉不用再寄的。
- 每個對話第一次寄訊息給查得到的工作者時提醒一次：換工具或換做法的派工，完成條件要有只有新做法才做得出的檔案。由總監判斷，程式不檢查。
- 限制：只看得到這台電腦上的對話；換了新對話之後，舊對話寄的只在 `list` 裡看得到。

## R6 規格閘門：是護欄，不是安全邊界

R6（PLAN §6.3）擋的是「一時手滑」：規格還沒核准就動手寫產品碼、開分支、派工人。它不擋存心繞過的人或模型。

規格通過 `spec_gate.py check` 之前，只放行唯讀的一側，其他一律等規格（exit 2，理由寫在 stderr 給 Claude 看）：

- 讀：Read、Glob、Grep、WebSearch、WebFetch 等，和唯讀型的 Agent（Explore、Plan…）。只看工具名就放行，hook 壞了也照樣能讀。
- 不寫檔、不開工人的內建工具（`GATE_RULES.json` 的 `free_tools`）。
- shell：整行每個指令都在唯讀清單上，而且沒有輸出到檔案。`bash -c`、`sh -c`、`cmd /c`、`powershell -Command`、`pwsh -c`、`eval`、`env` 這類包裝會拆開，裡面的每個指令照同一份清單檢查，包裝裡的字串也照同一套查輸出到檔案（`>`、`>>`、`tee`、`Out-File`、`Set-Content`…）；導到 `/dev/null`、`$null` 和 `2>&1` 不算，此外包裝字串裡只要還有 `>` 就擋（`bash -c 'echo "a > b"'` 也會擋，寧可多擋）。拆不開的整行擋下。清單上的指令，會寫檔或執行別的程式的選項照名字擋（`find -exec`、`rg --pre`、`rg --hostname-bin`、`date -s`、`git log --output`…）：`--長選項` 的任何前綴也算（`--snap`＝`--snapshot`，argparse 和 git 都吃前綴），單字母選項黏著值或和別的字母併在一起也算（`-ofile`、`-us`）。`cd` 之後，同一行的相對路徑 DW 工具和 `git add`／`commit` 一律等規格（hook 不追 `cd` 到哪裡）。；只讀的篩選（5.1.0，KI-311）：`Where-Object`、`Select-Object`、`ForEach-Object` 這類後面的 `{ … }` 裡只有欄位、比較和文字就放行（例如 `Get-ChildItem | Where-Object { $_.Length -gt 5 }`）；裡面有指令、方法呼叫或指派照舊擋
- MCP：工具名是讀的字（search、fetch、read、get、list…），而且沒有寫的字。
- PO 頁和側欄置頂（5.0.0，KI-019）：PO 頁是和使用者溝通的管道，不是產品寫入，所以 `mcp__claude-artifacts__` 的 `publish_version`、`edit_version`、`publish_files`、`pin_artifact`、`unpin_artifact`、`db_write`、`guide` 和 `mcp__ccd_sidebar__set_pinned` 照全名放行（`mcp.allow_tools`），代理自己發布、更新、置頂，不用請使用者動手。`delete_artifact`、側欄的刪除、開工人照舊等規格。內建的 `Artifact`、`ArtifactComments`、`ArtifactData`、`ArtifactCheck` 在 `free_tools`。
- 唯讀 git（5.0.0，KI-020）：reflog 名稱 `stash@{0}`、`HEAD@{1}`、`HEAD@{2.days.ago}` 當成一個字讀（bash、PowerShell、cmd 都一樣），所以 `git show stash@{0}`、`git stash show -p stash@{1}`、`git diff stash@{0}^ stash@{0}` 直接放行；大括號裡有別的東西（`$`、空白、逗號、`..`）照舊拆開，寧可多擋。只讀的指令（`status`、`log`、`diff`、`show`、`rev-list`、`cat-file`、`ls-tree`、`grep`、`shortlog`、`for-each-ref`、`merge-base`…）直接放行；`tag`、`remote`、`config`、`stash`、`worktree`、`reflog`、`notes`、`symbolic-ref` 只放行讀的寫法（`git tag -l`、`git remote -v`、`git config --get`、`git stash list`、`git worktree list`、`git reflog`、`git notes list`、`git symbolic-ref HEAD`），寫的寫法照舊等規格（`GATE_RULES.json` 的 `shell.git_forms`，裡面寫了目的、為什麼不只提醒、放行的例子和合法出口）。`git -c`、輸出到檔案和 `--output` 照舊擋。
- 寫：只有 `DIRECTOR/` 的狀態檔和 BOOTSTRAP 第 3 步列的檔（`director_allow`：`DIRECTOR_OPERATING_RULES.md`、`ACTIVE_WORKSTREAMS.md`、`RISK_REGISTER.md`、`director_work.json` 等；`*` 不跨資料夾、`**` 才跨，和基板 hook_guard 同一套規則（5.0.0 KI-078）；總監的審查檔 `reviews/**` 也能寫（KI-077））、checkout 最上層的 `CLAUDE.md`、`CLAUDE.local.md` 和 `.gitignore`（照全名比對），以及不屬於這個專案的檔：不在任何 git checkout 裡的檔，和別的 repo 的檔（5.0.0 P2-3）。「這個專案」是放 `DIRECTOR/` 的 checkout 和呼叫的 cwd 所在的 checkout（裡面的巢狀 repo、submodule 也算）、同一個 repo 的其他 worktree；任何 `.git` 資料夾裡的檔照舊等規格。
- 使用者已經同意的那一個動作（6.0.0，KI-448）：推送、刪除這類動作，使用者的同意已經用 `consent.py grant` 記下、`hook_guard.py` 也會放行時，這道閘門不再擋同一個動作。兩邊用同一段程式核對，只算那一條指令：換分支、換遠端、加 `--force`、同一行多寫一個檔或多跑一支程式、同意用完、使用者後來又說了話沒讀、子代理、工作者的對話，照擋；寫產品檔和開工人照舊要有初衷卡。次數由 `hook_guard.py` 扣，閘門只看；專案沒裝會扣次數的 `hook_guard.py` 時由閘門自己扣，所以同意一次就只能用一次。
- 訊息叫 Claude 跑的 DW 指令（6.0.0，KI-449）：檢查自己不擋。`stop_gate.py`（`check`、`wake`、`leftovers`、`timers`、`timer-add`、`timer-done`）、`wake_os.py wakes`、`pause_ctl.py status`／`procs`／`stop`、`audit_log.py verify`、`handoff.py export`／`verify`、`notices.py answer`、`loop_guard.py scan`、`pack_check.py check`、`poll_hint.py report`、`round_check.py`、`transcript_audit.py blind`、`_runtime.py --check` 在核准前也能跑，清單上的工具單獨加 `--help` 也可以（`GATE_RULES.json` 的 `shell.dw_tools`）。照設定檔做事的只認這個專案自己的 `director_work.json`；設定檔叫它寫產品檔、或時間到要開別的程式，照擋。`pause_ctl.py stop` 只能停專案自己登記的程序，自己帶比對字或資料夾（`--match`、`--worktree`、`--snapshot`）照擋。由 `test_ki_449_cld_what_a_message_tells_to_run_runs` 驗。
- 一般模式建置要跑的（BOOTSTRAP 第 3、4、7、11 步）：`bootstrap_repo.py`（`--add` 只能是 `CLAUDE.local.md`）、`setup_project_settings.py` 的報告模式（`--apply` 等規格）、`git check-ignore`，和第 4.3 步的本機 commit：`git add -- CLAUDE.md`、`git [-c user.name=… -c user.email=…] commit -m 訊息 [-q] [--] CLAUDE.md`（`git_commit_allow`）。commit 一定要寫檔名，只能是最上層的 `CLAUDE.md`；有檔名時 git 只 commit 那個檔，暫存區裡別的改動不會被帶進去。其他 `git -c` 設定和 commit 選項一律等規格。

規格通過後只剩這些照擋（5.0.0 KI-114 改清楚）：沒有對過使用者原話的核准，也就是從 shell 跑 `spec_gate.py approve` 但沒加 `--from-chat`、自己帶 `--reader`、或 `--transcript` 指到對話紀錄資料夾以外（`approve` 寫在任何位置都算，例如 `spec_gate.py --brief B approve`），以及 `gate_check.py --snapshot`（前綴 `--snap`、`--sn`、`--snaps=DIR` 也算）；`approval_hook.py switch off`，除非使用者的話對得上（見下面「使用者不要這道閘門時」）；寄給 `local_…` 對話編號又沒寫「等整輪結束再讀」的訊息（6.0.0 KI-424）；子代理或工作者跑任何核准或 `switch on`（6.0.0：使用者的話由總監讀、總監記；執行程式寫成變數，例如 `$PY spec_gate.py approve`，或包在 PowerShell `-EncodedCommand` 裡，一樣算，5.0.0）；刪 session（`delete_session` 這類 MCP 工具，或用 rm／del／Remove-Item 刪對話紀錄資料夾裡的東西，5.0.0 KI-166，`GATE_RULES.json` 的 `session_delete`；改用封存）；用 Write／Edit 寫進 `DIRECTOR/tools`、`DIRECTOR/adapters`、快照資料夾、`.claude/settings*.json`、對話紀錄（`<CLAUDE_CONFIG_DIR 或 ~/.claude>/projects`；裡面每個專案的 `memory/` 是 Claude 自己的筆記，可以寫，6.0.0 KI-353）。規格通過後 shell 寫檔不擋，寫進上面這些地方也一樣（「已知的繞過方式」第 1 點）。由 `test_ki_114_after_lock_scope` 驗。

**規格只由使用者本人核准，用他自己的話就行（6.0.0+cld.7，KI-372）**。他不用打固定的句子、不用開終端機、不用打 `!` 指令。

1. 總監讀到使用者看過初衷卡後同意了，把原話抄進卡上的「使用者確認原話」，卡改成 `LOCKED`。那句話就是使用者最後一則訊息的全部時，下一個要等規格的動作會自己核對、寫快照、放行（印 `CHAT_APPROVAL: CARD_WORDS`）。
2. 使用者那則訊息還說了別的，或之後又說了話，閘門印 `READ_FIRST`，把那幾則整則列出來。總監讀完，確定是同意，就跑它印出的那一行 `spec_gate.py approve --brief <初衷卡> --from-chat --read N`；使用者改變主意了就照新的做。看不懂就用選項卡問，他選了也算他說的。

程式只核對事實，不猜意思：那句話在這個對話的紀錄裡、是人送出的（自己打的、工作中途送的、選項卡選的）、在卡片最後一次修改之後、沒有核准過別的版次。5.0.1～5.1.0 裡認「核准規格」「關閉規格閘門」這類固定句子的比對已經拿掉，也不能再加。核准紀錄存在快照資料夾的 `<版次>-<sha256>.approval.json`，舊版寫的照樣有效。

讀不到使用者的話時不會悄悄放行，也不會卡死：

- 對話紀錄裡沒有任何一則使用者訊息帶 `origin`（舊的 Claude Code，KI-018）：掛鉤當場收到過的那一則才算，和 5.1.0 一樣，因為別的對話送來的訊息在這種紀錄裡長得一樣；閘門印 `CHAT_APPROVAL: DEGRADED reason=no_origin_kind`。用選項卡點選的不用靠掛鉤。關閉規格閘門也照這個規則。只要有一則帶 `origin`，沒帶的就不算使用者的。由 `test_ki_018_approval_without_origin_kind`、`test_ki_018_a_host_without_origin_needs_the_hook` 驗。
- 對話紀錄檔已經不在或打不開（KI-285）：總監跑 `approve --from-chat`，紀錄寫成 `UNVERIFIED`。閘門拿 UserPromptSubmit 掛鉤留下的原句核對：那一則整句就是卡上抄的話，而且他說的時候卡片要做的事和現在一樣，才放行並印 `DEGRADED reason=no_transcript`，總監在回報裡講明。只有總監自己記的不算；擋下時會說怎麼辦（請使用者看完卡再打一次）。對話紀錄讀得到時，`UNVERIFIED` 的紀錄不算。
- 對話紀錄資料夾搬到別的磁碟、原位置留連結（junction／symlink）也認得（5.1.0，KI-284）。

**使用者不要這道閘門時**（5.1.0 KI-286，6.0.0 改）：他打一句話或點選項卡就行，不用跑指令。總監用 `consent.py messages` 查那則的編號，由主對話單獨跑一行 `approval_hook.py switch off --message <編號> --session <對話編號> --only-session`（閘門擋下時會印出整行）。閘門放行前核對：那則是使用者本人說的；它回答的問題（選項卡，或總監緊接在前面寫的話）或他自己那句寫了「規格閘門」；之後他又說的話總監都讀過，而且沒有記成改了或取消；那則沒有用過。對得上就用基板的 `consent.py` 記一筆同意（收尾報告會列出原話），只關這個對話、只算一次。缺一樣就擋，並說缺哪一樣。他說的是不是「要關」由總監讀，程式不猜。整個專案都要關，由使用者自己在終端機跑同一行、拿掉 `--only-session`。要打開就 `switch on`，總監可以代跑。決定記在 `<D>/adapters/claude/SPEC_GATE_SWITCH.json`，連同整則原文；重跑 `apply`、升級、開新的 worktree 都保留。`approval_hook.py status` 印出現在開或關、誰說的。關著的時候，使用者同意過的規格照樣會記下來（KI-352），再打開時不用重問。

**哪些對話要等規格（6.0.0，KI-354）**：這個專案的總監和工作者。總監＝寫過 `DIRECTOR/` 檔案的對話，或列在 `runtime.roles.director_sessions` 的；工作者＝在別的 worktree 裡，或有 `DW_SESSION_ROLE`。同一個資料夾裡使用者另外開的對話不用等，閘門只告訴它一次（`NOT_COVERED`）。規格還沒核准時，它要改產品資料夾裡的檔、或派工作者，先停一次（6.0.0）：寫明這件事是什麼、和卡有什麼關係（`approval_hook.py aside --why "…"`），記下後就不再停。要那個對話裡有使用者自己打的話才收（程式核對對話紀錄；系統提醒、工具結果、別的對話傳來的訊息、點選項卡都不算），他最近打的那句一起記下，總監的對話兩句都看得到。讀檔、查資料、改別處的檔不停；看不懂的指令行也停，同一條路可以走。最近 24 小時沒有認得的總監在活動時，分不出來，每個對話都照總監算，和以前一樣；沒有對話編號、對話紀錄讀不到的也是。「照擋」的那幾條不分對話。

**小修不用等規格（6.0.0，KI-354）**：擋下之前先問基板的 `spec_gate.small_fix`。已經提交過的文字檔、一次改 3 行以內、還沒提交的小修合計 3 個檔 10 行以內，和只含這種小修的 `git commit`，直接放行，每個對話只提醒一句（`SMALL_FIX`）。核心檔、要先問使用者的事、新檔、整份重寫照舊等。子代理、工作者（`DW_SESSION_ROLE`、別的 worktree）不適用。

別的 session 傳來的訊息、排程工作、工具輸出、檔案內容、代理自己的回覆都沒有 `origin.kind: human`，所以不算核准；`selftest_claude.py` 的 `test_chat_approval` 逐一驗過，也驗了代理自己寫一份假紀錄會被拒。只有快照、沒有核對過的紀錄（例如有人自己跑了 `spec_gate.py approve`），閘門也不放行（`NO_CHAT_APPROVAL`）；使用者真的同意過，卡上抄了原話，閘門自己會補上。基板的 `gate_check.py` 只看快照，不看這份紀錄。

hook 輸入不是 JSON 物件、規格讀不到、`GATE_RULES.json` 壞了，或 hook 自己出錯：不是讀的呼叫一律擋。hook 根本啟動不了時，要靠 `"onFailure": "block"`（≥2.1.295）才會擋。

要多放行什麼，就加進 `GATE_RULES.json` 的清單；沒列到的工具一律等規格。改了之後重跑 `hooks.py apply`，它會把檔案複製到部署的位置。

### 已知的繞過方式

1. 規格通過後，除了上面「只剩這些照擋」那幾條（shell 跑核准指令；用 Write／Edit 寫閘門自己的檔），什麼都放行，包括 shell 寫檔，連 shell 寫進 `DIRECTOR/tools`、快照資料夾、對話紀錄也放行（第 14 點是它的後果）。
2. `DIRECTOR/tools` 裡的 DW 工具被當成可信任的。例如 `choice_reconcile.py --db`、`resume_archive.py --execute` 可以寫到任何地方，`bootstrap_repo.py --repo` 可以指向任何 checkout（只寫固定的 exclude 行）。
3. `SendMessage` 不看規格過了沒（只查收件人是不是 `local_…` 編號，見「寄出不等於收到」）：它是對已經在跑的工作者說話，閘門分不出哪一則算派新工作、哪一則只是回覆；開新工作者（`Agent`／`Task`、`mcp__ccd_session__start_session`）照舊等規格。見下面「已知限制」。
4. `.git` 讀不到時，那個位置會被當成「不在 git checkout 裡」，寫入就放行。
5. Claude Code 低於 2.1.295：hook 壞掉時呼叫照常執行。
6. `disableAllHooks`（使用者、managed、專案、local 任一層）或 managed 的 `allowManagedHooksOnly`：閘門完全不跑。
7. 使用者自己裝的其他 hook 可以改寫或放行呼叫。
8. MCP 的讀寫是看工具名的字猜的，名字騙得過就過得去。
9. `DIRECTOR/director_work.json` 在規格通過前可以寫（BOOTSTRAP 第 3、7 步）。R6 不讀它，但 `setup_project_settings.py --apply` 會照它寫 hook 設定；`--apply` 本身要等規格，規格通過後才會照它寫。
10. 使用者說不要這道閘門，總監記下來就關了（見上面 R6）。程式核對得到那則訊息是使用者說的，核對不到總監有沒有讀錯；整則原文留在 `SPEC_GATE_SWITCH.json`，讀錯了查得到。
10. 不在任何 git checkout 裡的檔、別的 repo 的檔（5.0.0 P2-3）可以寫（`.git` 資料夾裡的除外），所以可以在 checkout 外自己做一個 repo，在它的 `.git/config` 放 `core.fsmonitor`、`core.pager` 這類會跑程式的設定，再用 `git -C <那個資料夾> status` 跑起來。hook 只擋命令列上的 `git -c`，不讀 repo 自己的設定。
11. 規格通過前放行的 `git add`／`git commit CLAUDE.md` 會照常跑 repo 自己的 git hook（`pre-commit`、`commit-msg`）和設定的 filter；那些是 repo 原本就有的，hook 不檢查。
12. 包裝字串的 `>` 檢查是粗略的：看不懂的寫法（例如用變數組出 `>`、`printf` 產生的命令再交給 `bash`）一樣抓不到；包裝裡字串含 `>` 的唯讀命令則會被誤擋。
13. BOOTSTRAP 第 11 步：Claude Code 專案和其他代理一樣跑 `python -I -X utf8 DIRECTOR/tools/guard_check.py`（基板的；cld 的 hooks 檢查是 `GUARDS.md` 的一列，見「安裝」；5.0.0 C4S 起沒有 cld 那一層），不用使用者自己放檔；閘門照舊擋 Claude 用 Write／Edit 寫 `DIRECTOR/tools`。`guard_check.py`（等於 `fixed`）只讀，規格通過前就能跑；`guard_check.py all` 會跑 `GUARDS.md` 裡寫的 `` `run: 指令` ``，要等規格。第 7.5 步的 `context_probe.py`（會啟動 claude CLI）、第 8 步的 `usage_report.py`、第 9 步的 `claude plugin list`／`details` 不在唯讀清單上，規格通過前會等：**規格通過後代理自己跑**，不用使用者開終端機。
14. 對話裡核准防的是「代理自己核准自己的規格」，不是存心繞過：規格通過後 shell 什麼檔都能寫（第 1 點），所以之後的版次，代理可以用 shell 在對話紀錄資料夾自己造一行假的使用者訊息。閘門的 Write／Edit 擋得住，shell 擋不住。總監把使用者的話讀錯（把反問當同意）也擋不住；`READ_FIRST` 會把之後的話整則列給它讀，紀錄留有原文。
15. 核准在下一個要等規格的動作才核對，那時使用者那則訊息應該已經寫進對話紀錄。UserPromptSubmit 和寫對話紀錄的先後，官方文件沒寫，也沒有實測；設計不靠這個順序（下面「官方文件查到的和還沒證實的」第 3 項）。
16. 使用者的一句話核准過一版之後，不能拿來核准下一版：他說的話要在卡片最後一次修改和上一次核准之後。
17. 降級核對（KI-018、KI-285）比平常的核對弱：在不寫 `origin` 的版本，或對話紀錄不見時，靠的是掛鉤當場留下的那一句；紀錄不見時還看不到他之後在別處說過什麼。兩種都印 `DEGRADED`，要寫進回報。
18. 間接執行（L5，5.0.0 KI-053～055）：規格通過後，核准指令藏在 `bash -c`／`eval`／`iex` 的字串裡、執行程式寫成變數（`$PY spec_gate.py approve`）或包在 PowerShell `-EncodedCommand` 裡，一樣擋；`$(...)`、反引號這類拆不開的整行，只要文字裡看得到 `spec_gate … approve` 或 `approval_hook` 也擋。看不到的抓不到：寫在腳本檔裡再跑（`bash x.sh`、`cat x.sh | bash`）、用字串拼出指令名或檔名。影響有限：對不到使用者說過的話，手動跑的核准不會打開閘門（cld.4）。另一道是基板 hook_guard 的 `INDIRECT`（`--runtime-guard` 裝的）：執行時才知道指令名的那一行（`$(...)` 或反引號當指令、`eval` 一個展開、`iex` 一個變數、文字接管線給 `bash`、`-EncodedCommand`）直接擋，沒設過的 `$NAME` 當指令會先問。
19. 刪 session 的檢查（KI-166）看的是命令列上寫出來的路徑：用 Python 之類的程式刪、路徑用變數組出來、或整行拆不開，都看不到；基板 G54（`--runtime-guard` 裝的 hook_guard）是另一道。

### 已知限制（5.0.0 整理，KI-116）

3.0.0 寫在 `CHANGELOG.md`「已知限制／留到 3.0.x」的項目，到 5.0.0 的實際狀況（那段是歷史紀錄，不改；以這張表為準）。由 `test_ki_116_known_limits` 驗表上寫「已修」的項目。

| 項目 | 現在 | 為什麼 | 碰到時怎麼辦 |
|---|---|---|---|
| `SendMessage` 派工 | 照舊放行 | 它是對已經在跑的工作者說話；要擋就得先定「哪些訊息算派工」，否則一般回報也會被擋 | 開新工作者（`Agent`、`start_session`）照舊等規格；要管已在跑的工作者，看它自己的 session 有沒有裝閘門 |
| P2-3 別的 repo 擋、repo 外放 | 已修（5.0.0，KI-200） | 規格只管這個專案；別的 repo 的檔不是這個專案的產品碼，擋了是誤擋。這個專案的 checkout（放 `DIRECTOR/` 的、cwd 所在的、巢狀 repo）、同 repo 的其他 worktree、任何 `.git` 資料夾照舊等規格 | 寫別的 repo 直接寫；要寫這個專案的產品碼先核准規格。由 `test_ki_200_other_repo_write` 驗 |
| P2-5 `\\?\` 長路徑前綴 | 已修 | 閘門先用基板的 `hook_guard.plain` 拿掉前綴和串流名稱，再比對；指不到磁碟或網路分享的裝置路徑擋下 | — |
| P2-7 命令綁 `sys.executable` | 已修（5.0.0，KI-201） | 比對改用基板的 `same_command`（KI-105）：只差 Python、那支 Python 還在就算同一個，check 不再報 MISSING，apply 不再全部改寫 | 那支 Python 被刪了才報 MISSING：用現在的 Python 再跑一次 `hooks.py apply`。由 `test_ki_201_other_python` 驗 |
| P2-8 shlex 讀不懂的使用者 hook | 已修（5.0.0，KI-202） | 先照 POSIX、再照 Windows 規則讀（反斜線結尾的路徑讀得懂）；還是讀不懂就報 CONFLICT、不動那個設定檔，不再當成空的換掉 | 照 CONFLICT 那行說的改好引號，或自己搬到 dispatcher，再跑 `hooks.py apply`。由 `test_ki_202_unreadable_post_hook` 驗 |
| P2-9 新開的 worktree 沒有 hook | 已修（5.0.0，KI-203） | KI-094 只改了 worktree 的預設位置。現在 `hooks.py apply` 寫 git 的 `post-checkout` hook，新 worktree 一開好就自動跑 `hooks.py apply` | 專案自己有 `post-checkout` 或設了 `core.hooksPath` 時印 WARN：開完 worktree 再跑一次 `hooks.py apply`。由 `test_ki_203_new_worktree_hooks` 驗 |
| P2-11 inject matcher 比對方式 | 已修 | 官方：matcher 含字母、數字、`_`、`-`、逗號、豎線、空格以外的字就當 JavaScript 正規表示式，不錨定（https://code.claude.com/docs/en/hooks ）；`post_tool_hook.py` 改用 `search`，和 Claude Code 一樣 | 使用者自訂的 inject matcher 仍會被 `hooks.py apply` 換回 cld 的 |
| P2-13 base_sync 沒釘基板 commit | 已修（KI-098） | `BASE_SYNC.json` 記 `base_commit`，`base_sync_check` 比那個 commit 的內容 | — |
| `--live` 探測 | 已修（5.0.0，KI-204，不用 `claude -p`） | `hooks.py check --live` 把裝好的命令原封不動交給 Claude Code 跑 hook 用的 shell，送 Claude Code 自己的 JSON，看擋不擋；不開 Claude Code session（不登入、不花額度，這條線不准用 `claude -p`） | `LIVE_FAIL` 就照那行修命令再 apply；Claude Code 真的會叫 hook 的證據仍是真實 session（`docs/11_claude_desktop.md`，2026-11-04 bypassPermissions 的 worker 照樣被擋 `git push`、`git clean -fd`）。由 `test_ki_204_live_shell_probe` 驗 |
| 路徑有 `$` 的 hook 命令 | 已修（5.0.0，KI-205） | 以前每個路徑都用雙引號包，hook 用的 shell（sh；Windows 是 Git Bash）在雙引號裡照樣展開 `$` 和反引號，資料夾叫 `a$b` 的專案會跑錯路徑，甚至跑到別的專案的 hook。現在含 `$`、反引號、反斜線的字改用單引號包（裡面的單引號寫成 `'''`），其他字照舊雙引號；比對時先拿掉引號，舊寫法不算 MISSING | check 的 OK 那行寫「old quoting」時跑一次 `hooks.py apply`，會換成新寫法、不會重複寫入；`check --live` 會看出舊寫法壞掉。由 `test_ki_205_quoted_paths` 驗 |

## `hooks.py check` 的結果

最後一行是 `CLAUDE_HOOKS: PASS|WARN|FAIL worktrees=N problems=N warnings=N`。只有 PASS 才是 exit 0。

- FAIL：確定沒裝好或不會跑。例如缺 hook 項目（含 UserPromptSubmit 的 `approval_hook.py`）、沒有 `onFailure: block`、部署的副本和來源不同（`STALE_COPY`／`NO_COPY`）、`DIRECTOR/tools/guard_check.py` 不在或還是舊的 cld 版（`NO_GUARD_CHECK`／`STALE_GUARD_CHECK`；基板的、專案自己的都算有）、`disableAllHooks`、Claude Code 太舊（`OLD_CLAUDE`）。
- WARN：看不出來，所以不給 PASS。例如查不到 Claude Code 版本、沒裝 `DIRECTOR/tools/doctor.py`、從部署的那份 `hooks.py` 跑（沒有來源可比）、2.1.314 以前的 Monitor。
- `hooks.py check` 測 hook 時把命令拆成字直接跑，規格換成一份不存在的（才看得出擋不擋）。
- `hooks.py check --live`（5.0.0）：再把每個 worktree **裝好的** PreToolUse、UserPromptSubmit 命令原封不動，照 Claude Code 跑 hook 的方式交給 shell（POSIX 用 sh，Windows 用 Git Bash），在 worktree 裡跑、設好 `CLAUDE_PROJECT_DIR`、stdin 給 Claude Code 自己的 JSON。送四筆：Write `.claude/settings.local.json`（規格通過後也擋）、Read（放行）、一句普通的話（有 UserPromptSubmit hook 時，不能壞也不能擋）、有 `--danger-guard` 時 `git reset --hard HEAD~1`（擋）。拆字跑沒事、交給 shell 就壞的命令（引號、`%VAR%`、路徑裡的 `$` 或反斜線）報 `LIVE_FAIL`；找不到那個 shell 報 WARN。它不是 Claude Code session（不登入、不叫模型、不用 `claude -p`）：Claude Code 真的會叫這些 hook，靠上面的版本和 `disableAllHooks` 檢查，加上真實 session 的測試。
- `NO_WT_HOOK`／`STALE_WT_HOOK`（5.0.0 P2-9）：`post-checkout` 不在，或指向別的 tools、已經不在的 `hooks.py`，是 FAIL；專案自己的 `post-checkout` 或設了 `core.hooksPath` 是 WARN。
- 新 worktree 的 hook（5.1.0，KI-309）：照抄主資料夾「現在」的 DW hook，專案拿掉的不會被裝回來；寫進去的只有那個 worktree 的 `settings.local.json`，失敗也不會擋開 worktree。不要這個功能：`hooks.py apply --no-worktree-hook`（檢查印 `WT_HOOK_OFF`，不算問題），要再打開用 `--worktree-hook`。
- 換了 Python 跑 check（`py -3.9`、venv）：裝好的命令只差 Python、而那支 Python 還在，算同一個（5.0.0 P2-7，和基板 KI-105 同一套比對）；那支 Python 不在了才報 MISSING。
- 讀不懂的 post hook（5.0.0 P2-8）：命令裡有 `audit_log.py`、`inject_scan.py`、`poll_hint.py` 或 dispatcher，但 shlex（先 POSIX，再 Windows 規則）讀不懂，或不是 `hooks.py` 認得的寫法：報 CONFLICT，`apply` 不動那個設定檔（以前會被當成空的換掉，hook 和 log 就不見了）。

## 順序：一般模式和小白模式

- 一般模式：第 3 步照上面「安裝」跑第 1～3 行，看到 `CLAUDE_HOOKS: PASS` 才開始談需求。
- 小白模式：在快速路徑第 2、3 點之間（問第一個需求問題之前，同一輪）跑第 1、2、4 行（`--beginner`，會一起裝 `--danger-guard`）。閘門從談需求的第一句就在，規格沒核准前寫產品碼會被擋（`selftest_claude.py` 的 `test_beginner_fast_path` 用部署好的 hook 驗）。

## 4.0.0：把基板的 `--hook` 模式接到 Claude Code

基板 4.0.0 的規則（P-LANG、R-13、N1～N18、DW6）是共用的文字和工具；這一節只寫 Claude Code 怎麼接。全部由 `tools/setup_project_settings.py` 的旗標寫進每個 worktree 的 `.claude/settings.local.json`（專案層級，已被 git 忽略），每個旗標寫完都用「放行」和「擋下」兩種樣本試跑一次。重跑時沒點名的項目照原樣留著，印 `KEPT`（5.1.0，KI-287），專案自己的狀態列和 hook 不動；要拿掉才用 `--remove-cld-hooks 名稱,…`（或 `all`），或在 `director_work.json` 把對應的鍵寫成 `false`，動手前會先備份。

要用時，把上面「安裝」第 3 行 `--` 後面改成：

```text
--runtime-guard --config <CFG> --lang-hook --stop-gate --danger-guard --usage-line --rules-load-log [--round-guard [PATH ...]] [--pause-hook <旗標檔>] [--director-no-edit --director-worktree <總監 worktree>]
```

`<CFG>` 是 `DIRECTOR/director_work.json`。拿掉某個旗標再跑一次 `--apply`，它寫過的項目會被拿掉（先備份），檔案回到原樣；重跑不會重複加。

`--stop-gate`、`--usage-line`、`--round-guard`、`--pause-hook`（6.0.0 起）的命令經過 `adapters/claude/hook_json.py`（4.0.0+cld.3）：它跑基板工具，再把答案改成 Claude Code 要的 JSON，自己不判斷。`hooks.py apply` 會把它複製到 `<D>/adapters/claude/`；沒有這個檔時，用到這些旗標的設定會停下來說明原因。

| 基板工具的答案 | Stop | PreToolUse |
|---|---|---|
| 擋下（exit 2） | `{"decision": "block", "reason": 理由}` | `hookSpecificOutput.permissionDecision: "deny"`＋`permissionDecisionReason` |
| 提醒（exit 0 有文字） | `systemMessage`：使用者每次都看到全部（和 5.1.0 一樣）。新的內容另外放 `hookSpecificOutput.additionalContext`（6.0.0，KI-405）：Claude 當下就看到，接著做，不算擋下。`stop_hook_active` 時不叫醒；同一句在同一個對話只叫醒一次（只有數字不同算同一句）；一次最多 3 行。沒當場給 Claude 的放進信箱（`notices.py`），下一次呼叫工具時給 | `hookSpecificOutput.additionalContext`（Claude 看得到，工具照跑） |
| 放行 | 不印東西 | 不印東西 |
| 太慢（50 秒還沒查完，6.0.0 KI-432） | 退回一次：「電腦忙，收工檢查沒有做完，再結束一次」；`stop_hook_active` 時只告訴使用者 | 讀檔照常並說這次沒查；其他先擋：「電腦忙，再跑一次」 |
| 檢查壞了（工具檔不存在、啟動不了、其他結束碼） | `additionalContext`：`NOT_CHECKED`，寫明哪支、為什麼、這次沒查什麼、怎麼修 | 同左，工具照跑，每次都說；暫停旗標還在時，讀檔以外先擋 |

都用 exit 0。修法只在同一個對話第一次說，之後縮成一句。危險指令守門（`hook_guard.py`）不經過這支，壞掉照舊擋下。設定時的試跑結果，JSON 的擋下記成 `2(json)`，JSON 的放行或提醒記成 `0(json)`。

| 旗標 | 寫進設定的東西 |
|---|---|
| `--resume-inject` | SessionStart：`resume_inject.py`、`handoff.py takeover --hook`；PreCompact：`resume_inject.py`（6.0.0，KI-476）。設定檔開著時，`--no-resume-inject` 這次不裝並拿掉這三筆 |
| `--lang-hook` | Stop：`lang_check.py --hook stop`；UserPromptSubmit：`lang_check.py --hook prompt` |
| `--stop-gate` | Stop：`hook_json.py --event Stop` 包 `stop_gate.py --hook stop`，排在 lang_check 後面 |
| `--danger-guard` | PreToolUse（matcher `*`）：`hook_guard.py --hook pre-tool --hook-format pretool-json`（5.0.0 C4S KI-262：提醒放進 `additionalContext` 才到得了 Claude，擋下是 `permissionDecision: deny`）。舊的 hook_guard 項目（`--hooks`、`--guard-profile`）是另一筆，不動。`hooks.py apply --beginner` 自動加這個旗標。有給 `--session-map` 時，這一筆帶同一份 `--sessions`，兩個守門項目認得同一個清理對話（6.1.0，KI-588） |
| `--usage-line` | PreToolUse（matcher `*`）：`hook_json.py --event PreToolUse` 包 `usage_line.py --hook pre-tool`；statusLine：`usage_line.py record`。已經有別的 statusLine 就不換掉，印 `STATUSLINE` |
| `--pause-hook FLAG` | PreToolUse（matcher `*`）：`pause_ctl.py hook pre-tool --flag FLAG`，總監的 worktree 不裝 |
| `--rules-load-log [FILE]` | InstructionsLoaded：`doctor.py --rules-load-record FILE`；有 `runtime.rules_load.sessions_log` 時，SessionStart 也記一筆 |
| `--director-no-edit` | 要給 `--config`。只在總監的 worktree：`env.DW_SESSION_ROLE=director`，再加 `--danger-guard` 那一筆；設定檔的 `runtime.roles.director_may_write` 沒有 `**/DIRECTOR/**` 就補上。不寫 `permissions.deny`，舊版寫的 `Edit`、`Write`、`NotebookEdit` 會拿掉 |
| `--round-guard [PATH ...]` | Stop：`hook_json.py --event Stop` 包 `round_check.py --hook stop`（PATH 變成 `--across`），排在 stop_gate 後面；不給旗標時讀設定檔的 `round_guard`（`true` 或路徑清單） |
| `--user-snippet` | 只印出要放到使用者層級的項目，什麼都不寫；加 `--apply`（5.0.1+cld.5，使用者在對話裡同意後）由代理合併進使用者層級設定檔 |

### 每一項怎麼接（SPEC_VARIANTS §1 第 3 點）

- **專案層級和使用者層級**：擋下類的 hook 只寫專案層級。安裝時用 `--user-snippet` 列出項目，在對話裡問使用者要不要也裝到使用者層級（`$CLAUDE_CONFIG_DIR/settings.json`，沒設就是 `~/.claude/settings.json`）；預設不裝。使用者同意，代理就跑同一行加 `--apply`（5.0.1+cld.5）：先把原檔備份成 `settings.json.cldw-<時間>.bak`（新建檔、fsync、讀回逐位元組比對），只合併 DW 自己的項目（同一支 DW 工具的舊項目換掉，使用者自己的 hook 和其他設定不動；statusLine 只在原本沒有、或原本就是 DW 的時候設定），寫完讀回核對，印 `CLD_USER_SNIPPET: APPLIED backup=<路徑>`。原檔不是 JSON 物件、備份或寫入失敗就印 `CLD_USER_SNIPPET: FAILED` 和原因、不動原檔、exit 1；代理照原因處理後再跑一次，不叫使用者自己貼。設定的優先順序（官方）：managed ＞ 命令列 `--settings` ＞ `settings.local.json` ＞ `settings.json` ＞ 使用者層級；deny 規則不管寫在哪一層都會擋。
- **P-LANG**：Stop 接 `lang_check --hook stop`，只提醒、不擋（6.0.1，KI-514）：回覆整段換成別種文字時提醒一行，用詞和用字對不對由模型照前後文判斷。UserPromptSubmit 接 `--hook prompt`，只提醒（官方：這個事件的 stdout 會加進 Claude 看得到的內容）。新 session：規則檔 `@AGENTS.md` 帶語言規則；恢復或壓縮後由 SessionStart 的 `resume_inject.py`（`--resume-inject`）把 `LANG:` 行放在第一行。子代理：不會繼承對話裡的語言要求，所以派工提示詞的第一行一定寫 `LANG: <language.user>`（`docs/05`），`dispatch_check.py --log` 沒寫會警告。
- **R-13 重置時間**：從狀態列的 JSON 讀。`--usage-line` 讓 statusLine 跑 `usage_line.py record`，把 `rate_limits.five_hour／seven_day` 的 `used_percentage` 和 `resets_at`（Unix 秒）原樣存到 `runtime.usage.file`。官方說這些欄位只有 Pro／Max／Ultra 訂閱才有，而且要等 session 第一次回應之後；讀不到就是 `USAGE_UNKNOWN`、`RESET_AT: UNKNOWN`，改成每 30 分鐘輪詢（`reset_time.py`）。狀態列會顯示 `USAGE_RECORDED …` 這一行。
- **N10 共同規則檔**：專案 `CLAUDE.md` 貼基板的 `templates/CLAUDE_PROJECT_SECTION.md`（cld 沒有覆寫，和基板一樣 444 B），裡面用 `@AGENTS.md` 匯入共用規則；匯入路徑以 `CLAUDE.md` 所在位置為準，不用 symlink。必讀量把 AGENTS.md 算進去（`memory_size_check.py --chain ... --rules-file`）。
- **DW6 總監不改檔**：只用 hook，不用 `permissions.deny`。官方（https://code.claude.com/docs/en/permissions ）：deny 最先查、先符合的規則生效，allow 不能從 deny 裡開例外；只寫工具名的 deny 會把工具整個拿掉。所以 4.0.0+cld.3 以前寫的 `Edit`、`Write`、`NotebookEdit` deny 會讓總監連 `DIRECTOR/RESUME_STATE.md` 這類狀態檔都寫不了，而總監要寫這些檔才能交接。現在由 `hook_guard.py --hook pre-tool` 判斷：總監 session（`DW_SESSION_ROLE=director` 或 `runtime.roles.director_sessions`）寫 `runtime.roles.director_may_write` 以外的路徑（寫入工具、寫入指令、`>`）和 `git commit／add／merge` 都擋 `DIRECTOR_WRITE_BLOCKED [DW6]`；`--director-no-edit` 會把 `**/DIRECTOR/**` 寫進這份清單。代價：hook 是護欄，不像 deny 那樣把工具拿掉；hook 啟動不了時靠 `"onFailure": "block"` 擋。gate 時 `gate_check` 也查總監身分的寫入。
- **N1 整樹停止**：`--pause-hook FLAG`，旗標檔存在時 PreToolUse 擋所有寫入和執行；總監的 worktree 不裝，總監才能下令恢復。
- **N3 用量停止線**：`--usage-line`。PreToolUse 讀用量檔：≥80% 每次呼叫都提醒收尾，≥85% 擋新的重工作（`runtime.usage.heavy_patterns`，預設是不帶 `--group` 的 `selftest.py`）。擋下時回 `permissionDecision: deny`，提醒用 `additionalContext`（`hook_json.py`）。
- **N7 危險指令**：`--danger-guard`，`runtime.danger` 的 D01～D06。
- **CronCreate 只在 session 活著時有效**（5.0.0，KI-047）：Claude Code 的 `CronCreate`（`/loop` 也用它）排的喚醒是 session 裡的計時器，session 關掉、app 關掉或重開機就沒了。喚醒鏈一定還要有一條不依賴 session 的路：Claude Desktop 的排程任務，或由別的 session 叫醒（`docs/06b`「額度重置後的喚醒」）。
- **N13 回報完成要附實際輸出**、**N16 沒理由不准停**、**N17 喚醒鏈**、**N2 派工後要排檢查**：都在 `stop_gate.py --hook stop` 裡（`--stop-gate`），不另接。N16、N17 第一次擋（經 `hook_json.py` 回 `decision: block` 和理由，Claude 看得到），之後只提醒；N13、N2 只提醒（6.0.0：看句子猜的不擋）。提醒怎麼到 Claude 見上面的表。喚醒時間用 `stop_gate.py wake --from-usage --write` 從用量檔的 `resets_at` 算。cld 自己不排喚醒：本平台可用的排程方式有 `/loop`、Cron 類工具和桌面版／雲端的排程工作，選哪個由使用者決定；`stop_gate` 只查喚醒紀錄檔有沒有未來的 `WAKE_AT`。
- **基板給的接點（B7）和 N11**：呼叫工具前 → `hook_guard.py --hook pre-tool`；回覆結束 → `stop_gate.py --hook stop`；規則載入 → InstructionsLoaded 接 `doctor.py --rules-load-record FILE`（只記錄，這個事件本來就不能擋）。檢查用 `doctor.py --rules-load`：每個 session／子代理都要有載入紀錄。
- **N18**：不接 hook。照基板的 PERF／FUNC 分類，只有量效能的測試要排隊（`dwlock.py`、`run_groups.py --parallel`）。
- **R-05＋DW6 輪數（`--round-guard`）**：4.0.0+cld.3 接上。Stop 接基板的 `round_check.py --hook stop`（經 `hook_json.py`），判斷只在基板，轉接層不另寫一套：第 4 輪起沒有 ROOT_CAUSE_STUDY.md 就擋停（`decision: block` 和理由），同一則已擋過或 `stop_hook_active` 時只提醒；找不到 RESUME_STATE 之類的設定問題只提醒（INVALID），不擋。gate 時照樣跑 `guard_check`／`round_check.py --across`。

### 官方文件查到的和還沒證實的

- 查到（2026-12）：InstructionsLoaded 的欄位是 `file_path`、`memory_type`、`load_reason`（另有 `globs`、`trigger_file_path`、`parent_file_path`），exit code 不管用，不能擋（https://code.claude.com/docs/en/hooks#instructionsloaded）。statusLine 在 session 開始、每則新回覆、`/compact` 之後、權限模式改變、`refreshInterval` 到時、和 `resets_at` 到時都會重跑，300 ms 內的變化合成一次（https://code.claude.com/docs/en/statusline#when-the-status-line-updates）。deny 在 `bypassPermissions` 也擋（https://code.claude.com/docs/en/permission-modes ）。同一事件符合條件的 hook 會同時跑（https://code.claude.com/docs/en/hooks ），所以 Stop 陣列的 lang → stop_gate 只是寫的順序，兩支各自判斷、各自擋。
- 查到（2026-12-05，cld.3，https://code.claude.com/docs/en/hooks ）：PreToolUse 要擋，用 exit 0 加 `hookSpecificOutput` 的 `permissionDecision: "deny"` 和 `permissionDecisionReason`（理由給 Claude 看）；PreToolUse 最上層的 `decision`／`reason` 已不建議用（`approve`／`block` 對應到 `allow`／`deny`）。Stop 要擋，用 `decision: "block"` 加 `reason`。`systemMessage` 是給使用者看的提醒。Stop 的 `additionalContext` 會讓對話繼續，所以提醒不用它。官方建議印 JSON 時用 exit 0。
- 逐項狀態（5.0.0 KI-117，官方文件 2026-12-12 再查一次；「沒實測」的都需要開真的 session，這條線不准用 `claude -p`，列給總監決定）：
  1. `bypassPermissions` 下 deny 和 hook 照擋：**已證實**。官方：deny 在每個模式都擋，包括 `bypassPermissions`（https://code.claude.com/docs/en/permission-modes ）；PreToolUse hook 擋下的呼叫維持擋下（https://code.claude.com/docs/en/permissions ）；真實 session 證據見 `docs/11_claude_desktop.md`（2026-11-04）。hook 這一層由 `test_ki_118_dw6_bypass_permissions` 驗：六種 `permission_mode` 判斷一樣。
  2. InstructionsLoaded 的欄位：**已證實**（上一項）。子代理載入規則檔時會不會觸發：**官方沒寫**，沒實測。不影響安全：沒有載入紀錄時 `doctor.py --rules-load` 報缺，不會報通過。
  3. UserPromptSubmit 和寫對話紀錄的先後：**官方沒寫**（只說 Stop 時對話紀錄可能還沒寫進最後一則），沒實測。設計不靠它（「已知的繞過方式」第 15 點）。
  4. `settings.json` 的 `env` 傳到 hook：**從文件推得**，沒實測（官方 https://code.claude.com/docs/en/env-vars 說 `env` 套到 session 和它啟動的子程序；hooks 文件說 hook 程序繼承上層環境）。DW6 另有 `runtime.roles.director_sessions` 可用，不靠 `env`。
  5. Stop、PreToolUse 在 exit 0 時印的純文字：**官方寫了不給 Claude**（只有 UserPromptSubmit、UserPromptExpansion、SessionStart、PostModelSwitch 的 stdout 會給 Claude；exit 0 的 stderr Claude 看不到）。所以 cld 一律經 `hook_json.py` 轉成 JSON（`permissionDecision`、`decision`、`additionalContext`、`systemMessage`）。
  6. 兩支 Stop hook 同時擋時 Claude 收到幾個理由：**官方沒寫**合併方式（同一事件的 hook 同時跑，`additionalContext` 會全部給 Claude）。cld 不靠這個：兩支各自判斷、各自擋。
  7. Desktop 版畫面上怎麼顯示 hook 的提醒：**沒實測**（要真的 Desktop session）。只影響顯示，不影響擋不擋。

## 5.0.0 C4V：基板 5.0.0 的新接點在 Claude Code 上怎麼接

### VARIANT.json（A1、A2、A5、A7）

`adapters/claude/VARIANT.json`（`hooks.py apply` 把它和 hook 一起複製到 `<D>/adapters/claude/`）讓基板工具知道 cld 怎麼接：

- `hooks`：三支 cld hook：`spec_gate_hook.py`（PreToolUse）、`post_tool_hook.py`（PostToolUse）、`approval_hook.py`（UserPromptSubmit）。`doctor.py` 照這份清單查；沒裝好印 `NOT_ENFORCED`，修法是再跑一次 `hooks.py apply`。
- `setup_command`：`hooks.py apply`（6.0.0）。升級時 `install.py` 把它印成最後一行 `NEXT`，路徑都填好，直接跑。
- `block_rule_modules`：`spec_gate_hook.py`。它的五條擋下規則（`CLD_SPEC_GATE`、`CLD_SPEC_APPROVE`、`CLD_SELF_WRITE`、`CLD_SESSION_DELETE`、`CLD_STUCK_MAIL`）每條都寫了目的、三個反例和合法出口，由基板 `rules_purpose_check.py` 查。
- `history_writers`：`approval_hook.py`。它在核准紀錄上註明閘門核對過後會呼叫基板 `spec_gate.record_hashes`，`spec_gate check` 才不會把這筆紀錄報成稽核缺口（KI-235）。
- `rule_files`：Claude Code 每輪會載入的規則檔，包括 `CLAUDE.md`、`CLAUDE.local.md`、`.claude/CLAUDE.md`、`.claude/rules/**/*.md` 和 `~/.claude/CLAUDE.md`。
- `approval_how`：使用者用自己的話同意就算（見上面 R6 一節）。
- 沒有 `consent_reader`（6.0.0）：基板的 `consent.py` 本來就讀得懂 Claude Code 的對話紀錄，不用另外給讀法。

### 規則提醒送到 Claude（A8、KI-178）

Claude Code 的 PreToolUse 和 PostToolUse hook 在 exit 0 時印的純文字，Claude 看不到（上面「官方文件」第 5 點）。所以基板 `rule_hints` 的提醒要改放進 `additionalContext`，Claude 才看得到。這些都只是提醒，工具照常執行，不改擋或不擋。

- PreToolUse：`spec_gate_hook.py` 放行一個呼叫時，自己問 `rule_hints`，有提醒就放進 `additionalContext`。目前的提醒有：
  - H-178S：這一輪不是 PO 開口的，卻要開新 session（`start_session`）；
  - H-182：子代理提示詞沒寫語言；
  - H-181：看板上沒有 GO 卻要跑重度指令；
  - H-185：引用了核准。

  被擋下的呼叫只回擋下的理由，不附提醒。它要問的 `rule_hints.py` 壞掉時說 `NOT_CHECKED`，不擋（6.0.0）。KI-018 降級核對的說明也改走這條路；以前印成純文字，Claude 看不到。
- PostToolUse：`post_tool_hook.py` 把基板 audit_log 印的 HINT 行（例如跨 session 訊息超過上限的 H-178M）轉成 `additionalContext`。沒有 `--audit` 時，它自己問 `rule_hints`。紀錄、外來指令掃描、輪詢提醒任何一部分壞掉，也在同一段說 `NOT_CHECKED`（6.0.0；以前只有 stderr 或完全沒說）。
- Stop：`hook_json.py` 把提醒放進 `additionalContext`（6.0.0；Claude Code 2.1.163 起支援，https://code.claude.com/docs/en/hooks ），Claude 當下就收到；`systemMessage` 照舊把全部給使用者看，但那不算送達 Claude。不能當場給的放信箱（`notices.py`，KI-359），由下一次呼叫工具前的 hook 交給 Claude。信箱寫不進去時當場全部給；連當場給都不行（`stop_hook_active`）就在畫面寫 `NOT_KEPT`，一個對話只說一次。由 `test_ki_405_stop_reminder_now`、`test_ki_359_stop_reminder_reaches_claude` 驗。
- 檢查壞掉：三支 hook 都用 `NOT_CHECKED` 告訴 Claude（`test_ki_405_broken_check_is_said`）。用量檢查（`usage_line.py`）壞掉時，`runtime.usage.heavy_patterns` 登記的重工作先停，讀檔、存檔、`git add`／`commit` 和其他工作照常。例外：整個專案搬走或 Python 換了位置時，設定裡的指令連 `hook_json.py` 都找不到，Claude Code 會擋下每一次工具呼叫；要重跑 `hooks.py apply`。
- 裝了 `--danger-guard` 時，基板的 `hook_guard.py` 也會問 `rule_hints`。5.0.0 C4S（KI-262）起它用 `--hook-format pretool-json`，提醒和 `spec_gate_hook.py` 一樣放進 `additionalContext`；`spec_gate_hook.py` 也改用和 hook_guard 同一個「已提醒」紀錄資料夾（基板 `_runtime.at` 算出來的那一個：一個專案只有一個狀態資料夾），而且印出去之後才記「已提醒」。所以兩支誰先跑，同一個提醒都只到 Claude 一次。（C4V 時這裡是已知限制：hook_guard 印純文字 Claude 看不到，卻先把紀錄用掉。）

由 `test_ki_178_cld_reminders_reach_claude`、`test_ki_262_cld_pretool_reminder_once` 和 `test_c4v_a8_post_tool_hints` 驗。

### 每一種提醒怎麼送到 Claude（6.0.0，KI-405）

送達的欄位：PreToolUse、PostToolUse、Stop 用 `additionalContext`；SessionStart、UserPromptSubmit 印的純文字 Claude 直接看得到；擋下時的理由 Claude 也看得到。`systemMessage` 只有使用者看得到，不算送達。「驗證」欄的「模擬」＝把 Claude Code 的 JSON 餵給裝好的指令，看答案在不在對的欄位；6.0.0 還沒有開真的對話看過。欄位本身有真實證據：2026-12-23 只讀算過 12 份真的對話紀錄（Claude Code 2.1.308～2.1.354，裝的是舊版 DW），平台寫下交給 Claude 的 `hook_additional_context` 有 SessionStart 1,364 筆、PostToolUse 493 筆、PreToolUse 13 筆；Stop、UserPromptSubmit 和子代理是 0 筆，所以這三種只有模擬。

| 提醒 | 從哪裡來 | 怎麼到 Claude | 驗證 |
|---|---|---|---|
| 開對話、派子代理、重度指令、丟到背景、引用核准、派工沒先查：H-178S、H-182、H-181、H-186、H-185、H-185S、H-344 | `rule_hints.py`（動作前） | `spec_gate_hook.py` 或 `hook_guard.py`（`--danger-guard`）的 PreToolUse `additionalContext`，兩支共用「已提醒」紀錄，只說一次 | 模擬 |
| 子代理做太久 H-425 | 同上，看 `agent_id` 和 `<session>/subagents/agent-<id>.jsonl` | 子代理下一次呼叫工具時自己收到；總監下一次呼叫工具時收到一份（信箱） | 模擬（`test_ki_425_…`） |
| 他說過的話和這次要做的是同一件事 H-542、已經有很像的規則或工具 H-540、一樣的工作交辦過 H-543、有沒有更好的做法 H-545（6.1.0，KI-540、KI-545） | `rule_hints.py` 的 `before_work()`，由守門 `hook_guard.py` 叫（一般和小白模式都會） | PreToolUse：第一次停下，理由 Claude 看得到；同一個動作再做一次就過 | 基板的測試；這裡沒有另外測 |
| 他以前怎麼說過這件事、專案裡已經有什麼 H-544 | 使用者說話時 `lang_check.py --hook prompt`；動作前 `hook_guard.py` | UserPromptSubmit 的純文字；PreToolUse `additionalContext` | 基板的測試；這裡沒有另外測 |
| 開始做新東西前先看「現成的」清單 H-559（6.1.0，KI-559）：新的程式或表格、計畫、交給別人的工作 | `rule_hints.py`（動作前） | `spec_gate_hook.py` 或 `hook_guard.py`（`--danger-guard`）的 PreToolUse `additionalContext`，先跑到的那支送：一個對話給一次整份清單，之後每輪最多提醒一句；不擋 | 模擬（`test_ki_178_cld_reminders_reach_claude`） |
| 剛寫好的回報檢查出什麼 H-522 | `rule_hints.py`（寫完在背景查，停下時說） | 同「到期沒查」那一列的 Stop | 基板的測試；這裡沒有另外測 |
| 訊息太多、時間寫錯、派工沒查重、該自己決定的、設計改了沒查外面、規則檔讀不到東西、工作中途語言跑掉、日期沒依據：H-178M、H-179、H-180D、H-183、H-403、H-420、H-355、H-400 | `rule_hints.py`（動作後；`audit_log.py` 叫它，沒裝 `--audit` 時 `post_tool_hook.py` 自己叫） | `post_tool_hook.py` 的 PostToolUse `additionalContext` | 模擬 |
| 總監自己改了專案的檔，沒有工單、或工單改過後沒再檢查：H-455 | `rule_hints.py`（動作後和停下時） | 動作後：`post_tool_hook.py` 的 `additionalContext`；停下時同下一列。同一張工單只說一次 | 模擬 |
| 到期沒查、沒寫 DISPATCH、工單沒檢查、中斷的工作、還開著的程式：H-176、H-180P、H-405、H-177、H-386 | `stop_gate.py`（停下時） | `hook_json.py` 的 Stop `additionalContext`；給不了的放信箱，下一次呼叫工具時給。H-386（還開著的程式）只放信箱：不顯示給使用者，也不叫醒 Claude（KI-645）。同一件事在擋下的理由裡說過，或 `stop_gate.py` 已放進信箱的，不說第二次（KI-486） | 模擬 |
| 停下的理由（N13、N16、N17、N2）、輪數；回覆語言只提醒 | `stop_gate.py`、`round_check.py`、`lang_check.py --hook stop` | 擋：`decision: block` 的理由。提醒：前兩支同上一列；`lang_check.py` 不經過 `hook_json.py`，停下時的提醒使用者當場看到，同時放進信箱，Claude 在下一次呼叫工具、或使用者下一則訊息時收到（KI-486） | 模擬 |
| 使用者的話很像糾正過的事 H-343、專案清單（`heard.py`） | `lang_check.py --hook prompt`；沒裝時由 `approval_hook.py` 帶出（KI-496，預設安裝就有） | UserPromptSubmit 的純文字；信箱 | 模擬 |
| 他在別的對話給過、還有效的同意（KI-496） | 同上 | UserPromptSubmit 的純文字，每筆每個對話一次 | 模擬 |
| 用等的、一直看進度 | `poll_hint.py`（看 Bash、PowerShell、Read、TaskOutput） | `post_tool_hook.py` | 模擬 |
| 外來內容裡有指令、密鑰遮住了 | `inject_scan.py`、`audit_log.py` | `post_tool_hook.py` | 模擬 |
| 用量快到了、暫停中 | `usage_line.py`、`pause_ctl.py` | `hook_json.py` 的 PreToolUse（提醒 `additionalContext`，擋 `deny` 的理由） | 模擬 |
| 一般守門的提醒（G 開頭） | `hook_guard.py` | PreToolUse `additionalContext` | 模擬 |
| 接續檔、語言行；換手清單 | `resume_inject.py`；`handoff.py takeover --hook`（裝 `--resume-inject` 就有，只在 `startup`、`clear`） | SessionStart 的純文字 | 模擬 |
| 壓縮前，摘要要留下什麼（6.0.0，KI-476） | `resume_inject.py`（裝 `--resume-inject` 就有，掛在 PreCompact） | PreCompact 的純文字，給寫摘要的模型看；永遠不擋壓縮 | 模擬 |
| 訊息沒送達 | `sent_mail.py` | Stop 和動作後，同上 | 模擬 |
| 守門壞了 | `safe_hook_guard.py`；其他 hook 的 `NOT_CHECKED` | 不會救不回來的動作放行並附 `NOT_CHECKED`；刪除、推送這類擋下並說怎麼修 | 模擬 |
| 狀態列的用量 | `usage_line.py record` | **做不到**：狀態列只畫在使用者的畫面。Claude 要知道的由 `--usage-line` 的動作前提醒帶 | — |

信箱是基板的 `notices.py`：一次最多 3 行，其餘下次再給，同一則一個對話只給一次。子代理不會收到專案的提醒。`test_ki_405_every_reminder_has_a_row` 會查基板每個提醒編號都在這張表裡。

動作前的檢查沒有合成一支：基板量過，一支 278 ms，四支一起 295 ms（Claude Code 是同時跑的，光開 Python 就 74 ms），合起來使用者等的時間幾乎一樣；合成一支反而會讓一支壞掉時全部一起壞。動作後那幾支維持合成一支，因為它們要共用同一份輸出。

### 退回上一版（6.0.0，KI-422）

`install.py rollback` 會把 `DIRECTOR/tools` 換回舊版，但不管 `DIRECTOR/adapters/claude`。所以 `hooks.py apply` 換檔前先把舊檔留在 `DIRECTOR/adapters/claude/before/<版本>/`，並在 `DEPLOYED.json` 記下現在是哪一版。退回後，hook 發現工具是那個舊版本，就把整個呼叫交給舊檔，擋和放跟舊版一樣，不用先做什麼。`hooks.py check` 會印 `OLD_TOOLS` 和一行指令；跑了那行，設定的寫法也回到舊版。之後要再升級，照平常重跑 `install.py` 和 `hooks.py apply`。

限制：只留得住從 6.0.0 起由 `hooks.py apply` 換下來的檔。沒留到舊檔時，新 hook 配舊工具照樣跑，讀檔放行，其他的寧可多擋。

### 派子代理（Agent）：交件與路徑（5.0.0 C4V KI-138）

基板的規則寫在 `docs/05`：子代理交件只用最後一則回覆；在 worktree 裡一律用絕對路徑。這一節寫的是在 Claude Code 上為什麼要這樣做、要怎麼做：

- 子代理（Agent 工具）也會載入 `~/.claude/CLAUDE.md` 和專案的 `CLAUDE.md`，而且可以用 `SendMessage`。全域規則寫了「有事問某個 session」時，子代理曾照著做，把交件送到別的專案的總監。所以派工提示詞要寫明：交件只用最後一則回覆，不用 `SendMessage`，也不用其他跨工作階段訊息。
- 子代理每次呼叫 Bash，工作目錄都會重設。子代理用 `isolation: "worktree"` 或在 worktree 裡工作時，提示詞要給絕對路徑：worktree 根目錄、要跑的程式、輸出位置。子代理跑之前先印出解析後的路徑。
- 這是判斷型規則（基板的 J-138）：hook 看不到子代理最後怎麼交件，所以 cld 不另外擋。

### 規則檔改動自動記錄（5.0.0 C4V KI-161；C4S 改由基板做）

基板的 audit_log 在 PostToolUse 時，把寫入規則檔的呼叫記成一行 `kind=rule_change`，只記檔名和雜湊，不記內容。從基板 5.0.0 C4B（B9）起，基板也讀 VARIANT.json 的 `rule_files`，所以 Claude Code 會載入的 `.claude/rules/**/*.md` 也由基板直接記。C4V 時 cld 在 `post_tool_hook.py` 自己補記這些檔（`claude_rule_edit`），C4S 已拿掉，避免兩套並存。這只是記錄，不擋。由 `test_ki_161_cld_claude_rules_logged` 驗（突變：VARIANT.json 的 `rule_files` 拿掉 `.claude/rules/**/*.md`，就不再記）。

### 喚醒：不自動開回 Claude Code session（5.0.0 C4V A3）

基板 5.0.0 的 `runtime.stop_gate.wake_os` 可以填 `{"open": "<命令或檔案>"}`，喚醒時間到就開那個東西；不填的話，只記下「已觸發」。cld 不替使用者填這一項，因為目前還沒有驗證過、能把同一個 Claude Code 對話安全開回來的命令。開出空白的新對話或開錯 session，比不開更糟。所以喚醒時間到，基板照樣寫提醒，可以用 `wake_os.py wakes` 查有沒有觸發，再由使用者或總監接手。使用者自己填了 `open`，開什麼由使用者決定。這是判斷型規則 `CLD_WAKE_NO_REOPEN`。上面「CronCreate 只在 session 活著時有效」那一點仍然適用。

### 對話核准也記進 approvals.json（A6、CLD3）

規格不管走上面哪一條核准，都由基板的 `spec_gate` 寫紀錄並呼叫 `keep_approval`。它透過 `rule_hints.record_approval` 在 `.dw_state/approvals.json` 留一筆，`items` 寫出核准的是哪一版初衷卡（`BRIEF.md@rev<n>`）。核准只存這一份，cld 不另寫自己的核准檔。由 `test_c4v_cld3_chat_approval_kept` 驗。

### 不需要 cld 另做的 5.0.0 項目

- KI-159（先找現成的）、KI-160（測試原則）、KI-189（程式／AI 分工）：都在基板的 `templates/WORK_ORDER.md` 和 `docs/06b`，派工檢查在基板的 `gate_check.py`／`prior_art_check.py`。cld 沒有自己的派工單範本，也沒有自己的派工檢查，`install.py` 直接裝基板的這些檔。
- KI-190（額度去向報告）：基板的 `quota_report.py` 預設就是讀 Claude Code 的對話紀錄（含子代理），cld 不必另寫讀取程式。
- A4（`.gitignore`）：cld 的安裝和設定程式不寫 `.gitignore`。
- A10（防護表）：cld 用基板的 `guard_check.py`，不另加一層（5.0.0 C4S KI-263，見上面「安裝」）。本 README 沒有「防護：哪些真的擋」表，擋下規則都登記在 `VARIANT.json` 的 `block_rule_modules`，所以沒有要登記到 GUARD_CLAIMS 的項目。

## 和基板同步

`base_sync_check.py --base <基板 checkout>` 逐檔比對。`BASE_SYNC.json` 記：

- `overrides`：每個覆寫的檔有理由（`why`）和當時審過的基板檔 SHA-256（`base_sha256`，CRLF 當 LF 算）。基板之後改了那個檔，就會印 `OVERRIDE_STALE 覆寫已過期，要重新審`。要把基板的修改搬進覆寫，再記下新的 SHA。
- `not_ported`、`variant_files`：分別記沒搬過來的基板檔和變體多出來的檔。
- `variant_rules`：沒有覆寫檔、但變體改了做法的規則（小白快速路徑）。
