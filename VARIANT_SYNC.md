# 變體版本同步表（VARIANT_SYNC）

本變體（`cld-DIRECTOR-WORKER` `6.1.0+cld.9`）跟隨基板 `6.1.0`（commit `807fa6d`，還沒發版）。合入新的基板凍結版時，`BASE_COMMIT` 和〈覆寫〉表一起改。

檢查（不寫檔、不花額度）：

```text
python -I -X utf8 tools/base_sync_check.py --sync --latest <最新基板版號，或最新基板的資料夾> --strict
```

下面三行由工具讀，格式照抄，只改值：

```text
BASE_VERSION = 6.1.0        # 跟的基板版本，要和 BASE_VERSION 檔一樣
BASE_COMMIT = 807fa6d       # 合併進來的基板 commit（7～40 位 hex）
<!-- 6.1.0：BASE_COMMIT 是合併時的基板 6.1.0 提交；基板發版前再有提交時，合進來後一起改。 -->
MAX_BEHIND_MINOR = 1        # 最新基板多出幾個 MINOR 還算可以；超過就 WARN
```

## 差幾版

不手寫，由工具每次現算 `LAG major_behind=… minor_behind=… patch_behind=…`。

## 覆寫

改過的基板檔，一檔一列，與 `adapters/claude/BASE_SYNC.json` 的 `overrides` 一致：

| 基板檔 | 為什麼要改 |
|---|---|
| `START.md` | 給 AI 讀的入口：第 1 節選版本和基板一字不差，第 2 節是 Claude Code 的讀法和安裝，檔案地圖多一列平台說明 |
| `CHANGELOG.md` | 變體自己的版本歷史（基板原檔完整保存於 `CHANGELOG-upstream.md`） |
| `VERSION` | 變體版號 `6.1.0+cld.9`（接續 `3.0.0-cld.1` 不歸 1；基板版號在 `BASE_VERSION`） |
| `.gitleaksignore` | 多兩行：cld 提交 e77952c 裡測試用的假密碼（基板同一份測試資料，提交編號不同） |
| `tools/setup_project_settings.py` | 把基板的 `--hook` 模式接到 Claude Code 事件的 cld 旗標（`--stop-gate`、`--danger-guard`、`--usage-line`、`--round-guard`、`--pause-hook`、`--rules-load-log`、`--director-no-edit`、`--user-snippet`）；基板原有旗標照舊；基板 KI-476 的時限、壓縮前提醒和子代理檔已併入 |
| `tools/selftests/test_b20_doctor.py` | KI-560：這一組核對的是基板自己的說法，`doctor.py` 要不看這個平台的 `VARIANT.json` 來問（其他組早就這樣做）；只改一行，等基板收進去就拿掉 |
| `tools/selftests/test_b20_suggested.py` | `dw.py done`、`dw.py pretest` 會跑專案自己的檢查，初衷卡核准前照舊等；等基板收進去就拿掉 |
| `tools/selftests/test_f610_hooks.py` | KI-517：收工前那一筆經過 `hook_json.py`，由它用 `fast_start.py` 啟動，測試照這個寫法讀；等基板收進去就拿掉 |

## 所屬系列

本變體＝基板 `6.1.0`（`807fa6d`）＋`adapters/claude/`。五個版本的網址和適合誰用見 `README.md`「選哪一個版本」，版號看各自的發行頁。

## 新增（只有這個變體有）

`adapters/claude/`：hook 接線。
`README_REPO.json` 寫這個平台自己的字，兩頁和圖由基板的樣板產生（`tools/readme_build.py --write`），不手改。

## 沿用上游（和基板逐位元組相同）

覆寫 8 檔（`CHANGELOG.md`、`VERSION`、`.gitleaksignore`、`tools/setup_project_settings.py`、`START.md`，和等基板收進去就拿掉的三個測試檔 `tools/selftests/test_b20_doctor.py`、`tools/selftests/test_b20_suggested.py`、`tools/selftests/test_f610_hooks.py`）；其餘全部沿用，理由見 `adapters/claude/BASE_SYNC.json`。

## 拿掉（NOT_PORTED）

無。

## 跨變體借用

無：已併進基板（`CHANGELOG-upstream.md` 3.0.0）。

## 版號規則

基板 `X.Y.Z`；變體 `X.Y.Z+cld.N`，序號接續前一版，不歸 1；舊 `-` 版號仍有效。
