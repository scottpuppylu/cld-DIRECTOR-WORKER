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

`<R>` 是本規則包，看到 `CLAUDE_HOOKS: PASS` 才算裝好。一般模式第 3 步跑第 1～3 行；小白模式在快速路徑第 2 點之後、問需求之前，同一輪跑第 1、2、4 行：

```text
python -I -X utf8 <R>/tools/install.py install --to <專案>/DIRECTOR/tools --execute
python -I -X utf8 <R>/tools/bootstrap_repo.py --repo <專案>
python -I -X utf8 <R>/adapters/claude/hooks.py apply --repo <專案> --tools <專案>/DIRECTOR/tools -- --runtime-guard
python -I -X utf8 <R>/adapters/claude/hooks.py apply --repo <專案> --tools <專案>/DIRECTOR/tools --beginner
```

## 需要的版本

- Claude Code ≥2.1.295：hook 項目的 `"onFailure": "block"` 從這一版起才有作用。更舊的版本 hook 壞掉時呼叫會照常執行。
- `hooks.py apply` 寫的每個 hook 項目都有 `"onFailure": "block"`；`hooks.py check` 會查。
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
- 小白模式：快速路徑第 2 點之後、問第一個需求問題之前，同一輪跑第 1、2、4 行（`--beginner`）。閘門從談需求的第一句就在，規格沒核准前寫產品碼會被擋（`selftest_claude.py` 的 `test_beginner_fast_path` 用部署好的 hook 驗）。

## 和基板同步

`base_sync_check.py --base <基板 checkout>` 逐檔比對。`BASE_SYNC.json` 記：

- `overrides`：每個覆寫的檔有理由（`why`）和當時審過的基板檔 SHA-256（`base_sha256`，CRLF 當 LF 算）。基板之後改了那個檔，就會印 `OVERRIDE_STALE 覆寫已過期，要重新審`。要把基板的修改搬進覆寫，再記下新的 SHA。
- `not_ported`、`variant_files`：分別記沒搬過來的基板檔和變體多出來的檔。
- `variant_rules`：沒有覆寫檔、但變體改了做法的規則（小白快速路徑）。
