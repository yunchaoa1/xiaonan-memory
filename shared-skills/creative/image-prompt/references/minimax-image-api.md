# MiniMax-H3-Image 接口与字段坑

## 端点与模型

| 项 | 值 |
|---|---|
| 文生图 | `POST https://api.minimax.cn/v1/images/generations` |
| 图片编辑（图生图） | `POST https://api.minimax.cn/v1/images/edits` |
| 鉴权 | `Authorization: Bearer $MINIMAX_CN_API_KEY` |
| 模型 | `MiniMax-H3-Image`；高速版 `MiniMax-H3-Image-Highspeed`（参数相同，只改 model 名） |
| 域名 | 国内站 `api.minimax.cn`，国际站 `api.minimax.io`。key 从 platform.minimax.cn 拿就用 cn |

两个接口都是同步接口；开 `stream` 后逐张推送。

## 参数

- `aspect_ratio`：`1:1` / `3:4` / `16:9` …，比例范围 1:3 ~ 3:1（含边界）
- `area`：`1K` / `2K` / `4K`（默认 4K）。按比例换算，如 2K + 16:9 = 2720×1536
- 面积必须落在 655,360 ~ 20,000,000 像素之间，**超界直接返 400，不会自动缩放**
- `n`：1~10，默认 1
- `response_format`：`url`（默认，**链接 24 小时过期，必须当场下载落盘**）或 `b64_json`
- `prompt_optimizer`：文生图默认开。开了模型会改写提示词，**实际用的词在返回的 `revised_prompt` 里，效果不对先读它**
- `aigc_watermark`：设 `false` 不加水印
- prompt 上限 32000 字符；关掉增强时只读前约 4096 token

**试风格一律 `area: "1K"`**，方向和质感对了再上 2K/4K —— 和 Seedream 那条「试风格用 1K」是同一条省钱纪律。

## 返回结构（字段名坑）

```json
{"data": [{"url": "...", "size": "1760x2368", "revised_prompt": "..."}], "usage": {...}}
```

**图片地址字段是 `data[].url`，不是 OpenAI 那套 `data[].image_url`。** 按 `image_url` 取会拿到 None，白等一轮下载。

部分失败时仍返 200，失败项只有 `error` 字段；成功张数看 `usage.generated_images`。

## 参考图（图片编辑接口）

- 1~16 张，走 `images[].image_url`
- 三种传法：公网 URL、`mm_file://{file_id}`、`data:image/jpeg;base64,...`。本地文件最省事的是 base64 data URI
- 单文件 ≤64MiB，宽高 128~8192px，长宽比 ≤4:1
- 图片编辑**始终开启 prompt 增强**，关不掉

## 实测行为（用来定预期，别重复试）

- 给一张低清、带背景、侧脸的截图当参考，相似度约 **70–80%**：发型、眼型、视线方向、三庭比例锁得住
- 但模型会主动"美化"：脸削成小 V 脸、鼻翼收窄、嘴唇变嘟嘟唇、皮肤塑料化。**参考图锁脸有天花板**，想更准得靠训练专属模型或换脸后处理，不是继续调提示词
- 纯文字生成时：描述越具体（骨相、瑕疵、具体光源）越像真人；形容词越好听（精致/理想化/完美）越像 AI 标准脸
- **否定句会反着来**：写「不要网红脸」，出来的脸更网红。要压默认审美只能写正向的具体物

## 常见 400

- `size` 传了 `宽x高`，同时又传 `aspect_ratio` 或 `area` → 两者二选一
- 面积超界，或宽高比超出 1:3 ~ 3:1

## 用 M3 看图反推人脸（能拆准，但拆准 ≠ 画得出）

文本模型 `MiniMax-M3` 是多模态的，可以拿一张人脸截图让它逐项拆五官、产出一段可直接用的提示词。**它比肉眼判断准**：同一张脸，肉眼估「下庭短」，它测出来是「中庭较长、下庭较短」，方向就不同了。凡哥说「你没审美」时，这条路比硬猜可靠——**把审美判断外包给模型，别自己下结论**。

调用（OpenAI 兼容，直接塞 base64 图）：

```python
POST https://api.minimax.cn/v1/chat/completions
{"model": "MiniMax-M3",
 "messages": [{"role":"user","content":[
    {"type":"text","text": PROMPT},
    {"type":"image_url","image_url":{"url":"data:image/jpeg;base64,..."}}]}],
 "max_tokens": 12000, "temperature": 0.3}
```

**两个必踩的坑：**

1. **`max_tokens` 给小了会被 think 吞光，正文 0 字。** M3 把思考写在 `content` 里（`<think>…</think>` 块），4000 额度全烧在思考上，`finish_reason=stop` 但正文一片空白——看着像成功，其实什么都没拿到。**给到 12000**，取正文时从 `</think` 后面截。
2. **问题问太宽会让思考失控。** 问「分四部分详细分析」它会逐像素量坐标、写几千字推理，正文还没开始就超了。**砍成「只输出：五官表格 + 一段提示词，不要解释不要思考过程」**，思考量立刻降下来。

**拆得准 ≠ 画得出（必须记住的边界）：** 拿 M3 从原图拆出来的提示词去文生图，跟原脸只有 **40%** 相似，颜值还掉三成——文字抓到的是「这类脸」的公共特征，抓不到「这张脸」的坐标（苹果肌的具体饱满度、下巴尖的具体形态全对不上）。对照：同一张脸走 `images/edits` 带参考图是 **70–80%**。**所以 M3 的价值在拆解和描述，不在复刻；要复刻只能上图生图 / 参考图 / LoRA。**
