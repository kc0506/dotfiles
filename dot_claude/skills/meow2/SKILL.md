---
name: meow2
description: >-
  NTU CSIE 的 meow2 工作站（`ssh meow2`，帳號 b10401006，4×RTX 4090）操作指南。當被要求「上去
  meow2 / 在 CSIE 工作站 / 透過 ssh 到遠端」做任何事、或任何重運算（ASR、GPU 模型、大量 embedding、
  訓練）要找地方跑時使用 —— 跑 uv/conda/python 任務、GPU 訓練、看/改遠端檔案、裝套件、清空間、同步資料。
  涵蓋非互動 ssh 的工具載入陷阱、home 2GB quota 與 ~/tmp2 / .symlinks 慣例、哪些東西預設會寫進 home、
  任務卡住時的診斷步驟、GPU 選卡禮儀、conda 研究環境用法。避免 agent 因不熟環境踩雷。
---

# meow2（NTU CSIE 工作站）

`ssh meow2` = `b10401006@meow2.csie.ntu.edu.tw`。**NTU CSIE 大學部專屬**工作站。
- 硬體：4× RTX 4090（各 24 GB）、48 核、125 GB RAM、本地 `/tmp2` 13 TB（RAID0）。
- home = `/home/course/select/b10401006`（NFS，慢、有 quota）；shell = zsh；CUDA 在 `/opt/cuda`。
- 這是**共用機器**，別獨佔資源（見「GPU 禮儀」）。dotfiles 用 chezmoi 管、源自 `github.com/kc0506/dotfiles`。

---

## ⚠️ 頭號雷：非互動 ssh 只載入 `.zshenv`

zsh 啟動檔：**非互動非登入 shell（`ssh meow2 'cmd'` 就是這種）只讀 `.zshenv`**；`.zshrc`（含 `mise activate`、conda/mamba init、`/opt/cuda` PATH、alias）**只給互動 shell**。所以裸 `ssh meow2 'python …'` 曾經拿到系統 `/usr/bin/python`、`uv`/`mamba` 直接 not found。

現況（`.zshenv` 已加 mise shims）——依需求選調用方式：

**A. mise 工具 → 直接可用**，不用任何 wrapper：
```bash
ssh meow2 'uv --version'          # ✅ uv python node nvim rg fd gh just uvx pnpm 都直接能用
ssh meow2 'cd ~/tmp2/ev-project && uv run python foo.py'
```

**B. 要 conda/mamba 環境、alias、或 `/opt/cuda` → 先 source 完整互動環境**（互動式小指令用；長任務見下方「預設仍會寫進 home」，source `.zshrc` 會觸發 oh-my-zsh 往 home 寫東西）：
```bash
ssh meow2 'source ~/.zshrc >/dev/null 2>&1; conda activate physdreamer; python train.py'
```
`>/dev/null 2>&1` 只吞掉 source `.zshrc` 當下的雜訊；之後命令的 stdout/stderr 照常。這一招等同「用戶登入後的完整環境」。

**C. 只想跑某個 conda 環境的 python → 直接用絕對路徑**（最輕、免 activate）：
```bash
ssh meow2 '~/miniforge3/envs/physdreamer/bin/python train.py'
```

> 別用 `ssh meow2 'zsh -ic "…"'`：`-i` 會觸發 oh-my-zsh compinit，噴一個 `.zcompdump` parse error 和日期 banner 到 stderr（功能正常但很吵）。要完整環境就用 B 的 `source ~/.zshrc`。

---

## 檔案該放哪：home 2 GB 硬 quota

