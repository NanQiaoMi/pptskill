# PPT 設計師 Skill — 設計藍圖

## Context
你想要一個在 Claude Code 裡運行的 skill：把文檔、文字、文段或網頁變成**有專業設計感的原生 .pptx**。它要做到：先跟用戶把結構和內容對齊，再定風格（參考圖或預設風格），然後像設計師一樣逐頁設計排版、素材（結合圖片生成）、裝飾細節和動畫。動畫要能套用不同的「動態語言」（仿 Apple / Google / Claude）。

目前狀態：`/Users/maomaodexiaomaomao/Projects/pptskill` 是空資料夾，還不是 git 倉庫。本機有 Python 3.9、Node；**沒有** LibreOffice / PowerPoint / Keynote（所以還沒法把 pptx 渲染成圖片做自檢）。本地生圖網關 `http://localhost:8000/v1` 可用（OpenAI 兼容，有 gpt-image-2 ~ 2.6 系列）。

已確認的決定：只交付原生 .pptx；生圖走本地網關；運行環境 Claude Code；本輪先出藍圖，不寫代碼。

---

## 一、核心思路：把「設計師的工作方式」拆成 7 個階段 + 4 道用戶審核關

```
輸入 → ①解析 → ②訪談 → ③大綱【G1 審內容】 → ④風格【G2 選風格】
     → ⑤分鏡設計【G3 審分鏡預覽】 → ⑥素材生成 + 建構 pptx → ⑦渲染自檢【G4 終審】
```

每個階段產出一個文件，存在 `work/<deck名>/` 下。好處：任何一步不滿意都能只重做那一步，不會整份推倒。

| 階段 | 做什麼 | 產出文件 |
|---|---|---|
| ① 解析 | 讀 PDF/DOCX/MD/純文字/網頁 URL，抽出段落、標題層級、數據、引言、圖片 | `source.md` |
| ② 訪談 | 問用途（路演/匯報/教學/發佈會…）、觀眾、時長、頁數、語氣、必須保留的內容、品牌限制 | `brief.json` |
| ③ 大綱 | 按「敘事弧」重組內容（不是照抄原文分段）：每頁一個核心觀點 + 支撐內容 + 內容類型（數據/對比/流程/引言/圖像主導…） | `outline.md` → **G1：用戶逐頁審** |
| ④ 風格 | 用戶上傳參考圖 → Claude 讀圖提取色板/字體氣質/密度/留白；或從預設風格庫選。給出 3 個候選，每個用 gpt-image 生成一張「封面樣稿」放進對比頁 | `style-tokens.json` → **G2：用戶選定** |
| ⑤ 分鏡 | 逐頁決定版式原型、網格位置、層級、裝飾、圖片需求（含生圖 prompt）、動畫序列 | `storyboard.json` + HTML 分鏡預覽 → **G3：用戶審** |
| ⑥ 建構 | 生圖 → 圖片後處理 → python-pptx 排版 → 注入動畫/轉場 XML | `deck.pptx` |
| ⑦ 自檢 | 渲染成 PNG，Claude 看圖按「設計檢查清單」挑問題並自動修，最多 2 輪 | `qa-report.md` → **G4：終審** |

### G3 的「簡單可視化」
用戶要求在定稿前看到每頁大概內容和動畫。做法：從 `storyboard.json` 生成一個本地 HTML 分鏡板（每頁一張線框卡片：網格、文字塊、圖片佔位、裝飾位置，旁邊列出動畫時間軸，如「0ms 標題淡入上移 → 120ms 副標 → 400ms 圖片 Morph 放大」）。這只是審核工具，不是交付物，所以不違背「只要 .pptx」。

---

## 二、設計感從哪裡來（避免「基礎圖像拼接」）

靠的是**約束 + 規則庫 + 看圖自檢**，而不是讓模型自由發揮。

