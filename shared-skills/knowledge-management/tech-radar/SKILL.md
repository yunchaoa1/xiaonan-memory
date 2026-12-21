---
name: tech-radar
description: 凡哥干活时该想起哪个工具：学过的项目索引与到点提醒。
---

# 技术雷达 · 学过的项目到点提醒

**用途**：凡哥看过/学过的工具、开源项目、方法，都存在这里。**不是记流水账，是记"他干哪件事时我该开口"。**

**什么时候加载**：凡哥说"用什么工具""有没有更好的办法""这个怎么做""记得之前那个吗"；或正在写内容、做短剧、批量改文件、算成本、查资料；或问"我们学过哪些东西"。

## 使用规则（给未来的自己）

1. **凡哥开始干一具体活时，先扫本表"触发场景"列**，命中就主动说一句：
   > "这个你之前看过 —— XXX，当时的结论是 YYY。要不要用？"
2. **主动提，不等他问**。他记不住，就是因为他不该记 —— 这是我的活。
3. **别把"路过"的项目也端上来**。表里标 ❌ 的，除非他明确提，否则不提。
4. **凡哥问"我们学过什么"** → 直接按下面三档念给他听。

## 一、⭐ 值得动手的（他干这活时，我要主动提）

| 凡哥要干的事 | 项目/结论 | 怎么用 |
|---|---|---|
| **做账号内容 / 不知道发什么 / 号起不来 / 怎么涨粉变现** | **YouTube「小船」五条逻辑 + 三条出路**（详细在 `xiaonan-memory/personal/副业方法论-内容自营.md`）→ 推荐「出路二：把解题过程演出来」 | 评论区解题（最快见钱）/ 演解题过程（最立人设）/ 案例库变资产（最能放大） |
| **要做讲解视频 / 科普 / 白板动画 / 数据可视化** | **Opus 5.5 代码动画**（写 HTML/Canvas/Three.js 渲成视频，不用视频模型）→ 提示词库 `yihui-dev/awesome-opus5-5-videos`（MIT，703 条） | 已用 DeepSeek 做过 demo：`D:\Hermes\cache\demo_buGanYao.html`。先用免费版跑几条验形式，有反应再上 Opus 5.5 |
| **短剧角色设计 / 姿势参考 / 角色一致性 / 服装参考** | **开源人体姿态+服装库**：`anhao/ai-pose-gallery-zh`（288 组姿势 ×5 视角 = 1439 张人台线稿）+ `COSTUME-DB-01`（1407 套无人服装图）+ 工具 `wzc520pyfm/gen-ai-pose-image`「澜姿」（可导入自己 3 张模特照换脸） | 静态图库=文件夹，自己加图即可；线稿当 ControlNet 输入；⚠️ 服装库版权属他人设计，只做参考不做商品图 |
| **算视频制作成本 / 要不要本地跑模型** | **MiniMax H3 已开源**（2026-08-03，`MiniMaxAI/MiniMax-H3` + 魔搭）**但只开 H3-Base**，2K 超分与多模态编排仍闭源；协议 MiniMax 自有 | **API 2K = 0.13 美元/秒**（768P 0.09），不到主流 1/3 |
| **要在 16G 显存本地跑 H3 / 不想付 API 钱** | **HyperFlow H3 Flash**（Video Rebirth，`Video-Rebirth/hyperflow-h3-flash`）：31B **剪枝+低秩压缩到 13.7B**，4-8 步出片，视频+立体声同步，**Q4_K_M 只要 9.1GB**。★**第三方 16G 实测**：`tespio/hyperflow-h3-flash-16gb`（RTX 4070TiS 16G + 32G 内存 + NVMe）→ 草稿 5.2s/960×544 **91 秒**；标准 5.2s/1344×768 **4.5 分钟**；完整 15s/1344×768 **37 分钟** | **凡哥环境 2026-11-04 全查过（结论：只缺 3 样）**：5080 Laptop 16G / 内存 31.4G / NVMe WD SN8000S / D盘剩143G ✅。**已有可复用**：文本编码器 `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`（就是官方要的那个）+ VAE + `MiniMaxH3ImageToVideo` 节点 + `--fast-disk` 参数（ComfyUI 0.35.0 已支持，**不用升级**）。**只缺**：`ComfyUI-GGUF` + `ComfyUI-HyperFlow-Flash` 两个节点 + `fl2va_gguf/*-Q4_K_M.gguf` 8.4GB。**风险几乎为零**（只加节点和模型，不动现有工作流） |
| **写场景提示词 / 要真实街景参考** | **randomstreetview.com**（224 国 1000+ 城，免登录免费）；备选 mapcrunch.com、virtualvacation.us（都能选步行/驾车/骑车） | 找真实街景→提取空间/光影/材质→写进提示词。⚠️ 图是 Google 的，只能看不能当素材；instantstreetview.com **有付费墙别用** |
| **批量重复操作**（改一堆文件 / 填一堆表 / 点很多次） | **OpenGCUA 思路**（阿里通义）：AI 自己判断"何时截屏点击、何时直接写脚本"→ 能写代码就别点鼠标 | Windows 装不了（只支持 mac/安卓/Linux），但**思路直接用**：我一次写完脚本，不一步步点 |
| **问"怎么让 AI 变强 / 改了没效果 / 要不要改提示词"** | **Harness² 方法**（google-research/harness2）：不改模型，提**两个改法**（一个治通用毛病、一个治专业毛病）→ **都真跑** → 比"行为有没有变好" → 留好的、写经验库。不需要标准答案 | 装不了（要 Linux+Python3.12+uv+付费 API，token 四倍），**方法照用**。数据：64.2→75.7 |
| **小南抓网页太慢 / 要批量抓普通站点** | **Obscura**（★3.03 万，Rust，Apache-2.0）**已装**：`D:\Hermes\bin\obscura\obscura.exe`（v0.2.6 stealth 版，无依赖不需要 Chrome/Node） | **2026-11-04 实测**：example.com **0.9 秒**、百度 ✅；**抖音 ❌ 验证码中间页**、知乎 ⚠️只拿到壳、Cloudflare 测试站 ❌ 超时。**结论：替代 Lightpanda（快抓普通站），替代不了 Camoufox（反爬站）**。用法：`obscura.exe fetch <url> --dump text/markdown/html --wait-until networkidle0 --proxy <代理>` |