- **home（NFS）大學部只有 2 GB**，一超過整個 home 變 **read-only**，任務會離奇壞掉。所以**任何會長大的東西都不准放 home**：資料集、模型權重、快取、build 產物、venv、conda env。
- **一律放 `~/tmp2/`**（→ `/tmp2/b10401006`，本地快碟）。這是所有工作的根據地。
- **2026-11-27 起暫時改道**：資安事件後系上重建了 home（舊 home 內容全沒了）並把 `/tmp2` 鎖成 root-only（`/tmp2/b10401006` Permission denied，「下線備份清理中」，取回要寫信 217ta）。現在 `~/tmp2 → /var/tmp/b10401006`（meow2 的 root 磁碟，與系統和其他同學共用，2026-11-27 剩約 49 GB；`/tmp` 是 tmpfs 吃 RAM，不能用）。dotfiles 的 `setup-csie.sh` 會自動選：`/tmp2/$USER` 可寫就用它，否則 `/var/tmp/$USER`（`CSIE_BULK` 可覆寫）。`/tmp2` 恢復後要搬回：停掉 lab 服務、把 `/var/tmp/b10401006` 內容搬到 `/tmp2/b10401006`、`ln -sfn /tmp2/b10401006 ~/tmp2`。大量下載前先 `df -h /var/tmp`，別塞爆共用的 root 磁碟。
- **`.symlinks` 技巧**：home 裡許多 dotdir 其實是 symlink 指到 `~/tmp2/.symlinks/*`，把快取搬離 2 GB home：`.cache .cargo .rustup .npm .gnupg .vscode-server .mutagen .triton .nv miniforge3` 等。
  **裝新工具若會在 home 建大快取，比照辦理**：
  ```bash
  ssh meow2 'mkdir -p ~/tmp2/.symlinks/.foo && ln -sfn ~/tmp2/.symlinks/.foo ~/.foo'
  ```
- 快取實際上是靠 **symlink** 擋在 home 外，不是靠環境變數（2026-11-13 實測）：`~/.cache → ~/tmp2/.symlinks/.cache`、`~/.local/share → ~/tmp2/.symlinks/.local/share`。所以 uv / pip / HF hub / torch hub / onnxruntime 的預設快取、uv 裝的 python、mise installs 都落在 tmp2。`UV_CACHE_DIR` 只在 `.zshrc`（非互動 ssh 拿不到），`HF_HOME` 沒設；別以為它們有生效。
- `/tmp2` 是本機 ext4（`/dev/md127`，RAID0，`data=journal`：資料也走日誌，fsync 很重）。**不保證可靠、會定期清、快滿時會停你寫入**。當暫存用，重要產物要往 git / 外部備份。查空間：`ssh meow2 'df -h /tmp2'`、查 home quota：`ssh meow2 'quota -s'`。
- 路徑一律寫 **`~/tmp2/...`**（= `/tmp2/b10401006`），不要寫裸 `/tmp2/...`。

### 預設仍會寫進 home（NFS）的東西 → 要排除

| 來源 | 寫什麼 | 怎麼避免 |
| --- | --- | --- |
| 下面「方法 B」`source ~/.zshrc` | oh-my-zsh 自動更新（`~/.oh-my-zsh/.git` objects）、`~/.zcompdump-*` | 長任務 / 批次**不要用 B**；能用 A（mise 工具）或 C（conda env 絕對路徑）就用。非用不可時 `DISABLE_AUTO_UPDATE=true source ~/.zshrc` |
| 工作目錄是 `~` | `__pycache__`、`wandb/`、`outputs/`、`*.log`、`nohup.out` | 一律 `cd ~/tmp2/<proj>` 再跑；tmux/nohup 的 log 寫到 `~/tmp2/<proj>/` |
| 沒被 symlink 的 dotdir | `~/.config/*`、`~/.local/state`、`~/.ipython`、`~/.jupyter`、`~/.keras`、`~/.netrc`、`~/.python_history` | 新工具第一次跑完查一次：`find ~ -xdev -newermt '<開始時間>' -not -path '*/tmp2/*'`，有長大的就比照 `.symlinks` 搬走 |

批次 job 的保險前綴（不依賴 `.zshrc`）：
```bash
ssh meow2 'cd ~/tmp2/<proj> && export UV_CACHE_DIR=~/tmp2/.symlinks/.cache/uv HF_HOME=~/tmp2/.symlinks/.cache/huggingface TMPDIR=~/tmp2/tmp && mkdir -p $TMPDIR && …'
```

---

## Python 環境

- **首選 uv**（mise 提供，非互動直接可用）。專案多是 per-project `~/tmp2/<proj>/.venv` + `pyproject.toml`：`cd` 進去 `uv run …` / `uv sync`。
- **研究專案多用 conda 環境**（miniforge3，`.condarc` 設 `auto_activate_base: false`）。列出：`ssh meow2 'ls ~/miniforge3/envs'`。現有含 `physdreamer gic genphys-diff physgaussian kernelbench-agent ev_* cv_hw2_py38 …`。跑法見上面 B / C。
- **meow2 連 PyPI 很慢（2026-10-19 實測約 1 MB/s），連 download.pytorch.org 約 17 MB/s**：torch 走 `--index https://download.pytorch.org/whl/cu130`（驅動 CUDA 13.0），裝 torch 從近一小時變成不到一分鐘。
- **不要 `pip install` 到系統 python**；也別在互動 base env 亂裝。

