# 抖音视频抓取（CDP 方案 · 2026-09-21 实测全链跑通）

## 🔇 铁律零：抓视频一律静音，不许外放

抓取/拉片只为了拿标题、帧、字幕、转写，**从不需要真的听**。开着外放＝在凡哥电脑上突然冒出短视频声音，是纯粹的打搅。**这不是等他抱怨再纠正的事，是开跑前就该设好的状态。**

**每一条抓取路径都要落实静音，缺一条就漏一条：**

1. **起 Chrome 时**：命令行加 `--mute-audio`（与 `--remote-debugging-port` 同一行写）。
2. **打开页面后立刻执行，只静音、不要暂停**：
   ```python
   js("""(() => { let n=0; document.querySelectorAll('video,audio').forEach(v=>{ v.muted=true; v.volume=0; n++; }); return n; })()""")
   ```
3. **抽完帧回来复查一次**：视频页会自己连播（推荐流、自动下一集），重新静音或关掉标签。
4. **收工时把那个浏览器实例关掉**，别留在后台继续播。

**PITFALL：静音不要顺手写 `v.pause()`。** 抖音播放器被 pause 之后再 seek，`readyState` 会永久停在 `0`、`videoWidth` 变 `0`，此后所有抓帧全部返回 `null`，刷新页面也常常不再恢复。静音用 `muted=true` 就够；真要抽帧再 `pause` + `currentTime`，抽完立刻恢复播放或整页重开。连续 seek 抽十几帧时尤其容易撞上——**发现 `videoWidth:0` 不要继续 seek，直接重开页面**。

**判断有没有漏**：`page_info()` 之后如果页面在跑视频，先静音再读正文——顺序反了就已经响过几秒。

---

## ⚡ 登录态的第一顺位：Hermes 自带浏览器

**在请凡哥扫码之前，先试 `browser_exec`。** 它驱动的那个 Chrome 用固定 profile 目录（`D:\Hermes\browser-profile`），**里面带着登录态**——直接导航到 `douyin.com/video/<id>`，`js("document.body.innerText")` 就能拿到完整正文：标题、点赞/评论/收藏/分享、发布时间、作者昵称 + 粉丝数 + 获赞数、**作者全部作品标题**、前几条热评。

```python
new_tab("https://www.douyin.com/video/<id>")
wait_for_load()
js("""(() => { document.querySelectorAll('video,audio').forEach(v=>{ v.muted=true; v.volume=0; }); })()""")
print(js("document.body.innerText")[:3000])
```

判据：正文里出现「粉丝 x 万 / 获赞 x 万」这类数字＝真的进到页面了；只剩「扫码登录 / 获取验证码」＝登录态掉了。

**所以抖音链接的完整顺序是：**

```
wigolo fetch（10 秒拿标题/简介）
  → browser_exec 读 innerText（拿正文 + 作者 + 作品列表，零成本）
  → 仍不够才请凡哥扫码登录
  → 要音视频流才上 CDP 全链
```

**前两步都不需要凡哥动手**，别一上来就让他扫码。

---

## 🚨 凡哥发抖音链接时的固定动作（2026-10-21 复盘，别再走弯路）

**第一个动作永远是这条，不许先上 camoufox / browser_use / yt-dlp：**

```bash
cd ~ && timeout 150 wigolo fetch "https://www.douyin.com/video/<id>" --force-refresh --json 2>&1 | tail -50
```

- URL 一律换成 `douyin.com/video/<id>` 形态（`modal_id=` / `/user/self?...` / `jingxuan?modal_id=` 全是登录壳）
- 这一步就能拿到**标题 + 完整简介 + 话题标签**，44 秒左右
- **2026-10-21 实际踩过的错**：绕去用 camoufox 抓 `jingxuan?modal_id=` 和 `share/video/`，两次都只拿到推荐列表 / 登录壳，白白耗掉十几分钟。**wigolo fetch 一次就中。**

**要正文内容（口播讲了什么）才往下走 CDP 全链**，流程见下面第 1～6 步。全程约 5 分钟：
起 Chrome(9222) → playwright connect_over_cdp → 抓 network → 提取 media-video/media-audio → curl 带 UA+Referer 下载 → ffmpeg 合流 → faster-whisper large-v3 转写。

