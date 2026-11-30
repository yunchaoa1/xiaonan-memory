---
name: subject-assets-opc-test
description: 生成主体资产图（人物四视图/场景主图+派生角度/道具）时加载。把已批准的 OPC 资产清单编译成一张资产图提示词；出图走豆包 Seedream 5.5（模型无关的编译模板）。
version: 0.4.0-rc
author: Hermes Agent
license: MIT
metadata:
  hermes:
    category: creative
    tags: [opc, seedream, subject-assets, direct-generation]
    related_skills: []
---
# Subject Assets 编译模板（出图走豆包 Seedream 5.5）

**出图工具（2026-11-18 换轨）**：默认出图走**豆包 Seedream 5.5**（火山方舟 API，纯文本提示词、全正向），最高 2K：**横屏 16:9 = 2816x1584，竖屏 9:16 = 1584x2816**（无 4K）。云电脑上的 Qwen-Image 2.1（ComfyUI 三件套）保留为**备用/批量通道**，工作流未拆。本模板与模型无关：编译规则（四格一致性、锁风全句、EXCLUSIONS）照用，出图参数按当次所用模型填。

## Prompt-Writing Rules（编译规则，模型无关；2026-09-24 立，2026-11-18 换轨 Seedream）

1. **写详细描述**——Seedream 5.5 吃自然语言长描述（约 300-500 词），纯文本全正向，不要极简关键词堆、不写否定句。
2. **肯定式为主**（官方倾向 positive phrasing）；排除项少而准，不能用来替代正向描述。
3. **身份分两段写：识别点用文字，颜值用固定托底句**——识别点（脸型/颧骨/下颌/眼型/眼距/眉形/鼻/唇/肤色/发际线）用文字写明白、跨图逐字不变；颜值（好不好看）整段粘贴《高颜值角色基线》里的颜值托底句。有参考图时参考图仍是最高身份锚，文字不取代参考图。多参考图按顺序绑定，并写明各图角色。
4. **保持项点到为止**——写"保持服装与发型不变"即可，不要展开描述要保留的内容。
5. **要渲染的文字引号逐字**；不确定的文字不加。
6. **画幅/分辨率只走参数**，不写进 prompt 正文。
7. 锁风措辞以正向为主，"东方五官 + 修长比例 + 国漫渲染"三锚点缺一不可（凡哥实测）。

## Style Selection

Use `references/opc-style-and-asset-tiering-v0.1.md`. Qwen-Image 2.1 has no fixed official
style menu; OPC presents five customer-friendly directions: 3D animated film, Japanese
anime, Korean full-color webtoon, Chinese ink/gongbi, and realistic cinematic concept
design. Lock one project style before generating characters or scenes and carry the same
style descriptor into every asset request.

The style is a platform-level global parameter chosen outside the node through a
customer-facing dropdown (`style_id`), inherited and never chosen or changed by this node.
It is adjustable across the project lifetime without rewriting subject facts. Character,
scene, and prop visible facts are decoupled from style: switching style changes only the
rendering language, not facial geometry, hairstyle, wardrobe structure, spatial topology,
materials, or palette logic. When compiling prompts, fill the `[STYLE]` placeholder with the structured style declaration for the locked `style_id` from `opc-style-prompt-vocabulary-v0.1.md` (style name + 2-3 key traits + one explicit exclusion, placed near the front of the prompt) — never a bare label such as "3D animated film style" (drifts toward realistic CGI), and never an over-stuffed keyword stack: Qwen-Image 2.1 reads natural-language description, so write the style as a sentence-level declaration rather than a keyword dump.

## High-Attractiveness Character Baseline（2026-11-26 技能师改：两段分工 + 颜值托底句 + 机械验收）

细则文件：`references/opc-high-attractiveness-character-rules-v0.1.md`。

**一、默认高颜值，降档要写明降在哪几项。** 除非剧本明确写了丑、老、病、糙、普通路人，所有角色按高颜值出；降档必须在提示词里点名降在哪几项，不许只写“长相普通”。

**二、两段分工（原来“不写五官”和“逐项写五官”两条矛盾的合并口径）。**

