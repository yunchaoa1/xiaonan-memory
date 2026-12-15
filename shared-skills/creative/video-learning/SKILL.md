---
name: video-learning
description: 凡哥发抖音/B站/YouTube 链接要学习拉片时加载。抖音固定先用 wigolo fetch 抓 douyin.com/video/<id>（见 references/douyin-capture.md），别上 camoufox。Learn from video content — download, extract frames, analyze visually, synthesize into documentation. Use when the user shares a video link or asks you to study a video for pipeline/knowledge integration.（中文触发：从视频学习内容（下载、抽帧、分析、总结）时加载）
platforms: [windows]
---

# Video Learning Workflow

Use this skill when the user wants you to learn from a video (tutorial, lecture, demo) and integrate the knowledge into existing pipelines or documentation.

## Trigger conditions

- User shares a Douyin/Bilibili/YouTube link and asks you to study it
- User downloads a video for you to learn from
- User mentions "学习这个视频" / "看这个视频" / "固化到管线"

## Workflow (ordered)

### 1. DOWNLOAD (if not provided as local file)

**先读页面正文 —— 大多数教程/科普视频根本不用下**（实测，最省时的一步）：

- **「章节要点」**是平台自动生成的章节摘要，`inner_text("body")` 里直接就有每章标题 + 一段说明。四步流程、关键时间点全在里面，**比逐帧 OCR 快一个数量级**，也不用 ASR。
- **`douyin.com/user/self?...&modal_id=<id>`（个人页/点赞页带弹窗）**：页面正文里带着整个列表每条作品的完整文案 + 话题标签 + 数据，目标那条直接可读。
- 只有「界面上的具体参数、屏幕上滚动的代码、手把手操作的细节」才必须抽帧。

**顺序固定：读正文 → 够用就到此为止 → 不够再下视频抽帧。** 先抽帧再看文本是白干。

**抖音视频比 CDP 更短的一条下载路（实测可用）**：页面已经在浏览器里打开时，直接在 DOM 里取带签名的 CDN 直链，再带 referer 下载，不用去翻 network 记录：

```python
direct = js("document.querySelector('video').currentSrc")
```

```bash
curl -sL -A "<浏览器 UA>" -e "https://www.douyin.com/" -o out.mp4 "<直链>"
```

直链带过期时间（URL 路径里那段十六进制就是），**拿到就立刻下**，隔一轮回来就是 403。下完 `ffprobe` 核时长和分辨率，确认是不是那一条再说。

**PITFALL: Do NOT blindly try random CLI tools.** Search first or ask the user what tool they prefer.

