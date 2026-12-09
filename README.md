# MathGenerator

數學題庫生成器（V18）與展開式生成器。

## Windows 開發環境
1. 電腦須已有 Python 3（含 tkinter）；不會重新安裝 Python。
2. 雙擊 `setup.cmd`：建立或沿用 `.venv`、安裝 SymPy、修復全域 pip、安裝缺少的 MiKTeX、寫入使用者 PATH。
3. 重新開啟 PyCharm，選擇 `.venv/Scripts/python.exe` 作為專案直譯器。
4. 在 MiKTeX Console 啟用自動安裝缺少的套件。
5. 執行 `question_generator_v18.py` 或 `expansion_generator.py`。

## Windows EXE 打包
雙擊 `build.cmd`，會安裝 PyInstaller 並產生 `dist/MathGenerator.exe`、`dist/ExpansionGenerator.exe`。需在 Windows 執行，不能直接用 Linux 產生 Windows EXE。

發佈 dist 中兩個 EXE、MiKTeX 安裝腳本與所需 Preset JSON。EXE 使用者不需要 Python，但 PDF 編譯仍需要 MiKTeX 或其他提供 pdflatex 的環境。雙擊 `install_miktex.cmd` 即可安裝缺少的 MiKTeX；已有編譯器則跳過。安裝後重新開啟程式以更新 PATH。

## 設定
一般 Python 執行時設定 JSON 放在程式旁，EXE 執行時放在 EXE 旁（需有寫入權限）。已有個人 Preset 請自行複製到對應目錄，本專案未附使用者的本機 Preset。

## GitHub
提交源碼、設定範例及腳本；build、dist、個人設定與 PDF 排除。EXE 建議透過 Releases 發布。