- **第一段 · 识别点（这是谁）**：脸型、颧骨、下颌、下巴、眼型、眼距、眼睑、眼尾走向、眉形、鼻梁鼻尖鼻翼、唇形唇厚、肤色、痣疤、发际线发型——用文字写明白，跨图逐字不变。有定基调图/参考图时，参考图仍是最高身份锚，文字识别点与参考图同时在场。
- **第二段 · 颜值托底（好不好看）**：紧接在识别点段后面，整段照抄细则里对应“性别+年龄”的托底句，一个字不改。
- **身份照识别点走，颜值照托底句走，两段都在，缺一段就是不合格。** 禁止把颜值要求拆成形容词塞进识别点句子里，也禁止为保相似度整段省掉颜值段。

**三、高颜值不许写空词。** 漂亮、帅气、出众、协调、均衡、精致、美丽、英俊、气质好、有魅力、五官端正——一律不许出现，出现就等于没写，按不合格退回。必须落到骨相、皮肤、眼睛、比例、发际线、身材的具体项（句子在细则“颜值托底句”一节，女/男 × 20/30/40 岁共六组，整段可粘贴）。

**四、男女、年龄分开。** 男重骨相立体、眉骨、下颌、身高体态；女重皮肤质感、面部柔和度、五官精致度、气质。20 像 20，30 像 30，40 像 40；高颜值不等于年龄消失，不许靠“嫩”糊过去。

**五、验收机械门槛（出图核对前必须逐条过，不靠眼力）。**

1. 查提示词里**有没有整段颜值托底句**：把细则中对应的那一组（性别+年龄）第一句和最后一句原文，在当次提示词里逐字搜索。
   - 两句都逐字命中 → 通过；
   - 缺其中任何一句、或被改写过 → **不合格，退回重编译，不许交图**。
2. 查**空词黑名单**（同上第三条第 8 个词），在提示词正文里逐个搜索，命中任何一个 → 不合格，退回重写。
3. 降档角色：查提示词里有没有写明降在哪几项（剧本丑/老/病/糙/路人以外的角色一律按第 1 条满额通过）。
4. 以上三条全过，才进入“同一张脸、没崩脸崩手”的出图核对；**提示词这道门没过，后面的核对做了也不算验收通过。**

**六、不要让所有角色长同一张脸。** 识别点段各人各异；托底句共用不改字，两者并存不冲突。

## Purpose

Compile one approved upstream asset specification into one direct Qwen-Image 2.1 subject-asset
sheet for one character, scene, or prop. The node generates the final asset in one pass; it
does not first produce a separate template and then expand it. It owns only fixed-rule prompt
compilation and image generation.

## Boundary

This node is a closed black-box production function with one single job: read one approved
upstream asset package/version, apply its own fixed rules, generate the designated visual asset
**once**, and deliver it. It does not read chat messages, customer requests, platform-side
instructions, other project files, or unapproved drafts. It never interviews or proposes
options. It never generates a second image for the same asset in one run.

A customer-requested local rewrite is a platform-model and version-orchestration concern, not a
node capability. The platform creates a new controlled approved input version, then this node
runs the same fixed rule again. Every prompt fact must resolve to a source field or a rule in
this Skill.

## Required Input

Input is one versioned JSON-like request containing:
- `node_run_id` and `prompt_schema_version`;
- approved `source_manifest[]` with path/URI, version, approval status, and SHA-256;
- `asset_spec` with `asset_id`, `asset_type`, `spec_version`, and `state_version`;
- sourced `visible_facts`, `required_invariants`, `allowed_changes`, and `explicit_unknowns`;
- controlled runtime `provider`, `runtime_model_id`, endpoint, and credential reference;
- requested size, quality, background, and output format;
- ordered `reference_images[]`, or an explicit empty list.
A credential reference may identify a secret but must never contain a secret value.

## Input Interpretation