---

## GPU 禮儀（重要，共用機器）

用戶明確要求：**別獨佔別人正在用的 GPU**。

1. 先看誰在用：`ssh meow2 'nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv'`
2. 挑**空的卡**（memory.used ≈ 0），用 `CUDA_VISIBLE_DEVICES` 綁定：
   ```bash
   ssh meow2 'source ~/.zshrc >/dev/null 2>&1; CUDA_VISIBLE_DEVICES=1 conda activate physdreamer; python train.py'
   ```
3. 4 張卡不要全吃；大 job 前若卡都在忙，先問用戶或等。
5. **閒置持卡會被砍、也照樣扣額度**：推論服務（ComfyUI、vLLM…）跑完一批就停，不要開著等下一批。2026-11-16 一個跑完 prompt 後閒置、仍佔 GPU 的 ComfyUI 在幾分鐘內被無聲砍掉（沒有 log，帳號其他程序沒事）；ComfyUI 的舊 `start.sh` 也記過兩次同樣的事。批次 driver 應該「沒開就開、跑完就關」（範例：`~/tmp2/vgen-edit/scripts/batch.sh`）。另外，GPU 額度每天約 00:30 重置，持 2 張卡且無閒置卡時扣 4.4 倍；大批次排到重置後跑（`gpu-usage now` 看剩餘）。
4. 工作站整體負載可看 `monitor.csie.ntu.edu.tw`。CSIE 規範：GPU 機器每人上限約 1600% CPU / 30 GB RAM，異常用量會被直接砍 process 並短暫停權。

---

## 重運算留在 meow2；卡住時先診斷、再回報

- 用戶的原則：**重運算（ASR、GPU 模型、大量 embedding、訓練）一律在 meow2**。meow2 出問題時修 meow2 或回報用戶，**不准默默改在用戶的 Mac 上跑**（2026-11-13：subagent 改用本機 mlx-whisper，一個 process 吃到 27.7 GB 統一記憶體）。
- 任務卡住，先查證據再下結論，別憑印象說「NFS 卡住」：
  ```bash
  ssh meow2 'ps -o pid,stat,wchan:32,etime,args -u $USER | grep -v grep | grep <name>'   # stat=D 表示卡在 I/O，wchan 是卡在哪個核心函式
  ssh meow2 'ls -l /proc/<pid>/fd | grep -v -e socket -e pipe -e anon_inode; ls -l /proc/<pid>/cwd'
  ssh meow2 'df -T <每個可疑路徑>'                                                # nfs4 = home；ext4 /dev/md127 = /tmp2
  ```
  也看整台機器的記憶體：`ssh meow2 'free -g; vmstat 1 3'`（共用機器，別人的 job 會把 swap 吃滿）。
  2026-11-12 的 ASR 卡住：打開的檔案全在 `/tmp2`（含 onnxruntime 的 SQLite 遙測 DB + WAL，`~/.cache/Microsoft/DeveloperTools/.onnxruntime/`），不在 home；另一個 worker 卡在 page fault（wchan `folio_wait_bit_common`），當時整台 swap 19/19 GB 全滿、free 只剩 2 GB。主因是**機器記憶體壓力**，不是 NFS home。對策：模型與資料只放 `~/tmp2`、`HF_HUB_OFFLINE=1`（模型已下載時）、job 開跑前先看 `free -g`，swap 快滿就等或回報。
- 回報時附上 `stat` / `wchan` / 檔案所在的檔案系統，讓用戶能判斷。

## ws1：CPU 重運算（144 核、755 GB、無 GPU）

