# CHANGELOG（clddw：DIRECTOR-WORK 的 Claude Code 版）

這是變體自己的紀錄。版號在 `VERSION`（變體版號＝上游版號＋`+cld.N`；4.0.0 以前發過的版本用舊寫法 `-cld.N`，照舊），帶著的基板版號在 `BASE_VERSION`，基板的完整 CHANGELOG 逐位元組放在 `CHANGELOG-upstream.md`。升級時兩份都讀：基板的「遷移」照做，再照這份做變體自己的步驟。版號規則（MAJOR／MINOR／PATCH）和基板相同。

## 6.2.0+cld.11 — 2027-01-02

跟到基板 DIRECTOR-WORK 6.2.0（commit `5938a95a8dad3085f4fec380bbeb46406a59651c`），接著 6.1.1+cld.10。起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。MINOR：不再會丟紀錄，少誤擋、少重複提醒，補上刪檔、送出密碼檔和跳過提交檢查的漏洞。舊專案換上就能用。

對齊初衷：初衷 5（成品要真的對：看做過什麼，不看說了什麼）；使用者不用多做事。永久刪除和密碼外流的檢查只變嚴；放寬的有兩處：自己剛做的測試輸出可以搬到回收處（救得回來）、查看 git 設定不算改推送位置。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.2.0 的檔案 | 沿用 | 逐位元組相同，由 `base_sync_check --strict` 核對 |

- KI-682：專案初衷卡還沒核准時，`dw.py start`（開工檢查）和 `safe_hook_guard.py --restore`（修復）也能跑，各自單獨一行。以前連 DW 自己叫你跑的這兩行都擋。
- 同一時間，`dw.py health`（健康檢查）也能跑；這是提醒自己叫人跑的。
- KI-683：開工檢查自己壞掉時，找原因的 `hooks.py check`、修復的 `safe_hook_guard.py --restore`、存進度的 `RESUME_STATE*.md` 照樣能做；其他動作照擋，訊息寫明哪三件可以。
- 「輸出有遮字」的長說明，一段對話只說一次；壓縮以後會再說一次。之後只標出遮了哪裡。
- 規則文字跟著基板改：`templates/AGENTS.md` 的第一個動作是 `dw.py start`；`docs/06b_on_demand_procedures.md`、`docs/15_upgrading.md` 寫收尾檢查只看做過什麼；檢查規則加了 G60（密碼檔送出去）和 G61（跳過檢查）。
- 安裝時自己試一次收尾檢查，改用一件還沒做完的待辦來試（`setup_project_settings.py`），不再用一句「做完了」。
- 其他的改動在基板，這一版一樣有：收尾檢查和派工檢查不再從用字猜意思、四種會溜過去的刪檔寫法、密碼檔要離開電腦時先問、跳過提交前檢查時先問、紀錄不再互相蓋掉、每半小時的清單重查改在背景。全文見 `CHANGELOG-upstream.md` 的 6.2.0。

### 延後

- 沒有（已知問題總表沒有未結的列）。

## 6.1.1+cld.10 — 2026-12-29

跟到基板 DIRECTOR-WORK 6.1.1（commit `9492611103de0adf1fb24b1a209dc26e21becdc0`），接著 6.1.0+cld.9。PATCH：收工檢查少打斷你，守門答完一定會結束，自測少跑重複的部分。守門擋什麼、放什麼，還有同意和刪檔的規則都沒有改。基板的改動見 `CHANGELOG-upstream.md` 的 6.1.1 段。起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.1.1 的檔案 | 沿用 | 逐位元組相同，由 `base_sync_check --strict` 核對 |

- KI-637：停下的那一刻如果人在專案以外的資料夾，收工提醒現在存進安裝時記下的那個專案；以前說「寫不進去」，而且每次收工都說。真的沒有地方存，一段對話只說一次。「送出去但對方沒收到的訊息」這份紀錄改放專案的紀錄資料夾，換版本不會不見；6.1.0 已經寫在舊位置的不會自動搬。
- KI-638：背景還有程式在跑時，收工不再停下 AI，畫面給你一行「背景的 … 還在跑，… 的修改還沒驗證完」，同一件事只說一次；這一行只給你看，不會讓 Claude 再回一則。程式結束後照原來的規則判。
- KI-639：專案自己的檢查給的提醒，同一句在一段對話只說一次。判斷用基板的，這裡實際經過 `hook_json.py` 試過。
- KI-643：守門到了時限，給完答案一定會結束。判斷和基板同一支，擋什麼、放什麼不變。
- KI-645：「這次開的程式還有 1 個沒看到結束」是提醒 Claude 的，以前也顯示給你看，而且每次都讓它再回一則。現在不顯示、也不讓它再回，等它下一次用工具時才收到。
- KI-605：這個版本的雲端測試不再重跑和基板相同、已經全綠的部分；少多少時間還沒有量到。
- KI-631、KI-632、KI-633、KI-634：會因為電腦忙而忽紅忽綠的測試，改成不看時間。
- KI-642：這個平台自己的雲端測試也可以手動開始：平常和推送一樣，已經全綠的同一批檔案不重跑；要全部跑就加 `-f everything=true`；Windows 的暫存資料夾用短檔名時，KI-637 那題不再出錯。
- `adapters/claude/KEPT.json` 改從 6.1.0+cld.9 起算；更早換了什麼，看標籤 `v6.1.0+cld.9` 的那一份。

對齊初衷：使用者不用多做事（同樣的提醒不重複）；初衷 5（成品要真的對：還沒驗證完的不當成做完）。

### 規則檔改動

- `adapters/claude/README.md`〈每一種提醒怎麼送到 Claude（6.0.0，KI-405）〉：加一句，H-386（還開著的程式）只放信箱，不顯示給使用者，也不叫醒 Claude（KI-645）。

對齊初衷：使用者不用多做事（不需要他處理的提醒不再跳出來）；初衷 5（成品要真的對：提醒還在信箱裡，AI 下一次用工具時照樣看得到）。

### 延後

- 沒有（已知問題總表沒有未結的列）。

## 6.1.0+cld.9 — 2026-12-28

跟到基板 DIRECTOR-WORK 6.1.0（commit `42a1b531a9e2fe7a384b33717fd4da26b5190e25`）。MINOR：和基板 6.1.0 同一個理由，內容見 `CHANGELOG-upstream.md` 的 6.1.0 段；這裡只寫 Claude Code 版自己的部分。起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。這一版接著 6.0.1+cld.8。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.1.0 的檔案 | 沿用 | 逐位元組相同，由 `base_sync_check --strict` 核對 |
| KI-527（README 重做、`START.md`） | 改寫 | 版面和圖用基板那一套；Claude Code 的名稱、安裝、實際攔得到什麼寫在 `README_REPO.json` |

- KI-527：`README.md`（中文）、`README.en.md`（英文）改成給人看的介紹頁，先貼提示詞、後看圖，前半給第一次用的人，後半給專業使用者；Claude Code 上誰把關、哪些由程式停下，寫在後半第 4、5 節，每一句都對得到測試。
- KI-527：給 AI 讀的內容（選版本、這個平台的安裝和讀法、檔案地圖）搬到 `START.md`；維護用的段落搬到 `VARIANT_SYNC.md`。
- KI-556：守門的 hook 項目在每一種模式都寫 `"onFailure": "block"`；`tools/setup_project_settings.py` 和基板手動合併，cld 的接線（`hook_json.py`、`--danger-guard`、狀態列）保留。`VARIANT.json` 的 `guard_host` 跟著改，`doctor.py --guard-table` 印得出時限和逾時會停下。
- KI-556：`adapters/claude/` 裡的 hook 也從程式被啟動那一刻算時間（用基板 `safe_hook_guard.py` 那一支），電腦很忙、啟動慢的時候，還來得及說「電腦忙，再跑一次」。
- KI-563：用 Python 讀密碼或金鑰檔，和 `cat .env` 一樣被擋；測試跑的是 `hooks.py apply` 真的寫進設定的那幾筆 hook。小白模式只裝危險指令那幾條，兩種寫法都不查，和以前一樣。
- KI-535、KI-541：`approval_hook.py` 和 `spec_gate_hook.py` 把整個呼叫（工具、整行指令、資料夾、對話、是不是子代理）交給 `consent.py`，「一次同意好幾個版本庫」才對得到；程式原本就這樣做，這一版補上測試。
- KI-560：`VARIANT.json` 的 `hooks` 補上收工前、開場、壓縮前三個時機；以前沒列，`doctor.py` 就不會說它們沒接。
- KI-517：經過 `hook_json.py` 的檢查（收工前、額度）也用 `fast_start.py` 啟動，答案一樣，每次少等一點；舊版沒有那個檔就照舊直接啟動。
- KI-449：初衷卡核准前，6.1.0 的訊息叫 Claude 跑的 `dw.py have`、`dw.py list`、`rule_hints.py approve --action … --message …` 放行；`dw.py done`、`dw.py pretest` 會跑專案自己的檢查，照舊等核准。同意的內容只認使用者那則訊息，不收 Claude 自己寫的字。
- KI-570：沒有東西會弄丟時 `git reset --hard` 照做，所以安裝時的試跑和 `check --live` 改用 `git reset --hard HEAD~1` 當「一定要擋」的例子；不然沒有未提交修改的專案，照說明安裝會印 `SETUP_FAIL`。
- KI-586：同意要對得上對話裡登記它的那一次執行才算；用基板的讀法，cld 沒有另外寫。紀錄被改過就停下，總監用同一則訊息重新記一次，不用再問使用者。
- KI-588：同時裝 `--session-map` 和 `--danger-guard` 時，兩個守門項目帶同一份 `--sessions`，負責清理的對話不會一個放行、一個擋；受保護清單上的東西照擋。已經裝好的專案重跑一次 `hooks.py apply`。
- KI-598：用連結資料夾或 Windows 短檔名開專案，保護和提醒跟平常一樣；刪檔看東西真正在哪裡，Git Bash 的 `/tmp` 和 `/c/` 寫法也算。判斷用基板的，掛鉤的接法不變，不用重新安裝設定。
- KI-604：同意發版（`gh release create`）後，在專案的哪個子資料夾登記都算；放在裡面的另一個版本庫、別的專案照樣停下來問。判斷用基板的，不用重新安裝設定。
- 提醒的信箱寫不進去時，`NOT_KEPT` 在一個對話只說一次，不再每次回覆都印；提醒本身照樣顯示。
- KI-405：`adapters/claude/README.md` 的提醒表補上 6.1.0 新的六種提醒（H-522、H-540、H-542～H-545）。
- `adapters/claude/KEPT.json` 改從 6.0.1+cld.8 起算，寫明 README 每一節搬到哪裡。
- KI-628：收工檢查要擋的時候，以前會先查「寄出的訊息有沒有送達」才回答；查得慢，超過 60 秒時限，Claude Code 就當作沒擋。6.0.1+cld.8 也會。現在先擋，沒送達的訊息在下一次收工告訴你。
- 基板同時修了五種「小事出錯，該擋的就放過」（KI-621、KI-624、KI-625、KI-626、KI-628），這一版一起有，見 `CHANGELOG-upstream.md`。

