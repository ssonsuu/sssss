# MathGenerator

V18 題庫生成器與展開式生成器。

## Windows 開發
- 已安裝 Python 3.10+（含 tkinter）；setup 不會下載 Python。
- 雙擊 setup.cmd：偵測 Python、修復 pip、寫入使用者 PATH、建立或沿用 .venv、安裝依賴、安裝缺少的 MiKTeX、啟用自動套件下載並試編譯 PDF。
- 不需要 PDF 時可在 CMD 執行 `setup.cmd -SkipLatex`。
- 重新啟動 PyCharm，將直譯器設定為 `.venv\Scripts\python.exe`。
- 若虛擬環境失效，舊環境會改名備份，不會刪除。
- 若使用者 PATH 已寫入但舊程式找不到指令，請重新啟動程式或登出登入。Machine PATH 仍可能有較高優先級的其他版本。

## 打包
雙擊 build.cmd。使用專案 .venv 安裝 PyInstaller，檢查依賴、執行 smoke_test.py，再打包兩個 EXE。兩者完成後才更新 dist；舊 dist 保留於 build/stage-*/previous-dist。release 內會生成具時間戳的 ZIP。

打包會複製存在的題型及出題 Preset JSON；發布前請確認沒有私人資料。舊 dist 內的個人設定不會自動加入發行包。

## 使用者
發行 ZIP 內含兩個 EXE 及獨立 MiKTeX 安裝腳本。EXE 不需 Python，但 PDF 仍需 LaTeX。設定與 Preset 寫在 EXE 旁，請放在可寫入目錄。

## GitHub
提交源碼、安裝與打包腳本、共用 Preset。忽略 .venv、build、dist、release 與個人記憶。
