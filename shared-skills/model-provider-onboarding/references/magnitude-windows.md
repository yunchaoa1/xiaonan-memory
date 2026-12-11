# Magnitude 本机部署（Windows，实测跑通）

把一个 60~70 GB 的稀疏 MoE 模型塞进 16 GB 显存 + 31 GB 内存的笔记本并跑起来。全流程实测，坑全部踩过。

## 一、装

```bash
# 桌面版（含 CLI + 图形界面，能看硬件测评与模型推荐）
powershell -NoProfile -ExecutionPolicy Bypass -Command '& ([scriptblock]::Create((irm https://magnitude.dev/install.ps1))) -Desktop'
# 只装 CLI（服务器/无头）
irm https://magnitude.dev/install.ps1 | iex      # PowerShell 里跑
```

脚本自带发布者签名与 checksum 校验，成功时打印 `Installed app and CLI`。

**PATH 陷阱**：`C:/Users/<user>/AppData/Local/Programs/Magnitude/magnitude`（无扩展名、无 `--version` 输出）是 GUI 壳，直接执行什么都不打印。真正的 CLI 在一带空格的目录：

```
C:/Users/<user>/AppData/Local/Programs/Magnitude CLI/magnitude.exe
```

所有命令都用这个全路径，别指望 `which magnitude`。

## 二、代理（最容易卡死的地方）

模型的权重全从 HuggingFace 拉。国内直连 `huggingface.co` 超时（`hf-mirror.com` 能通，但引擎认不认镜像要现查）。

**实测可行的路是走本机代理，但有两个必须一起做的动作，少一个就失败：**

### 1. 桌面版的 service 不读 shell 环境变量

桌面 app 起的 `magnitude-service.exe` 是你另开的 shell 的**外部进程**，你 `export HTTPS_PROXY` 它看不见。症状：`models search` 报 `Hugging Face search failed`。

修法：**先杀掉桌面 app 全部进程，再用带代理的 `magnitude serve` 顶替**。

```bash
export HTTP_PROXY=http://127.0.0.1:<代理端口> HTTPS_PROXY=http://127.0.0.1:<代理端口> \
       NO_PROXY=127.0.0.1,localhost,::1 no_proxy=127.0.0.1,localhost,::1
"$M" serve        # 后台常驻，status 里 Owner 会变成 Headless
```

文档明写「the desktop app always wins」——桌面 app 活着时 `serve` 只会等待，所以杀进程不是可选步骤。

### 2. 忘了 NO_PROXY 会把本机请求也代理掉

代理开着而 `NO_PROXY` 没排除 `127.0.0.1` 时，CLI 访问本地服务的请求也被塞进代理，返回 **`Health returned HTTP 502`**。看到 502 先查 NO_PROXY，不是服务坏了。

代理端口不要猜。读系统设置：

```bash
reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" | grep -i ProxyServer
```

用户说「我开代理了」指的是**系统代理**，WinINET 那一层；Python/Rust 程序默认都不读它，仍要显式给环境变量。

## 三、模型存哪（C 盘不够的直接解）

默认根目录 `C:\Users\<user>\.magnitude\models`。一个 70 GB 的量化模型会把 C 盘吃穿，`models show` 里给出：

```
Installation  Failed
Reason        Not enough disk space. Free at least 2.02 GB and try again.
```

`models folders` 只管「扫描」已有 GGUF 的目录，**不是下载目标**。文档也没写改下载根目录的配置项。

**可行的做法是把默认目录用目录联接指到别的盘**，程序无需改配置：

```python
# 1. 停 serve  2. 清掉原目录  3. 建联接
subprocess.run(['cmd','/c','mklink','/J',
                r'C:\Users\<user>\.magnitude\models',
                r'D:\Magnitude\models'])
```

`mklink /J`（junction）不需要管理员权限，程序读写路径完全透明。

## 四、下载失败要去 show 里看

`models pull` **立刻返回**，只打印一行 `Downloading …` / `Check progress: …`。它只是把任务交给服务，不是下载过程。

所以下载失败时 `pull` 的输出里什么也看不到。失败原因在：

```bash
"$M" models show <model-id> | grep -iE "Installation|Progress|Runtime|Reason"
```