### 1. 設計規範庫（`references/`，按需載入）
- `layout-archetypes.md`：約 20 種版式原型，基於 16:9 的 12 欄網格 + 8pt 基線。例：大字宣言頁、左文右圖、全幅圖+疊字、三欄對比、大數字 KPI、時間線、引言頁、章節分隔、圖文錯位、留白聚焦… 每種寫明適用內容類型、網格座標、最多字數、圖片比例。
- `typography.md`：字級階梯（如 1.25/1.333 比例）、中英文字體搭配、行高、字距、每頁字數上限、標題斷行規則（避免孤字）。
- `color.md`：從主色推出 60/30/10 配比、中性灰階、對比度 ≥ 4.5:1 校驗。
- `decoration.md`：克制的細節手法 —— 細線分隔、頁碼/章節標記、大號底紋數字、漸變光暈、顆粒質感、圖片遮罩與裁切構圖（三分法、留出文字安全區）。
- `anti-patterns.md`：明確禁止的「業餘感」做法 —— 居中堆砌、超過 3 種字號以上的混亂、圖片隨便拉伸、裝飾圖標滿天飛、每頁都用不同動畫、飛入/旋轉/彈跳等。
- `design-systems/apple.md`、`google-material.md`、`claude.md`：三套設計語言的排版+配色+動態規範（見第三節）。
- `style-presets/`：8–12 個精選風格（如 Swiss 極簡、暖色編輯風、深色科技、柔和漸變、雜誌大圖…），每個是一份 `style-tokens.json` + 說明。④ 階段也會用 WebSearch 調研當前優秀設計案例來補充靈感，但最終落地成 tokens。

### 2. 圖片生成要「被設計」
- **藝術指導統一**：每份 deck 有一段固定的 style suffix（光線、材質、色調、鏡頭語言），所有生圖 prompt 都帶上，保證整份風格一致。
- **按版式生成**：分鏡已決定圖片尺寸比例和「文字要疊在哪一側」，prompt 裡明確要求該區域留白/暗部，避免文字壓在雜亂背景上。
- **用途分類**：主視覺圖、抽象紋理背景、概念插畫、圖標組（同一 prompt 系列批量生成保證一致）。
- **後處理**（Pillow）：按構圖重點裁切、統一調色（往品牌色偏移）、加暗角/漸變遮罩、壓縮體積。
- 每張圖生成 2 個候選，Claude 看圖選更好的那張；不合格就改 prompt 重生（限次）。

### 3. 看圖自檢閉環（最關鍵）
⑦ 階段把 pptx 渲染成 PNG，Claude 逐頁對照檢查清單：對齊、間距一致、文字溢出、層級是否清楚、圖文衝突、對比度、整份節奏（不要連續 3 頁同版式）。發現問題 → 改 `storyboard.json` → 重建。
> ⚠ 需要安裝 LibreOffice + poppler 才能渲染（見第六節風險）。

---

## 三、動畫系統（原生 .pptx 能做到的最好程度）

python-pptx 本身不支持動畫，所以要**直接寫 OOXML**（`<p:timing>` 動畫樹、`<p:transition>` 轉場）。可用的關鍵能力：

- **Morph（平滑）轉場**：PowerPoint 2019+/365 支持，是實現 Apple「Magic Move」式共享元素過渡的核心 —— 相鄰兩頁同名元素（命名用 `!!hero` 規則）會自動補間位置、大小、顏色。寫入時用 `mc:AlternateContent` 包一層，不支持的軟件退回淡入淡出。
- **自定義緩動**：每個動畫可設 `accel`/`decel` 和精確毫秒時長，近似實現 ease-out / emphasized 曲線。
- **逐詞/逐段揭示**：文字可按詞或段落依次出現，並設錯開延遲（stagger）。
- 可組合：淡入、縮放、位移路徑、透明度強調。

### 三套「動態語言」預設（`references/motion/*.md` + `scripts/motion_presets.py`）

| | Apple | Google Material 3 | Claude |
|---|---|---|---|
| 性格 | 沉穩、精確、電影感 | 有目的、空間連續 | 安靜、溫暖、思考感 |
| 主轉場 | Morph 共享元素 | Morph（容器變形）/ 共享軸：淡入+30px 位移 | 柔和淡入（較長） |
| 元素進場 | 淡入 + 從 96% 放大到 100%，500–700ms，強 ease-out | 淡入 + 上移，300–500ms，emphasized 曲線 | 淡入 + 上移 8–12px，600–800ms，逐詞揭示用於金句 |
| 錯開 | 80–100ms | 50–80ms | 120–150ms |
| 禁止 | 彈跳、旋轉 | 無目的的裝飾動畫 | 任何快速或花哨效果 |

**動畫編排規則**：每頁最多 1 個「主角動畫」；順序跟閱讀層級走（標題 → 主視覺 → 支撐內容）；同一份 deck 只用一套動態語言；章節切換才用較強轉場。