- Preferred: IDM (Internet Download Manager) — browser extension, one-click
- CLI fallback: `yt-dlp` if installed
- **B站 412 先升级 yt-dlp，别急着换工具**（2026-09-09 实测）：旧版 yt-dlp（2026.6.9）抓 B 站报 `HTTP Error 412: Precondition Failed`，`uv pip install -U yt-dlp` 到 2026.8.19+ 即直接下载成功（官方已修 B 站 412）。cookie 导出（`--cookies-from-browser edge/chrome`）在浏览器运行时锁库会失败，是绕路不是正解。
- **PITFALL (Windows/MSYS 路径坑，2026-09-09 实测)**：yt-dlp 是 Windows 原生程序，`-o "/d/数字资产/..."` 这类 MSYS 路径会被当成相对路径解析（`\d\...`）→ 文件写错位到 `C:\d\...`。给原生程序传路径一律用 `C:/...` 形式，或先 `cd` 到目标目录再用相对文件名。
- B站-specific: `bilix` may work when yt-dlp is blocked
- **B站搬运号多，下完先抽 2–3 帧验证是不是那部片**（实测踩过）：同一部剧在 B 站有六七个搬运版，时长从 22:32 到 48:15 不等，标题照抄但内容可能拼的、开头挂一段与剧情无关的空镜。**下完别直接抽全片**——先 `ffmpeg -ss 60 -ss <中段> -ss <靠后> -frames:v 1` 抽三张用 vision 认一眼人物，确认真是那部再全片抽帧。否则抽完一整套才发现是错的片子，白干一轮还得重下。
- **抖音（Douyin）：yt-dlp 走不通，改走 CDP 抓流（2026-09-21 全链跑通）**。抖音接口带反爬签名（a_bogus / X-Bogus + ttwid），yt-dlp 报 `HTTP Error 403: Forbidden` → `Fresh cookies (not necessarily logged in) are needed`；`--cookies-from-browser chrome` 在 Chrome 运行时锁库失败（`Could not copy Chrome cookie database`），Edge 能读出 cookie 但抖音照样 403——**这是签名问题，不是 cookie 问题，别在 cookie 上反复试**。另注：`douyin.com/jingxuan?modal_id=<id>`（精选页形态）yt-dlp 直接报 `Unsupported URL`，得换成 `douyin.com/video/<id>`。
  **可行路径**：起一个带远程调试端口的 Chrome 实例 → playwright `connect_over_cdp` 驱动它打开视频页 → 从 network 记录里取**带签名的 CDN 直链** → curl 下载音/视频流 → ffmpeg `-c copy` 合流 → 之后照常 ASR + 抽帧。完整命令见 `references/douyin-capture.md`。
  **前置条件（后加的，比抓流更重要）**：那个 Chrome 必须带**已登录态的 profile**。未登录 profile 无论无头还是有界面，页面都只停在“视频数据加载中”，media 直链一条都不出现。所以开跑前先 `inner_text("body")` 探一下：拿到真实标题就继续，还是空壳就直接请凡哥在窗口里扫码（详见正文 pitfall 5）。
- **IF multiple tools fail**: suggest the user install IDM (internetdownloadmanager.com) or download via app → transfer to PC
- **PITFALL: Do NOT spend excessive time on download attempts.** If 2-3 tools fail, report the blocker and suggest alternatives.

Save to: `D:\SDkecheng\小南学习课堂\` or user-specified path.

### 2. EXTRACT FRAMES

Use ffmpeg to extract frames at regular intervals:

```bash
mkdir -p "<output_dir>/frames"
ffmpeg -i "<video_path>" -vf "fps=1/15" -q:v 2 "<output_dir>/frames/frame_%03d.jpg" -y
```

- `fps=1/15` = one frame every 15 seconds. **按视频长度调密度**（2026-09-11 实测）：
  | 视频长度 | 采样密度 | 说明 |
  |---|---|---|
  | ≤ 2 分钟（短视频/竖屏教程） | **`fps=1/1.8`**（≈1.8 秒/帧） | 默认 1/15 只会出 3–4 帧，**整段过程全部漏掉**。51 秒的视频用 1.8s/帧 出 28 帧刚好覆盖全过程 |
  | 2–15 分钟 | `fps=1/5` ~ `fps=1/8` | 步骤型教程 |
  | > 15 分钟 | `fps=1/15` ~ `fps=1/30` | 讲座/长课，靠转写兜底 |
- Use Windows absolute paths for vision_analyze compatibility

**⚠️ 短教程必须"画面 + 口播"一起读，缺一必漏**：本例 51 秒视频里，**方法只在口播里**（"减去一笔 → 这就是特斯拉的 logo"），**成品形态只在画面里**（方框内建筑式图形 + 锁标 + 发光字实景）。只转写会不知道长什么样，只看帧会不知道思路。两个都要。

### 3. ANALYZE CONTENT (choose method)

**Method A: Audio Transcription (PREFERRED for tutorials/lectures)**
For videos where the primary content is spoken — tutorials, lectures, courses — extract audio and transcribe:

**⚠️ 先算时长再决定转不转全片（凡哥 2026-09-18 当场催问『这么长时间吗？』）**——medium int8 CPU 约 **0.6× 实时**（424s 音频 ≈ 265s 转写），**58 分钟音频 ≈ 36 分钟**，用户等不起、也不会告诉你他在等。
1. **开跑前先 `ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 <file>` 拿到分钟数**，把预计耗时一句话告诉凡哥，别默默挂后台。
2. **> 15 分钟的视频：先抽帧定位关键段，只转那一段**（本例 22 分钟教程，关键信息集中在 16:05–18:15；`ffmpeg -ss <起> -to <止> -i a.m4a seg.m4a` 后只转 seg）——比全片快一个数量级。**视频页的章节时间轴**（`inner_text("body")` 里的 `00:30 冲突驱动型开场 / 01:56 …`）就是现成的索引，先拿它定区间。
3. **教程类优先读画面**：界面截图/参数表/下拉值往往比口播更精确——`抽帧 → ffmpeg xstack 拼宫格 → vision 逐字读`，几秒出结果（本次教学视频里"二采为什么会暴显存"的关键设置就是这么读出来的）。
4. 必须后台跑就 `notify_on_complete=true`，并主动报「还要多久 / 当前到哪」。

```bash
# Step 1: Extract audio to WAV
ffmpeg -i "<video>" -vn -acodec pcm_s16le -ar 16000 -ac 1 "temp_audio.wav" -y