本次两个失败都是这样才发现的：先是磁盘不足（`Installation Failed` + `Reason`），再是网络。

监控进度用 `models list` 里那一行的百分比，或者直接看落盘目录增长：

```bash
du -sm "$HOME/.magnitude/models"     # 每隔 30~60 秒采一次算速率
```

实测 15~16 MB/s 时 67 GB 约 70 分钟。

## 五、装完之后是编译，不是立刻能用

下载完状态是 `Compiling/Optimizing`，它为本机显卡现场编内核，可能十几分钟。

```
Compiling 19% → Optimizing 39% → Installed → Unloaded → (load 后) Ready
```

编译没完成时 `load` 不会报错，只是不生效。等 `models show` 的 `Installation` 变成 `Installed` 再 load。

`models load` 也是**异步**的：命令 0.4 秒就返回，真正的加载要几十秒。`status` 里 `Active model` 出现模型名、`Runtime` 是 `Ready` 才算加载完。

## 六、接进 Hermes（别自己猜端点）

服务的 `127.0.0.1:10100` 是 Web UI，`/v1/*` 全部返回 HTML。真正的推理引擎在另一个自动分配的端口上，而且带 API key 鉴权（直接打返回 401）。

**不要手写 provider 配置，用官方命令让它自己写：**

```bash
"$M" connections list                 # 列出支持的 harness（Hermes 会被识别为 Installed）
"$M" connections connect hermes       # 自动往 config.yaml 写 provider
```

它写进去的是：

```yaml
providers:
  magnitude:
    name: Magnitude
    base_url: http://127.0.0.1:10100/inference/v1/proxies/hermes
    api_key: magnitude-local
    transport: chat_completions
```

注意 endpoint 里带 `/proxies/<harness>` 这一层。连完 `diff` 一下 config.yaml 确认改动范围（会顺带把 YAML 重新排版，那不是内容变更）。

**这条端点同样不能走代理**，测试脚本要么 `proxies={'http':None,'https':None}`，要么带上 NO_PROXY。

## 七、实测性能：跟推荐数字差一个数量级

参考配置：RTX 5080 Laptop 16 GB + 31 GB 内存，Qwen3.8 Flash Next 180B 总参 / 6B 激活，2-bit 量化 67.3 GB。

| 指标 | 引擎预测 | 实测 |
|---|---|---|
| 解码速度 | ~72 tok/s | **10~11 tok/s** |
| 内存占用 | — | 95.7%（31 GB 里只剩 1.3 GB）|
| 放置 | GPU 12 GB / RAM 26.5 GB / SSD 28.8 GB | 同左 |

**差 7 倍的原因**：26.5 GB 要进系统内存，而机器上开着浏览器、聊天软件时可用内存只剩几 GB，剩下 28.8 GB 的专家权重每次都要从 SSD 读。引擎的 tok/s 估算是按「测量那一刻的空闲内存」算的，不代表边干别的事边跑的真实速度。

**首字延迟尤其难看**：冷启动后第一问 2.7 tok/s，第二问 8.2，第三问 11.3 —— 缓存逐步填充。判断速度要跑三问以上取稳定值，别用第一问。

## 八、质量抽样（判断值不值）

同一台机器、同一模型，三类活的输出：

- **定义类**（「什么叫分镜」）：一句话说准，不绕。
- **创作类**（写 30 秒短剧开场）：有环境声（「荧光灯嗡嗡」）、动作带动机（「手指悬在屏幕上方，没有拿起来」）、冲突靠一个动作收（「把手机翻过去」）。不是 AI 那种平铺直叙。
- **推理类**（「16 GB 显存为什么能跑 70 GB 模型」）：原理正确，表述干净。

**质量不像 2-bit 该有的样子**——这个档位的实际可用性比量化位数暗示的高。真正的短板是速度，不是智力。

## 九、该不该装（判断口径）

先说清楚它能干什么：**只能跑文字模型。生图、生视频一概替代不了。**

算账：云端 flash 档一天认真干活几块钱，为省这点下载几十 GB、忍受 10 tok/s、还要和别的显存用户抢资源，多数时候不划算。

**真正的价值只有一条：涉密材料不出这台机器。** 需要本地转写、本地整理战略/融资/法务内容的场景，这是唯一解。按这个卖点讲，不按省钱讲。