用戶建議把 CPU 類重運算（大量 ffmpeg 解碼、影格分析等）丟到 ws1（`ssh ws1`）。2026-11-28 實測：
- ~~`/tmp2` 只有 root 能進~~：**2026-12-22 已開放**，`/tmp2/$USER` 存在（7.5 TB，ws1 本機硬碟，和 meow2 的 `/tmp2` 是不同顆、不互通）。`~/tmp2` 這個 symlink 在 NFS home 上、兩台共用，指向 `/tmp2/b10401006`，所以在 ws1 上解析到 ws1 自己的 `/tmp2`。後果：home 裡指到 `~/tmp2/.symlinks/*` 的 dotdir（`~/.local/share`、`~/.cache`…）在 ws1 上要另外建內容，否則是斷的 symlink（12-22 時 `~/.local/share` 在 ws1 還不存在，所以 mise／uv／rclone／claude 都不能用）。替代做法：`kc0506/dev-data` 的 `scripts/ws1-devtools.sh` 把 uv、rclone、pnpm、devdata 裝進 `~/tmp2/devtools/`，用 `source ~/tmp2/devtools/env.sh`。
- **Node 專案的 `pnpm install` 放 ws1**：2026-12-22 在 meow2 跑 `pnpm install`（pnpm 12，725 個套件），兩分鐘內整個帳號被砍兩次（lab、orca-agents 一起掉；被砍前帳號只有約 380 thread、4.6 GB、不到 1 核，觸發條件不明）。ws1 上同一個 install 3 秒完成、沒事。home 是 2 GB quota。`/tmp` 是 **tmpfs（吃 RAM）**，而且是共用機器：用完清掉大檔（例如上傳的影片）。
- 沒有 uv：裝到 `/tmp/$USER/bin`（`curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=… INSTALLER_NO_MODIFY_PATH=1 sh`），`UV_CACHE_DIR`、`UV_PYTHON_INSTALL_DIR` 也指到 `/tmp/$USER`。有 ffmpeg、tmux、rsync。
- **`ulimit -u` = 2048，執行緒也算在內**。每個 `uv run` 和每個 numpy（OpenBLAS）都會開一個核心一個執行緒（144 個）。24 個平行 job 會把上限用完，新的執行緒開不起來（EAGAIN），ffmpeg 回傳結束碼 245。對策：只建一個 venv，直接呼叫 `venv/bin/python`；設 `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1`；ffmpeg 加 `-threads N`；平行數抓在 16 左右。用 `ps -u $USER -L --no-headers | wc -l` 看峰值。
- 子程序失敗要檢查結束碼。cropdetect 這類「失敗就回傳預設值」的呼叫，在資源不足時會悄悄給出錯的結果。
- 範例：`~/main/MD/im-rotation-exam/pipeline/steps_remote.py`（push／status／pull、tmux、每個 job 一份 log、在遠端單一連線裡等待）。

---

## meow2 直連 IP 有問題時：經 meow1 跳板

meow2 直連被 fail2ban 封鎖時，**使用者同意經 meow1 跳板**（2026-11-16、2026-11-29 兩次確認）：在 `~/.ssh/config` 的 `Host meow2` 加 `ProxyJump b10401006@meow1.csie.ntu.edu.tw`（2026-11-29 起已加，直連恢復後拿掉）。這是使用者的決定，下面「不要繞過封鎖」指的是沒問過使用者就自己繞。

`~/.ssh/config` 對 meow1／meow2／ws1–10／`*.csie.ntu.edu.tw` 開了連線共用（`ControlMaster auto`、`ControlPath ~/.ssh/cm-%C`、`ControlPersist 10m`）：第一次登入後，之後的 `ssh meow2 '…'` 共用同一條連線（實測 1.08 s → 0.07 s），fail2ban 看不到新登入。`ssh -O check meow2` 看主連線、`ssh -O exit meow2` 關掉。

（舊紀錄）2026-11-16 起 meow2 直連不通時改走跳板。ControlMaster 經跳板時會斷（`mux_client_request_session: ... Broken pipe`），自動重連，無害；但每次指令都是一次新連線，輪詢更要寫成遠端單一連線。

## 等待遠端任務：不要反覆 ssh 輪詢

meow2 有 **fail2ban**，短時間大量 ssh 連線會被封 IP（2026-11-15：一個 subagent 留下的 `until ssh meow2 '…'; do sleep 20; done` 迴圈，等待條件永遠不會成立，跑了近 3 天、約 12,000 次連線，整個來源 IP 被 meow2 拒絕連線；ws1 不受影響）。

- 等待寫成**遠端的一條連線**，而且一定有期限：
  ```bash
  ssh meow2 'timeout 2h bash -c "until test -f ~/tmp2/<proj>/out/done; do sleep 60; done"'
  ```
  不要在本機寫 `until ssh …; do sleep …; done`。
