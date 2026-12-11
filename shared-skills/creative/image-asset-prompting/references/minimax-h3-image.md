# MiniMax-H3-Image 出图：接口契约与已验证行为

凡哥的剧集/漫剧项目出图走这条通道。下面全是实测过的，不要再重新摸一遍。

## 接口

```
文生图    POST https://api.minimax.cn/v1/images/generations
图片编辑  POST https://api.minimax.cn/v1/images/edits        （带 1–16 张参考图）
模型名    MiniMax-H3-Image / MiniMax-H3-Image-Highspeed
鉴权      Authorization: Bearer <MINIMAX_CN_API_KEY>
```

域名用 `api.minimax.cn`（国内站）。**不要用文本通道那个 `api.minimaxi.com/anthropic`** ——那是 Hermes 的 Anthropic 协议通道，图片接口不走那里。key 从 `D:\Hermes\.env` 的 `MINIMAX_CN_API_KEY` 取。

两个接口都是同步的。

## 参数

```json
{
  "model": "MiniMax-H3-Image",
  "prompt": "...",
  "aspect_ratio": "3:4",        // auto 或 X:Y，范围 1:3 ~ 3:1
  "area": "2K",                 // 1K / 2K / 4K（默认 4K）
  "n": 1,                       // 1~10
  "response_format": "url",     // url（24h 有效）或 b64_json
  "prompt_optimizer": true,
  "aigc_watermark": false
}
```

- `size` 传「宽x高」时不要再传 `aspect_ratio` 或 `area`，否则 400。
- 面积必须在 655,360 ~ 20,000,000 像素之间，**超了直接 400，不会自动缩**。
- 2K + 3:4 → 1760×2368；2K + 16:9 → 2720×1536；4K + 3:4 → 3552×4736。
- 参考图（仅 edits）：JPG/PNG/WEBP/HEIC，单张 ≤64MiB，边长 128–8192px，长宽比 ≤4:1，1–16 张；请求体总大小 ≤64MiB，超了就改成公网 URL。

## 响应

```json
data[].url            // 图片地址，或 b64_json
 data[].size           // 实际宽高，以这个为准，不是你要的那个
 data[].revised_prompt  // 模型重写后的提示词——调参必看
usage.generated_images  // 成功几张
```

**`revised_prompt` 是调参的钥匙。** `prompt_optimizer: true` 时模型会改写你的提示词，效果不对时先看它被改成了什么，再决定改输入还是关掉改写。

部分失败仍返回 200：`data` 有几项就几项，失败项只有 `error`。全部内容审核失败返 422，余额不足返 402。

## 已验证行为（三条都是实测，不是推测）

### 1. 写「不要 X」会反着来

同一张脸的 A/B：不加禁忌清单 vs 加「不要网红脸、不要磨皮、不要塑料皮肤、不要尖下巴大眼睛」。**加了的那张反而更网红、皮肤更塑料、眼睛更大。**

机制：负面描述会把模型的注意力引向那个概念，它不但没避开，还加强了。

**所以长相一律正面写。** 要「软骨相」写 `smooth jawline`，不写 `no sharp jaw`；要「不过度磨皮」写「皮肤细腻均匀、哑光」，不写「不要磨皮」。

注意区分两类：**描绘长相的否定句有毒；描绘结构缺陷的**（手指、水印、文字）在传统 SD 模型上是标准做法，但在 MiniMax 上也没必要，能省就省。

### 2. 它会往「平均值」收敛

`精致 / 理想化 / 完美 / 绝美` 这类词会把脸拉向模型的审美平均脸——好看但撞脸，没有辨识度。

反过来，**具体骨相 + 识别锚点 + 真实细节**才能出有辨识度的脸：

```
❌ 五官精致，面部理想化
✅ 偏窄的鹅蛋脸，颧骨略高但收得干净，下颌线有一道柔和转折；右眼下 2mm 一颗淡痣
```

### 3. 「真实」写过头会变丑

写「真实毛孔、痘印、雀斑、左右脸不对称」→ 出来是沧桑、显老、不好看。这是去 AI 味的常见动作，但它和高颜值直接冲突。

正确写法是「上镜的真实」：细腻、均匀、柔软、哑光、透出血色感，**纹理能看见但不显脏**。

## 常用尺寸

| 用途 | aspect_ratio | area |
|---|---|---|
| 角色定妆照 / 竖屏分镜 | 3:4 | 2K |
| 横屏镜头 | 16:9 | 2K |
| 快速试方向（省钱） | 3:4 | 1K |

**试方向用 1K，定稿再上 2K。** 凡哥对花费敏感，出图前先报张数和档位。

## 脚本骨架

```python
import os, requests

env = {}
for line in open(r"D:\Hermes\.env", encoding="utf-8"):
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

r = requests.post(
    "https://api.minimax.cn/v1/images/generations",
    headers={"Authorization": f"Bearer {env['MINIMAX_CN_API_KEY']}",
             "Content-Type": "application/json"},
    json={"model": "MiniMax-H3-Image", "prompt": prompt,
          "aspect_ratio": "3:4", "area": "2K", "n": 1,
          "response_format": "url", "prompt_optimizer": True,
          "aigc_watermark": False},
    timeout=300,
)
d = r.json()
for it in d.get("data", []):
    if it.get("url"):
        open(path, "wb").write(requests.get(it["url"], timeout=180).content)
```

图片生成单张要几十秒，超时给足 300s；下载图片再 180s。

## 坑

- **下载图片时字段名是 `url`，不是 `image_url`。** 写错会静默返回 0 张。
- **`size` 是以模型实际输出为准**，回读确认，不要拿请求参数当结果报给凡哥。
- **不要拿文本通道的域名试图片接口**，会 404，然后误判成「模型不支持出图」。
- **跑完先拿 `revised_prompt` 对一遍**，很多时候不是模型不行，是它把你的话改写偏了。
