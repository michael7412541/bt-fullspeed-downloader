# BT 全速下載器（aria2 + Web UI）

零第三方 Python 套件依賴、以 **aria2** 為底層引擎的 BT / 磁力連結全速下載工具，內建深色模式本機網頁介面與「自動安裝 `aria2` + 一鍵啟動」腳本。

## 一鍵快速啟動（自動安裝 aria2）

1. 點擊本頁面右上角 **Code → Download ZIP**（或 `git clone`）下載並解壓縮。
2. 依照你的作業系統執行：
   - **Windows**：直接雙擊 `start.bat`（會自動下載官方 `aria2c.exe` 至 `bin/` 並開啟瀏覽器）。
   - **macOS / Linux**：在終端機執行：
     ```bash
     chmod +x start.sh
     ./start.sh
     ```
     （若尚未安裝 `aria2`，腳本會自動透過 Homebrew / apt / dnf / pacman 安裝並啟動）
3. 啟動後瀏覽器會自動開啟 `http://127.0.0.1:8080`。
4. 建議先點擊右上角 **「🚀 更新極速 Trackers」**，接著即可貼上 `magnet:?xt=...` 磁力連結或拖曳 `.torrent` 檔案開始全速下載！

## 核心特色

- **全速下載調校**：預設不限速（`max-overall-download-limit=0`）、16 執行緒分塊、不限制單任務 Peer 數（`bt-max-peers=0`）、啟用 DHT / DHT6 / LPD / PEX。
- **一鍵更新極速 Trackers**：自動從公開來源抓取最新高速 Tracker 清單並即時熱套用，不需重啟任務。
- **支援磁力連結與 `.torrent` 檔案**：支援多行批次貼上磁力連結，或拖曳 `.torrent` 檔案上傳。
- **斷點續傳與進度保存**：自動儲存 `aria2.session`，關閉再開啟可無縫接續未完成任務。
- **即時 Web 管理介面**：即時顯示總上下傳速度、各任務進度條、Peer/Seed 數量、剩餘時間（ETA）與引擎設定。
