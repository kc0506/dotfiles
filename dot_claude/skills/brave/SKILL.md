---
name: brave
description: >-
  操作瀏覽器的完整做法：使用者本人的 Brave（他現有的視窗、分頁、登入狀態）一律經過 Brave Gate
  （127.0.0.1:9322），新開的 headless／自動化 Brave 一律用 brave-automation。凡是要用 CDP、
  Playwright、Puppeteer、chrome-devtools-mcp（mcp__brave__*）、raw websocket 碰任何 Brave，
  或處理 brave-gate／brave-host／Brave Launcher、同意視窗、token、信任規則、擴充功能載入、
  Brave 連不上或跳提示時，先讀這份。
---

# Brave：怎麼操作、什麼不能做

這台 Mac 上有兩種 Brave，用途完全分開：

| | 使用者本人的 Brave | 自動化用的 Brave |
|---|---|---|
| 是什麼 | 他每天在用的那個：現有分頁、登入狀態 | 一次性的乾淨瀏覽器（Brave 的 APFS 複本，另一個 bundle ID） |
| 怎麼連 | 只經過 **Brave Gate**：`http://127.0.0.1:9322` | `brave-automation --headless=new --remote-debugging-port=9333 …` |
| 誰管 | `brave-host`（LaunchAgent）以子程序身分執行，走 `--remote-debugging-pipe` | 你自己開、自己關 |

專案與設計：`~/main/tools/brave-gate`（README、`docs/DESIGN.md`）。給使用者看的說明在 Gate 選單的「使用說明」。

## 絕對不做

- 不直接連 Brave 本體（9222 或任何它自己的 debug port），不讀 `DevToolsActivePort` 去連它。
- 不帶 `--remote-debugging-port` / `--remote-debugging-pipe` 啟動或重開使用者的 Brave，也不要自己啟動
  `/Applications/Brave Browser.app`。要開網址就交給 Brave Launcher：`open -a "Brave Launcher" <url>`。
- 不結束、kill、重開 brave-host：Brave 是它的子程序，管線一斷 Brave 就關。
- 不自己新增信任規則、不切換 Brave 的模式，除非使用者要求。

Bash 的 PreToolUse hook（`~/.claude/hooks/brave-gate-guard.py`）會擋下前兩條裡的指令；被擋時照它的說明改走 Gate，不要繞。

## 連使用者的 Brave（經過 Gate）

```bash
BRAVE_GATE_PURPOSE="把 NTU COOL 的作業期限整理成表：只讀，不點擊、不送出" node script.mjs
#   script.mjs: const browser = await chromium.connectOverCDP('http://127.0.0.1:9322')
```

- **目的一定要寫**，寫給使用者看：會讀什麼、點什麼、改什麼。它會出現在同意視窗、選單的「使用中」和稽核紀錄。
  - 腳本：環境變數 `BRAVE_GATE_PURPOSE`（可用中文），或網址加 `?purpose=…`。
  - MCP（`mcp__brave__*`）：第一次呼叫前先跑 `brave-gate purpose "…"`（15 分鐘內、同一個 session 有效）；MCP 設定裡的目的只是通用句子。
- **身分**：Gate 沿著程序祖先找到 `claude` 程序，認出是哪個 session。使用者設了「所有 Claude Code session」信任規則時不會跳視窗；
  沒有的話，同一個 session 第一次連線會跳一次同意視窗，連線前先跟使用者說一聲。
- **背景執行用 Bash 的 `run_in_background`**。不要用 `( … ) &`、`nohup`、`disown` 讓程序脫離：祖先鏈一斷，Gate 就把它當不明程式另外詢問。
- **照平常的寫法開頁就好，Gate 不會讓它搶前景**：`contexts()[0].newPage()`、`page.bringToFront()`、`Target.createTarget`、`Target.activateTarget` 都能用，細節看「用真的視窗，但不搶前景」。
  `browser.newContext()` 和 `browser.newBrowserCDPSession()` 會被 Gate 擋。一次工作重複用同一個分頁，做完關掉。