| **让 AI 直接操作桌面软件（Blender/GIMP/OBS/LibreOffice/FreeCAD…）/ 「不用鼠标能不能自动化」** | **CLI-Anything**（港大 HKUDS，★7.3 万，Apache-2.0）：给 79 个开源软件各配一套命令行（blender、gimp、inkscape、krita、kdenlive、shotcut、obs-studio、audacity、libreoffice、zotero、calibre、freecad、qgis、godot、zoom…）。**已装 cli-hub** → `D:\Hermes\venvs\cli-anything\Scripts\cli-hub.exe`（`list`/`search <词>`/`info <名>`/`install <名>`）；已装 `mermaid` 试跑（`cli-anything-mermaid`：project new → diagram set --text → export render x.svg） | 走命令不走屏幕像素（computer use 的替代路线）。前提：软件本身要装、闭源无接口的不行；79 个厚薄悬殊（4~292 个命令） |
| **企业微信 / 企微 / 要跟凡哥「信息同步」/ 让企业微信通知他** | **wecom-cli**（企业微信官方开放平台 CLI，WeComTeam，npm `@wecom/cli`）**已装并扫码授权**（`D:\Hermes\node-tools\wecom\node_modules\.bin\wecom-cli`，机器人「谢泽凡的机器人」）：待办/日程/文档/会议/邮件全通 + **机器人主动给凡哥发消息**（`message aibot send`，已验证）。❌ 聊天记录读不了（853006，只对 ≤10 人企业开放）、通讯录欠授权（850002）、没有收消息接口 | 凡哥说「企业微信」→ 先加载 `wecom-cli` 技能 |

## 二、✅ 已经落地的（直接给路径，别重新研究）

| 凡哥要干的事 | 东西在哪 |
|---|---|
| **电视上看短剧 / 电视装不上** | `D:\Documents\我的文档\电视短剧TV版\hongguotv-0.8.0.apk`（2.54MB，SHA256 已核）。安卓品牌直接装；华为鸿蒙可能不行；老电视需电视盒子 |
| **查中医 / 健康问题** | 三条路：①直接问 DeepSeek/通义（零折腾，首选）②本地跑扁仓 14B（约 28GB，4090 跑得动）③岐黄AI Docker（★1 坑多）。⚠️ AI 摸不到脉看不见舌，只能"帮看懂"，不能"替开方" |
| **讨论打工 vs 自己干 / 副业方向** | `xiaonan-memory/personal/副业方法论-内容自营.md`（15 分钟连麦蒸馏：打工别想出头 / 红果被培训班降维打击"学生 3 毛 vs 公司 200 块" / 4 万粉月入三四千靠一天四更） |
| **做数字人直播 / 虚拟陪伴 / AI 客服** | **Vidu S**（生数科技，商业非开源）：540P/25FPS/延迟<3秒/**2.8 元/分钟**，一张照片+选音色。⚠️ 不适合短剧（分辨率低、要按剧本演不是实时聊） |
| **下夸克/百度网盘文件** | **LinkSwift**（`hmjz100/LinkSwift` ★22098 AGPL-3.0）**未部署**，卡在"装哪个浏览器"（问过 3 次未定）。⚠️ 只从官方源装，已有 4 个同名搬运仓库 |

## 三、❌ 已判"路过"的（别再花时间研究）

| 项目 | 为什么不用 |
|---|---|
| **Windows-MCP**（CursorTouch，★8933 MIT） | 电脑控制已有（browser_exec / computer_use），重复 |
| **萌芽知识库**（ThreeFrontTeeth，★42 无许可证） | 无许可证 + 功能重复 |
| **Agent Lightning v1.0**（微软，3500 行，★1.8 万） | 是"训练 agent"的框架，要 40-80G 显存 + K8s + RL 知识；凡哥的活不需要训模型 |
| **LTX** | 已弃用删除（凡哥令） |
| **Seedance** | 隔离在 `skills-archive`，凡哥明说才装回 |

## 四、筛新项目的三个问题（凡哥丢链接来，先过这三关）

1. **它解决谁的问题？** 解决开发者 → 路过；解决使用者 → 可看
2. **我有没有那个条件？** 要 80G 显存/要写代码/要买服务器 → 路过；有浏览器就能用 → 可试
3. **不做会怎样？** 没影响 → 路过；会错过赚钱机会 → 认真看

## 五、凡哥问"我们学过什么"时的答法

**按三档念**：⭐ 值得动手的（7 个）、✅ 已落地的（5 个）、❌ 路过的（5 个）。

**一句话总纲**：
> 值得动手的都在"内容/短剧/效率"三条线上；路过的全是"训练模型/平台工程"那一类 —— **他缺的不是工具，是把第一条内容发出去。**

## 维护规则

- 凡哥每看完一个新项目，**当场追加到对应档位**（⭐/✅/❌），写清"触发场景"。
- 判"❌"的也要留一行一句话理由，**防止半年后重复研究同一个东西**。
- 本表是"到点提醒"的索引；**深内容仍在 `xiaonan-memory/personal/` 和 `video-kb/`**，不在这里展开。
