# 變體版本同步表（VARIANT_SYNC）

本變體（`cld-DIRECTOR-WORKER` `5.0.0+cld.5`）跟隨基板 `5.0.0`（公開發版標籤 `v5.0.0`，commit `9ab58a9`）。合入新的基板凍結版時，`BASE_COMMIT` 和〈覆寫〉表一起改。

檢查（不寫檔、不花額度）：

```text
python -I -X utf8 tools/base_sync_check.py --sync --latest <最新基板版號，或最新基板的資料夾> --strict
```

下面三行由工具讀，格式照抄，只改值：

```text
BASE_VERSION = 5.0.0        # 跟的基板版本，要和 BASE_VERSION 檔一樣
BASE_COMMIT = 60bf7b9       # 合併進來的基板 commit（7～40 位 hex）
<!-- 5.0.0 之後（KI-279）：BASE_COMMIT 從發版提交 9ab58a9 移到只改 tools/selftest.py 的 60bf7b9（d7c0ef5 之後再一個只改測試的提交）（UTC 機器與變體也能過的測試）。 -->
MAX_BEHIND_MINOR = 1        # 最新基板多出幾個 MINOR 還算可以；超過就 WARN
```

## 差幾版

不手寫，由工具每次現算 `LAG major_behind=… minor_behind=… patch_behind=…`。

## 覆寫

改過的基板檔，一檔一列，與 `adapters/claude/BASE_SYNC.json` 的 `overrides` 一致：

| 基板檔 | 為什麼要改 |
|---|---|
| `README.md` | Claude Code 變體說明頁（`5.0.0+cld.5`、系列表、新增／沿用／拿掉／跨變體借用／安裝，配合 24 KB 必讀鏈上限） |
| `CHANGELOG.md` | 變體自己的版本歷史（基板原檔完整保存於 `CHANGELOG-upstream.md`） |
| `VERSION` | 變體版號 `5.0.0+cld.5`（接續 `3.0.0-cld.1` 不歸 1；基板版號在 `BASE_VERSION`） |
| `tools/setup_project_settings.py` | 把基板的 `--hook` 模式接到 Claude Code 事件的 cld 旗標（`--stop-gate`、`--danger-guard`、`--usage-line`、`--round-guard`、`--pause-hook`、`--rules-load-log`、`--director-no-edit`、`--user-snippet`）；基板原有旗標照舊 |

## 從別的變體借的做法

寫在 `README.md` 的〈跨變體借用〉（目前無），這裡不重寫。
