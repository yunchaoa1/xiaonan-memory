# 可打印文档：HTML → A4 PDF（中文 / 给凡哥打印用）

> 场景：凡哥说「帮我生成 PDF，我要打印」。本次产物＝面试题单（12 题、两页 A4）。
> 适用：清单 / 题单 / 一页纸 / 检查表 / 表格式方案 —— 要**排版好看且能打印**的中文文档。

**不要用 PDF 工具库直接画（reportlab 那类）做这种带层级的表格式文档** —— 排版成本高、中文要手配字体。**用 HTML + 无头浏览器打印**，CSS 控制一切，改内容只改 HTML。

---

## 一、写 HTML（要点）

```css
@page { size: A4; margin: 14mm 15mm 12mm 15mm; }   /* 页边距写这里，别用 body padding */
body { font-family: "Microsoft YaHei", "SimSun", sans-serif; font-size: 10.5pt; line-height: 1.6; color:#111; }
```

- **中文字体**：`Microsoft YaHei`（微软雅黑）本机一定有；正文字号 **10～10.5pt** 是打印可读下限，再小就不适合拿在手上看。
- **层次靠左边色条 + 缩进**，不靠字号堆叠：每条内容一个 `border-left: 3px solid <色>`，答法行 `margin-left: 20px`。
- **三档判断用 ○ / △ / ×**，不用 emoji —— emoji 在无头打印里可能掉字或变彩色方块。
- **别让小块被切到下一页**：条目容器加 `break-inside: avoid;`。

## 二、转 PDF（Windows · Edge 或 Chrome 都行）

```bash
"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" \
  --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="D:/Documents/我的文档/02_团队/招聘/xxx.pdf" \
  "file:///D:/Documents/我的文档/02_团队/招聘/xxx.html"
```

- **路径一律用 `C:/…`、`D:/…` 正斜杠原生路径**；HTML 用 `file:///` 前缀。**中文路径实测可用**，不用挪到临时英文目录。
- `--no-pdf-header-footer` 去掉页眉页脚（否则会印上日期和文件地址）。
- 控制台会刷一堆无关报错（QQBrowser importer / EDGE_IDENTITY / task_provider）—— **只看 `NNNNN bytes written to file …` 这一行就算成功**。
- 别把命令接在 `| tail` 后面判 exit code，那是管道的返回码，会误判。

## 三、验证（三件套，必须做）

```bash
# 1) 页数 + 尺寸
"/d/Hermes/venvs/media/Scripts/python.exe" -c "
from pypdf import PdfReader
r=PdfReader('xxx.pdf'); b=r.pages[0].mediabox
print('页数',len(r.pages),'尺寸',round(float(b.width)/72*25.4,1),'x',round(float(b.height)/72*25.4,1),'mm')
"
# 2) 渲染成图看排版
"/d/Hermes/venvs/media/Scripts/python.exe" -c "
import pypdfium2 as pdfium
pdf=pdfium.PdfDocument('xxx.pdf')
for i in range(len(pdf)):
    pdf[i].render(scale=115/72).to_pil().save(f'_pv{i+1}.png')
"
# 3) vision_analyze 逐页看：中文有没有方块/乱码、层级、色条缩进、有没有截断压边
```

- 依赖装在 **`D:\Hermes\venvs\media`** 这个独立 venv（`pypdf` / `pypdfium2` / `pillow`），**不要往 Hermes 主 venv 装**。
- 验完把 `_pv*.png` 删掉，别留中间产物在交付目录。

## 四、页面溢出怎么办（本次实测）

- 症状：A4 页数比预期多一页，最后几行被挤到第 2 页。
- **不要一味缩字号**（缩到 9pt 以下，凡哥拿在手上看着累 → 会被要求重排）。
- **正解：按大节强制分页**，让第 2 页从一个干净的位置开始：

  ```css
  h2.pb { page-break-before: always; break-before: page; margin-top: 0; }
  ```
  `<h2 class="pb">三、…</h2>`

- 本次的分页结果是：**第 1 页＝验真假 + 制衡能力（前半场用），第 2 页＝深度追问 + 收尾（后半程用）** —— 分页逻辑和服务于「他面试时怎么翻」对齐，不只是为了凑页数。
- 页面尺寸核对：A4 = 210 × 297 mm（PDF 里约 595 × 842 pt）。

