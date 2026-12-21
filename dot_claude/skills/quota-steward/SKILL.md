---
name: quota-steward
description: Quota Steward（https://steward.kc0506.tw，自建的 AI 批次排程器，與 Claude Code 內建的 /steward PR 盯梢無關）把任何專案的長時間 AI 批次工作（大量 Claude 呼叫、詳解生成、分類、judge）排進雲端，和使用者共用同一個 Claude 訂閱額度。要跑「會花很多額度、要排隊、要在 Mac 闔上時繼續」的 Claude 工作、要查排程任務進度、要拉回雲端產出、或 SessionStart 收件匣提到 Steward 時，先讀這份。
---

# Steward

Cloudflare 上的排程器（Worker + Durable Objects + Containers）。原始碼與設計：`~/main/tools/quota-steward`（`DESIGN.md`）。
取代舊的本機 Quota Steward（launchd + `~/Library/Application Support/QuotaSteward`）：**新工作一律用 Steward，不要再寫 launchd plist。**

## 什麼時候用

- 一批 Claude 呼叫要跑超過幾分鐘，或要等額度（5 小時窗口、週額度）→ 交給 Steward，不要在 session 裡前景跑、不要自己 sleep 等重置。
- 只是一兩次呼叫：直接跑，不需要 Steward。
- 要 GPU（ASR、embedding）：Steward 雲端沒有 GPU，照 meow2 skill；之後可用 `runs_on` label 接外部 runner。

## 接入一個專案（一次）

1. repo 根目錄放 `steward.toml`：`project`（slug）、`title`、`inputs`（gitignore 但任務要讀的檔案 glob）、`outputs`（產出 glob）、
   `setup`、`secrets`、`instance`，repo 外的檔案用 `[mounts]`（`"~/x" = "~/x"` 還原到 run 的 $HOME）。範例：`~/main/MD/im-rotation-exam/steward.toml`。
2. 程式裡每次 Claude 呼叫走 steward：
   ```python
   sys.path.insert(0, os.environ.get("STEWARD_SRC") or str(Path.home() / "main/tools/quota-steward/python"))
   from steward import query          # 等租約 → 呼叫 → 記錄 request/response/transcript
   res = await query(content, model="claude-sonnet-5-5", system_prompt=P, note="batch-003", units=10)
   ```
   或保留自己的呼叫，用 `Gate(job).wait()` / `.record(windows, cost=…)`（舊 quota_steward.Gate 的 drop-in）。
   uv 腳本的 inline 依賴要有 `httpx`、`pydantic`（claude-agent-sdk 不會帶）。
3. 工作必須**可重跑不重做**：已完成的單位從產出檔判斷並跳過（run 暫停後續跑時，之前的產出會疊回來）。
   雲端 run 每 5 分鐘把產出中途存檔一次（只收 10 秒內沒被改的檔），run 意外死掉時下一次從存檔接著做：
   產出檔要**每完成一批就寫一次**（最好寫暫存檔再 rename），不要全部做完才一次寫。
4. 要等超過 2 小時時，雲端 run 會以 exit 75 暫停、之後自動續跑；較短的等待留在 container 裡等。不要 catch `SystemExit`。

## 指令（`steward`，已裝在 ~/.local/bin）

```
steward submit -t 標題 -d "做什麼、為什麼" [--priority 0-3] [--deadline "12/05 08:00"] [--after T] -- <command>
steward status | tasks [-p .] | show T | logs T [-f] | cancel T | retry T | priority T N | pause T | resume T
steward pull                # 把完成任務的產出拉回 working tree（本機改過的檔案不覆蓋，寫成 .steward-conflict）
steward inbox               # 收件匣；SessionStart hook 會自動把本專案未讀的事放進 context
steward sleep --until 08:00 --five 90     # 時間範圍覆寫（睡覺時放寬）
steward policy show | policy set mode=now budget=60 hard=5   # hard：超過上限再多幾 % 就強制停止
steward stop T… | stop --all   # 立即停止（含進行中的呼叫）；steward resume（不給 T）恢復整個排程
```

- `-d` 必填，寫 what 與 why（viewer 第一眼看到的）。
- 送出後看 viewer：`https://steward.kc0506.tw`（第一次用 `…/api/gate?k=$(cat ~/main/.secrets/steward-gate-secret)` 設 cookie；連結要給使用者時用 `pbcopy`，不要印出密鑰）。
- 收件匣說「產出已上傳」→ 先 `steward pull`，檢查後 commit；再做後續（build、deploy…）。

## 排錯

- `steward` 指令連不上（`連不到 Steward`）：先 `curl -s https://steward.kc0506.tw/api/health`。如果 `dig +short steward.kc0506.tw`
  有結果但本機解析失敗，是 macOS 快取了舊的「不存在」：暫時用 `STEWARD_URL=https://steward.kchong0506.workers.dev`，
  或請使用者跑 `sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder`。
- 任務失敗：`steward logs T` 看輸出；viewer 的執行紀錄頁有每次呼叫的 request／response／transcript。
- 想知道任務什麼時候在跑、為什麼在等：viewer 的「時間軸」頁（每個任務一列，等待依原因上色，疊上 5 小時用量與窗口重置）。
- 「強制停止」：用量超過上限再多 `hard` 點時全部停下，暫停到那個窗口重置後自動恢復；要提早恢復用 `steward resume` 或總覽的「恢復排程」。

## 換 Claude 帳號

Steward 用的帳號是 `~/main/.secrets/steward-claude-oauth-token`（setup-token），`pnpm release` 時上傳成 Worker secret。
同目錄的備份：`-prev-20261126` 是主帳號（週額度週日 15:00 重置），`-caseyhongtw1` 是另一個帳號（週五 00:00 重置）。
使用者說「換帳號」時：

1. 用 `cc-usage` 看使用者這邊的帳號（週重置時間）；不確定 token 屬於哪個帳號時，用 steward 的 `probe_windows()` 在本機帶
   `CLAUDE_CODE_OAUTH_TOKEN` 各送一次探測比對重置時間（不要用 `steward probe`：它會把讀數回報進 Steward）。token 不印出。
2. 把對的那份 `cp -p` 成 `steward-claude-oauth-token`，`cd ~/main/tools/quota-steward && pnpm release`。
3. `POST /api/usage/refresh`（或總覽的「更新用量」），確認 `steward status` 的週重置時間換成新帳號的。
   不同帳號的重置時間不同，新讀數不會被「窗口內只增不減」擋住。

## 底線

- 不要在 session 裡用 `STEWARD_FAKE_CLAUDE` 以外的方式測試 steward 本身（真呼叫花的是使用者的訂閱）。
- Secrets 不進對話：project secret 放 `~/main/.secrets/steward-project-secrets.json`（`S_<PROJECT>__<NAME>`），`pnpm release` 時上傳。
- 部署 Steward 本身一律 `cd ~/main/tools/quota-steward && pnpm release`（備份 → 演練 → 部署 → smoke）。