### 發版前實測

- 真的 Claude Code（Sonnet 5.6，力道中）各跑一次兩件小事：請它設計檢查流程、請它處理「玩家抱怨存檔弄丟」。要看的三點都做到：沿用專案裡現成的工具並真的試跑；自己提出不打斷玩家的自動存檔；最後一則寫清楚做了什麼、還差什麼。被停 0 次。小缺點：要求表的期限自己填了日期，有寫明是暫填（KI-609）。每件只跑一次，只能說做得到，不能說 6.1.0 比 6.0.1 好。

### 已知限制

- 175 條危險指令逐條試，沒有全擋：預設的「建議」設定擋下 119 條，「全擋」設定擋下 132 條。例如用 `curl` 把 `.env` 傳出去、`git commit --no-verify`、`docker system prune`、`git checkout -- 檔案` 都沒擋到（KI-611）。跟 6.0.1 比沒有變鬆（「全擋」那時是 125 條）。平常的 19 條，「建議」0 條被停，「全擋」停 1 條（沒寫名字的 `git stash`）。
- 守門是防手滑，不是安全邊界：它看的是 AI 送出的指令，AI 用程式改檔、或改掉守門自己的設定，它擋不完。真的要擋，請用 Claude Code 自己的權限設定和沙箱。
- 自己剛開的測試工作樹要收掉時，還是會先問你；基板寫的「不用問」在這一版還沒有生效（KI-610）。

### 規則檔改動

- `adapters/claude/README.md`〈需要的版本〉：時限和逾時那兩段照 KI-556 改寫。
- 基板的規則檔照基板 6.1.0 換過（沿用，一字不差），每一份改了什麼看 `CHANGELOG-upstream.md` 的〈規則檔改動〉：`docs/01`、`docs/02`、`docs/03`、`docs/04`、`docs/05`、`docs/06b`、`docs/07`、`docs/08`、`docs/09`、`docs/10`、`docs/11`、`docs/12`、`docs/12a`、`docs/13`、`docs/14`、`docs/15`、`templates/AGENTS.md`、`tools/guard_rules.json`。

### 延後

- 沒擋到的手滑指令（KI-611）和收掉自己的測試工作樹（KI-610），下一版做。

對齊初衷：使用者不用多做事（貼一段話就開始，AI 自己選版本）；初衷 5（成品要真的對：沒測過的寫沒測）。

## 6.0.1+cld.8 — 2026-12-27

跟上基板 DIRECTOR-WORK 6.0.1（commit `78ba126da4161363771bdaf3563fa0b8add3dfe7`）。PATCH：雲端測試瘦身，發版會停下的事都在推送之前先問。基板的改動見 `CHANGELOG-upstream.md` 的 6.0.1 段；cld 自己的部分是雲端測試（KI-506）。

起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。這一版接著 6.0.0+cld.7。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.0.1 的檔案（KI-480、KI-498～503、KI-505、KI-508、KI-509、KI-514、KI-518～520） | 沿用 | 逐位元組相同，`base_sync_check --strict` 是 PASS |

- KI-499：這個版本的雲端測試只跑看得到自己檔案的組，其餘由檔案相同、全綠的基板那一輪證明，紀錄裡有連結；看不出來的照舊全跑。推到 main 的同一份檔不再跑一次。
- KI-506：cld 自己的雲端測試（`claude-adapter.yml`）推到 main 時，同一份檔在候選輪跑滿所有機器而且全綠，就不再跑一次，紀錄裡留那一輪的連結；仍開一台機器查檔案以外的事（基板的標籤是不是同一個提交）。只跑一部分機器的分支輪不算數，看不出來就照舊全跑。怎麼算「同一份檔、全綠」用的是基板的判斷。推標籤不再另跑一次。
- KI-514：說明檔跟著改，語言檢查只提醒、不擋回覆。KI-509：平台測試改成收回後每次用新的一句話登記。
- `adapters/claude/KEPT.json` 改從 6.0.0+cld.7 起算；從 5.1.0 到 6.0.0 換了什麼，看標籤 `v6.0.0+cld.7` 的那一份。

### 規則檔改動

- `docs/07_quality_gates.md`（基板 KI-502）：發版時看不到雲端綠燈就停，加 `--tests-here` 才在本機跑。

對齊初衷：初衷 5（成品要真的對：少跑的每一組都指得出哪一輪證明過，看不出來就全跑）；使用者不用多做事（發版不再佔住他的電腦幾小時）。

### 延後

- 工具裡還有一些地方靠字詞猜意思（例如交件和派工的用字），下一版改成程式只查事實、意思由模型讀（KI-515）。
- 「只提醒」模式（`--guard-mode remind`）仍會停下先問的六件事（KI-504）。
- 6.0.0 那一段列的其他已知限制照舊。

## 6.0.0+cld.7 — 2026-12-26

跟上基板 DIRECTOR-WORK 6.0.0（合入 commit `469218b`）。MAJOR：和基板同一個理由，整合並修實際專案用 5.1.0 時遇到的問題，沒有新的必填欄位。5.1.0 有過、現在換了做法的東西逐項寫在 `adapters/claude/KEPT.json`。基板的改動見 `CHANGELOG-upstream.md` 的 6.0.0 段；這裡只寫 cld 自己的部分。

起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。這一版接著 5.1.0+cld.6。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.0.0 的檔案（KI-340～491） | 沿用 | 逐位元組相同，`base_sync_check --strict` 是 PASS |
| `tools/setup_project_settings.py` | 改寫 | 三方合併：基板 KI-358 的改動收進來，保留 Claude Code 自己的旗標，每個 hook 的時限、壓縮前提醒、子代理檔改用基板的寫法（KI-476），cld 自己的程式併進同一張表；經 `hook_json.py` 轉一手的項目不算「合成一個」，使用者要求拿掉的不算遺失 |
| `consent.py` 的 `consent_reader` | 不做 | 基板本來就讀得懂 Claude Code 的對話紀錄；另外給讀法反而會少掉它的快速查找 |
| `interim_5.1.0/`（KI-347、KI-348 的臨時檢查） | 拿掉 | 已內建在 `tools/request_ledger.py`、`tools/check_scope.py` |

### 行為改變