A character input supplies stable visible identity facts and a declared state delta. The character's
stable visible identity facts (facial geometry, hair, skin, body proportions, wardrobe structure, and
worn accessories) come from two lawful sources only: (a) the visible fields of the approved upstream
asset package (identity masters and character snapshots), or (b) a customer-supplied appearance
specification delivered by the platform as a new controlled input version. The node never interviews,
prompts the user, or invents these facts. When neither source provides enough stable visible identity
facts to compile a four-view sheet, return `ASSET_BLOCKED` and do not infer appearance from occupation,
kinship role, or dramatic personality. A scene input
supplies spatial core, orientation/topology, visible anchors, and requested views. A prop input
supplies repeatable geometry, material, structure, state, and its social-use context when that
context is sourced by the approved upstream package. For wearable or carried props, that context
may include the user's life stage, era, daily environment, carrying need, and visible history of
use. These facts guide a common-sense design inference without becoming a literal occupational
costume. Explicit unknowns remain absent from the compiled prompt. The node does not resolve
missing information through questions, self-diagnosis, or invented design; it applies only the
declared input and fixed Skill defaults.

## Style Lock (凡哥 2026-09-04 定稿 v2)

项目 style_id=`3d_animated_film` 时，prompt 必须用**中国 3D CG 动漫锁风措辞**（国漫 3D 动画风：《凡人修仙传》《雄狮少年》质感——3D 建模+东方审美，非皮克斯非写实）：
- 结构：`Chinese 3D donghua animation style, Chinese 3D CG anime character, oriental facial features: oval face, refined phoenix eyes, slender small nose, slender realistic 7.5-head-tall proportions, elegant smooth skin, fine detailed hair strands, refined fabric folds, cinematic CG render, soft warm lighting, gentle depth of field`
- 显式排除（凡哥实测去皮克斯）：`not Pixar style, not Disney style, not western cartoon, no rounded chubby body proportions, no big circular western eyes, not photorealistic, not realistic skin pores, not flat 2D cel anime, no ink outlines`
- **禁用写实渲染词**：subsurface scattering skin / PBR material detail / volumetric lighting 会漂向写实 CG（凡哥实测），不得单独使用；要 3D 质感用 "Chinese 3D donghua cinematic render"。
- 凡哥历次纠正：裸标签漂 2 次元 → subsurface/PBR 偏写实 → large eyes/rounded 偏皮克斯欧美。**东方五官+修长比例+国漫渲染三锚点缺一不可**。
- 每张资产图的 prompt 都带这组锁风措辞，与 `references/opc-style-and-asset-tiering-v0.1.md` 的结构化风格声明合并使用。

## 定基调图 = 种子（画风传递的唯一可靠做法）

**画风定下来之后的第一张图叫定基调图（baseline）。它的用处不是“看看到不到”，而是当种子——后续每一个人物、
每一张四视图、每一个角度，都要拿它当参考图（图生图），而不是回头用原始照片或重新拿文字描述。**

流程：第一张从原始照片/文字出 → 用户确认画风 → **后续全部改成“以定基调图为唯一身份与画风依据，保持它的脸、
发型、画风不变，只做 X 改变（换角度 / 扩成四视图 / 换成另一个人）”→ 同样把它当种子往下一层传。**

**为什么不能用原始照片：** 原始照片是写实的，模型见了它会往写实方向拉——文字里写再多“二次元/动漫感”都拉不住。
同一个风格词串，用真人照片做参考出来的偏写实，用已经风格化的定基调图做参考出来的才是那个画风。

**文字定不住笔触，图才能。** 实测规律（凡哥逐轮反馈收敛出来的）：写“毛孔/细纹/真实皮肤质感”→太写实像照片；
删掉这些改“干净细腻通透”→塑料假；加“动漫式五官/眼睛大”→眼睛夸张。**同一句风格词，模型每次的理解都在飘，
靠改文字永远收敛不了。** 正确做法是：文字只负责“锁住什么、改什么”，画风本身交给参考图。

**风格词必须逐字一致。** 同一部剧的每一个资产（人物/场景/道具），风格句一个字不改地照拄。变一个词，就不是一个
世界的人了。改风格词只允许发生在“定基调阶段”，一旦定稿就冻结。