## 八、Edge 直出 ＋ 一页定稿（会议要点单实测 · 不装任何依赖）

只求“HTML → 一页 A4 PDF”，不用 playwright：

```bash
"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" \
  --headless --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="D:/.../xxx.pdf" "file:///D:/.../xxx.html"
```

免依赖验证三招（本机常缺 pymupdf/pypdf 时用）：

```bash
# 1) 页数（纯字节匹配，零依赖）
python -c "import re;print(len(re.findall(rb'/Type\s*/Page[^s]', open('x.pdf','rb').read())))"
# 2) 版式目检：直接把 HTML 截成图，再 vision_analyze（比渲染 PDF 快）
msedge.exe --headless --disable-gpu --hide-scrollbars \
  --screenshot="D:/Hermes/cache/scratch/p1.png" --window-size=1000,1414 "file:///D:/.../xxx.html"
# 3) 文本核对走 pdftotext -layout（但 WPS/子集字体导出的中文抽不出来，别据它判内容缺失）
```

### 压到「就一页」的参数（密集要点单实测）

会议要点单这类**信息密度高、又必须一页**的版面，上表那套“只动 0.2pt”调不动，直接一档给到位：

```css
@page{size:A4;margin:9mm 12mm}
body{font-size:9.7pt;line-height:1.42}
h2{font-size:11.4pt;margin:7px 0 3px}
li>ul>li{font-size:9.3pt}     /* 二级条目 */
td,th{padding:2px 5px}        /* 表格最吃高度 */
```

实测：同样内容 11pt / line-height 1.72 / margin 14mm 时**两页**（第 2 页只剩收尾几行），换成上面这组＝**一页且可读**。优先压 `@page` 边距与表格 padding，再压正文字号；9pt 以下就该回去删内容而不是继续缩。

⚠️ PDF 里 `--no-pdf-header-footer` 必加，否则页脚会印上文件路径和日期，交给老板的东西不能带这个。

## 九、交付话术

报**完整绝对路径**（凡哥铁律），并交代三件事：
1. 几页、每页放什么（他能预判怎么翻）
2. 打印设置：**A4 / 缩放 100% /「实际大小」**，别选「适应页面」
3. 源文件路径也留下（「要改直接说，我改完重导」）

---

## 六、路线 B：Playwright 渲染（2026-11-23 实测 · 采购计划书 8 页 ＋ 周会要点单 1 页）

本机没 Edge 路径依赖、也没 pypdf 时走这条，控制更细（`@page` 全部生效）：

```python
from playwright.sync_api import sync_playwright
import pathlib, pymupdf
src = pathlib.Path("xxx.html").resolve()
out = pathlib.Path("xxx.pdf").resolve()
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page()
    pg.goto(src.as_uri())            # 用 as_uri()，别手拼 file:///
    pg.wait_for_timeout(800)
    pg.pdf(path=str(out), format="A4", print_background=True,
           margin={"top":"14mm","bottom":"12mm","left":"15mm","right":"15mm"})
    b.close()
d = pymupdf.open(str(out)); print("页数", d.page_count)
```

**逐页目检（比 pypdfium2 更省事，主 venv 装了 pymupdf 就够）**：

```python
for i, page in enumerate(d):
    page.get_pixmap(dpi=85).save(rf"D:\Hermes\cache\pdf_pv\p{i+1}.png")
```
→ 再 `vision_analyze` 一张张看：**中文有没有方块／文字有没有压边／表格有没有折行／有没有孤立标题**。
（中间图放 cache，别丢在交付目录。）

### 调到「正好 N 页」的实操循环（本次 8 页定稿用了 5 轮）

**一次只动两个变量**，每轮重渲染 + 数页数，别整段重排：

| 想要的效果 | 动哪里 |
|---|---|
| 少 1 页（末页只溢出 1–2 行） | 先动 `.foot`/末段的 `margin`、`padding`；再动正文 `font-size` **0.2pt**（10.6 → 10.4）、`line-height` 0.08（1.7 → 1.62） |
| 多填空、字更好读 | 优先放大 `.say`/要点块的字号与 `padding`，正文少动 |
| 页数还是一样 | **看第 2 页到底溢出了什么**（`pymupdf` 取 `d[1].get_text()`），往往只是一行页脚 —— 别去动正文 |

### 四个排版坑（本机实测，逐条踩过）