- KI-372：使用者用自己的話核准規格，不用打固定的句子，也沒有字數限制。`approval_hook.py` 原本用四條正規式認「核准規格」「關閉規格閘門」，全部拿掉。意思由總監讀；程式只核對那句話是使用者本人說的、在卡片最後一次修改之後、之後他又說了什麼。使用者還說了別的時，閘門把那幾則整則列出來（`READ_FIRST`），總監讀完再放行。
- KI-352：主對話可以跑 `spec_gate.py approve --from-chat`。沒有加 `--from-chat`、自己帶讀法、或對話紀錄指到別處的，照舊擋；子代理和工作者也不能替使用者記。閘門關著時，使用者同意過的規格照樣記下來。
- KI-424：寄出不等於收到。寄給 `local_…` 對話編號會卡到對方整輪結束，現在寄之前就停，給出名字；寫「等整輪結束再讀」可以照寄。寄出的都記帳（不存內容），到對方的紀錄查有沒有送達，10 分鐘沒送達就在停下時和下一次呼叫工具時列出來。查不到的寫「沒查」。新檔 `sent_mail.py`，沒有新增 hook。
- 關閉規格閘門的做法改了（KI-286）：不再認「關閉規格閘門」這類固定句子。使用者打字或點選項卡都算，不用跑指令：總監用那則訊息的編號跑 `approval_hook.py switch off … --only-session`，閘門核對是他本人說的、講的是這道閘門、之後的話都讀過、沒有用過，才放行，只關這個對話、只算一次。對不上照舊擋。整個專案都要關，由使用者自己在終端機跑同一行。打開（`switch on`）總監可以代跑。舊的紀錄照樣有效。
- KI-352：規格核准前可以跑 `consent.py`、`request_ledger.py`、`have_it.py`、`prior_art_check.py`。以前會擋，使用者同意了也沒地方記。只准單獨一行：前後接別的指令、接管線、設變數、輸出到檔案、寫到這個專案的 `DIRECTOR/` 以外，照舊擋。
- KI-353：Claude 可以寫自己的筆記資料夾（`~/.claude/projects/<專案>/memory/`），不再被當成對話紀錄擋下。
- KI-354：同一個資料夾裡使用者另外開的對話不用等規格，閘門只告訴它一次。規格還沒核准時，它要改產品資料夾裡的檔、或派工作者，會先停一次：用 `approval_hook.py aside --why` 寫明和卡的關係，記下後照做。那個對話裡要真的有使用者自己打的話才收，程式會核對對話紀錄；系統提醒、工具結果、別的對話傳來的訊息、點選項卡都不算。他最近打的那句一起記下，總監的對話看得到。讀檔和改別處的檔不停。分不出是哪個對話、或讀不到它的紀錄時，和以前一樣要等。
- 初衷卡還沒核准時，小修直接放行（KI-354）：規格閘門擋下之前先問基板的 `spec_gate.small_fix`。已經提交過的檔、一次 3 行以內，和只含這種小修的 `git commit`，不用等；每個對話只提醒一句。子代理和工作者不適用。這一條比 5.1.0 寬，依據和完整條件寫在 `CHANGELOG-upstream.md`「總驗收找到、這一版修好的」。
- 升級時多印一行 `NEXT`，直接給 cld 自己要跑的 `hooks.py apply`（`VARIANT.json` 的 `setup_command`）。
- KI-359：停下時的提醒以前只有使用者看得到（`systemMessage`），Claude 收不到。現在同一段也放進信箱，Claude 下一次呼叫工具時收到，收到才記成已送達（當下就送到的做法見 KI-405）。
- KI-405：停下時的提醒多放一份在官方支援的 `additionalContext`，Claude 當下就看到，不必等下一次呼叫工具。使用者照舊每次都看到全部（`systemMessage`）。`stop_hook_active` 時不再叫醒，同一句在同一個對話只叫醒一次，一次最多 3 行，其餘放信箱。
- KI-405、KI-411：檢查工具不見了、啟動不了或當掉時，Claude 會收到 `NOT_CHECKED`：哪支、為什麼、這次沒查什麼、怎麼修。停下和動作前（`hook_json.py`）、動作後（`post_tool_hook.py` 的每一部分）、規格閘門的提醒都一樣。以前停下時只有使用者看得到，動作前會把每一次呼叫都擋掉，動作後完全沒說。危險指令守門壞掉照舊擋。用量檢查壞掉時，登記過的重工作先停，讀檔、存檔和其他工作照常。
- KI-405：`--pause-hook` 也經過 `hook_json.py`，擋下和提醒都送到 Claude 看得到的欄位。`pause_ctl.py` 不見時，暫停旗標還在就照樣擋寫入，讀檔照常。舊的設定照樣會擋；重跑一次 `hooks.py apply -- --pause-hook <旗標檔>` 就換成新的寫法。
- KI-417：報告、搜尋字、註解、提交訊息裡提到 `approval_hook.py`、`spec_gate.py approve`，不再被當成核准指令擋下。閘門照舊找這些名字，只有能證明是文字的才放行；真的執行，包括巢狀 shell、編碼、別的程式代跑，照樣擋。`hooks.py` 認閘門時也改成看真的執行的腳本。
- 升級後同一個 hook 不會跑兩次：舊項目用另一種寫法指到同一個檔（Windows 短檔名、目錄連結、大小寫）時，`hooks.py apply` 照樣合成一個。以前會說「two values」而停住，新舊兩個都留著，一個動作記兩行。
- `hooks.py apply --only-this` 在別的 worktree 跑時，不再把 `GUARDS.md` 那一列從主要資料夾改指到那個 worktree（KI-309）。
- `post_tool_hook.py` 遮住密鑰時加一句「只有顯示被遮，檔案沒變」。
- `hooks.py apply --only-this` 寫進 `GUARDS.md` 的那一列也帶 `--only-this`，之後檢查不會跑去看別的工作樹。
- 印給人照跑的指令，路徑都加雙引號（KI-381）：`GUARDS.md` 那一列的重建指令、`doctor.py` 印的修復指令。專案路徑有空白時照樣能跑。
- 核准的依據改了（KI-285、KI-372）：UserPromptSubmit 的 `approval_hook.py` 留著，但不再看使用者打了什麼句子。對話紀錄讀不到，或舊版 Claude Code 沒寫每一則是誰送的（KI-018），它才留下他打的原句；閘門拿原句和卡上抄的話比對，對得上才放行。只有總監自己記的不算。
- KI-422：`install.py rollback` 退回 5.1.0 之後，cld 的 hook 還能用。`hooks.py apply` 換檔前先留下舊檔，退回後 hook 把呼叫交給舊檔，擋和放跟舊版一樣；`hooks.py check` 印 `OLD_TOOLS` 和要跑的那一行。
- KI-419：守門入口改啟動基板的 `safe_hook_guard.py`，守門本身壞掉時讀檔、存檔和修復照走，救不回來的動作照擋。
- KI-432：每個 hook 都寫明時限，守門 90 秒，其他 60 秒。以前沒寫，卡住的檢查會讓每個動作等滿 600 秒。重跑一次 `hooks.py apply` 就補進舊設定，使用者自己的 hook 不動。逾時照樣擋；cld 自己的 hook 會說「電腦忙，再跑一次」。基板守門逾時的訊息由 Claude Code 印，改不了。
- 舊版 Claude Code 的同意（KI-018）：它沒寫每一則是誰送的時，使用者打字同意關閘門、核准規格，改由掛鉤留下的原句證明（基板 `consent.own_proof`）；掛鉤沒收到過的照舊不算。
- 掛鉤收到的呼叫開頭有 BOM，或是 UTF-16 時，照樣讀得懂。以前兩道守門讀不懂就放行，強制推送過得去；規格閘門和暫停檢查則連讀檔都擋。
- KI-427：規格閘門讀對話紀錄改成一行一行讀，只留要核對的那幾則。200 MB 的紀錄，每次核對用不到 100 MB。
- KI-425：子代理做太久的提醒，子代理和總監各收到一次。之前 cld 用自己的狀態資料夾，同一句會說兩次。
- KI-402、KI-424：核准對不上（`UNVERIFIED`）、訊息查不到有沒有送達時，直接寫下一步怎麼做。
- `--resume-inject` 會多接一個 SessionStart：開新對話或清空後，換手清單對不上就告訴 Claude（B14）。
- 關閉規格閘門時加 `--read` 會當掉，已修。
- 基板帶進來的：使用者的要求自動追到成品（KI-347）、檢查寫明查了什麼和沒查什麼（KI-348）、派工前先查做過沒有（KI-340、KI-341）、從字句猜意思的檢查只提醒不擋（KI-383）、對話資料夾是連結時同意照樣算數（KI-380）。
- KI-435：初衷卡核准前，只讀不寫的指令不再被擋。這些是真實對話裡抓到的誤擋：算雜湊（`md5sum`、`sha256sum`、`git hash-object`）、`unzip -l`、`xxd`、`od`、`jq`、`sed -n '1,90p'`、`python --version`、`git branch -avv`、`git ls-remote <遠端名>`、`git -c core.quotepath=false …`、逐檔讀取的 `for` 迴圈、只列印大小和雜湊的 PowerShell `ForEach-Object`。會寫檔或會執行別的程式的寫法照擋：`git hash-object -w`、`unzip <檔>`、`xxd <檔> <檔>`、`sed` 的 `w` 和 `e`、迴圈變數當成選項或程式名。
- KI-436：初衷卡核准前可以寫 `DIRECTOR/REQUESTS.md`。規則要總監當場記下使用者的要求，閘門以前卻擋住。
- KI-438：初衷卡核准前可以寫 `DIRECTOR/sketch/`。規則說草圖和小樣直接做、放這裡，閘門以前卻擋住，總監只能用文字畫。擋下的訊息也會說可以放哪。
- KI-448：使用者同意過、已經記下的那一個推送、刪除或發布，不再被初衷卡檢查擋第二次。只放行那一個、只算一次；其他動作照舊等初衷卡核准。
- KI-449：DW 的訊息叫 Claude 跑的指令（例如 `stop_gate.py wake`、`pause_ctl.py stop`），規格閘門不再擋。會寫成品檔、停別人的程式或載入別的設定的寫法照擋。
- KI-476：`setup_project_settings.py` 自己就會寫每個 hook 的時限，不必靠 `hooks.py apply` 再補；裝 `--resume-inject` 時多接一個壓縮前的 hook，告訴寫摘要的模型要留下什麼，它永遠不擋壓縮；專案多了 `dw-worker`、`dw-reader` 兩個只帶必要工具的子代理。`--no-resume-inject` 這次不裝，並拿掉先前裝的。使用者自己的 hook、自己改過的時限和子代理檔都不動。
- KI-486：停下時的提醒不再說兩次。擋下的理由裡說過的、或已經放進信箱的，`hook_json.py` 不重複。回覆語言的提醒也會放進信箱，Claude 下一次呼叫工具就收到，不必等使用者的下一則訊息。
- KI-485：cld 自己會擋的規則也寫明憑什麼擋（狀態、路徑、指令名這類事實，不靠猜字句的意思）。
- KI-479：`doctor.py --guard-table` 會列出 Claude Code 的守門逾時或壞掉時會怎樣：守門自己 60 秒內回答，平台等 90 秒，兩種情況都會停下。
- KI-496：使用者在 A 對話同意推送，跑到 B 對話說收回時，B 馬上列出那筆同意和收回它的那一行指令。以前要多裝 `--lang-hook` 才有；預設安裝和升級後重跑 `hooks.py apply` 就會有，不多一個 hook，也不用寫 `language` 設定。專案還沒有 `director_work.json`、或在另開的工作樹裡說，也一樣有。每則訊息多花約 0.1～0.3 秒。不想要的專案在 `tools_not_used` 寫 `heard` 和原因。
- 自動測試直接拿 `BASE_SYNC.json` 寫的那一個基板提交來比對，不再看候選分支當時停在哪；基板發版後，標籤也要是同一個提交，不同就失敗。
- KI-456、KI-461、KI-481、KI-488～491 直接沿用基板，cld 不用另外改。

### 規則檔改動

- `adapters/claude/README.md`：R6 一節改寫（怎麼核准、怎麼關、哪些對話要等），新增「每一種提醒怎麼送到 Claude」和「退回上一版」。
- 還沒在真的 Claude Code 對話裡實測 6.0.0 的 hook；用的是 Claude Code 的輸入格式餵給裝好的指令。
- 基板的規則檔改動（和 `CHANGELOG-upstream.md` 6.0.0 段一樣）：
  - `PURPOSE.md` 初衷 9（KI-413）：總監和使用者一起把成品想出來，主動查別人怎麼做、提更好的做法和不同意見；以前的規則偏「照他說的做」，成品會被他說得出來的程度限制。
  - `docs/02_work_orders_gates.md`（KI-397）：同一串事手動做到第三次，總監判斷要不要做成固定做法；先查有沒有現成的。
  - `PURPOSE.md` 整份更新：初衷 11 條、核心 12 項。依據使用者 12-22 的決定：改不改由總監依他的需求滾動決定，不必每次等他改；縮小他的最終權力、開始花錢、放寬安全底線仍要他先同意。
  - 規則逐句重看（KI-414）：重複的只留一處，細節搬到用到時才讀的檔；`docs/03_communication.md`、`docs/09_memory.md` 等都有改寫，搬走的逐筆寫在 `tools/KEPT.json`。
  - `docs/02_work_orders_gates.md`：使用者的要求和做過的東西、檢查要說查了什麼、一個修正放進多個版本時的順序、只重跑失敗的和受影響的測試（KI-340～350、KI-368、KI-370）。
  - `docs/04_quota_efficiency.md`：壓縮太頻繁時怎麼調門檻；使用者說額度已刷新時怎麼記（KI-360）。
  - `docs/01_roles_authority.md`、`docs/12_chat_to_product.md`、`docs/12a_before_brief.md`：每一步先想更好的做法；一次問完，每題附為什麼問和建議（KI-468）。限制性規則怎麼寫只留在 `docs/02` 一處，內容沒變。
  - `docs/05_models_effort.md`：模型名稱更新為 Opus 5.6；批次換模型只動要換的那幾條。
  - `docs/06b_on_demand_procedures.md`：程式內的東西怎麼刪、背景工作與等待、使用者的同意怎麼記（KI-351、KI-356、KI-361、KI-364、KI-372）。
  - `docs/06b_on_demand_procedures.md`、`templates/WORK_ORDER.md`：說「沒有／找不到」要寫查了哪裡，影響刪除或重做的換一種方法再查一次（KI-377）。
  - `docs/07_quality_gates.md`：下載、上傳、匯出要看到檔案、大小合理才算完成（KI-378）。
  - `docs/08_safety_rules.md`：核准一次一件、一個對話、12 小時內，做完、取消或東西又改過就結束；程式內的物件也算刪除。
  - `docs/07_quality_gates.md`、`docs/06b_on_demand_procedures.md`、`docs/02_work_orders_gates.md`、`docs/04_quota_efficiency.md`、`docs/14_user_guide.md`：工具細節和檔案清單搬到 `tools/README.md`，一字不改，原處留一句和去處。
  - `docs/12_chat_to_product.md`、`docs/12a_before_brief.md`：核准規格的指令不用再指定對話紀錄檔（KI-352）。
  - `docs/13_bootstrap_details.md`、`docs/15_upgrading.md`：`REQUESTS.md`、過渡補丁怎麼移除、升級後同意要重新記一次。
  - `templates/AGENTS.md`：寫明修缺陷先寫假設再動手；整理規則時漏了這半句，補回來（KI-407）。
  - `tools/guard_rules.json`：G01、G02 改指向 `consent.py`；暫停時放行 `git add` 和 `git commit`（KI-364、KI-372）。

