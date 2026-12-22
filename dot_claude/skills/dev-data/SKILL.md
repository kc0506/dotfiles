---
name: dev-data
description: 使用者的開發用資料（國考課本／原文書、Goodnotes 講義與筆記、考古題、Complete Anatomy 3D 資產、各專案被 gitignore 的大型資料）的正本在 Google Drive 的 dev-data/，用 `devdata` CLI 查找、拉取、上傳。在工作站（ws1、meow2）或任何地方需要這類檔案、找不到某個專案的 raw／media／work 資料、或要把新資料放上雲端時，先讀這份。
---

# dev-data：開發資料放在哪、怎麼拿

程式碼在 GitHub（`kc0506/*`，多半是 private）。程式碼以外的資料，正本在 Google Drive 的 `dev-data/` 資料夾，
用 `devdata` CLI 存取（repo：`kc0506/dev-data`，Mac 上在 `~/main/tools/dev-data`）。

## 先看有什麼

```bash
devdata ls -l                 # 所有收藏與說明
devdata ls --repo loci        # 某個 repo 相關的資料
devdata find -i 'guyton'      # 用檔名找（regex），回傳「收藏 id、大小、路徑」
```

總覽也在 Drive 上的 `dev-data/INDEX.md`（`rclone --config ~/.config/devdata/rclone.conf cat devdata:INDEX.md`）。
每個收藏的完整檔案清單在 `dev-data/_index/manifests/<id>.tsv`。

## 拉下來用

```bash
devdata pull <id>                          # 整個收藏
devdata pull goodnotes '112-2/大體'        # 只拉某些子路徑（檔案或資料夾）
devdata pull <id> --dry-run                # 先看會拉什麼
```

- 預設位置 `~/tmp2/devdata/<id>/`（`DEVDATA_DIR` 可改）。**工作站 home 只有 2 GB，不要拉進 home。**
- 拉下來的是**副本**：不要在副本上改完就算數。產出寫回專案 repo，或之後用 `devdata push` 推回。
- ws1 和 meow2 的 `~/tmp2` 是各自的本機硬碟，不互通：在哪台跑就在哪台拉。
- **ws1 先 `source ~/tmp2/devtools/env.sh`**：ws1 上 mise 不能用，devdata、uv、rclone、pnpm 裝在 `~/tmp2/devtools/`
  （腳本 `kc0506/dev-data` 的 `scripts/ws1-devtools.sh`，可重跑）。
- Node 專案的 `pnpm install` 放 ws1 跑，不要在 meow2 跑（2026-12-22 兩次都讓整個帳號被砍，見 meow2 skill）。

## 已經還原好的工作區

| 位置 | 內容 | 怎麼來的 |
|---|---|---|
| ws1 `~/tmp2/anatomy-viewer` | kc0506/anatomy（3D 解剖 viewer）分支 `wip/snapshot-20261222` ＋ `anatomy-viewer-assets` | 依 `devdata ls -l` 裡該收藏的步驟 |
| ws1 `~/tmp2/complete-anatomy-extract` | kc0506/complete-anatomy-extract ＋ `complete-anatomy`（萃取產物） | 同上 |

工作區是可丟的副本，壞了就照 `devdata ls -l` 的步驟重建。

## 推上去（新增資料）

只在資料所在的主機（通常是 Mac）做：

1. 在 `~/main/tools/dev-data/collections.toml` 加一筆 `[[collection]]`，`description` 寫給 agent 看：裡面是什麼、什麼時候用。
2. `devdata push <id> --dry-run` 確認範圍，再正式推；推完會自動更新 INDEX.md、manifests 和推送紀錄（`_index/runs/`）。
3. commit 並 push `kc0506/dev-data`。

`push` 預設只新增、更新，不刪除 Drive 上的檔案；`--sync` 才會鏡像，刪掉的移到 `_trash/<時間>/`。
**不准放病人資料**；個人文件（合約、帳單、錄取通知）用 `exclude` 排除。

## 權限與故障

- 憑證是自建 OAuth client 的 `drive.file` 範圍：**只看得到 dev-data 自己上傳的檔案**，看不到使用者 Drive 的其他東西。
  所以 Drive 上既有的資料夾不能直接讀，要先列進 collections.toml，由 Mac `push`（會先用使用者原本的 rclone 設定下載）。
- 設定檔 `~/.config/devdata/rclone.conf`（600）。CSIE 工作站的 home 是共用 NFS，meow2 設好 ws1 也讀得到。
- `devdata status` 檢查設定、rclone、能否讀到 index。讀不到時：先確認 rclone 在 PATH（meow2 由 mise 提供；
  ws1 要先 `source ~/tmp2/devtools/env.sh`），再看 token 是否失效：
  失效就在 Mac 跑 `sh ~/main/.secrets/rclone/authorize-drive-file.sh`，再 `devdata setup` 並把 rclone.conf 複製到工作站（步驟見 repo README）。
- 安裝 CLI：`uv tool install git+ssh://git@github.com/kc0506/dev-data`（更新：`uv tool upgrade devdata`）。