**冻结之后必须回头查已出资产（这一步不做就会出“混血片”）：** 人物批、场景批、道具批往往是**不同时间、不同
脚本**出的，定基调改词时最容易只改了人物、场景道具还停在旧词。做法：用 search_files 扫每个生图脚本里的风格常量
（通常叫 `STYLE` / `style`），把每批实际用的风格句并排列出来比对；时间戳也一并看（哪批先出、哪批后出）。
**查到不一致的，重出那一批**——不要指望视频模型的提示词把画风拉回来，参考图是什么画风成片就是什么画风。

## Universal Pure-White Background Rule

Every subject-asset image uses a pure-white canvas background (`#FFFFFF`) for every asset type.
Characters and props are isolated directly against pure white. A location keeps its approved
interior materials inside the floor-plan or camera-view footprint, while all unused canvas,
outer margin, panel backing, gutters, and separators are pure white. No gray, beige, colored,
transparent, textured, gradient, environmental, checkerboard, or decorative background is part
of the generated asset specification.

## Asset Sheet Contract

All deliverables use **Qwen-Image 2.1 native maximum size** and a pure-white (`#FFFFFF`) canvas,
panel backing, gutters, and separators. Two supported frames: **横屏 landscape 16:9 = 2816x1584**（Seedream 2K；Qwen 备用通道仍为 2752x1536）,
**竖屏 portrait 9:16 = 1584x2816**（Seedream 2K；Qwen 备用通道 1536x2752）. Do not upscale and call it native maximum.

**Grid Format Rule (凡哥 2026-09-04 定稿 v2，边框稳定约束)**：任何多面板宫格图（四视图人物/四视图道具/机械拼合的场景图）：
- **子图间分割线**（prompt 必写）：`uniform ultra-thin hairline dividers between panels, every divider exactly the same 1mm thickness, thin light-gray hairline lines`——每根线同粗细，禁粗细不一。
- **宫格外无边框**（prompt 必写）：`no outer frame, no outer border around the whole sheet`。
- **禁止项**（凡哥实测边框粗细不稳定，prompt 必写）：`no thick borders, no black frames, no comic panel outlines, no double lines, no colored dividers, no decorative edges`。
- 子图本身无描边，画面直达细线。

## Character Sheet

Principal character assets are a four-panel multi-view set, not a single portrait: exactly three
full-body standing views (front, one side, back) plus one **chest-up view** (胸部以上：完整的头、颈、双肩、
胸前一截衣服) at a slightly turned angle. The face detail remains the highest-priority identity reference —
keep it readable — but the fourth panel must hold the head at **35–45% of the panel height**.
"One side" means one side view only; never split it into left-side and right-side views.

第四格的口径演进（凡哥逐次实测收敛，按最新的来）：贴脸特写（头占 50–60%）✗ 头重脚轻 → 腰以上（头占
25–35%）凡哥否了，说头太小画面空 → **胸部以上（头占 35–45%）✓ 定稿**。写提示词时用"胸部以上特写，能看到
完整的头部、颈部、肩膀和胸口那一截衣服"，并把"头部高度占该格高度 35-45%"写进量化要求。

**Do not compile the fourth panel as "facial-feature detail / face close-up / 面部特写 / 贴脸".**
Four equal-width panels sit side by side: the three full-body panels carry a head about 1/7 of panel
height, so a fourth panel whose head fills 50–60% reads as a bobblehead sheet — top-heavy and
unbalanced. Commission the fourth panel as a waist-up half-body so all four heads carry comparable
visual mass while facial structure stays clearly legible. State "四格等宽" and "前三格人物脚底在同一水平线" explicitly.

Acceptance is measurable, not eyeballed: cut the sheet into four equal panels, measure the character's
ink bounds in panel 4, and confirm head height (crown to chin, estimated) falls in **25–35%** of panel
height. Over that, recompile and regenerate.

（上面 25–35% 是旧口径；按本文开头 Character Sheet 的**胸以上 35–45%** 验收。两种都要求量化测量，
不靠目测——量法：切四等份、取第四格非白像素的上下边界，头高=（头顶→下巴）/格高。）