### 從 5.x 升級

- 先照基板 6.0.0 的「從 5.x 升級」做（`CHANGELOG-upstream.md` 的 6.0.0 段），再做下面這些。5.x 的舊設定、舊工單、舊指令照樣能用。
- 照安裝時印的每一行 `NEXT` 跑，最後一行是 `adapters/claude/hooks.py apply`。還沒跑前，舊設定的 hook 照樣能用。
- 要退回 5.1.0：照安裝時印的那一行 `~ BACK` 跑，再跑 `hooks.py check` 印的那一行。那一行弄丟了，在 6.0.0 規則包的資料夾跑 `python -I -X utf8 tools/install.py rollback --to <專案>/DIRECTOR/tools`，它不改東西，只把完整的 `~ BACK` 再印一次。
- 總監看一次專案的程式，把開關寫在哪些檔填進 `requests.switch_patterns`；真的沒有開關就填 `[]`。
- 已經核准的規格和關閉閘門的紀錄不用重做。`DIRECTOR/tools/local_checks/` 裡的 5.1.0 臨時檢查可以留著，不會重複提醒。

### 延後

- 基板延後的項目見 `CHANGELOG-upstream.md`；cld 自己沒有新的延後。
- 用程式自動開的對話（`claude -p`）裡，「好」不算使用者同意，因為紀錄看不出是真人打的字；桌面程式和終端機裡自己打的字都算。
- 規格還沒核准前，會寫檔或會跑專案程式的指令仍要等（`python -c`、`python -`、`mkdir`、`git add` 成品檔、開瀏覽器、PowerShell 的變數指定）。只讀的指令不用等。
- 沒接規格的別的對話，寫成品檔或開工作線時會停一次；使用者在那個對話裡說過要做就放行。
- 總監自己的小修，每次提交後重新計數。
- 退回 5.1.0 後，壓縮前的 hook 和兩個子代理檔會留著；舊版裡它們只會多印一段接續內容，不會擋任何事。
- 壓縮前的提醒和子代理檔只用 Claude Code 的輸入格式測過，還沒有在真的對話裡看過效果。
- Claude Code 2.1.295 以前的版本，檢查超過時限時平台會直接放行；請用較新的版本。

對齊初衷：使用者用自己的話就好，不用多做事；不誤擋；沒有查的不能說查過。

## 5.1.0+cld.6 — 2026-12-19

跟上基板 DIRECTOR-WORK 5.1.0（標籤 `v5.1.0`，commit `b60e9b9`）。MINOR：修實際專案用 5.0.1 時遇到的問題，沒有新的必填欄位。基板的改動見 `CHANGELOG-upstream.md` 的 5.1.0 段；這裡只寫 cld 自己的部分。

起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。這一版接著 5.0.1+cld.5。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 5.1.0 的檔案（KI-288～339） | 沿用 | 逐位元組相同，`base_sync_check --strict` 是 PASS |
| `tools/setup_project_settings.py` | 改寫 | 三方合併：基板 5.1.0 的改動都收進來，保留 Claude Code 自己的旗標；`--director-worktree` 搭配 `--director-no-edit` 時算有作用，不印 `NO_EFFECT` |

### 行為改變

- KI-286：使用者在對話裡打一句「關閉規格閘門」就關、「開啟規格閘門」就開，不用改設定。重新套用、升級、開新的 worktree 都保留。只認使用者本人打的整句話。
- KI-310：使用者看過初衷卡後說的同意（例如「照這樣做」）就算核准，不必一定要打「核准規格」。
- KI-311：規格還沒核准時，接在後面的唯讀過濾指令（例如 `| head`、`| sort`）不再被擋。
- KI-287：重新安裝會保留專案自己寫的 hook 和狀態列；要拿掉才用 `--remove-*` 旗標。
- KI-309：新 worktree 照抄主資料夾現在的 DW hook，專案拿掉的不會被裝回來。
- KI-284、KI-285：對話紀錄搬到別的磁碟、原位置留捷徑時，照樣找得到；原本那份紀錄不在了，已經核對過的核准仍然有效。
- KI-337：專案安裝的狀態列不再蓋掉使用者自己的狀態列，兩個都會顯示。
- KI-328：使用者在對話裡點名同意後，代理可以刪分支、推標籤；主分支和已發布的標籤仍然不能刪。
- 基板另外帶進來的：跨指令顯示密鑰會擋（KI-327）、對話紀錄資料夾是連結也讀得到（KI-329）、`selftest.py --quick`（KI-331）、`migrate_check.py` 升級前先列出要改的地方（KI-332）。
- 基板 5.1.0 帶進來的：使用者同意過的 `git push` 和移除工作樹由代理執行（KI-299），完成宣告、機密檢查、刪檔提醒的誤擋減少，裝了沒用到的工具會被列出來（KI-319）。

### 規則檔改動

- `docs/06b_on_demand_procedures.md`：補上等待中的項目怎麼寫、完成宣告只擋哪幾種句子、每週重置後的推算、過期計時和時間寫錯的提醒（KI-288、KI-289、KI-322～326）。
- `docs/15_upgrading.md`：升級步驟加上先跑 `migrate_check.py`，並寫明 `selftest.py` 在專案裡只驗安裝（KI-307、KI-331、KI-332）。
- `tools/guard_rules.json`：G01、G02 改成使用者在對話裡同意後由代理執行，強制推送仍然不行（KI-299、KI-328）；G45、G54 加上對話紀錄不能改寫；G50、G51、G57 補上漏掉的密鑰寫法，並拿掉誤擋的情況。

### 從 5.0.1 升級

- 先照 `CHANGELOG-upstream.md` 5.1.0 段的「遷移」做：沒有斜線的路徑範圍變大（只指根目錄就寫 `/src`、`/README.md`），`setup_project_settings.py` 的參數沒作用時結束碼是 1。
- 重跑一次 `adapters/claude/hooks.py apply` 和專案原本的 `setup_project_settings.py` 指令。專案自己的 hook、狀態列和權限設定會留著；`permissions.deny` 裡的 `git push *` 會自動拿掉，改由 hook 判斷。

### 延後

- 基板延後的項目見 `CHANGELOG-upstream.md`；cld 自己沒有新的延後。

對齊初衷：初衷 5（成品要真的對：沒有跑過的不能說跑過，裝了沒用的會被指出）；不誤擋；使用者不用多做事。

## 5.0.1+cld.5 — 2026-12-13

跟上基板 DIRECTOR-WORK 5.0.1（標籤 `v5.0.1`，commit `14483cb`）。PATCH：只修 bug，規則不變，舊檔案和舊設定照樣通過。5.0.0 在 GitHub 的自動測試（CI）上有測試失敗或跑到一半被切斷（本機全過），原因是 GitHub 測試機和本機的環境不同。基板的改動見 `CHANGELOG-upstream.md` 的 5.0.1 段；這裡只寫 cld 自己的部分。

起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。這一版接著 4.0.1+cld.4。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 5.0.1 的檔案（`tools/transcript_audit.py`、`tools/selftest.py`、`tools/REGRESSIONS.json`、`.github/workflows/selftest.yml`） | 沿用 | 逐位元組相同，`base_sync_check --strict` 是 PASS |
| 5.0.0 之後只改測試的基板提交（KI-279：`d7c0ef5`、`60bf7b9`、`392fbed`） | 沿用 | 已包含在 5.0.1 裡，`BASE_COMMIT` 改指 `14483cb` |

### 行為改變

- `selftest_claude.py`（KI-279）：Spec Gate 的變異測試把已安裝 hook 的兩種寫法（短檔名和長檔名）都換掉。GitHub Windows 測試機的暫存資料夾是短檔名 `RUNNER~1`，hook 指令裡卻是長檔名，原本換不到，變異測試因此失敗。
- 基板 5.0.1 帶進來的：盲審檢查在 Windows 短檔名下不再把包裡的讀取判成包外（KI-280）；CI 時限 Windows 120 分鐘、Linux 60 分鐘；共用測試在 UTC 時區和沒有 git 的步驟也成立（KI-279）。
- 版號、說明頁系列表、`VARIANT_SYNC.md`、`BASE_SYNC.json` 換成這一批：基板 `5.0.1`、本變體 `5.0.1+cld.5`。
- `adapters/claude/spec_gate_hook.py`（KI-283）：規則檢查用的 `false_block_probe` 先在暫存資料夾跑 `git init`；電腦上沒有 git 時這一步直接出錯，規則檢查就報 FAIL（GitHub 自動測試裡「拿掉 git」那一段就是這樣失敗的）。現在沒有 git 時跳過這一步，資料夾當一般資料夾測；擋下的規則本身沒有改。

### 從 5.0.0 升級

- 不用做任何事，換上這一版的檔案即可；設定和 hook 不用重新套用。

### 延後

- 沒有新的延後。

對齊初衷：初衷 5（成品要真的對：測試在 GitHub 自動測試和本機都要真的測到，不放寬比對）；不誤擋（短檔名不再讓檢查判錯）。

### 併入的 5.0.0+cld.5（沒有發版）

5.0.0+cld.5 在 GitHub 自動測試沒過，沒有發版；這一版接著 4.0.1+cld.4，5.0.0+cld.5 的內容併在這裡（序號不跳號，SPEC 1-8，KI-282）。

跟上基板 DIRECTOR-WORK 5.0.0（標籤 `v5.0.0`）。基板的改動見 `CHANGELOG-upstream.md` 的 5.0.0 段；這裡只寫 cld 自己的部分。下面分 C4S（第 3 階段）和 C4V（第 2 階段）兩段。

起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。這一版接著 4.0.1+cld.4，跟上基板 5.0.0（公開發版 commit `9ab58a9`，標籤 `v5.0.0`）。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 5.0.0 的檔案（`BASE_SYNC`） | 沿用 | 逐位元組相同，`base_sync_check --strict` 是 PASS |
| `hook_guard.py --hook pre-tool` 的提醒格式 | 改寫 | cld 的 `--danger-guard` 用 `--hook-format pretool-json`，提醒放進 `additionalContext`，Claude 才看得到（KI-262） |
| `guard_check.py` | 沿用 | 拿掉 cld 自己的一層，直接用基板那支（KI-263） |
| 派工單範本、`gate_check`／`prior_art_check`（KI-159、160、189） | 沿用 | cld 沒有自己的派工單範本，用基板的 |
| 喚醒後自動開回 session（A3） | 不做 | `CLD_WAKE_NO_REOPEN`：由人判斷要不要接手 |
| 寫 `.gitignore`（A4） | 不做 | cld 不改使用者的 `.gitignore` |

