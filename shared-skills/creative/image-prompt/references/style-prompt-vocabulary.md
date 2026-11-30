# 画风提示词书写方法（结构化声明 + 笔触 + 减法原则 + 精致度）

> 来源：OPC 主体资产节点多轮实测 + OpenAI GPT Image 2 官方 Cookbook + 3D 动漫漫剧领域资源（Dave 次世代CG模板 / 塔猴漫剧人物教程）。适用于 GPT Image 2；z-image 等中文工具参考「方法论」部分（中文表达画风同样要具体）。

## 核心方法论

1. **GPT Image 2 用 minimal prompting，不是关键词堆栈**：GPT Image 2 有推理层（Thinking Mode），官方明确「Precise style control with minimal prompting」。风格声明用「风格名 + 2~3 关键特征 + 1 个明确排除」，不要堆 15 个关键词（堆太多反而让模型混乱、过度执行）。
2. **结构化声明 > 逗号堆砌**：用分段标签（STYLE / OUTPUT / …）而非逗号串，风格声明放 prompt 靠前。
3. **笔触维度（画风漂移的根因）**：漂移常因"没写笔触"——模型默认走 painterly 渐变（写实）。描述**"怎么画"**比"什么风格"更能锁定画风。两条路径：平涂 cel shading（`flat color fills, hard shadow edges, no gradient brushwork`）vs painterly（`layered brushstrokes, soft painterly`）。
4. **减法原则（纠正漂移的关键，实测踩坑）**：**往动漫靠用减法，不用加法**。写实感来自 `cinematic / film-quality / real` 这些词，删掉它们就往动漫靠；硬加 anime 词（`anime lighting / anime materials / anime palette`）反而更写实。正确做法：删写实信号，保留动漫五官（`anime facial proportions with large expressive eyes`）。
5. **负向指令与正向词同等重要**：模型默认偏写实/3D，必须写 `not photorealistic / not realistic skin` 主动拉回，只写正向词拉不回来。
6. **相邻画风互漂**：3D动漫↔写实3D、日式↔韩式、水墨↔工笔，用专属词 + 负向词钉死边界。
7. **禁止品牌词**：不写 Pixar / 迪士尼 / Ghibli，直接描述视觉特征。

## 五种画风

### 1. 3D动漫电影风（真实 3D 渲染 + 动漫角色设计，非写实 Pixar、非 2D 平涂）
> 关键认知：**「3D 动漫电影」≠「三渲二」**。三渲二（cel-shaded 平涂）会漂回二次元；正确的是「真实 3D 体积 + 动漫审美」，类似《原神》/国产 3D 国漫。最终锁定声明：
```
Stylized 3D rendered anime character, next-gen 3D CG quality — 3D volume, highly detailed, rim light with warm-cool contrast, detailed skin and hair strands and fabric texture, anime facial proportions with large expressive eyes, clean bright colors; not photorealistic, not realistic skin texture, not flat 2D cel-shading.
```
避坑：禁止裸写 "3D animated film style"（漂写实）；禁止走 cel-shaded 平涂路线（漂二次元）。

### 2. 日式动漫风（2D 赛璐璐）
```
2D anime style, hand-drawn animation, cel shading, bold clean outlines, crisp linework, flat color fills, two-tone shading, expressive anime eyes, limited color palette
```
负向：`no 3D rendering, no photorealistic, no realistic skin, no smooth gradients`

### 3. 韩式彩漫/条漫风（manhwa / webtoon）
```
Korean webtoon style, manhwa style, full-color digital painting, clean smooth line art, soft cel shading, vibrant balanced color palette, detailed iris eyes, smooth skin with soft blush
```
负向：`not manga, not photorealistic`。避坑：韩式=柔和立体+全彩；日式=平涂+重线稿。

### 4. 国风水墨/工笔风
水墨（写意）：`Chinese ink wash painting, sumi-e, wet washes, dry brush, broken ink, xuan paper texture, negative space, monochrome ink, cinnabar seal stamp`
工笔（精细）：`gongbi, fine linework, layered washes, rich mineral color`
负向：`no neon colors, no glossy shading, no 3D rendering, no photorealistic`。避坑：明确 "Chinese" 区分日式。

### 5. 写实电影概念设计风
```
cinematic concept art, film concept design, real human proportions, natural materials, cinematic lighting, three-point lighting, color grading, depth of field
```
避坑：写实是默认方向，点明 "concept art / cinematic lighting" 拉电影质感而非"照片"。

## 精致度三件套（3D 动漫角色"精致感"来源）