**下游要用单张图时怎么裁：** 视频模型要的是单张人物图，四视图直接喂会把四格当成四个人。裁法：
用 PIL 统计**非白像素的列分布**定位第一格人物的真实左右边界（**不要盲目四等分**——人物不一定正好占满
格宽），只裁第一格且不能带出第二格一丝；人完整、垂直占画面高 85%；等比缩到宽 1024。裁完用 vision
逐张确认“只有一个人 / 人完整 / 脸清楚 / 无变形”。

**裁完还要贴回标准画布，别把细长条直接喂模型：** 从四视图裁出来的第一格往往接近 1:2.2 的细长条（只裁了
格宽、却是全高），直接送进视频模型会被拉伸或构图发怪。统一**贴到 2:3 竖幅画布（1024×1536），人物垂直占
92%、水平居中、白底**，再送。多角色用同一套画布参数，比例才齐。

**State-Version Rule (凡哥 2026-09-04 定)**: a changed outfit or an injury state is a new state
version — generate a complete new four-view character sheet of the same person wearing the full
new outfit, or with the injury on the body. Never render clothing as a separate wearable prop
sheet to composite onto the character, and never render an injury (bandage/wound/blood) as a
standalone patch sheet: reference images are always fully dressed, complete people, because
combining clothes or wounds onto a base body is unacceptable.

**Accessory Boundary (凡哥 2026-09-04 纠偏)**: removable accessories (hat, scarf, glasses,
handbag) are PROPS, not outfits — they never trigger a character state-version sheet. The
character sheet is always the accessory-free baseline; wearing states are combined downstream
at the storyboard/staging level by referencing the character sheet + the prop sheet together.
Only an actual clothing change or a body injury justifies a new character state version.

Establish sourced facial geometry, hair, skin, shoulder/upper-body proportions, current wardrobe
structure, worn accessories, and visible expression. Classify each visible fact as SOURCE_FACT,
DERIVED_DEFAULT, or UNKNOWN. A DERIVED_DEFAULT is allowed only when the approved identity/state
strongly entails a minimal, reality-grounded consequence. The standard for every DERIVED_DEFAULT
is plain common sense — what an ordinary person would regard as reasonable for that identity and
state, never a counterintuitive or attention-grabbing choice. Examples: a recently discharged
serviceman gets a short crew cut (板寸) with tapered sides and nape; a middle-aged homemaker gets
natural fine lines and a few white strands. Write the derived fact precisely (use "crew cut", not
"short hair") so the model actually enforces the detail instead of blurring it into a generic term.
External props are a separate responsibility and are absent. Do not infer bags, props, decorative design, or unrelated
biography from occupation or relationship. Keep age, clothing, hair, body proportions, palette,
style, and stable identity anchors consistent across the set.

## Scene Sheet（2026-10-08 凡哥定改版：主图先行 + 逐机位派生）

**背景**：一次生成"场景四宫格"会让四格**看着像四个不同场景**（材质/光线/尺度对不上——凡哥实测 ✗）。社区/行业共识（Nano Banana Pro"一图派生多机位"教程、Reddit r/aifilmmaking 场景一致性专帖、国内 AI 长片导演陈小雨"让 AI 每次只专注于一件事"）与项目角色四视图经验一致：**场景多格一次生成不稳定，必须分步**。角色四视图与道具四视图保持"一次多格"不变（已成熟），本条只改场景。

**三步流程（身份一致优先）**：
1. **主图（Scene Master）= 俯视图**：先单张生成场景**正俯视主图**（从正上方垂直向下看），作为场景身份锚——锁定**完整平面布局、四面墙及门窗位置、固定地标、走道关系**，同时锁定材质、配色与光线氛围。社区共识（B站场景一致性工作流："俯视图+九宫格是室内空间逻辑的定海神针"）与 Reddit r/aifilmmaking"master image 建立空间视觉事实"一致。此图为该场景资产的**唯一身份源**。
2. **逐机位派生**：以俯视主图为参考图（`<image1>`）做**图生图**，逐个生成平视机位（按剧本需要的区域，如灯室/木梯/门口），**每张只允许改变"机位"这一个变量**，其余全部写"与参考图完全一致"（空间布局/材质/配色/光线/地标）。墙面材质与细节由派生平视机位呈现。保持项点到为止。
3. **机械拼合**：需要多格交付形态时，把主图与派生图**机械拼合**为宫格（俯视在固定位置，作为空间总览格）。