### 從 4.x 升級

- KI-279（發版後）：帶入只改測試的基板提交 `392fbed`：`tools/selftest.py` 的時間測試在 UTC 機器（GitHub CI）也成立；KI-113 測試在沒有公開基板提交 `a046408` 的變體不再跳過，改查手上有的 `80942a9` 的樹；兩個 KI-014 測試在 Linux 不再跳過（改跑同一情況的 POSIX 版）；CI 拿掉 git 的那一步裡，KI-113 與 KI-062 測試改為跳過。`BASE_COMMIT` 跟著改成 `392fbed`。
- 先照基板 5.0.0 的「從 4.x 升級」做（`CHANGELOG-upstream.md` 的 5.0.0 段），再做下面變體自己的步驟。
- 重跑一次 `hooks.py apply`（同樣的參數），再跑 `hooks.py check`：`--danger-guard` 那一筆改成基板 `hook_guard.py --hook pre-tool --hook-format pretool-json`（KI-262），`<D>/tools/guard_check.py` 換成基板那支（A10）。
- 比對擋下訊息原文的腳本：訊息開頭改成 `[規則代號]`（`CLD_SPEC_GATE`、`CLD_SPEC_APPROVE`、`CLD_SELF_WRITE`、`CLD_SESSION_DELETE`），改看代號。

### C4S S-cld（第 3 階段）

這一段是 5.0.0 第 3 階段（C4S）cld 線做的事：跟上基板 v410-b3w `71bd323`，拿掉 C4V 的暫時做法，把 cld 的四條擋下規則登記進規則表。工作單是 `v410/C4S_ORDER.md` 和 `v410/C4S2_ORDER.md`（C4S-2），細節和紅綠紀錄在 `v410/C4S_cld_REPORT.md`、`v410/C4S2_cld_REPORT.md`。

#### 跟上基板

- 依序帶進基板 v410-b3w `4376dd6`（`b28fd9b`）、`3adf6ab`（`aff656b`）、`f45b7e7`（KI-271、KI-272，`47f3917`）、`0431d6a`（KI-273，`042312e`）、`e791ab0`（KI-274，`e8551dc`）、`5ff915e`＋`71bd323`（KI-275，C4S-2）。每次 `base_sync_check --strict` 和 `--shared tools/hook_guard.py` 都是 PASS。
- 再跟上基板 v410-b3w `9073b4e`（C4 帳本 red/green：`known_issues_check.py` 認證據格寫的回歸測試名；`regress_all.py --ledger` 對 `red:N/A（理由）`＋`green:N/A（理由）` 的列不要求登記測試；REGRESSIONS.json 補 10 個 KI），四個工具檔逐位元組照抄。
- 再跟上基板 v410-b3w `92ff40e`（C4：`regress_all.py` 判斷測試有沒有被 main() 跑時，也讀 main() 呼叫的同一檔函式，`all_groups()` 裡的測試不再誤報 REG_NOT_IN_SUITE），兩個工具檔逐位元組照抄。
- 再跟上基板 v410-b3w `a9fb599`（C4 全套測試：`quota_report.py --help` 在非 UTF-8 主控台可用、`hook_guard.py` 決定 JSON 只在一處寫、R-05 文件檢查跟上 KI-162 字句），三個工具檔逐位元組照抄。
- `selftest_claude.py --only NAME[,NAME]`（KI-264，`5d75eb7`）：只跑指定的測試組；打錯名字、空清單是 exit 2，不會「0 組通過」。

#### 拿掉的暫時做法

- KI-161（`dc9ed9c`）：`post_tool_hook.py` 自己補記 `.claude/rules/**/*.md` 的 `claude_rule_edit` 拿掉。基板 C4B B9 起讀 `VARIANT.json` 的 `rule_files`，由基板記；兩套不能並存。規則表 `CLD_CLAUDE_RULES_LOGGED` 改指向基板的 `rule_change.rule_files`。
- KI-263：`<D>/adapters/claude/guard_check.py` 這一層拿掉，cld 直接用基板的 `guard_check.py`。
  - `settings` 項：`VARIANT.json` 新增 `settings_replaced`（`hooks.PostToolUse`、`hooks.PostToolUseFailure` 由 `post_tool_hook.py` 代替），基板讀它，不再把 G3 收合當成缺。
  - cld 的 hooks 檢查：`hooks.py apply` 在 `<D>/GUARDS.md` 寫一列「cld hooks（hooks.py check）」，只留一列；`guard_check.py all` 會跑它（`hooks.py check --guard-row`）。
  - `hooks.py apply --beginner`：有 `director_work.json` 時寫入 `danger_guard: true`（印 `CONFIG`），基板的 `settings` 項才知道要 danger guard。
  - 舊安裝留下的 `<D>/adapters/claude/guard_check.py`，`hooks.py apply` 標 `UNUSED`，不刪。
  - `setup_project_settings.py` 報告模式那行改成 `USER_LEVEL not installed`（拿掉冒號）：基板 `settings` 項跳過的字是 `USER_LEVEL`，有冒號的那行會被當成問題行。`--user-snippet` 模式的 `USER_LEVEL:` 兩行不在 `guard_check` 讀的報告裡，照舊。
- KI-273：`VARIANT.json` 新增 `config_keys`，列出 cld 工具會讀、但基板 `setup_check.py` 不認得的 `director_work.json` key。`setup` 項不再把它們當打錯；真的打錯的 key 照樣報。C4S-2（基板 KI-275）起基板認得 `guard_only`、`inject_scan`、`loop_config`、`loop_guard`、`resume_inject`、`resume_max_bytes`，也照 cld 讀的方式檢查型別，所以這 6 個從 `config_keys` 拿掉，剩 cld 自己才讀的 7 個：`danger_guard`、`director_no_edit`、`pause_hook`、`round_guard`、`rules_load_hook`、`stop_gate_hook`、`usage_line_hook`。

#### 行為改變

- 行為改變（KI-262）：`--danger-guard` 那一筆改成 `hook_guard.py --hook pre-tool --hook-format pretool-json`。提醒放進 `additionalContext`，Claude 看得到；擋下是 `permissionDecision: deny`。`spec_gate_hook.py` 的提醒改用 hook_guard 同一個「已提醒」紀錄資料夾（設定檔的 `stop_gate.state_dir`，預設 `.dw_state`），而且印出去之後才記。兩支 hook 不管誰先跑，同一個提醒都只到 Claude 一次（C4V 的已知限制解除）。
- 規則表：`CLD_SPEC_GATE`、`CLD_SPEC_APPROVE`、`CLD_SELF_WRITE`、`CLD_SESSION_DELETE` 四條擋下規則登記進 `adapters/claude/RULES_REGISTRY.json`。目的、為什麼只提醒不夠、合法出口和反例在 `spec_gate_hook.py` 的 `BLOCK_RULES`，基板 `rules_registry` 讀得到（C4B B1），沒有 `RULE_NO_PURPOSE`（C4V 的已知限制解除）。

#### 新增的測試（都登記在 `adapters/claude/REGRESSIONS.json`）

- `test_ki_262_cld_pretool_reminder_once`、`test_ki_263_cld_guard_check_modes`、`test_ki_273_cld_config_keys`、`test_ki_264_cld_selftest_only`；`test_guard_check` 改寫成沒有 cld 那一層的版本。

#### 已知限制

- `hooks.py apply --beginner` 但專案還沒有 `director_work.json`：沒地方寫 `danger_guard`，`hooks.py` 印 `NO_CONFIG`，基板 `settings` 項會列 `danger_guard (not wanted)`。補一份有 `danger_guard: true` 的設定檔就好。
- `spec_gate_hook.py` 對唯讀的子代理（Explore、Plan 等）提早放行，不走提醒；這類呼叫的 H-182 只經 danger guard 送到 Claude。

跟隨基板 5.0.0 改到的規則檔：docs/02、docs/04、docs/06b、docs/07、docs/10、docs/11、docs/12、docs/12a、docs/14、docs/15、`templates/AGENTS.md`、`guard_rules.json`。改了什麼見 `CHANGELOG-upstream.md` 的 5.0.0 段；變體自己的改動在上面各段。

對齊初衷：
1. 幫到誰：使用 cld 的人和總監。`guard_check` 在三種安裝模式都看得懂 cld 的安裝，提醒真的送到 Claude，擋下規則有目的可查。
2. 不誤擋：這一版沒有新增擋下；四條既有擋下規則只是登記，反例照舊由 `rules_purpose_check.py` 跑過。
3. 規則不過度工具化：拿掉兩個 cld 自己補的暫時層，改用基板的做法，不另加使用者操作。
4. 成品要真的對：每一項都有測試和紅綠紀錄（`v410/C4S_cld_REDGREEN_*`），3.11 和 3.9 都跑過。

### C4V V-cld（第 2 階段）

這一段是 5.0.0 第 2 階段（C4V）cld 線做的事。基板在 v410-b3w `4144630` 已改好的部分，這裡接到 Claude Code 上。待辦是 `C3W_PHASE2_TODO.md` 的 A1～A10、CLD1～CLD4，加上總表 KI-138、159、160、161、178、189、190 的 cld 對應。

#### 跟上基板

- 帶進基板 v410-b3w `4144630`（commit `69b039a`）。`base_sync_check --strict` 是 PASS。

#### 新增

- `adapters/claude/VARIANT.json`（A1、A2、A5、A7），`hooks.py apply` 把它複製到 `<D>/adapters/claude/`。內容有四項：
  - `hooks`：三支 cld hook。`doctor.py` 照這份清單查，沒裝好就印 `NOT_ENFORCED` 和修法。
  - `block_rule_modules`：`spec_gate_hook.py`。它的四條擋下規則 `CLD_SPEC_GATE`、`CLD_SPEC_APPROVE`、`CLD_SELF_WRITE`、`CLD_SESSION_DELETE`（細化 G54），每條都寫了目的、三個反例和合法出口，基板 `rules_purpose_check.py` 查出來沒有問題。
  - `history_writers`：`approval_hook.py`。
  - `rule_files`：`CLAUDE.md`、`CLAUDE.local.md`、`.claude/CLAUDE.md`、`.claude/rules/**/*.md`、`~/.claude/CLAUDE.md`。