- 輪詢條件必須能真的變成立；路徑或計畫改變（改在本機跑、搬資料夾）時，先停掉相關的等待迴圈。
- 用 Bash 背景任務等待時，記下 PID；工作結束前確認沒有殘留：`ps -Ao pid,etime,args | grep 'ssh meow2'`。
- 被封時（`Connection refused`、ws1 正常）：先停掉本機所有連 meow2 的迴圈，回報用戶；**沒問過使用者，不要從 ws1 等其他主機跳進 meow2 繞過封鎖**（使用者已同意的跳板見上一節）。判斷是不是被封：從 meow1 測 `timeout 6 bash -c "</dev/tcp/meow2.csie.ntu.edu.tw/22"`，meow1 通、家裡不通就是被封（只測 port，不登入）。
- **沒有迴圈也會被封**（2026-11-29）：幾個 subagent 同時開發 sentinel-lab，各自跑 `bin/lab-release`、`infra/reload-control.sh`、`bin/lab-dev`、一次一條的 `ssh meow2 '…'`，一天上千次短連線，家裡的 IPv4 和 IPv6 都被拒（同網路的 win4090 也被拒）。所以：
  - 已開 ControlMaster（見「meow2 直連 IP 有問題時」一節）後，一般指令一條一條下也不會產生新登入；但主連線斷掉（閒置 10 分鐘、跳板 Broken pipe）、不是用這台 Mac 的設定連、或同時開超過 10 個頻道時，會退回每條都重新登入。所以等待一律寫成遠端單一連線、有期限；同一件事的步驟合成一條；不必為了 fail2ban 刻意合併一般指令；
  - 派 subagent／fork 會碰 meow2 時，在說明裡寫進這一節（fail2ban、合併指令、不准輪詢）。
- meow2、ws1 **都是 timeout**（不是 refused），連 ping 都不通：多半是系上停機，不是被封。先看 nasalab 公告 `https://wslab.csie.ntu.edu.tw/`（首頁「最新公告」），再用 `nc -z -G 5 www.csie.ntu.edu.tw 443` 對照：系網站通、工作站不通，就是工作站停機。2026-11-23 起，系上因資安事件把 LDAP 下線，ws1–ws10、meow1–meow3 全部停機；11/27 meow2 恢復，主機重建（host key 換新，ED25519 `SHA256:C+TA2ejEuUbdunDzQfYkJkJ3XSScRWFBSkY+cwIV/MM`）、密碼要走 SSO Hero 重設、home 是全新的（authorized_keys、`~/.config`、`~/.ssh` 都重放過）。

---

## Isaac Sim / Omniverse Kit（2026-11-16 實測，專案 `~/tmp2/synth-cctv`）

- pip 版 `isaacsim[all,extscache]==6.2.0.0`（Python 3.12，`uv pip install ... --extra-index-url https://pypi.nvidia.com`）在 Arch + 驅動 580 上 headless RTX 正常。缺 `libxml2.so.2` 只讓 asset converter 載不起來，不影響渲染。
- **一次只跑一個 Kit 行程**。兩次「第二個 Kit 正在啟動、第一個也在跑」時，整個帳號被砍（`systemd --user` 重啟，sentinel-lab 也跟著重啟）。當時 thread 才 ~450，不是 nproc；單一 Kit RSS 約 10–15 GB。確切觸發條件沒查證（推測是 CSIE 每人 RAM 巡檢），所以別再同時跑兩個 Kit 來驗證。
- 單一 Kit：約 230 threads，RSS 10–15 GB（9 支攝影機 + 22 個人物時 13 GB 的 cgroup 上限會 crash，用 24 GB）。
- Kit 預設會把 crash minidump 和匿名遙測上傳給 NVIDIA：啟動參數加 `--/crashreporter/url= --/crashreporter/alwaysUpload=false --/telemetry/enableAnonymousData=false --/privacy/usage=false --/privacy/performance=false`。
- 資產從 S3 串流時每個請求約 0.5 s 延遲、Kit 一次一個請求，第一次載場景要 10–20 分鐘；並行下載很快（48 條並行約 0.6 GB/min）。專案的 `scripts/mirror_assets.py` 鏡像到 `~/tmp2/isaac-assets`。

## 長任務 / 破壞性操作