底层契约不变：面板是同一场景的机位视图（主图 + 细节派生），全部属于同一场景并保持空间身份。
Scene Master fact: initial scene master view becomes the identity source of the scene asset.

The screenplay selects which empty spatial regions and fixed landmarks must be visible. It does
not authorize rendering characters, body parts, actions, plot props, shot labels, captions, or
storyboard annotations. Every panel is an unoccupied location view containing architecture,
fixed furniture, and permanent landmarks only. People, performance, handled objects, and prop
contact enter later in the storyboard node. Plot-critical ordinary props remain deferred to
storyboards.

### Common-Sense Base + Screenplay Addition

Establish a believable common-sense base first, then add the screenplay's fixed structures.
For a modern home, a living-room base normally includes a sofa seating area, a low coffee
table, a television on a low console, and a usable open activity area. A kitchen base reads as
a usable kitchen with its worktop/chopping-board area, hob, sink, and normal counter line. A
dining area reads as a usable dining area with a table and ordinary chairs. These are everyday
common-sense impressions, not a checklist. Incidental plants, ordinary furniture, small
appliances, and household details may appear when they are consistent with the dwelling and do
not contradict the screenplay; they do not trigger rework for quantity or unnamed source.

On top of that base, add only the screenplay's extracted fixed structures, such as an entrance
door with a clear wall-side area for a bag, a window sill with a green pothos, a washed-blue
dining cloth, a hob, or a chopping-board worktop. Do not render the extracted structure list
as an empty room; the base must remain recognizable and usable.

### Subject-Centered Spatial Anchoring

The scene compiler expresses cross-view consistency through visible subject anchors, not
camera-relative words alone. For each panel:

1. Select one visible fixed subject from the scene's visible fixed landmarks as the panel anchor
   (entrance door, sofa, coffee table, TV console, kitchen worktop, hob, dining table).
2. Describe every other visible fixed object from that anchor's own front, back, left, or right.
   Object-relative directions do not rotate when the camera moves.
3. Repeat the same object's unique identity, count, material, orientation, and nearest-neighbor
   relationships in every panel where it is visible.
4. A camera change may alter screen-left/screen-right, projection, occlusion, crop, and visible
   range only. It must not change real object coordinates, adjacency, orientation, or quantity.
5. Use at least two shared fixed landmarks between neighboring panels whenever the approved scene
   makes them visible.
6. Relationships unsupported by the approved scene facts remain unknown and are not invented.
   Plot props are not promoted into fixed landmarks.

The scene master view is the shared spatial truth. Each derived panel must be reversible: its
anchor and visible neighbor relationships must map to one unambiguous position in the master view.

## Scene Prompt Writing（2026-10-08 实测调通 · 凡哥验收"比较稳定"）

### 写法五条（社区实证 + 本地实测）

1. **开场句 = 画面是什么**：直接以画面内容开句（如"一间宽敞的石砌灯塔塔楼的一层室内，午后时分"），不用"为XX生成…"的任务式开头。
2. **物体流**：每个物体一个独立句子——"什么物体 + 在哪 + 什么材质状态"（如"一扇厚重的木门，高约两米，闭合在墙上，门板由竖向木板拼成"）。
3. **尺度自然句**：把"宽敞 / 直径足有五米 / 塔壁高约四米"写进散文句，防止空间被画成井；楼梯必须写"贴壁、无中柱、踏面保持水平、均匀平顺升高、绕行近一整圈"防折叠。
4. **排除段 = 名词列表 + "均排除"**：如"墙面上的第二道门、额外的拱形开口、散置的道具、人物、玩偶、文字，均排除"。**不写"不要…"否定句**（官方指南：否定句会催生对应概念；Qwen 默认 cfg=1 无 negative 通道，排除只能靠名词列表式正向写法）。
5. **风格句收尾**：视角 + 渲染 + 光 + 色调 + 氛围一句收（如"从塔顶斜上方约四十五度向下俯视，像从塔顶边缘探头往下看……电影级CG渲染，柔和暖光……"）。