- `adapters/claude/RULES_REGISTRY.json`（A9）：cld 自己的規則列，編號都用 `CLD_` 開頭（KI-192）。判斷型的列都有 `verify`。`rules_registry.py check --repo .` 是 PASS。
- `adapters/claude/README.md` 新增一節「5.0.0 C4V：基板 5.0.0 的新接點在 Claude Code 上怎麼接」，寫 VARIANT.json、提醒、子代理交件、規則檔記錄、喚醒、核准紀錄，還有哪些項目不需要 cld 另做、為什麼。
- `selftest_claude.py` 新增 7 個測試，都登記在 `adapters/claude/REGRESSIONS.json`：`test_c4v_cld1_encoded_from_base`、`test_c4v_variant_json`、`test_c4v_cld3_chat_approval_kept`、`test_c4v_a8_post_tool_hints`、`test_ki_178_cld_reminders_reach_claude`、`test_ki_161_cld_claude_rules_logged`、`test_ki_138_cld_reply_only_readme`。

#### 行為改變

- 行為改變（A10、CLD4）：`<D>/tools/guard_check.py` 改用基板的那支。cld 只在 `<D>/adapters/claude/guard_check.py` 留一層：先跑基板的，再加 `hooks` 一項，並換掉 `settings` 一項的判讀（commit `3c23793`）。
- 行為改變（CLD1、KI-241）：閘門讀 PowerShell `-EncodedCommand`、`-e`、`-ec` 的內容時，改用基板的 `guard.encoded_commands`，cld 自己那份 `ENCODED` 刪掉（commit `de93e5f`）。
- 行為改變（A8、KI-178）：`spec_gate_hook.py` 放行一個呼叫時，會把基板 `rule_hints` 的 PreToolUse 提醒（H-178S、H-182、H-181、H-185）放進 `additionalContext`，Claude 看得到；工具照常執行。被擋下的呼叫不附提醒。KI-018 降級核對的說明以前印成純文字，Claude 看不到，現在也改走這條路。
- 行為改變（A8）：`post_tool_hook.py` 把基板 audit_log 印的 HINT 行（例如 H-178M）轉成 `additionalContext`；以前這些是純文字，Claude 看不到。沒有 `--audit` 時，它自己問 `rule_hints`。
- 行為改變（KI-161）：寫入 `.claude/rules/**/*.md` 的呼叫，現在也會在 audit log 記一行 `kind=rule_change`，只記檔名和雜湊。基板已經記過的檔（例如 `CLAUDE.md`）不會記第二次。
- 行為改變（A6、CLD3、KI-185）：對話裡核准規格、經閘門核對過以後，會透過基板的 `spec_gate.keep_approval` 在 `.dw_state/approvals.json` 留一筆，`items` 是 `BRIEF.md@rev<n>`，核准只存這一份。寫核准紀錄後會呼叫 `spec_gate.record_hashes`（A5、CLD2）。

#### 不另做的項目（理由寫在 `adapters/claude/README.md`）

- KI-159、160、189：在基板的派工單範本、`docs/06b` 和 `gate_check`／`prior_art_check` 裡。cld 沒有自己的派工單範本，也沒有自己的派工檢查。基板這幾項的測試在 cld 樹裡跑，3.11 和 3.9 都全綠（`C4V_cld_BASE_KI_7_in_cld_tree.log`）。
- KI-190：基板的 `quota_report.py` 預設就是讀 Claude Code 的對話紀錄。
- A3：cld 不替使用者填 `wake_os.open`（`CLD_WAKE_NO_REOPEN`）。
- A4：cld 不寫 `.gitignore`。

#### 已知限制

- 裝了 `--danger-guard` 時，基板的 `hook_guard.py --hook pre-tool` 印的提醒是純文字，Claude 看不到。兩支 hook 同時跑，同一輪的 H-178S 可能被它先用掉。已列進 `C4V_BASE_ASKS`。（C4S 已解除，見上面）
- cld 的四條擋下規則還沒登記成 `RULES_REGISTRY` 的列：這一版基板的 `rules_registry.purpose_ids` 只讀 `tools/` 的模組，不讀 `VARIANT.json` 的 `block_rule_modules`。已列進 `C4V_BASE_ASKS`。（C4S 已解除，見上面）

對齊初衷：
1. 幫到誰：使用 cld 的人和總監。基板 5.0.0 的提醒、核准紀錄和規則檔紀錄，在 Claude Code 上真的會送到 Claude，或真的會記下來；不是只有基板有，Claude Code 上卻失效。
2. 不誤擋：這一版新增的都是提醒和紀錄，沒有新增任何擋下。四條既有的擋下規則補上了目的、反例和合法出口。
3. 規則不過度工具化：KI-138 是判斷型規則，cld 只寫說明、不另外擋。A3 的喚醒不自動開回 session，由人判斷要不要接手。
4. 成品要真的對：每一項都有紅綠紀錄（`v410/C4V_cld_REDGREEN_*`），3.11 和 3.9 都跑過。

### 延後

- 沒有（已知問題總表沒有未結的列）。

### 經決定延後或不做（總表已關閉）

5.0.0 發版時，已知問題總表 278 列中 271 列已完成並附修前失敗、修後通過的證據；下面 7 列依決定表延後或不做，在總表裡已關閉：

- KI-027（P0，延到下一版）：cdx 在真實 Codex Desktop 上的實測還沒做（hook 自動信任、真實對話、Stop hook 路徑、hook 逾時加長後要不要重新信任、workspace-write 沙箱會不會擋寫設定）。目前只用合成輸入驗過。
- KI-149、KI-150、KI-151（P2，延到下一版）：一個使用中的專案同步 4.0.x 的剩餘工作：一份提案和 BRIEF 定稿、容器登入與小工單實測、一條被引用規則的出處補寫和它的回歸測試。
- KI-278（P2，延到 5.0.x）：實跑發現三處說明不足：`stop_gate wake --write` 會直接建立作業系統排程，指令旁沒寫明；手動刪掉 `.dw_state/wake_os.json` 後要重跑才恢復狀態；cld 的 brief 沒經過 spec_gate 時顯示 UNVERIFIED，但沒寫下一步。三項都不影響安全。
- KI-131、KI-144（P2，不做）：`trace_report --impact` 和 OTel gen_ai 欄位，評估後決定不做。

## 4.0.1+cld.4 — 2026-12-05

起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。這一版接著 4.0.0+cld.3，合三件事：跟上基板 4.0.1（PATCH，公開發版 commit `6ed4b2d`，標籤 `v4.0.1`）；GitHub 自動測試的修正（4.0.0+cld.3 的兩個自動測試流程在 GitHub 的 Windows 測試機上失敗，本機全過）；工單 WO_CLD4_NO_MANUAL_STEPS（PO：不要讓使用者多做事）：安裝和核准不再叫使用者開終端機、打指令或手動貼。原本暫用的 `4.0.0+cld.4` 沒有發過，直接用這個版號。

### 跟上基板 4.0.1（CI runner 修正）

- 基板 4.0.1 的 `tools/selftest.py`、`tools/container/run_worker.sh`、`tools/container/worker_clone.sh` 逐位元組帶進來（修了什麼見 `CHANGELOG-upstream.md` 的 4.0.1 一節：Git Bash 暫存資料夾改用 `cygpath -m "$TEMP"`、container 測試用 `os.path.samefile` 比資料夾、B8g 突變測試只在 PATH 找程式、dns_allow 要 UDP 和 TCP 都綁得到）。CI 修正還沒發版時暫時加的這三個覆寫拿掉，現在和基板相同。
- `BASE_VERSION` 改成 4.0.1，`VARIANT_SYNC.md` 的 `BASE_COMMIT` 改成 `6ed4b2d`，`CHANGELOG-upstream.md` 換成基板 4.0.1 的；`README.md`、`CHANGELOG.md`、`VERSION` 三個覆寫照基板 4.0.1 重審（基板只改了版號、系列表和 CHANGELOG），`base_sha256` 換新。
- adapter 測試 P1-6（設定把 hook 全關掉要判失敗）的 2 項（`project disableAllHooks is a FAIL`、`local disableAllHooks is a FAIL`）：`selftest_claude.py` 拿測試的暫存資料夾原字串去比 `DISABLED    <repo>`，runner 的 TEMP 是 8.3 短路徑（`RUNNER~1`），`hooks.py` 印的是解析過的長路徑，所以對不上。改成和 `repo.resolve()` 比（`hooks.py` 印的就是這種寫法）。`hooks.py` 本身沒錯，沒改。
- 根目錄 README 系列表改成目前版號：基板 `4.0.1`、cld `4.0.1+cld.4`、dsh `4.0.1+ds.10`、cdx `4.0.1+cdx.16`、agy `4.0.1+agy.9`。

### 新增

- P1 `adapters/claude/guard_check.py`：BOOTSTRAP 第 11 步的 `DIRECTOR/tools/guard_check.py`，由 `hooks.py apply` 放進 `<D>/tools/`（受信任的安裝步驟，和 `install.py` 一樣），repo 和模式記在 `<D>/adapters/claude/guard_check.json`。以前閘門擋 Claude 寫 `DIRECTOR/tools`，這一步只能叫使用者自己放，沒放就建不完。閘門對 `DIRECTOR/tools` 的保護沒有放寬。檢查項目：`hooks`（`hooks.py check`）、`settings`（設定的報告模式）、`ignored`（`git check-ignore`）、`setup`（`setup_check.py`）、`rounds`（每個有 RESUME_STATE 的 worktree 跑 `round_check.py --dir`）；`all` 另跑 `GUARDS.md` 的 `` `run: 指令` ``。每項印 `OK`／`MISSING` 和重建方法，最後一行 `GUARD_CHECK: PASS|FAIL`。`guard_check.py`（`fixed`）唯讀，規格通過前就能跑；`all` 要等規格。專案自己寫的 `guard_check.py`（沒有 `# dw-cld-guard-check` 標記）不換掉，印 `KEPT`。`hooks.py check` 缺這個檔是 `NO_GUARD_CHECK`、舊版是 `STALE_GUARD_CHECK`，都 FAIL。
- 第 3 項 `adapters/claude/approval_hook.py`：使用者在對話裡打「核准規格」就核准規格，不用開終端機或打 `!` 指令。UserPromptSubmit 時寫一筆待確認紀錄；規格閘門在下一個要等規格的動作，到對話紀錄（`<CLAUDE_CONFIG_DIR 或 ~/.claude>/projects/`）找使用者打的那一行（`origin.kind: human`、文字相同、時間差 180 秒內、沒被用過），對上了才寫快照。代理寫的假紀錄、工具輸出、別的 session 傳來的訊息、排程工作、代理自己的回覆都不算。從 shell 跑 `approval_hook.py`、寫對話紀錄資料夾一律擋。做法和限制見 `adapters/claude/README.md` R6 一節和已知繞過第 14～16 點。
- P2 `setup_project_settings.py --user-snippet --apply`：使用者在對話裡同意後，由代理合併進使用者層設定檔（`$CLAUDE_CONFIG_DIR/settings.json`，沒設就是 `~/.claude/settings.json`）。寫前備份 `settings.json.cldw-<時間>.bak`（新建檔、fsync、讀回比對）；只換掉同一支 DW 工具的項目，使用者自己的 hook 和其他設定不動；別人的 statusLine 不換；寫完讀回核對，印 `CLD_USER_SNIPPET: APPLIED backup=<路徑>`。失敗印 `CLD_USER_SNIPPET: FAILED` 和原因，原檔不動，exit 1，不叫使用者手動貼。
- `selftest_claude.py` 新增 `test_chat_approval`、`test_guard_check`、`test_user_snippet_apply`，全部用暫時的 `CLAUDE_CONFIG_DIR`，不碰真的 `~/.claude`。代理寫假紀錄、工具輸出裡有「核准規格」、別的 session、排程、沒有 origin、一小時前的訊息、同一句拿去核准下一版，都要被拒；mutation 拿掉 human 檢查、工具結果檢查、對話紀錄核對、時間檢查，各自會被抓到。

