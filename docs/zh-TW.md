# AI Ads Planner

**先查市場有幾筆可比資料，再用自己的預算和每單能留下的錢，算出回本門檻。**

LS-Labs 開發的獨立工具，目前只支援 ChatGPT Ads。

[英文首頁](../README.md) · [案例來源](../DATA.md) · [試算方法](../skills/lslabs-ai-ads-planner/strategy.md)

## 先用一筆生意試試看

有 Python 3.10 以上即可試算。若想起草文案，也可讓 AI 助理參考 [Skill](../skills/lslabs-ai-ads-planner/SKILL.md)，例如這樣問。

> 我在台灣賣可以維修的通勤包，預算三萬元，每單扣掉變動成本剩六百元，沒有其他費用。寫兩組 ChatGPT 廣告，幫我判斷要不要試。先用離線資料。

**這次先保留三萬元。** 全額花完要多賣 50 筆才回本。離線的 214 筆公開報告中，9 筆同時有每次點擊成本與按點擊計算的訂單轉換率，沒有一筆同時符合台灣和電商。還要確認投放資格、追蹤以及第一輪願意承擔的上限。下列標題是草稿範例，程式本身不產生文案。

| 買家在想什麼 | 可先測的標題 | 商品頁要回答 |
|---|---|---|
| 天天背，壞了怎麼辦 | 可以維修的通勤包 | 哪些零件能修，條件是什麼 |
| 舊包拉鍊壞了 | 該換通勤包了嗎？ | 新包的維修選項和差異 |

## 驗算

```sh
python skills/lslabs-ai-ads-planner/scripts/cases.py --kind order --industry shop --paired --format summary
python skills/lslabs-ai-ads-planner/scripts/strategy.py --example --out trial
```

`trial/plan.txt` 是計畫，`evidence.json` 保留文案、計算結果與資料來源，`share.md` 只留公開案例統計與出處。請另存原始輸入檔，以便日後重算。預設離線。只有規劃或試算指令加上 `--live` 才會嘗試讀取公開資料，請看 `source.live` 確認使用哪一版。這是獨立開源專案，沒有連接廣告帳戶或自動花費的功能。

## 選用的成效表檢查

解壓後打開 [tools/adsbench/index.html](../tools/adsbench/index.html)，選「繁體中文」。[Zoopa 的四組公開資料](https://zoopa.es/en/geo-ai-visibility/chatgpt-ads-experiment-1124-euros/)合計每次點擊約 €0.19，指定西班牙的三組約 €1.29。投放設定不能證明點擊者實際在哪裡，沒有歸因到名單也不等於沒有效果。

匯入自己的 UTF-8 CSV，至少準備 `campaign,market,currency,spend,clicks`。欄名不同就選「配對欄位」，沒有市場或幣別時手動填入固定代碼。先看整理過的文字，再按比較。請先確認期間、層級、每列範圍互不重疊，移除總計列。

在專案根目錄用 Node.js 22.13 以上的 22.x 或 24.x 驗算兩份範例。

```sh
node review.mjs examples/agency.csv --map examples/agency.json --market ES --lang zh-TW
node review.mjs examples/settled.csv --market US --require-results --lang zh-TW
```

第二個例子選取兩組美國活動，合計花費 200 美元、100 次點擊、5 筆訂單。單次點擊 2 美元，單次成效 40 美元。拿掉 `--market US` 會混入未追蹤的加拿大活動，成效欄應留白，結束碼為 3。這是測試資料。

分享圖只留比值、列數和判讀理由。欄位配對檔會記錄欄名與固定代碼，完整 JSON 有客戶活動資料，請自行保管。要用公開案例估算回本門檻請見 [Python Skill](../skills/lslabs-ai-ads-planner/SKILL.md)。試算先扣費用，再用固定點擊單價向下取整。總預算除以每張訂單的毛利後向上取整。預算 256 美元、單筆毛利 180 美元，買到 100 次點擊時需要 2 張訂單，1.5% 的假設成交率仍低於 2% 門檻。舊試算的期望值另列在 `historical_calculator`。試算不能代表投資報酬、投放資格或未來成效。

[回到首頁](../README.md) · [資料欄位](report.md) · [LS-Labs 中文試算頁](https://lslabs.tw/chatgpt-ads-calculator/)