- **範圍收窄**：只需要部分權限就申請窄一點的（限定網域、只能檢視、只限自己開的分頁）。
- **擴充功能**：`Extensions.*`（載入、重載、移除未封裝擴充功能）與擴充功能頁面（`chrome://extensions`、`chrome-extension://`）
  需要另外的「擴充功能」權限；第一次用到時 Gate 會跳升級視窗，上面寫著要載入的資料夾。
- **長期、固定跑的腳本**（cron、launchd，不是 Claude 的子程序）：
  `brave-gate request --label 名稱 --purpose 目的 [--domain '*.example.com'] [--access observe] [--tabs own] [--extensions] [--ttl 30d]`
  拿到 `http://127.0.0.1:9322/t/<token>`，再拿這個網址連線。

## 在使用者登入的網站上批次讀資料

網站分辨不出 Claude 在操作（`navigator.webdriver` 是 false，跟一般瀏覽一樣），所以只能靠這些規則自律。規則要寫在傳輸層並有測試鎖住：

- 開始前用一個輕量請求確認：是使用者本人的帳號、session 正常、沒有驗證頁。
- 第一個異常（驗證頁、401／403／429、非預期 HTML）就停。暫停狀態保留到使用者明確恢復，不自動重試、不換管道繞過。
- 每小時、每天都有請求總量上限。永遠不碰驗證頁。
- 能被動擷取（只記錄使用者自己打開的頁面已載入的資料）就不要主動爬。

2026-11-19：claude.ai 在使用者的 Brave 卡在「通過驗證又跳回」的循環。主因是管線模式讓 `navigator.webdriver` 變成 true，已修正並有 e2e 鎖住。前一晚也曾經透過 Gate 批次讀約 1,300 個請求。

## 自動化用的 Brave（brave-automation）

- CLI：`brave-automation --headless=new --remote-debugging-port=9333 …`。沒給 `--user-data-dir` 時，會自動用新的暫存 profile。
- Playwright／Puppeteer、自己 spawn：`executablePath` 一律設成啟動腳本 `~/.local/bin/brave-automation`。**不要**用 `brave-automation path` 印出的執行檔直接啟動：那會跳過腳本加上的 `--use-mock-keychain` 等參數，macOS 會跳出「Brave Automation 想使用鑰匙圈的 Brave Safe Storage」要使用者輸入密碼（2026-12-07：一個 agent 這樣啟動 headless 實例，視窗反覆跳出）。`path` 只拿來看版本、排錯。
- 自己組參數時也要帶 `--use-mock-keychain`；不需要 Brave 特性的 headless 量測，用 Playwright 內建的 Chromium／chrome-headless-shell 更單純。
- port 用 9333 以上。用完要關掉自己開的實例。
- 沒帶 `--headless` 的啟動會被腳本拒絕（視窗一開就搶走前景，`open -g` 也一樣）。需要真的視窗時用 `brave-automation window`，見下一節。
- 不要直接執行 `/Applications/Brave Browser.app` 開 headless：macOS 會把它當成使用者的 Brave，使用者點 Dock 時只會喚醒那個沒有視窗的程序。

## 用真的視窗，但不搶前景

真的 Brave 視窗可以在背景操作，不必退回 headless。兩種都用 `connectOverCDP`，程式照平常寫：

| 要什麼 | 怎麼連 |
|---|---|
| 使用者的 Brave（登入狀態、現有分頁） | `connectOverCDP('http://127.0.0.1:9322')` |
| 乾淨的、有視窗的 Brave（真的 GPU、真的更新率） | 背景執行 `brave-automation window --port 9340`，再 `connectOverCDP('http://127.0.0.1:9340')`；結束那個程序就一起關掉 |

**先確認 Gate 的版本**：`brave-gate help` 列得出 `foreground` 才是新版。列不出來就是舊版：`newPage()`、`bringToFront()` 會搶前景，只能用 raw CDP `Target.createTarget({ url, background: true })`；`brave-automation window` 也會拒絕啟動。

Gate 做的事：