### 行為改變

- 規格只認對話裡的核准：只有快照、沒有核對過的紀錄（例如自己跑了 `spec_gate.py approve`），閘門不放行（`NO_CHAT_APPROVAL`）。擋下的訊息改成請使用者在對話裡打「核准規格」。
- `hooks.py apply` 多寫 UserPromptSubmit 的 `approval_hook.py` 項目，並放 `guard_check.py`；`hooks.py check` 會查這兩項。
- `GATE_RULES.json`：`guard_check.py` 不帶參數或帶 `fixed` 在規格通過前放行。
- 根目錄 README 開始提示詞第 3 點從「不要自己做」改成「我說好再由你做」：使用者同意的事由代理自己做，不叫使用者開終端機。「核准規格」怎麼打，由閘門擋下時的訊息請使用者打（README 小白鏈只剩 1,032 B，比基板要求的 1,024 B 多不了一行）。第 7.5、8、9 步規格通過後代理自己跑，寫在 `adapters/claude/README.md`。

### 遷移

- 從 4.0.0+cld.3 升上來：基板 4.0.1 不用做任何事（見 `CHANGELOG-upstream.md` 的 4.0.1「遷移」）；cld 的步驟照下面。
- 重跑一次 `hooks.py apply`（同樣的參數），再跑 `hooks.py check`：會放好 `DIRECTOR/tools/guard_check.py`、裝上 UserPromptSubmit 的 `approval_hook.py`。
- 已經核准過的規格：升級後閘門會擋（`NO_CHAT_APPROVAL`），請使用者在對話裡打一次「核准規格」就補上紀錄，不用改卡。
- 以前使用者自己放的 `DIRECTOR/tools/guard_check.py` 會留著（`KEPT`）；要換成這一版的，先把它改名再跑 `hooks.py apply`。

### 跟上游的紀錄（基板 4.0.0）

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| BOOTSTRAP 第 11 步 `guard_check.py`（docs/13：沒有通用版） | 改寫 | 基板文件不改；cld 提供一份，由 `hooks.py apply` 放到基板說的位置，基板的 gate 讀取路徑不變 |
| `spec_gate.py approve`（docs/12、12a、templates/BRIEF.md 叫代理跑） | 改寫 | 基板檔不改；cld 的閘門本來就擋 Claude 從 shell 跑它，現在改成使用者在對話裡打「核准規格」，閘門核對後由它自己寫同一份快照 |
| 基板 docs 其他「手動」字句 | 不做 | 都是基板檔（`BASE_SYNC`），cld 不改；cld 的做法寫在 README 和 `adapters/claude/README.md` |

對齊初衷：
1. 幫到誰：PO 和使用 cld 的人。裝完不用再自己放檔、開終端機或貼設定；核准規格只要在對話裡打一句。依據：WO_CLD4_NO_MANUAL_STEPS、PO 2026-12-05 原話。
2. Desktop：UserPromptSubmit 和對話紀錄的 `origin` 欄位是在 claude-desktop 2.1.309～2.1.334 的紀錄看到的；沒有這個欄位的版本一律對不上，不會誤放。
3. 服務的初衷：核准仍然只能由使用者本人表態，靠工具核對，不靠代理自律。
4. 成品要真的對（初衷 5）：測試在 GitHub CI 和本機都要真的測到，不放寬比對。

## 4.0.0+cld.3 — 2026-12-05

起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。這一版接著 4.0.0+cld.2，基板一樣是 4.0.0（凍結 commit 05401d3，2026-12-05 再合重新凍結的 8fc76ba：B8e～B8g，之後再合 564826f：B9a～B9c，再合 8505dd2：B9d，再合 80942a9：B9e），基板檔一個都沒改，只加 Claude Code 的接法。版號用 `+cld.N` 寫法（基板 4.0.0 B8a）。

### 獨立審查的修正（版號不變）

- P1-1 小白模式也擋危險指令：`hooks.py apply --beginner` 自己加 `--danger-guard`（D01～D06），`hooks.py check` 在小白模式缺這一筆就 FAIL。安裝第 3 行（一般模式）也加上 `--danger-guard`。以前小白模式核准規格後，`git push --force`、`git reset --hard` 沒有東西擋。
- P1-2 總監能寫自己的狀態檔：`--director-no-edit` 不再寫 `permissions.deny` 的 `Edit`、`Write`、`NotebookEdit`。官方（https://code.claude.com/docs/en/permissions ）：deny 最先查，只寫工具名的 deny 把工具整個拿掉，allow 不能開例外，所以總監連 `DIRECTOR/RESUME_STATE.md` 都寫不了。現在只靠 `hook_guard.py --hook pre-tool`（DW6），並把 `**/DIRECTOR/**` 寫進設定檔的 `runtime.roles.director_may_write`；這個旗標因此要給 `--config`。試跑多兩項：總監寫 `DIRECTOR/RESUME_STATE.md` 放行、寫產品碼擋下。
- P2-1 根目錄 `README.md` 系列表改成目前版號（基板 `4.0.0`、cld `4.0.0+cld.3`、dsh `4.0.0+ds.9`、cdx `4.0.0+cdx.14`、agy `4.0.0+agy.8`），位元組數不變。
- P2-2 `setup_project_settings.py` 寫的 PreToolUse 項目（`--danger-guard`、`--usage-line`、`--pause-hook`）都加 `"onFailure": "block"`，`hooks.py check` 會查；Stop 不加（官方：對 Stop 沒作用，https://code.claude.com/docs/en/hooks ）。所以 `hook_json.py` 在 PreToolUse 遇到工具檔不存在（exit 1）時會擋。
- P2-4 小白模式的安裝時機三處寫成同一句（根 README、`adapters/claude/README.md`、`BASE_SYNC.json`）：在快速路徑第 2、3 點之間跑第 1、2、4 行。
- P2-5 根目錄新增 `VARIANT_SYNC.md`，`base_sync_check.py --sync --latest ../dw-base --strict` 不再是 INVALID。
- P2-6 轉接層檔頭的版號從 `3.0.0-cld.1` 改成 `4.0.0+cld.3`（`hooks.py`、`spec_gate_hook.py`、`post_tool_hook.py`、`adapters/claude/base_sync_check.py`、CI 檔）。
- 已知缺口（基板的事，cld 沒改基板同步的檔案）：基板 4.0.0 `pause_ctl.py` 的停止有一行指令能繞過，等基板修。再合 564826f 後已由基板 B9a 修好（暫停時一行裡每一段都要是 `pause_ctl.py status|procs|stop` 才放行），cld 沒另外改。

### 新增

- `adapters/claude/hook_json.py`（cld 裁定 4）：把基板工具在 hook 模式的答案改寫成 Claude Code 要的 JSON，自己不做判斷。擋下（基板 exit 2）：Stop 變成 `{"decision": "block", "reason": ...}`，PreToolUse 變成 `hookSpecificOutput.permissionDecision: "deny"` 加理由；兩種都是 exit 0。提醒（exit 0 有文字）：Stop 變成 `systemMessage`（給使用者看，不會把停下來的動作改成擋），PreToolUse 變成 `hookSpecificOutput.additionalContext`（Claude 看得到，工具照跑）。放行就不印東西。其他結束碼和工具找不到時照原樣傳回（PreToolUse 項目有 `onFailure: block`，所以會擋，見上面 P2-2）。出處：https://code.claude.com/docs/en/hooks 。
- `tools/setup_project_settings.py` 新旗標 `--round-guard [PATH ...]`（cld 裁定 3，R-05）：把基板 `round_check.py --hook stop` 接到 Stop（經過 `hook_json.py`，排在 `lang_check`、`stop_gate` 後面）。修圖輪數超過、又沒有根因研究時擋停；判斷全在基板的 `round_check.py`。PATH 會變成 `--across`；不給 PATH 時讀設定檔的 `round_guard`（`true` 或路徑清單）。規矩和其他旗標一樣：只寫專案層級、重跑不重複加、拿掉旗標再 `--apply` 就還原。
- `selftest_claude.py` 新增 `test_cld_json`、`test_round_guard`：擋下和放行兩種都測（Stop 和 PreToolUse），還有提醒、重跑、舊設定遷移，以及 mutation（拿掉擋下、改成放行、提醒變成擋、PASS 行沒濾掉、接線沒經過 `hook_json.py`）。
- `selftest_claude.py` 新增 `test_hook_fail_expected`（cld 裁定 6）：試跑失敗時 HOOK_FAIL 那行的「expected」要寫出每項該得的答案；mutation 把舊的「expected 0」放回去會被抓到。

### 行為改變

- `--stop-gate`、`--usage-line` 的 hook 命令改成經過 `hook_json.py`。擋下時 Claude Code 收到的是 JSON 而不是 exit 2；提醒會被看到。判斷和文字都沒變。
- 設定時的試跑結果，JSON 的擋下記成 `2(json)`、JSON 的放行或提醒記成 `0(json)`。
- 修正（cld 裁定 6）：試跑失敗的 HOOK_FAIL 行，「expected」後面改成照實際判斷列出每項該得的答案（例如 `round_allow=0 round_block=2(json) round_again=0(json)`），不再一律寫「expected 0」；有一般 hook_guard 時照舊先列 `allow=0 block=N`。判斷本身沒變。
- 修正：`setup_project_settings.py`（變體覆寫）的 `guard_entries`、`guard_hook`、`hook_command` 回到基板的意思（所有跑 `hook_guard.py` 的項目，含 `--hook pre-tool`）。cld.2 把 pre-tool 項目濾掉，基板 4.0.0 的 `doctor.py` 因此看不到它（基板測試 `test_doctor_pre_tool_400` 在 cld 失敗 3 項）。cld 自己只要一般 hook_guard 的地方改用新的 `classic_guard_entries`，行為不變。
- `README.md`（變體覆寫）縮短 382 B（LF 計）：細節（一般模式第幾步、`CLAUDE_HOOKS: PASS`、覆寫理由的位置）只留在 `adapters/claude/README.md`。小白鏈（算進 AGENTS.md 匯入）因此留下 1,034 B，過基板 4.0.0 B8d「至少留 1,024 B」的測試；上限和測試都沒改。
- 再合基板 8fc76ba 後，基板的版號規則行（`X.Y.Z+<標籤>.N`，多「舊 `-` 版號仍有效」）讓小白鏈只剩 1,008 B。`README.md` 的「安裝」順序改寫成「快速路徑第 2、3 點之間」（意思不變，`adapters/claude/README.md` 同一句一起改），再省 4 B 標點；小白鏈剩 1,038 B。