1. **孤立标题**：「六、采购方案」只剩标题在页底，内容全翻到下一页 → `h3{page-break-after:avoid}` ＋ 内容块 `page-break-inside:avoid`；章节开头要换页就显式 `class="pb"`。
2. **表格数值列折行**：`450 W` 被拆成两行、`CUDA 核心` 表头被拆字 → 给该列**显式列宽 + `white-space:nowrap`**；长文本列保持 `normal`。列宽总和别超 100%。
3. **页底大片空白**：某个大块 `page-break-inside:avoid` 被整体推到下一页 → 要么接受（章节结束的留白），要么把该块前面的小节拆出来填空；**别用缩字号去硬塞**。
4. **错字要逐页看才发现**：本次封面「报价以洽当日为准」漏了「谈」字——**只有渲染成图看出来**，纯 `pdftotext` 抽查容易漏。

## 七、环境不对时的两条兜底（先试这两招，别急着装东西）

**① 自带 chromium 缺失 → 改用本机已装的 Chrome/Edge**
症状：`playwright._impl._errors.Error: BrowserType.launch: Executable doesn't exist at …chromium_headless_shell-1248\…`（venv 升级/重建后常见）。
```python
b = pw.chromium.launch(channel="chrome")     # 或 channel="msedge"
```
两个浏览器本机都有（`C:/Program Files/Google/Chrome/Application/chrome.exe`、`C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe`）。
**不要去重下 chromium**，也不要改技能里已跑通的流程。

**② 一次性依赖用 `uv run --with`，不改环境**
症状：`ModuleNotFoundError: No module named 'docx'` / `'pymupdf'`，甚至 `No module named pip`。
```bash
uv run --with python-docx --python 3.11 gen_xxx.py      # 需要多个就 --with a --with b
```
比“先找带包的解释器、再 pip install、再改 venv”快一个数量级，也不污染主 venv。

**先搞清楚是哪个 python 在跑**：`python -c "import sys;print(sys.executable)"` —— PATH 里常有两个（Hermes 主 venv 与 uv 自带的），
同一个目录下上一次能 import 不代表这次也能。**换皮就换能力，别当成“包坏了”。**

**③ docx 与 PDF 两条路别强求统一**：要给别人改的给 `.docx`（`python-docx` 直出表格），要打印/看效果的给 `.pdf`（Playwright）。同一份内容两条都出，交付时说清哪个是源文件。

---

## 十、他说「你没改成」→ 先核 PDF 内容，再怀疑阅读器缓存

**现象**：同名文件已覆盖重导，他打开还是旧内容（PDF 阅读器缓存、或那个窗口一直开着没关）。我上一轮只回「我已经改了」，等于让他自己举证——错在这一步。

**核验顺序（三步，全部跑完再回话）**

```bash
# 1) 是否被占用（被占用时覆盖会失败或写到一半）
python -c "open(r'x.pdf','r+b').close(); print('没被占用')"
# 2) 重导后比对 mtime + 字节数（变化＝真写进去了）
ls -la --time-style=+%H:%M:%S x.pdf x.html
# 3) 抽正文核关键字（Edge 导出的 PDF 有 ToUnicode，中文能抽出来；pdftotext 对子集字体常是空白）
uv run --with pypdf --python 3.11 python -c "
from pypdf import PdfReader
t = PdfReader('x.pdf').pages[0].extract_text()
for kw in ['新版才有的句子','旧版才有的句子','页脚版次']: print(kw, '->', kw in t)"
```

- 第 3 步是唯一能**证明给他看**的：报「新句 True／旧句 False／共 1 页／xx KB／18:47 重导」，不要只说「已更新」。
- **`pdftotext` 抽不出中文≠内容缺失**（WPS 与子集字体导出常见），判内容只认 pypdf 抽文本或 openpyxl 读单元格；判版式只认截图。

**预防：页脚印版次**。凡是会改好几轮的打印件（要点单、题单、表），页脚固定放一行小字：

```html
<div class="foot">会后把录音发小南 → 纪要＋待办，交期登记进台账。
  <b style="color:#b03030">版次：11-30 18:52 第 2 版</b></div>
```

交付时说一句「打开看右下角有没有『第 N 版』，没有就是旧窗口」——省掉一整轮扯皮。

**覆盖失败时的退路**：另存 `xxx_新.pdf` → `mv -f xxx_新.pdf xxx.pdf`；别在原地反复重试。