### 避雷清单（本地实测踩坑）

| 坑 | 现象 | 正确做法 |
|---|---|---|
| 否定句"不要第二个门" | 每轮催生新门 | 名词列表式排除 |
| "门"字高频（>3次） | 墙上到处长门 | "门"只在自有句子里出现一次；其余用"出入口"或省略 |
| "通向 / 接入 / 内侧 / 通道" | 催生开口、门洞 | 删掉这些词；改"搭接 / 连到 / 靠墙" |
| "平台上方的开阔空间" | 催生"上层门" | 改"一整片连续的石砌墙面，向上延伸到画面之外" |
| "等轴测"术语 | 模型不认，出平视 | 改身体语言："从塔顶斜上方45度俯视、像探身往下看" |
| 不写尺寸 | 空间画成井 | 开场句写"宽敞"+ 散文句给直径/高度 |
| 楼梯只写"螺旋" | 踏板纸片感/折叠 | 写厚度三指 + 踏面/立板/踏沿可见 + 连续扶手 + 栏柱 + 无中柱贴壁 |

### 多层空间（楼上楼下）避雷（2026-10-08 灯室实测）

| 坑 | 现象 | 正确做法 |
|---|---|---|
| 顶层空间描写"上来的楼梯" | 塔顶凭空多出楼梯/出口 | **顶层只留"下去的口"**：写"从梯口向下隐约望见通往塔底的梯段"，楼梯本身一字不写 |
| 梯口画成正圆 | 地板中央一个大圆洞 | 写"**方形梯口，约一米见方**"（人通行口径，顺带防"猫洞"尺寸） |
| 梯口位置飘移 | 洞口跑到画面中央、与中央物件重合 | **贴墙 + 画面位置双锚定**："地面紧贴塔壁内侧……画面左侧紧贴塔壁处"，并写明"与中央灯台之间隔着一段开阔石地" |
| 上下层空间脱节 | 顶层梯口方位与下层楼梯不一致 | **连续性声明**："梯段沿同侧塔壁盘旋而下"——上层的口必须在下层楼梯的同侧正上方 |
| 平视机位拍地面物件 | 地面上的梯口不可见或乱放 | **拍地面必须用俯视**："比视平线略高的位置向下约三十度俯视"；平视只能拍立面 |
| 尺度句丢失 | 空间忽大忽小（井感复发） | **尺度句 = 固定段落，每版必带**：开场写"宽阔敞亮 + 直径X米"，并给 2-3 组参照（窗台高、灯台高、梯口尺寸） |

**验证版完整示例**：`references/scene-prompt-validated-2026-10-08.md`（潮汐塔塔底主图，凡哥验收通过）
Each panel repeats the empty-location contract independently: zero people, zero body parts, zero
text, zero labels, zero numbers, zero arrows, and zero loose plot props.

## Prop Sheet

A prop asset is a four-panel multi-view set, not a single front view: exactly four panels in one
Qwen-Image 2.1 native-maximum sheet (landscape 2752x1536 or portrait 1536x2752) — straight-on
front, one side, back, and one functional view.
The functional view shows the prop performing its core physical function (for example, a bag with its main
compartment opened, a lighter with the flame lit), derived from the prop's sourced physical
function rather than its story meaning. Establish silhouette, proportions, material, color, part
count, fasteners, controls, and current state. If the screenplay requires visible functional
states, the functional panel shows the primary function state; additional function states are
separate sheets with invariant parts and changed parts explicitly recorded. Ordinary keys, cups,
food, utensils, and generic household objects remain shot-level bindings. For wearable or carried
props, derive common-sense positioning from sourced user life stage, era, daily environment,
carrying need, and use history; do not equate occupation with military design or gender-coded color.