**什么时候用**：凡哥发来抖音链接要你学习／拉片，而 yt-dlp 拿不到。
**结论先行**：抖音不是"cookie 不够"，是**接口签名**问题——绕开的办法不是补 cookie，而是**借一个真浏览器会话，从网络层取带签名的 CDN 直链**。

---

## 第 0 步：只要标题/简介/话题，先试这条（10 秒 · 2026-10-11 实测）

**只想知道"这条视频讲的是什么项目/什么内容"时，根本不用起 Chrome + CDP：**

```bash
wigolo fetch "https://www.douyin.com/video/<id>" --force-refresh --json
```

**实测**：输出的 `evidence[].title` 直接给出**完整视频简介**（含 `#话题标签`）——本次就是靠它锁定开源项目名 `book-to-skill`；`canonical_url` 同时确认视频 ID。**别急着上重方案，这一步能省掉整条 CDP 链。**

**URL 形态决定成败**（同机同时实测，同一视频）：

| URL 形态 | 结果 |
|---|---|
| `douyin.com/video/<id>` | ✅ 真实标题 + 简介全文 |
| `douyin.com/jingxuan?modal_id=<id>` | ❌ 渲染成整个精选列表，**第一条往往不是你要的那条**（别把当前播放的视频当成目标） |
| `douyin.com/user/self?...&modal_id=<id>&showTab=like` | ❌ 同上，渲染成整个“喜欢”列表；未登录时是登录壳（"登录后即可观看喜欢、收藏的视频"）|
| `douyin.com/user/<昵称>` | ❌ 直接输中文昵称会返回**“用户不存在”**——用户页必须用 sec_uid（`/user/MS4...` 开头），从视频页的 `a[href*="/user/"]` 取 |
| `iesdouyin.com/share/video/<id>/` | ❌ 同上，登录壳 |

**处理任何抖音链接的第一步永远是：从 URL 里把数字 ID 抠出来，改写成 `douyin.com/video/<id>`。**
`modal_id=7710495418282511626` → `douyin.com/video/7710495418282511626`。
这一步不做，后面所有抓取都在抓错对象（拿到的正文里全是别人的标题）。


判据：输出里 `content_completeness.level: "shell"` + `reason: "app_shell"` ＝ **不是内容**，别当正文用；但 `evidence` 里可能仍带标题/简介，先翻那里再决定是否升级方案。

**shell 有两种，别混为一谈：**

1. **登录壳** —— `evidence` 里仍带着标题/简介，多由 `douyin.com/user/self?...&modal_id=` 这类 URL 形态造成，换成 `douyin.com/video/<id>` 即可。
2. **无感验证拦截** —— `evidence.title` 为空、只剩导航链接，**连 `douyin.com/video/<id>` 这个本该正确的形态也返回空壳**。判据在 network 里：出现 `rcm-nocaptcha` / `verifycenter` / `webmssdk` / `security-secsdk` 任一，同时主站 `www.douyin.com` 请求只有个位数、`aweme/detail` 响应为 0、media 直链为 0、`inner_text("body")` 只剩几十字导航（停在「视频数据加载中」）→ 撞的是验证，既不是登录墙，也不代表「这条视频没简介」。

**撞上第二种时，别在抓取工具上反复换**：wigolo 的各个 mode、CLI 版带 `--force-refresh`、`iesdouyin` 分享页、无头 CDP，全都会被同一道验证挡住，换多少种都是同一个空壳，只是白耗时间。**先看 network 里有没有那几个验证 SDK，再看要不要换方案。**

**升级路径（消验证）**：起**有界面的真实 Chrome**（去掉 `--headless=new`，保留 `--remote-allow-origins=*` 与干净 profile 目录），验证大概率放行；仍不放过就要用户本人扫一次码（登录动作不代劳）。**这一步本轮没走完，未标实测**；跑通后回来把结论写进「已知局限」。

**另一条同等有效的退路**：拿不到视频正文时，直接问用户「这条视频讲的技能/项目叫什么」，拿名字去 GitHub 搜同名仓库、比对官方文档——鉴定「是不是公开货重新包装」并不需要视频原文，只需要名字。别让抓取卡住整个任务。

