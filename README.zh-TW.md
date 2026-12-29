# AI Ads Planner

[English](README.md) · **繁體中文** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**你的市場有多少 ChatGPT 廣告案例可參考？** 可以直接看[公開資料](skills/lslabs-ai-ads-planner/data/cases.json)，再用自己的成本和已結算訂單，算出還差幾筆才回本。

2026-12-25 的快照有 **214 筆報告，來自 173 個來源網址**。只有 **9 筆**同時提供點擊成本與按點擊計算的訂單轉換率。7 筆為零，有成交的 2 筆都缺花費。這 9 筆中有 6 筆電商案例，台灣電商為零。這組樣本無法預測你的報酬。[查看分母與來源](DATA.md)。

## 離線試算

解壓縮後，在專案根目錄用 Python 3.10 以上執行，不用另裝套件。第一行統計可比案例，第二行將虛構的台灣商店範例存入新資料夾。

```sh
python skills/lslabs-ai-ads-planner/scripts/cases.py --kind order --paired --format summary
python skills/lslabs-ai-ads-planner/scripts/strategy.py --example --out trial
```

**範例要多賣 50 筆才回本。** 預算 30,000 元，每筆訂單在扣除廣告費前貢獻 600 元。`trial/plan.txt` 顯示 `hold`，因為投放資格、訂單追蹤和試投上限都還沒確認。可以複製[範例](skills/lslabs-ai-ads-planner/examples/shop.json)換成自己的數字。`evidence.json` 含業務資料，請保留在本機。

## 安裝成指令

在新的虛擬環境中，於專案根目錄執行第一行。安裝時可能下載建置工具。後三行可在同一環境的任何目錄執行。

```sh
python -m pip install .
lslabs-ads-cases --kind signup --format csv
lslabs-ads-plan --example
lslabs-ads-benchmark --trade shop --budget 110 --margin 100 --spent 70 --results 1
```

最後一例已花 70 美元，成交一筆貢獻 100 美元，**扣廣告費後貢獻 30 美元**。還有 40 美元預算。如果花完整筆 110 美元，則需兩筆訂單才回本。[費用、名單與停損假設](skills/lslabs-ai-ads-planner/strategy.md)。

只有試算或規劃指令加上 `--live` 才會讀取 LS-Labs 公開頁面。程式不連廣告帳戶。需要文案可讓 AI 助理參考 [Skill](skills/lslabs-ai-ads-planner/SKILL.md) 起稿，程式負責檢查給定的素材與數字。

**已有廣告 CSV？** 解壓縮後，在本機打開[獨立報表工具](tools/adsbench/index.html)，可切換繁中與英文。[中文操作範例和 Node 指令](docs/zh-TW.md)。

[MIT 程式碼](LICENSE) · [CC BY 4.0 資料](DATA.md) · [隱私](SECURITY.md) · [如何貢獻](CONTRIBUTING.md)