## Prompt Compilation

## One-Shot Generation Rule (凡哥 2026-09-04 定)

每个 asset_id 只调**一次**生成，结果生成后**立即交付并登记**。禁止重新生成、筛选、
择优、修图、或任何形式的"不满意再来一张"——节点没有第二次机会。生成一张 = 交付一张。

**场景例外（2026-10-08 凡哥定）**：场景资产采用"主图 + 逐机位派生 + 机械拼合"流程（见 Scene Sheet 节），
该流程整体视为**一次生成交付**（最终交付物为拼合后的场景资产图或主图+派生图集），
不属于"重新生成"，不受本条禁止约束。

1. Read the selected asset's approved visible facts and explicit unknowns.
2. Select the matching sheet job (character / scene / prop).
3. Compile the fixed prompt in the order: task, output, camera/projection, visible facts,
   layout/topology, invariants, allowed change, background/light, exclusions.
4. Send one generation request with the controlled runtime settings.
5. Output the generated image.

## Prompt Rules

The prompt contains only sourced visible facts, required invariants, the current state delta,
and neutral presentation wording. It may describe framing, plain presentation, or a clean
background for subject presentation. It must not add biography, motivation,
cinematic action, setting history, symbols, text, decorative architecture, or style facts.
Unknowns are not negative prompts and are not silently filled by model convention. Preserve
them as unknown in the fact map; use neutral wording only when it does not assert a value.
Keep external props, abilities, and scene bindings outside the identity master prompt.

## Runtime Resolution

**出图默认走豆包 Seedream（火山方舟 API）**；云电脑 Qwen-Image 2.1（ComfyUI 本地工作流）保留为备用通道。画幅按 Asset Sheet
Contract 的横屏/竖屏原生最大尺寸走工作流参数，不写进 prompt 正文。Runtime
telemetry, file validation, acceptance, and asset lifecycle management belong outside the Skill。

### 方舟 API 写法（实测跑通，照这个调）

```
POST https://ark.cn-beijing.volces.com/api/v3/images/generations
Authorization: Bearer <ark-... key>
{"model": <模型ID>, "prompt": <中文纯正向>, "image": <base64 或 URL>,
 "size": "2K", "response_format": "url", "watermark": false}
```

- **模型 ID 先查再用**：`GET /api/v3/models` 列出账号可见模型，取 `output_modalities` 含 `image` 的那几个。
  **列表里能看见不等于开通了**——没开通的调用会返回 `ModelNotOpen`，换同系列的另一个版本重试。
- **参考图用 base64 data URL**：`data:image/jpeg;base64,<...>`，不需要先传图床，实测可用。
- **`"watermark": false` 必须显式加**，否则右下角会印“AI生成”，落在衣服上裁不干净。
- 返回的 `url` **必须立即下载到本地**，它会过期。

### 成本纪律（凡哥在意这个，每一分都要花在出图上）

- **不要拿测试图探接口**。key 验证过就直接出真图，不要先出个红苹果看看通不通——那是白钱。
- **试风格阶段用低分辨率**（1K 级），定了画风再出 2K 成品。
- **每次出图前先报数**：“这次出 N 张，大概多少钱”，用户点头再跑。
- 一张 2K 约一块多，不便宜。**说清一次要跑几张，不要一张一张试**——用户会问“怎么效率这么低”。

## 验收口径补充（2026-11-26）

- 高颜值细则里的“颜值托底句”，来源是**本项目实测经验**；其中林蔚一案的失败（识别点写全、颜值没写、脸规整但普通）已由凡哥确认，其余五组按同一规律收敛写出，**尚未逐组实拍验收**。
- 细则里引的 Qwen-Image 2.1 官方资料已原地标注“来源模型已退役，未在豆包验证”，只作历史记录。
- 模型方从未发布中文高颜值词表；技能里不写官方出处。

## Output

Output the one generated image for the selected asset. Delivery, storage, and versioning of the
delivered asset happen outside this node.

## Prompt Templates

Use `references/prompt-compilation-templates-v0.1.md` for the character, scene, and prop sheet
prompt structures.