**什么时候才需要下面的 CDP 全链**：要**音/视频流、抽帧、口播转写**的时候。

---

## 为什么 yt-dlp 在抖音上走不通

| 尝试 | 实际报错 | 说明 |
|---|---|---|
| `web_extract <链接>` | `Failed to fetch url` | 页面正文 JS 渲染，抓不到静态文本——别在这上面耗时间 |
| `yt-dlp <精选页 URL>` | `Unsupported URL`（generic 兜底） | `douyin.com/jingxuan?modal_id=<id>` 是精选页形态，先换算成 `douyin.com/video/<id>` |
| `yt-dlp douyin.com/video/<id>` | `HTTP Error 403: Forbidden` → `Fresh cookies (not necessarily logged in) are needed` | 接口带 a_bogus / X-Bogus 签名 + ttwid |
| `--cookies-from-browser chrome` | `Could not copy Chrome cookie database` | Chrome 正在运行时 cookie 库被独占（Windows），关浏览器才能复制 |
| `--cookies-from-browser edge` | cookie 读到了，**仍 403** | 证明死结在签名，别继续在 cookie 上耗时间 |

---

## 全链（Windows + git-bash；路径一律 `C:/...` 形式给原生程序）

### 1. 起一个独立 Chrome 实例（带远程调试端口，不碰用户正在用的浏览器）

```bash
mkdir -p "$LOCALAPPDATA/Temp/vid/profile"
# terminal(background=true)：
"/c/Program Files/Google/Chrome/Application/chrome.exe" \
  --remote-debugging-port=9222 \
  --user-data-dir="C:/Users/<user>/AppData/Local/Temp/vid/profile" \
  --no-first-run --no-default-browser-check about:blank
```

健康检查（**必须 curl 通端口才算起来了**，光看进程启动不够——见下方 PITFALL 2）：

```bash
curl -s http://127.0.0.1:9222/json/version    # 要打印 Chrome/xxx
curl -s http://127.0.0.1:9222/json/list       # 拿 page 的 webSocketDebuggerUrl
```

> 不要用 `&` 后台化（会被拦），用 `terminal(background=true)`。任务完成后 kill 掉这个进程。

**⚠️ PITFALL 1：一律写 `127.0.0.1`，不要写 `localhost`（2026-11-23 实测）**
playwright 解析 `localhost` 会先走 IPv6 `::1`，而 Chrome 的调试端口只监听 IPv4 →
`BrowserType.connect_over_cdp: connect ECONNREFUSED ::1:9222`。
**改成 `http://127.0.0.1:9222` 立刻通**。curl 也同样写 `127.0.0.1`，避开同类歧义。

**⚠️ PITFALL 2：profile 目录被占用 → Chrome 静默退出（2026-11-23 实测）**
复用同一个 `--user-data-dir`（如 `Temp/vid/profile`）时，Chrome 会把启动命令转交给已有实例
然后**自己退出**：日志里明明打印了 `DevTools listening on ws://127.0.0.1:9222/...`，
但端口从未真正监听，`netstat` 里只剩一条 `TIME_WAIT`，playwright 报 `ECONNREFUSED`。
**治法**：每次换一个干净 profile 目录（`profile2`、`p3`…），并加 `--headless=new --remote-allow-origins=*`：

```bash
"/c/Program Files/Google/Chrome/Application/chrome.exe" \
  --headless=new --remote-debugging-port=9222 --remote-allow-origins=* \
  --user-data-dir="C:/Users/<user>/AppData/Local/Temp/vid/p3" \
  --no-first-run --no-default-browser-check --disable-gpu about:blank
```

判据：`process(action='poll')` 看到 `status: exited` 而端口不通 ＝ 撞上本条，换目录重起，**别反复重启同一个 profile**。
headless 模式下抖音视频页仍能正常渲染并吐出标题/章节要点（2026-11-23 实测拿到完整项目简介）。

### 2. playwright `connect_over_cdp` 驱动它 + 记录网络