# Step 2: Install faster-whisper (2026-09-09 实测推荐：比 openai-whisper 快数倍，CPU int8 medium 转中文 15.8 分钟视频 ≈12 分钟)
uv pip install faster-whisper

# Step 3: Transcribe (medium for Chinese; 模型从 HF 下载——直连被墙就加 HF_ENDPOINT 走国内镜像 hf-mirror.com)
export HF_ENDPOINT=https://hf-mirror.com
python -c "
from faster_whisper import WhisperModel
model = WhisperModel('medium', device='cpu', compute_type='int8')
segments, info = model.transcribe('temp_audio.wav', language='zh', vad_filter=True)
for s in segments:
    print(f'[{s.start:.1f}-{s.end:.1f}]', s.text)
"
```

- **模型下载被墙**：`huggingface_hub` 读 `HF_ENDPOINT=https://hf-mirror.com` 环境变量（国内镜像，直连可用）——whisper 等一切 HF 模型同理。
- **不要浪费时间抓 B 站字幕接口**：UP 无 CC 字幕时 `x/player/v2` 返回 `subtitle 数为 0`；音频转写是完整内容的正解。
- 转写结果要带时间戳分段（`[s.start-s.end]`），便于对齐帧号定位关键画面。

**Method B: Frame Analysis (fallback for visual-heavy content)**
Use when the video is primarily visual (UI demos, ComfyUI workflows, drawing tutorials).

**PITFALL: Do NOT try to extract subtitles/transcripts from Chinese video platforms.** B站 API is frequently blocked, and subtitle extraction rarely works. Use vision_analyze on extracted frames instead.

- Load key frames with `vision_analyze` using **full Windows paths** (e.g., `D:\SDkecheng\...\frame_001.jpg`)
- Ask for "完整文字" (complete text) on each frame
- Batch multiple frames in parallel (up to 6 per turn)
- Focus on frames likely to contain key content (title slides, step overviews, examples, tool interfaces)

**Note:** `vision_analyze` needs absolute Windows paths (`D:\...`), NOT MSYS paths (`/d/...`).

**学"AI 像真人"的参考片（表演/自然感拆解）**：走 `references/reference-film-teardown.md` 专项方法（等间隔扫描 → ASR 统计 → 关键段 6fps `tile` 宫格逐帧 → 判读原则）。**两条判读铁律（凡哥 2026-09-24 纠正）**：① "对焦听者"=叙事驱动（只在需要交代听者反应时用，不是有听者就拍听者）；② 微表情=准确对应当下情绪（不是一律克制）。

### 4. SYNTHESIZE

- Identify structure: problem → steps → examples → summary
- Extract actionable rules, checklists, templates
- Map to existing pipeline stages