### 遷移

- 審查修正：重跑一次 `hooks.py apply`（一般模式第 3 行現在帶 `--danger-guard`；小白模式照舊 `--beginner`），再跑 `hooks.py check`。總監的 worktree 用 `--director-no-edit` 時要給 `--config`：舊的 `Edit`、`Write`、`NotebookEdit` deny 會先備份再拿掉，設定檔補上 `**/DIRECTOR/**`。
- `--director-no-edit` 現在一定要給 `--config`，會改寫 `director_work.json`（先備份）。真實 Claude Code session 裡 PreToolUse 的 `onFailure: block` 會不會擋、settings 的 `env`（`DW_SESSION_ROLE`）會不會傳進 hook，仍是 NOT_VERIFIED（沒有實測）。
- 再合基板 564826f（B9a～B9c）：cld 這邊不用另外做；基板的遷移照 `CHANGELOG-upstream.md` 做。
- 再合基板 8505dd2（B9d：`worker_clone.sh import`、`run_worker.sh` 的暫存與錯誤訊息）：cld 這邊不用另外做。
- 再合基板 80942a9（B9e：git 失敗不再被當答案、`pause_ctl stop` 不用可能被重用的 PID）：cld 這邊不用另外做。cld 覆寫的 `setup_project_settings.py` 已帶入 B9e 的三處修正，`check-ignore` 失敗時會印 `GIT_ERROR` 並 exit 1。
- 先跑 `hooks.py apply` 一次，把 `hook_json.py` 部署到 `<D>/adapters/claude/`。沒有這個檔時，用到 `--stop-gate`／`--usage-line`／`--round-guard` 的設定會停下來並說明原因。
- cld.2 裝的 Stop／PreToolUse 項目會被判成 MISSING，重跑 `--apply` 就換成新的命令（舊的會先備份）。
- 要用 `--round-guard`，就在 `hooks.py apply` 的 `--` 後面加上這個旗標，再跑 `hooks.py check`。

### 跟上游的紀錄（基板 4.0.0）

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| `round_check.py --hook stop`（R-05） | 沿用 | Stop 照接（`--round-guard`），判斷不在 cld 另寫一份 |
| `round_check.py --hook-format json`、`_runtime.py` 的 `hook_block` JSON 形式 | 不做 | 統一改由 `hook_json.py` 包裝：提醒也看得到，PreToolUse 也用官方的 `permissionDecision` |
| `stop_gate.py`、`usage_line.py` 的 `--hook` 模式 | 沿用 | 程式不改，只把輸出包成 JSON |
| 基板 B8e～B8g（重新凍結 8fc76ba） | 沿用 | 基板檔逐位元組相同；README 版號規則跟著改成 `X.Y.Z+<標籤>.N`，`CHANGELOG-upstream.md` 換成新基板的原文 |
| 基板 B9a～B9c（重新凍結 564826f） | 沿用 | 基板檔逐位元組相同；cld 覆寫的四個檔都不是 B9 改的檔；README 只把凍結 SHA 改成 `564826f`（系列表版號本來就相同，cld 列照舊不加「R6 有 hook 擋」，必讀量不變），`CHANGELOG-upstream.md` 換成新基板的原文 |
| 基板 B9d（重新凍結 8505dd2） | 沿用 | 只改 `worker_clone.sh`、`run_worker.sh`、`selftest.py` 和 CHANGELOG，cld 都沒覆寫這些程式，逐位元組和基板相同；README 只把凍結 SHA 改成 `8505dd2`（同長度，必讀量不變），`CHANGELOG-upstream.md` 換成新基板的原文 |
| 基板 B9e（重新凍結 80942a9） | 沿用 | 14 處 git 失敗不再被當答案、`pause_ctl stop` 不用可能被重用的 PID；cld 覆寫的 `setup_project_settings.py` 三處修正（`git_said`、`rev-parse` 失敗就停、`check-ignore` 的 `GIT_ERROR`）自動合入，改動和基板相同；其他檔逐位元組和基板相同；README 只把凍結 SHA 改成 `80942a9`（同長度，必讀量不變），`CHANGELOG-upstream.md` 換成新基板的原文 |

對齊初衷：
1. 幫到誰：用 Claude Code 的總監和 PO。擋下時 Claude 會看到明確的理由；提醒不再只寫在 Claude 看不到的地方；修圖輪數超過又沒研究時，由工具擋停，不靠 AI 記得（R-05）。依據：cld 裁定 3、4，SPEC_VARIANTS_400 §1 第 3 點。
2. Desktop：hook 寫在專案的 `.claude/settings.local.json`，桌面版和命令列版讀同一份。JSON 的格式照官方文件，但沒有在 Desktop 實測，寫在 `adapters/claude/README.md` 的 NOT_VERIFIED。
3. 服務的初衷：硬線靠工具，不靠文字；只加一層格式轉換，基板的判斷只有一份。

## 4.0.0+cld.2 — 2026-12-05

起點＝DW 2.6.0 原封（見下面 3.0.0-cld.1）。這一版把變體對齊到基板 4.0.0（分支 v4-base，最後凍結 commit 05401d3），基板檔逐位元組照抄，只加 Claude Code 的接線。版號接續 3.0.0-cld.1，不歸 1；改用基板 4.0.0 B8a 的 `+cld.N` 寫法（`-cld.2` 沒有發過）。

這一版的旗標是：`--stop-gate`、`--danger-guard`、`--usage-line`、`--pause-hook`、`--rules-load-log`、`--director-no-edit`、`--user-snippet`。commit 3b77b85 的標題寫成 `--status-line`、又漏了 `--pause-hook`，以這裡為準（歷史不改）。

### 新增

- `tools/setup_project_settings.py`（登記成轉接覆寫）新旗標，把基板 4.0.0 的 `--hook` 模式接到 Claude Code：`--stop-gate`（Stop：`stop_gate.py --hook stop`，N2／N13／N16／N17，排在 `lang_check` 後面）、`--danger-guard`（PreToolUse `*`：`hook_guard.py --hook pre-tool`，N7 D01～D06＋DW6）、`--usage-line`（PreToolUse `*`：`usage_line.py --hook pre-tool`，statusLine：`usage_line.py record`，N3、R-13）、`--pause-hook FLAG`（N1，總監的 worktree 不裝）、`--rules-load-log`（InstructionsLoaded：`doctor.py --rules-load-record`，N11）、`--director-no-edit`（總監 worktree：deny `Edit`／`Write`／`NotebookEdit`＋`DW_SESSION_ROLE=director`＋`--danger-guard`，DW6）、`--user-snippet`（只印使用者層級的項目，不寫）。全部只寫專案層級；每個旗標寫完用放行和擋下兩種樣本試跑。
- `adapters/claude/README.md`「4.0.0」節：SPEC_VARIANTS §1 第 3 點每一項怎麼接，官方文件查到的事實（附網址）和 NOT_VERIFIED。
- `selftest_claude.py` 的 `test_cld_wiring`：設定結構、只寫專案層級、重跑不重複、拿掉旗標還原、每條擋下規則的 mutation。

### 行為改變

- 這些旗標都是要用才加；不加時 `setup_project_settings.py` 的行為和基板一樣。
- 加了旗標之後，拿掉旗標再 `--apply` 會把它寫過的項目拿掉（先備份）。

### 遷移

- 照基板 4.0.0 CHANGELOG 的「遷移」做；要用新 hook 的話，把 `hooks.py apply` 的 `--` 後面改成 `adapters/claude/README.md`「4.0.0」節那一行，再跑 `hooks.py check`。

### 延後

- `--round-guard`（R-05）：這一版還沒接，gate 時跑 `round_check.py --across`。已在 4.0.0+cld.3 接上（基板 4.0.0 的 `round_check.py --hook stop`）。

### 跟上游的紀錄（基板 4.0.0）

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| `lang_check.py --hook stop／prompt`（P-LANG、DW1） | 沿用 | Stop、UserPromptSubmit 照接（`--lang-hook`） |
| `stop_gate.py --hook stop`（N2、N13、N16、N17） | 沿用 | Stop 照接（`--stop-gate`），排在 lang_check 後面 |
| `hook_guard.py --hook pre-tool`（N7、DW6，B7） | 沿用 | PreToolUse `*` 照接（`--danger-guard`、`--director-no-edit`） |
| `usage_line.py`（N3）、`reset_time.py`（R-13） | 沿用 | 用量來源是 statusLine 寫的檔（`--usage-line`） |
| `pause_ctl.py hook pre-tool`（N1） | 沿用 | PreToolUse `*` 照接（`--pause-hook`） |
| `doctor.py --rules-load-record／--rules-load`（N11） | 沿用 | InstructionsLoaded 照接（`--rules-load-log`） |
| `round_check.py --across`（R-05） | 沿用 | gate 時跑；`--round-guard` 在 4.0.0+cld.3 接上 |
| `templates/CLAUDE_PROJECT_SECTION.md` 的 `@AGENTS.md`（N10） | 沿用 | 不覆寫，和基板一樣 |
| `memory_size_check.py` 算 `@` 匯入（N10） | 沿用 | 必讀量照它量 |
| `resume_inject.py` 的 `LANG:` 行、`dispatch_check.py` 的 `LANG_MISSING` | 沿用 | 新 session 和子代理拿到語言的方法 |
| `dwlock.py`、`run_groups.py --parallel`（N18） | 沿用 | 只有 PERF 排隊 |
| `tools/setup_project_settings.py` | 沿用＋改寫 | 登記成轉接覆寫：加上面這些 Claude Code 旗標；基板旗標的行為不變 |

對齊初衷：
1. 幫到誰：用 Claude Code 的總監和 PO。基板 4.0.0 的規則（回覆語言、沒理由不准停、喚醒鏈、用量停止線、危險指令、總監不改檔、規則載入紀錄）在 Claude Code 上由 hook 即時擋，不靠 AI 記得。依據：SPEC_VARIANTS_400 §1 第 3 點、SPEC_CLD_DSH_400 §2。
2. Desktop：hook 寫在專案的 `.claude/settings.local.json`，桌面版和命令列版讀同一份；子代理會不會觸發 InstructionsLoaded、Stop／PreToolUse 的提醒 Claude 看不看得到，沒有在 Desktop 實測，寫 NOT_VERIFIED（`adapters/claude/README.md`）。
3. 服務的初衷：中斷不丟進度（喚醒鏈）、省額度（用量停止線）、PO 不用盯細節（總監不改檔）；硬線靠工具，不靠文字。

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