```python
import json
from playwright.sync_api import sync_playwright

url = "https://www.douyin.com/video/<id>"
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")   # 必须 IPv4，localhost 会解析到 ::1 被拒
    ctx = b.contexts[0]
    page = ctx.pages[0]
    reqs = []
    page.on("request", lambda r: reqs.append((r.method, r.resource_type, r.url)))
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(12000)          # 等 MSE 把音/视频分片请求发出来
    print("TITLE:", page.title())
    print(page.inner_text("body")[:3000])  # 简介 + 章节列表常在这里
    json.dump(reqs, open("network.json", "w", encoding="utf-8"), ensure_ascii=False)
```

`page.inner_text("body")` 往往已经给出**视频简介 + 章节时间轴**（"章节要点 00:30 冲突驱动型开场…"），先读它就能拿到分段结构，省一轮抽帧。

### 3. 从 network.json 里取媒体直链

找这两类（都是 `206` + `fetch`/`media`，域名 `v26-web.douyinvod.com`）：

- 视频：`.../media-video-avc1/?a=6383&br=482&...`
- 音频：`.../media-audio-und-mp4a/?a=6383&br=189&...`

**整条 URL（含 query 签名）原样使用，不要截断**。签名有时效（分钟级），抓到即刻下载。

**格式覆盖要全（2026-09-24 补）**：视频流有两种编码变体——`media-video-avc1`（H.264）与 **`media-video-hvc1`（H.265）**；音频为 `media-audio-und-mp4a`。**自家过滤脚本只匹配 avc1 时会漏掉 hvc1**（实测报 `video_url_ok: False` 而音频正常）→ 别放弃，从 network.json 手动正则提取即可：

```python
import json, re
d = json.load(open('network.json', encoding='utf-8'))   # 顶层是 list，元素形如 [200, "xhr", "url"]
s = json.dumps(d, ensure_ascii=False)
urls = re.findall(r'https?://[^"\\ ]+', s)
vid = next(u for u in urls if 'media-video' in u)   # avc1 / hvc1 都能命中
aud = next(u for u in urls if 'media-audio' in u)
# 再 curl -L 下载（URL 含完整签名参数，原样使用）
```

另：页面里 `<video>` 的 `src` 显示为 `blob:`（MSE 流式播放）属正常——直链不在 DOM 里，只在 network 记录里，不要去页面里找。

### 4. 下载 + 合流

```bash
curl -sSL -H "User-Agent: <页面同款 UA>" -H "Referer: https://www.douyin.com/" \
     -o dy_video.mp4 "<video_url>"
curl -sSL -H "User-Agent: <页面同款 UA>" -H "Referer: https://www.douyin.com/" \
     -o dy_audio.mp4 "<audio_url>"
ffmpeg -loglevel error -i dy_video.mp4 -i dy_audio.mp4 -c copy dy_full.mp4 -y
```

抖音的音轨和视频轨是**两个独立流**——只下 video 拿到的文件没有声音。

**PITFALL：403 先查请求头，再怀疑签名过期（2026-09-24 实测）。** 裸 `curl`（不带 UA/Referer）对 `v26-web.douyinvod.com` 的直链**即使签名新鲜也会 403**（此前 `v11-weba.douyinvod.com` 域名裸 curl 能过——**不同 CDN 节点校验策略不同**）。补上 `-A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36" -e "https://www.douyin.com/"` 后实测 rc=200。**下载统一带 UA+Referer，最稳。**

### 5. 之后照常走本 skill 主流程

ASR 转写（`Method A`）→ 抽帧 / 要点页 vision（`Method B`）。
本 skill 下 `scripts/mangju_asr.py`（漫剧拉片同款）输出段的字段是 **`{s, e, t}`**，不是 `{start, end, text}`；JSON 顶层为 `{file, dur, n_seg, segments}`。

**同音错字要当心**：口播转写会有同音误字（实测「冲突驱动型」→「一度驱动性」、「盗梦空间」→「逗梦空间」、「延迟揭示」→「延迟街市」）。这类教学视频常带中英双语硬字幕——**关键术语的写法用抽帧读字幕交叉校验**，别直接采信 ASR 的错字再转述给人。

### 6. 顺手挖作者/团队/元数据（2026-09-24 增补：拉片/调研一体）

抓视频时把"这个人是谁、数据多少"一起带走：

