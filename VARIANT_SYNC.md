# 變體版本同步表（VARIANT_SYNC）

本變體（`cld-DIRECTOR-WORKER` `6.0.0+cld.7`）跟隨基板 `6.0.0`（還沒發版，目前到 commit `f28702a`）。合入新的基板凍結版時，`BASE_COMMIT` 和〈覆寫〉表一起改。

檢查（不寫檔、不花額度）：

```text
python -I -X utf8 tools/base_sync_check.py --sync --latest <最新基板版號，或最新基板的資料夾> --strict
```

下面三行由工具讀，格式照抄，只改值：

```text
BASE_VERSION = 6.0.0        # 跟的基板版本，要和 BASE_VERSION 檔一樣
BASE_COMMIT = f28702a       # 合併進來的基板 commit（7～40 位 hex）
<!-- 6.0.0：基板還沒發版，發版時 BASE_COMMIT 換成標籤 v6.0.0 的提交。 -->
MAX_BEHIND_MINOR = 1        # 最新基板多出幾個 MINOR 還算可以；超過就 WARN
```

## 差幾版

不手寫，由工具每次現算 `LAG major_behind=… minor_behind=… patch_behind=…`。

## 覆寫

改過的基板檔，一檔一列，與 `adapters/claude/BASE_SYNC.json` 的 `overrides` 一致：

| 基板檔 | 為什麼要改 |
|---|---|
| `README.md` | Claude Code 變體說明頁（`6.0.0+cld.7`、系列表、新增／沿用／拿掉／跨變體借用／安裝，配合 24 KB 必讀鏈上限） |
| `CHANGELOG.md` | 變體自己的版本歷史（基板原檔完整保存於 `CHANGELOG-upstream.md`） |
| `VERSION` | 變體版號 `6.0.0+cld.7`（接續 `3.0.0-cld.1` 不歸 1；基板版號在 `BASE_VERSION`） |
| `.gitleaksignore` | 多兩行：cld 提交 e77952c 裡測試用的假密碼（基板同一份測試資料，提交編號不同） |
| `tools/setup_project_settings.py` | 把基板的 `--hook` 模式接到 Claude Code 事件的 cld 旗標（`--stop-gate`、`--danger-guard`、`--usage-line`、`--round-guard`、`--pause-hook`、`--rules-load-log`、`--director-no-edit`、`--user-snippet`）；基板原有旗標照舊；基板 KI-476 的時限、壓縮前提醒和子代理檔已併入 |
| `tools/selftests/test_b20_agents_setup.py` | cld 的收工檢查由 `hook_json.py` 轉一手（60 秒），`--stop-gate` 要有設定檔；測試照這個樣子查，項目沒有少 |

## 從別的變體借的做法

寫在 `README.md` 的〈跨變體借用〉（目前無），這裡不重寫。