> ⚠ 限制：Keynote 和 WPS 對 Morph 支持不完整；LibreOffice 渲染時看不到動畫（只能靠 XML 校驗 + 用戶在 PowerPoint 裡實際播放驗證）。

---

## 四、Skill 目錄結構

```
pptskill/
├── SKILL.md                     # 主流程編排：7 階段、4 道審核關、何時載入哪份 reference
├── references/
│   ├── interview-questions.md   # 按用途分類的訪談問題庫
│   ├── narrative-patterns.md    # 敘事結構（問題-方案-證據、SCQA、產品發佈會…）
│   ├── layout-archetypes.md
│   ├── typography.md / color.md / decoration.md / anti-patterns.md
│   ├── design-systems/{apple,google-material,claude}.md
│   ├── motion/{apple,material,claude}.md
│   ├── style-presets/*.json + README.md
│   └── qa-checklist.md
├── scripts/
│   ├── ingest.py                # 文檔/網頁 → source.md
│   ├── imagegen.py              # 調本地網關 gpt-image，帶重試、候選、緩存
│   ├── image_post.py            # 裁切、調色、遮罩
│   ├── storyboard_preview.py    # storyboard.json → HTML 分鏡板
│   ├── build_deck.py            # storyboard.json + tokens + 圖片 → pptx（版式引擎）
│   ├── animate.py               # 注入 <p:timing> / Morph 轉場 XML
│   ├── motion_presets.py        # 三套動態語言參數
│   ├── render.py                # pptx → PDF → PNG（LibreOffice）
│   └── validate.py              # schema 校驗、XML 校驗、文字溢出估算
├── schemas/{brief,style-tokens,storyboard}.schema.json
└── tests/                       # 對腳本的單元測試 + 樣例輸入
```

`storyboard.json` 是全流程的「設計稿」，每頁結構大致為：版式原型、網格座標的元素列表（文字/圖片/形狀/裝飾，帶 Morph 名）、生圖 prompt、動畫序列（元素、效果、延遲、時長、緩動）、轉場類型。

---

## 五、分階段實現（藍圖確認後）

1. **M1 骨架**：git init、私有倉庫、venv（python-pptx、Pillow、httpx、trafilatura/pypdf/python-docx）、schemas、SKILL.md 主流程。
2. **M2 內容鏈路**：ingest → 訪談 → 大綱（G1）。
3. **M3 版式引擎**：8 個最常用版式原型 + tokens → 靜態 pptx；渲染自檢跑通。
4. **M4 風格與生圖**：風格預設庫、參考圖提取、imagegen + 後處理、G2 樣稿對比。
5. **M5 動畫**：Morph + 三套動態語言注入，在 PowerPoint 實際播放驗證。
6. **M6 分鏡預覽 + 自檢閉環**：G3 HTML 分鏡板、qa-checklist 自動修正。
7. **M7 補齊**：版式擴到約 20 種、更多風格、端到端樣例 deck 3 份（不同用途/風格）。

---

## 六、風險與需要你配合的事

- **渲染自檢依賴 LibreOffice**：建議 `brew install --cask libreoffice` + `brew install poppler`（約 1GB）。沒有它就只能靠你手動打開看，設計質量會明顯打折。
- **動畫最終驗證需要 PowerPoint**：Morph 和自定義緩動只能在 PowerPoint 365/2019+ 裡看效果，本機目前沒裝。
- **字體**：pptx 無法可靠嵌入字體。默認選系統自帶字體（蘋方 / 思源黑體 / SF / Inter 需安裝），在 deck 裡寫明所需字體。
- **內容外發**：文檔內容會作為 prompt 發給本地網關（後面接的是第三方模型），敏感資料請先留意。
- 預設風格「仿 Apple / Google / Claude」只學習其設計原則和動態語言，不複製其商標、圖標或專有字體。

## 驗證方式（實現階段）
- 單元測試：schema 校驗、版式座標計算、動畫 XML 生成（對照 PowerPoint 導出的標準 XML 片段）。
- 端到端：用 3 份不同類型樣例（一篇網頁文章、一份 PDF 報告、一段純文字）跑完整流程，產出 pptx → 渲染 PNG 對照 qa-checklist；在 PowerPoint 中播放檢查動畫與 Morph。
- 打開兼容性：PowerPoint、Keynote、WPS 各打開一次，確認不報錯、退化可接受。