- **作者**：监听里的 `aweme/v1/web/aweme/detail/` 响应 → `aweme_detail.author`：`nickname` 昵称 / `unique_id` 抖音号 / `signature` 简介 / `follower_count` 粉丝 / `total_favorited` 获赞。页面文本还会带"作者声明：内容由 AI 生成"（接口对应 `risk_infos`）。
- **主页作品列表**：`douyin.com/user/<sec_uid>`（sec_uid 从视频页 `a[href*="/user/"]` 拿；**PITFALL 2026-09-24：第一条匹配常是导航栏 `/user/self`（"我的"入口）——直接取第一条会抓到登录引导页，过滤只取 `/user/MS4` 开头（sec_uid 特征前缀）才是作者主页**）→ 打开后 `mouse.wheel` 滚动 3–5 次 → `inner_text` 抓作品标题（含 `#` 的行）+ "共创"标记。
- **元数据速查表**（`aweme_detail` 常用字段）：

  | 字段 | 用途 |
  |---|---|
  | `mix_info` | 合集名 + `current_episode`/`updated_to_episode`（确认系列集数） |
  | `statistics` | digg / comment / collect / share（`play_count` 常为 0 不给） |
  | `risk_infos` | "内容由 AI 生成"声明 |
  | `suggest_words` | 观众搜索词（= 真实观众认知线索，如"XX短剧演员表"） |
  | `author.ip_location` | 属地（接口可能为 None，页面文本有） |

- **评论**：`aweme/v1/web/comment/list/` 响应里拿前几条（完整翻页需签名，别硬啃）。
- **已知边界**：搜索页（`/search/`）未登录弹扫码框，不能无登录搜站内；找到的线索用 web_search 到站外补。
- **作品封面批量取**（要判断一个创作者的整体画风/颜值时最有用）：主页滚动 5–6 次触发懒加载，然后**只取作品卡片内**的图。别用 `document.querySelectorAll('img')`——那样会混进头像、广告位、导航图标（实测 53 张里一半是垃圾，拼出来是广告和别家视频）。
  ```python
  js("""(() => { const out=[]; document.querySelectorAll('a[href*="/video/"]').forEach(a=>{
    const im=a.querySelector('img'); if(!im) return;
    out.push({src: im.currentSrc||im.src, w: im.naturalWidth, h: im.naturalHeight,
              title: (a.innerText||'').replace(/\\n/g,' ').trim().slice(0,50)}); }); return out; })()""")
  ```
- **封面原图放不大，别浪费时间**：`~tplv-dy-cropcenter:323:430` 这个尺寸参数和 URL 上的 `x-signature` 绑定，改成 `1080:1440`（连同 `sh=323_430` 一起改）会被服务端降级回 323×430；把整个 `~tplv-*` 段删掉也拿不到原图。**323×430 已经足够看清五官**，直接拼九宫格交给 vision。
- **抓帧用 canvas 存 JPEG，比截图干净**：截图带着播放器 UI 和侧栏；`drawImage` 只取视频帧本身，而且拿到的是原生分辨率（实测 1024×576，比页面截图清晰）。
  ```python
  js("""(() => { const v=document.querySelector('video'); if(!v||!v.videoWidth) return null;
    const c=document.createElement('canvas'); c.width=v.videoWidth; c.height=v.videoHeight;
    c.getContext('2d').drawImage(v,0,0,c.width,c.height);
    return c.toDataURL('image/jpeg',0.92); })()""")
  ```
  返回 `data:image/jpeg;base64,...`，Python 侧 `base64.b64decode` 落盘即可。

---

## 抽帧与接触表（这次踩过的两个坑）

- **要点页要按段落口播时间点定位再去抽**：先转写拿时间戳，再在"公式/提示词讲到的那一秒"抽帧，比等间隔狂抽省一大半 vision 调用。本次 7 分钟视频只抽 5 张要点页就覆盖了五种开场。
- **多帧拼一张接触表**：

```bash
ffmpeg -loglevel error \
  -i f1.jpg -i f2.jpg -i f3.jpg -i f4.jpg \
  -filter_complex "[0][1][2][3]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0[o];[o]scale=1600:-1[o2]" \
  -map "[o2]" sheet.jpg -y
```

  **PITFALL**：`xstack` 和独立的 `-vf scale` 不能同时用，会报
  `Filtergraph 'scale=...' was specified for a stream fed from a complex filtergraph. Simple and complex filtering cannot be used together`。
  把 `scale` 写进**同一个** `filter_complex`（接在 xstack 后面，用 `[o]…[o2]` 链接）即可。