- **長任務用 `tmux`（`/usr/bin/tmux`）或 zellij（mise）detach**，別讓它綁在 ssh 連線上。例：`ssh meow2 'tmux new -d -s train "source ~/.zshrc >/dev/null 2>&1; CUDA_VISIBLE_DEVICES=2 python train.py |& tee ~/tmp2/<proj>/train.log"'`。
- **刪檔要謹慎**：用戶互動 shell 有 `del`（移到 `~/trash`）取代 `rm`，但**非互動 ssh 沒有這個函數**。刪東西前先確認路徑；`~/trash` 也吃 home quota，清完記得清 trash。
- **給長跑程式有意義的名字**（CSIE 規範，別叫 `a.out`）。
- **tmux 設了 `remain-on-exit on`**（`~/.tmux.conf`）：指令跑完 session 仍留著。重用同名 session 前先 `tmux kill-session -t <name>`，否則 `tmux new -d -s <name>` 會因 duplicate session 失敗、指令根本沒跑（從 ssh 呼叫時看不到錯誤）。2026-11-17 一次背景後處理就這樣沒跑。
- **vLLM `--uds`（unix socket）**：socket 檔在模型載入前就建立、載完才 listen，「socket 存在」不代表可以連（會 Connection refused）。就緒檢查要打 `/health`：`curl -sf --unix-socket <sock> http://localhost/health`。
- git identity 已設好（kc0506 / kchong0506@gmail.com）；`~/tmp2` 底下多數專案是 git repo。

---

## `~/tmp2` 的整理規則

**一個專案 = 一個資料夾**，名字和本機 repo 資料夾同名：本機 `~/main/MD/im-rotation-exam` ↔ meow2 `~/tmp2/im-rotation-exam`。同一個專案的所有東西都放在裡面，**不要每個 task 開一個 top-level 資料夾**（反例：`im-asr` + `im-core`、`imr-asr` + `imr-home` 都屬於同一個專案；`gt-*`、`ft-*`、`vad-*`、`sentinel-*` 一族各自散在頂層）。

```
~/tmp2/<project>/
  README.md        # 一兩行：本機 repo 路徑、這裡放什麼、誰在用（第一次建立時寫）
  <task>/          # asr/、embed/、align/、train/…；同一種 task 重跑放 <task>/runs/<YYYYMMDD-HHMM>/，不互相覆蓋
  logs/            # 所有 .log / nohup 輸出
  home/            # 真的需要假 HOME 時（例如隔離 NFS home），放這裡，不要另開 <project>-home
```

- **頂層不放散檔**（`*.log`、`*.json`、`*.py`、`probe.bin`）；臨時試驗放 `~/tmp2/scratch/<日期>-<名字>/`，用完刪。
- 共用快取照舊在 `~/tmp2/.symlinks/`、`~/tmp2/.cache*`、`~/tmp2/.hf`，不要在專案裡各存一份模型。
- 開新資料夾前先 `ls ~/tmp2` 看有沒有同專案的既有資料夾。
- 搬動或改名既有資料夾前先確認沒有 job 在用（`lsof +D <dir>`、tmux sessions），且先問用戶。

## 專案地圖

以 `ssh meow2 'ls ~/tmp2; cat ~/tmp2/*/README.md'` 為準，**不要相信這裡的舊清單**。2026-11-13 查：舊版 skill 列的 `ev-project`、`PhysDreamer`、`PhysGaussian`、`gic*`、`triton*`、`KernelBench`、`mednote` 等已不在 `~/tmp2`（`/tmp2` 會定期清）。若用戶問起這些，先查本機 `~/main/meow2/` 鏡像與 git remote。

本機 `~/main/meow2/` 是部分鏡像：code 走 mutagen 雙向同步、`PhysDreamer/data` 走 rsync（見本機 `scripts/`）。要動這些同步機制前先查相關 memory（`project-meow2-sync`）。

---

## 快速自檢（上去做事前可先跑）

```bash
ssh meow2 'source ~/.zshrc >/dev/null 2>&1; \
  echo "host=$(hostname)"; \
  nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv; \
  df -h /tmp2 | tail -1; quota -s 2>/dev/null | tail -1'
```

---

## 分享存取給別人

用 `guest` CLI（本機直接打，會自動 ssh 轉送）：每人一個 bwrap sandbox，看不到本帳號檔案，有 GPU/記憶體/CPU/期限限制。說明與安全測試見 `~/main/tools/guest-share/README.md`；改動 sandbox 後重跑 `tests/outside.sh`。