- 新分頁、新視窗一律開在背景，寫了 `background: false` 也一樣。
- `bringToFront()` 改成焦點模擬：頁面以為自己在最前面（有焦點、visible、照常繪製），畫面沒有真的切過去。`Target.activateTarget` 只回成功，什麼都不做。
- 點擊讓頁面自己開新分頁或 popup（`target=_blank`、`window.open`）時，Brave 會先跳到前面，Gate 再立刻把前景還給原本的 app，約 10 毫秒，偶爾到 0.1 秒。

**真的需要使用者看到畫面**（請他登入、按驗證碼、看結果）時，說明理由，之後 `page.bringToFront()` 就會真的切過去；`newPage()` 仍然留在背景：

- 腳本：`BRAVE_GATE_FOREGROUND="請你在這頁登入" node script.mjs`，或網址加 `?foreground=…`。
- MCP，或已經連著的連線：`brave-gate foreground "請你按驗證碼"`，2 分鐘內有效。
- 不要為了省事就預設帶著它。
- 自動化用的 Brave 要直接跳到使用者面前：`BRAVE_AUTOMATION_FOREGROUND="理由" brave-automation …`，先跟使用者說。

擋不到的：

- 使用者正在用 Brave、agent 的分頁又在同一個視窗時，頁面自己開的分頁會切走他正在看的分頁。會開 popup 的工作，先用 `Target.createTarget({ newWindow: true })` 開自己的視窗。
- 把縮到最小的視窗還原（`Browser.setWindowBounds`）會蓋在使用者的視窗上面，但不會拿走鍵盤焦點。
- 擴充功能自己開的視窗（`chrome.windows.create`）、Playwright 自帶的 Chromium 用 `headless: false` 開的視窗。
- hook 只看得到 Bash 指令，看不到寫在腳本裡的 `open -a "Brave Automation"` 或直接執行它的執行檔。

量測與測試在 brave-gate 的 `e2e/foreground.mjs`，CI 每次 push 都會在有桌面的 macOS 上跑。

## 指令與排錯

| 要做什麼 | 指令 |
|---|---|
| Gate 狀態、使用中的 client、授權 | `brave-gate status` |
| Gate 怎麼看待目前這個程序 | `brave-gate whoami` |
| 授權清單／撤銷 | `brave-gate grants [--all]`、`brave-gate revoke <id 前綴>` |
| 信任規則 | `brave-gate trust list`（`add`／`remove` 只在使用者要求時） |
| 讓這個 session 接下來 2 分鐘可以切到前景 | `brave-gate foreground "理由"` |
| 誰在跑 Brave、目前模式 | `brave-gate brave status` |
| 切換模式（Brave 會重開一次） | `brave-gate brave mode original` ／ `brave-gate brave mode gate`（只在使用者要求時） |

紀錄都在 `~/Library/Application Support/BraveGate/`：

- `audit/YYYY-MM-DD.jsonl`：每條連線、每個決定、每個 CDP 指令（附目標網址），還有上游的連線與斷線、睡眠與喚醒；
- `host.jsonl`：brave-host 的啟動、接手、子程序結束原因；
- `gate.sqlite`：授權與信任規則。

| 症狀 | 先看 |
|---|---|
| `brave-gate status` 連不上 | Gate 沒在跑：`open -g ~/Applications/Brave\ Gate.app` |
| Gate 連不上 Brave | `brave-gate brave status`：mode 是 original 的話，Gate 會退回遠端偵錯開關，這時會有 Brave 自己的允許提示 |
| 連線被拒（1008） | 原因寫在 close reason：被拒絕、token 錯誤或已撤銷、授權過期 |
| 指令被擋（「not allowed by an observe grant」「outside this grant's domains」「not permitted」） | 授權範圍不夠：跟使用者說明，申請合適的範圍，不要繞過 |
| 新分頁卡住不載入 | 有遺留的 auto-attach session。brave-host 在 client 斷線時會清掉；可以看 `host.jsonl` 的 `client-disconnect` |

改 brave-gate 的程式時：`just test` 跑單元測試加 e2e（headless，不會搶焦點）；`just install` 安裝 app。
`scripts/install-host.sh` 會重開 brave-host，在 gate 模式下 Brave 會跟著重開一次，所以要先跟使用者說。