- **更省事的替代（2026-09-24）：`tile` 一步拼宫格**——连续帧/关键段直接出拼图，免 xstack：

```bash
ffmpeg -ss <起始秒> -i in.mp4 -t 3 -vf "fps=6,scale=480:-1,tile=6x3" -frames:v 1 sheet.jpg -y
```

- **场景切换统计（剪辑节奏）**：`scdet` 的阈值选项实测不触发，改用 select+showinfo：

```bash
ffmpeg -loglevel info -i in.mp4 -vf "select=gt(scene\,0.2),showinfo" -vsync 0 -f null - 2>&1 \
  | grep -o "pts_time:[0-9.]*" | sed 's/pts_time://'
```

  计数 = 镜头切换数；均值镜头时长 = 总时长 ÷ （切换数 + 1）。

---

## 教学/演示类视频（屏幕录制）的高效提取顺序

像“用 XX 软件做 YY 的全流程”这种**录屏教程**，目标不是听口播，是**把屏幕上的操作步骤和链接提取出来**。顺序错了会白烧一堆 vision 调用：

**① 先读「章节要点」，一次拿全片骨架（零成本）**

开了 AI 章节的视频，`document.body.innerText` 里直接有整块的：

```
章节要点：共6个
00:00 引言
00:34 Magnitude介绍
  Magnitude是一款开源推理引擎，通过智能缓存、SSD专家流式加载…
01:00 下载与安装
…
```

**时间戳 + 每段一句话摘要都在里面**，不下载、不抽帧、不起 CDP。先把它落下来当提取大纲，后续抽帧只针对“需要看具体界面/文字”的那几段。

**② 抽帧按章节时间点定位，不搞等间隔狂抽**

一个 2 分钟的教程等间隔抽能出 68 张，绝大多数是重复画面。改成：挑 3–4 个关键章节的时间点，每组抽 6 张（每 2 秒一张）拼 3×2 宫格，一次 vision 看一组。**6 张一组的信息密度最高，再多 vision 就开始泛泛而谈。**

```bash
D:/tools/ffmpeg/ffmpeg.exe -loglevel error -i f012.jpg -i f013.jpg -i f014.jpg \
  -i f015.jpg -i f016.jpg -i f017.jpg \
  -filter_complex "[0][1][2]hstack=inputs=3[a];[3][4][5]hstack=inputs=3[b];[a][b]vstack=inputs=2,scale=1400:-1" \
  -y seg1.jpg
```

（拼图输出路径必须写**原生 `C:/` `D:/` 带盘符的完整路径**；在 git-bash 里给 ffmpeg 传 `/d/...` 会报 `Could not open file`。）

**③ 分辨率 ≤1024×576 的录屏：只指望大字，小字读不出来**

实测这类片源上，vision 能稳定读出来的是：**侧栏标题、列表项、按钮文案、表格行名**（“Skill库”、技能名清单、章节标题）。
**读不出来的是**：聊天对话框正文、输入框里的指令、设置面板的细节项——它会明确告诉你“分辨率受限无法逐字辨认”。

→ **别为了抠对话框里的那行字反复加 vision 调用。** 小字拿不到就换来源：视频简介、章节要点、作者主页作品列表、口播转写（`scripts/mangju_asr.py`）、或者直接把关键字（工具名/项目名）丢给 `web_search` 找官方仓库。**找到 GitHub 仓库再读文档，比从屏幕上抠字快十倍且更准。**

**④ 评论区/简介里的链接就是答案**

博主说“仓库地址我放评论区了”——先去读 `document.body.innerText` 里的评论区和简介，找不到再走接口。**推断仓库名（`owner/repo`）要写准大小写**，带中文名当路径会 404。

## 已知局限（写清边界，别当成"抖音不能抓"）

- 无登录态也能拿到公开视频的音/视频流；仅登录可见的内容不在本方案覆盖内。
- 签名 URL 会过期，隔天再用同一份 network.json 会 403——重新走一遍步骤 2 取新链接。
- 本方案依赖 Chrome + playwright（同机都已具备）；换机器若有缺失，先装 playwright 再用。