**教程类（方法/提示词公开型）学习纪律（2026-09-24 三连实测：AI角色真实感／空间拓扑账本／好莱坞开场）**：
1. **先读页面文本再抽帧**：方法常直接写在标题+简介里（如"空间拓扑账本写5层：固定地标、相对方位、通行路径、镜头轴线、出入口状态"）——页面文本+口播+画面三件套都要，别一上来狂抽帧。
2. **界面里的提示词逐字抠**：抽高清帧放大读界面文字；分页面板**每页都读**（01/03…03/03、"EXACT PROMPT"这类尾页常是完整版）；BEFORE/AFTER 改写板照抄全文进笔记。
3. **与自家 skill 逐条对比**，分三类："真新／半新／已有（互相印证）"——凡哥固定会问"和我们之前的 skill 比，新学了什么"。
4. **落地先报批**：改哪个 skill、加什么内容，先报方案、等凡哥批准再动手；凡哥说"你只需要学习X"时，把范围收在 X 内，不发散。

### 5. DOCUMENT & UPDATE

- Write structured documentation to the appropriate pipeline directory
- Update DASHBOARD.md to reflect completion
- Update memory log for the day

## Common pitfalls

1. **"瞎猜脑补" trap**: When a tool fails, search for alternatives rather than guessing. The user values efficiency over exhaustive exploration.
2. **Subtitle tunnel vision**: Don't waste time trying to extract CC/subtitles. Vision_analyze on frames is more reliable.
3. **Path formats**: vision_analyze requires Windows absolute paths. MSYS `/d/...` paths will fail with "Invalid image source".
4. **B站 anti-bot**: B站 frequently blocks CLI downloaders and API calls. Browser-based IDM is more reliable.
5. **抖音不要用 yt-dlp 硬碰**：403 是**签名**问题，补 cookie 解决不了（Chrome 运行时 cookie 库还锁着）。直接走 CDP 抓流，见 `references/douyin-capture.md`。
   **2026-12 起再 + 一道登录墙**：未登录访客的 `douyin.com/video/<id>`、`douyin.com/user/<sec_uid>` 一律只回 `app_shell`（正文只有“视频数据加载中”+ 扫码登录框，页内加载 `rcm-nocaptcha` / `webmssdk` 无感验证）。**wigolo（stealth/default/命令行）、iesdouyin 分享页、headless Chrome、有界面但全新 profile 五种都试过，全部空壳。**
   **先试这条（省掉请凡哥扫码）：`browser_exec(local=true)`** —— 它驱动凡哥自己那个 Chromium profile（自带登录态），打开 `douyin.com/user/<sec_uid>` 直接拿全：粉丝/获赞/作品数/简介/置顶 + 作品列表（`document.querySelectorAll('a[href*="/video/"]')` 取链接+文案）+ 视频页 `inner_text` 里的「章节要点」。实测走通。
   只有 local 也空壳时才请凡哥在窗口里扫码；别在无头浏览器上换花样。
   **抖音分享短链（`v.douyin.com/xxxx`）先用 `curl -sIL` 看 302 的 `Location`**：分享链接常常指向**用户主页**（`iesdouyin.com/share/user/<sec_uid>`）而不是单条视频 → 拿 `sec_uid` 拼 `douyin.com/user/<sec_uid>` 才能读作品列表；单条视频走 `douyin.com/video/<id>`。
6. **先读页面文本再抽帧**：视频页 `inner_text("body")` 常自带简介 + 章节时间轴；拿它对时间点抽"要点页"，比等间隔狂抽省几倍 vision 调用。接触表拼图注意 `xstack` 与 `-vf scale` 不能混用（详见 reference）。
7. **别把整部长教程丢给 ASR**：先报 ETA、或只转关键段（见 Method A 的时长纪律）。凡哥会直接问『这么长时间吗？』——**沉默的长任务＝体验失败**，不是"后台在跑就行"。
8. **「内容由AI生成」标签 ≠ 视频是 AI 做的**：它在抖音视频页里紧贴在「章节要点」块之后，是平台给**AI 生成的章节摘要**打的标注。别拿它当"这个视频是 AI 数字人/AI 批量生成"的证据。