市面 3D 动漫短剧角色精致度来自三个维度（缺一就显得廉价）：
1. **次世代 CG 质感**：`next-gen 3D CG quality`
2. **材质细节**：`detailed skin` / `hair strands` / `fabric texture`（不用泛泛的 smooth）
3. **光影强化**：`rim light`（轮廓光，人物从背景剥离）+ `warm-cool contrast`（冷暖对比）+ 体积光/丁达尔

## DERIVED_DEFAULT 精准映射（身份 → 可见细节）

身份事实推导可见细节必须**用精准词，不用模糊词**，才能让大模型发挥控制力：
- 服役复原 → `crew cut`（板寸），不是 `short hair`
- 模糊词丢失身份锚点，精准词才是控制点。上游提取可见细节、本层生成都适用。

## 使用规则

- `[STYLE]` 填结构化声明（风格名 + 关键特征 + 排除），禁止只用中文标签或笼统词，也禁止堆关键词。
- 一次一个画风，不混用。
- 人物 / 场景 / 道具共用同一套声明，保证项目视觉统一。

## ⚠️ Seedream 口径的三处差异（上面五档写自 GPT Image 2，Seedream 不一样）

- **负向词无效**：Seedream 只吃正向描述。上面各档里的 `not photorealistic / no 3D rendering` 这类排除句，在 Seedream 上**不要写**——把要的东西正向说清就行。
- **`3D动漫 / 3D卡通质感皮肤` 出来的不是「动漫」，是「平滑渲染」**：皮肤均匀、带釉面反光，观众读作塑料感。想要真正「画」出来的笔触，靠这几个词救不回来。
- **写实参考图会把画风往写实拽**：同一段风格词，带真人照片那版皮肤更平更均匀。照片管「这是谁」，管不了「笔触长什么样」。

## 六、CG 游戏写实风（多角色项目首选，Seedream 已验证最稳）

单张图上追笔触可行，但**锁不住**——换个角色、换一次调用，笔触就变。项目里有两个以上角色时，风格跑偏比单张不够惊艳严重得多，所以选**输出最稳定**的那一档。

**判定「稳」不靠感觉**：同一段风格词连出两三张不同角色，光比、皮肤处理、色温、五官比例都一致，才算稳。

```
CG游戏写实风格，次世代游戏角色质感，虚幻引擎5渲染，真实皮肤质感与次表面散射，毛孔级细节，电影级三点布光，柔和轮廓光，写实人体比例，五官精致立体，高清游戏CG，画面干净，质感高级
```

- **画风词逐字照抄，每个角色每个镜头都一样**——改一个词，跨角色就换一个世界的人。
- **颜值优先级**：不管角色几岁、什么职业，人物描述都要带「五官精致立体 / 皮肤细腻 / 眼神有高光」这类美化词。老人写好看的皱纹、不写干瘪；孩子写好看的小孩、不写苦相。
- **身份靠参考图，不靠文字**：五官细节一个字不写——写了会盖过参考图，既不像又难看。

### 6.1 定基调：先出一张，再批量（别反过来）

多角色项目要先把**画风钉死在一张图上**，再接其他角色。顺序反了会成批返工：先出了四张，用户说「质感不够细」，四张一起作废。

流程：

```
① 用最有代表性的那个角色（通常是主角或真人本人）出 1 张
② 用户点头 → 这一张定为基准，风格句逐字锁死
③ 其余角色按同一句风格词出，出完并排比对色温/光比/皮肤处理
④ 有任一张不像同一世界的人 → 只重出那一张，不动基准
```

**真人角色优先当基准**：他看自己的脸最准，能一眼说出「这不是我」「这像但丑」。虚构角色他只有“好不好看”一个判据，挡不住画风跑偏。

### 6.2 「细写实」要写具体到微细节，否则拿到的是一张光滑脸

只写“CG游戏写实”拿到的往往是均质、无瑕、釉面反光的脸——能被所有人读成塑料感。**细节得自己点出来，模型不会白给。**

| 部位 | 必须写出来的可见细节 |
|---|---|
| 皮肤 | 毛孔级纹理、额头与眼下的细纹、鼻翼两侧自然阴影、颈部皮肤的真实起伏 |
| 头发 | 单根发丝可见、碎发自然散开、发际线有真实过渡（不是硬边） |
| 眼睛 | 虹膜纹理、角膜反光、下眼睑湿润感 |
| 织物 | 每一道织纹、起毛、皱褶走向 |
| 嘴唇 | 唇纹、自然的干湿质感 |

叠加后的目标：像次世代主机游戏（《最后生还者》《战神》）的人物特写——真实到你分不清是照片还是 CG。

⚠️ **与「去 AI 化」的分寸不冲突**：微细节要写在画风层，不是写在人物描述层。写在人物描述里会变成“满脸斑点”（见 SKILL.md 核心规则 4）。
