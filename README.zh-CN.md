<div align="center">

[English](README.md) &nbsp;|&nbsp; **简体中文**

# `visual-qa` · 眼见为实

**别信 AI 口头说“改好了”，给它装一双能同时看清 4 种屏幕的眼睛。**

一条命令，**热启动约 2.5 秒 / 冷启动约 5.7 秒**。把 `1920 / 1440 / 1280 / 390px` 四视口拼成单张红/黄/绿状态总览图，同时跑完 **9 项确定性 DOM 与光学硬伤检查**（含像素级双 Logo 光学对齐、幽灵对号、中文孤字、手机端横向溢出罪魁定位），**默认 100% 本地零上传、零闪 Dock、自带 `SKILL.md`**，让 AI 自己看图改到过关再交差。

[![CI](https://github.com/supereric918/visual-qa/actions/workflows/ci.yml/badge.svg)](https://github.com/supereric918/visual-qa/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e)](LICENSE)
[![默认严格本地模式](https://img.shields.io/badge/security-local--only-0f172a)](SECURITY.md)

<br>

<img src="assets/hero-zh.jpg" alt="眼见为实 · visual-qa — 别信 AI 口头说改好了，给它装上四屏眼睛" width="900">

<sub>真实本地实测：<strong>2.55s</strong> 抓出 <code>examples/buggy-page.html</code> 的 <strong>P0=13 P1=9</strong>，<strong>2.84s</strong> 复验 <code>examples/good-page.html</code> 全绿 <strong>PASS</strong>，全程零联网。</sub>

<br><br>

<img src="assets/demo-zh.gif" alt="眼见为实动态演示：2.5 秒四视口扫描当场揪出手机端横向溢出并复验全绿" width="900">

<br><br>

<img src="assets/demo-contact-sheet.png" alt="visual-qa 真实生成的四视口总览图样例" width="900">

</div>

---

## 为什么需要 `visual-qa`

用 AI 写前端页面久了，会发现一个很现实的 Agent 常识：**大模型写 HTML/CSS 天生是“盲写”的**——它只读得到源代码文本，看不到页面在 `1920px`、`1440px`、`1280px` 和 `390px` 手机屏幕上的真实渲染结果。想让 AI 一次交出不塌版的页面，最有效的办法是给它装一双能同时看清 4 种屏幕的眼睛，让它自己验收改到过关再交差。

缺少这套视觉闭环时，Vibe Coding 里天天会撞见这些糟心事：

- 桌面端好好的，切到 `390px` 手机端定价条直接飞出屏幕右侧
- 图片路径写挂了，页面悄无声息挂着一块灰框裂图
- 复选框明明没勾选，里面却常驻一个幽灵 SVG 对号
- 顶栏左右并排两枚 Logo，CSS 高度相同但实际视觉大小差一倍多
- 吸顶公告条叠加导航栏，在笔记本矮屏上生生吃掉三分之一高度
- 圆角卡片配一条粗暴的顶部粗边框，角落里塞满 `8.5px` 蚂蚁小字

`visual-qa` 一键交出两样硬证据：一张**带红绿黄状态角标的 2×2 四视口总览拼图 `contact-sheet.png`**（让多模态 Agent 和人眼一眼扫完），以及可接入 CI 的 **9 项硬伤体检报告与退出码**。

---

## 9 项确定性硬伤检查

| 级别 | 检查项 | 抓什么问题 | 为什么只读代码容易漏 |
|---|---|---|---|
| **P0** | `js_errors` | 未捕获的 `pageerror` 与 `console.error`（自动过滤 `favicon.ico` 与被拦截外链噪声） | 静态语法全对，浏览器一跑就报错 |
| **P0** | `broken_images` | 可见 `<img>` 出现 `!complete \|\| naturalWidth === 0` | 坏路径和残缺 data URI 在源码里毫无违和感 |
| **P0** | `horizontal_overflow` | `scrollWidth > viewportWidth + 2`，精准点名越界元素；即便 Chromium `is_mobile` 自动撑宽 `window.innerWidth`，仍按目标视口宽度铁面拦截 | 桌面端看不出，`390px` 真机直接向右裁切 |
| **P0** | `ghost_checkmarks` | 未勾选复选框（`:not(:checked)` / `aria-checked="false"`）内部仍显形可见 SVG 图形 | 漏写隐藏规则时，对号永远挂在框里误导用户 |
| **P1** | `tiny_text` | 手机端 `< 11px` 或桌面端 `< 10px` 的可见文本 | `rem`/`em` 层层叠加后很难肉眼心算真实像素 |
| **P1** | `orphan_cjk_lines` | 中文标题/按钮/卡片头折行后末行只剩 1 个孤字 | 只有真实字体渲染折行后才会暴露 |
| **P1** | `dual_logo_optical_mismatch` | 顶栏相邻两枚 Logo 的**真实非背景前景像素高度**比值 `> 1.28x`（基于 Pillow 采样） | SVG 透明留白不同时，CSS 设同高照样一大一小 |
| **P1** | `border_overlap_clash` | 圆角卡片（`radius >= 8px`）出现异宽顶部/左侧粗边框，或 `border-top` 撞上 `::before` 顶条 | 写在样式里觉得没事，渲染出来边角生硬打架 |
| **P1** | `sticky_viewport_bloat` | 顶部 `fixed`/`sticky` 栏合并高度占比 `> 30%` 视口高度 | 大屏下觉得还好，`1280x720` 笔记本上压抑感爆棚 |

- **P0 硬伤**：默认直接返回退出码 `1`。
- **P1 警告**：默认打印提示，加 `--strict` 时升级为退出码 `1`。
- **参数或环境错误**：返回退出码 `2`。

---

## 30 秒上手

> **不会敲命令行？直接把下面这句话发给你的 Claude Code / Cursor / Antigravity / OpenCode：**  
> `请阅读 https://github.com/supereric918/visual-qa，帮我装好工具并装载 SKILL.md，以后每次改完前端页面都自动截四视口红绿灯图验到全绿再交差。`

> **装完立刻试这 1 句话（30 秒看红绿灯总览图）：**  
> 直接对 AI 说：`跑一下 visual-qa examples/buggy-page.html --strict，打开生成的 contact-sheet.png 给我指出手机端哪几个元素溢出了` —— 你会亲眼看到它 2.5 秒交出四屏红绿灯总览图和精确到 CSS 选择器的硬伤清单。

环境要求：**Python 3.10+**。

### 方式一：一行试用（支持直接从 GitHub 运行；PyPI 发包计划中）

```bash
# 免全局安装直接试用（需 uv）
uvx --from "git+https://github.com/supereric918/visual-qa.git" visual-qa path/to/index.html

# 或用 pipx 隔离安装
pipx install "git+https://github.com/supereric918/visual-qa.git"
```

### 方式二：克隆仓库跑自带样例

```bash
git clone https://github.com/supereric918/visual-qa.git
cd visual-qa
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
pip install -e .

# 若本机尚无 chrome-headless-shell，再执行此命令安装轻量化无头壳
playwright install chromium-headless-shell
```

> **macOS 提示**：系统自带 `/usr/bin/python3` 为 Python 3.9（`pip 21.2.4`），不支持 Python 3.10+ 与 PEP 660 可编辑安装（`pip install -e .`）。请使用 Python 3.10+（例如 `python3.12 -m venv .venv` 或 `uv`）并先升级 `pip`。
>
> **自动复用本机无头壳**：若本机已存在 `~/.local/bin/chrome-headless-shell` 或 `PATH` 中包含 `chrome-headless-shell`，`visual-qa` 会自动优先复用，无需重复下载浏览器且 macOS 零 Dock 跳动。若 macOS 回退到 `.app` 浏览器包，会在 stderr 打印明确警告。

### 直接跑自带样例夹具

```bash
# 干净参考页 -> PASS（退出码 0）
visual-qa examples/good-page.html

# 刻意埋雷页面 -> FAIL（退出码 1），并生成四视口拼图
visual-qa examples/buggy-page.html --strict --out-dir ./vqa-demo
```

实跑输出片段（本机冷启动 `5.66s` / 热启动 `2.51s`）：

```text
visual-qa [PASS] examples/good-page.html | 5.66s | P0=0 P1=0
Contact sheet: /tmp/visual-qa-good-page-xxxx/contact-sheet.png

visual-qa [FAIL] examples/buggy-page.html | 2.51s | P0=13 P1=9
Contact sheet: ./vqa-demo/contact-sheet.png
  [P0] [390x844] horizontal_overflow: scrollW=504 > vw=390 a.cta-btn(right=392>390), section#pricing.pricing-strip(right=504>390), div.price-tag(right=480>390)
  [P0] [1920x1080] js_errors: (1): console.error: Pricing widget init failed: window.BILLING_CONFIG is undefined
  [P0] [1920x1080] broken_images: (1): data:image/png;base64,BROKEN
  [P0] [1920x1080] ghost_checkmarks: (1) visible checkmark SVG inside unchecked box: Accept terms (unchecked ghost ch[13x13]
  [P1] [1920x1080] dual_logo_optical_mismatch: Unbalanced optical height between adjacent logos: PulseGrid (36px) vs PartnerCo (16px), ratio 2.25x (> 1.28x)
  ...
```

### 体检本地开发服务

```bash
visual-qa http://127.0.0.1:5173/ --strict --report-json ./report.json
```

---

## 装成 Agent Skill（`SKILL.md`）

把仓库根目录的 [`SKILL.md`](SKILL.md) 放进你的 AI 编程工具技能目录，改完前端自动截四视口拼图亲眼验货：

```bash
# 全局安装（Claude Code / OpenCode / 兼容技能目录的工具）
mkdir -p ~/.claude/skills/visual-qa && cp SKILL.md ~/.claude/skills/visual-qa/SKILL.md

# 或仅在当前项目启用
mkdir -p .claude/skills/visual-qa && cp SKILL.md .claude/skills/visual-qa/SKILL.md
```

直接适配 **Claude Code**、**OpenCode**、**Cursor**、**Antigravity**，以及任何支持终端命令与看图的多模态 Agent。

---

## 安全设计：默认严格本地模式

- **白名单收紧**：默认仅放行本地 `.html`/`.htm` 文件与本机回环预览端口（`127.0.0.1`、`localhost`、`::1`）；自动拦截 `127.0.0.1.evil.com`、`localhost@evil.com` 与远程 `file://` 等绕过写法。
- **默认开启 Chromium 沙箱**：默认不传 `--no-sandbox`，仅在受限容器环境显式传 `--no-sandbox` 或设置 `VISUAL_QA_NO_SANDBOX=1` 时关闭。
- **路由拦截 + 主机解析封锁**：非本地外链请求与非本地重定向在 Chromium 路由层当场阻断（`blockedbyclient`），且默认追加 `--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1, EXCLUDE ::1`，一并封死 WebSocket、WebRTC 与 DNS 预解析外泄。
- **零登录态接触**：每次运行都新建临时隔离上下文，绝不读取日常 Chrome/Edge 配置与 Cookie。
- **零隐藏副作用**：除 `--out-dir`（默认临时目录）外不向系统乱写文件；JSON 报告仅在显式指定 `--report-json` 时落盘；全程零遥测、零云端上传。
- **公网预览显式放行**：仅在自检本人公网预览地址时手动加 `--allow-remote`。

完整安全策略见 [SECURITY.md](SECURITY.md)。

---

## 常用参数速查

| 参数 | 默认值 | 说明 |
|---|---|---|
| `target` | 必填 | 本地 `.html`/`.htm` 路径或本机回环 URL（`127.0.0.1`、`localhost`、`::1`） |
| `--out-dir` | 临时目录 | 单视口截图与 `contact-sheet.png` 输出目录 |
| `--viewports` | `1920x1080,1440x900,1280x720,390x844` | 逗号分隔视口列表（宽度 `<= 480` 自动开启手机 `2x` 高分屏模拟） |
| `--wait-ms` | `450` | `load` 完成后等待动画落稳的毫秒数 |
| `--timeout-ms` | `12000` | 单视口页面加载超时时间（毫秒） |
| `--chrome` | 自动探测 | 指定 `chrome-headless-shell` / Chromium / Chrome 路径（优先级高于 `CHROME_BIN`） |
| `--allow-remote` | 关闭 | 显式允许检查用户本人的公网 `http(s)` 预览地址 |
| `--no-sandbox` | 关闭 | 在受限容器环境中关闭 Chromium 沙箱（也可设 `VISUAL_QA_NO_SANDBOX=1`） |
| `--report-json` | 关闭 | 将完整结构化 JSON 报告写入指定文件 |
| `--json` | 关闭 | 在终端标准输出打印 JSON 报告 |
| `--strict` | 关闭 | 将 P1 警告一并计为失败（退出码 `1`） |
| `--version` | — | 查看版本号 |

**浏览器探测顺序：** `--chrome` → `CHROME_BIN` → `~/.local/bin/chrome-headless-shell` → `PATH` 中的 `chrome-headless-shell` → Playwright 自带无头壳 → 系统 Chrome/Chromium/Edge 回退。

同时支持 `python3 -m visual_qa <目标>` 直接运行。

---

## 运行单元测试

```bash
python3 -m unittest discover -s tests -v
```

---

## 与常见验收方式的对比

| 维度 | 手动切设备截图喂 AI | 写整套 Playwright E2E | 云端视觉回归 SaaS | **`visual-qa`** |
|---|---|---|---|---|
| **启动成本** | 每次人工反复切屏 | 每个页面手写断言脚本 | 需账号并上传源码/截图 | **零配置一条命令直接跑** |
| **耗时** | 几分钟反复返工 | 编写 + 维护数小时 | 依赖网络往返 | **热启动约 2.5 秒出 4 视口总览图** |
| **多模态 AI 友好度** | 零散多张图难对齐 | 只有报错日志无总览图 | 网页看板不方便本地读取 | **单张绿/黄/红框总览图 + 结构化 JSON 报告** |
| **隐私与桌面体验** | 人工切窗打断思路 | 易误起完整 Chrome | 截图出境上云 | **默认 100% 纯本地 + `chrome-headless-shell` 零闪 Dock** |

---

## 常见问题（FAQ）

**如何拦住 AI 编程助手在手机端还没修好时就宣称“页面改好了”？**  
把 `visual-qa` 接进你的 Agent 技能或 CI：发版前跑一条命令，遇到横向溢出、裂图、JS 报错或幽灵对号直接返回非零退出码 `1`，强制 Agent 看完 `contact-sheet.png` 修到全绿再交差。

**`visual-qa` 会把我的页面代码或截图上传到云端吗？**  
默认不会。本工具默认严格本地运行（仅允许访问本地文件与回环地址，零外联请求），只有显式传入 `--allow-remote` 时才会抓取公网 URL。

**为什么在 macOS 上优先调用 `chrome-headless-shell`？**  
直接调用 `Google Chrome.app --headless` 会触发系统 LaunchServices，导致 Dock 图标反复跳动且干扰主浏览器。`visual-qa` 默认自动探测 `chrome-headless-shell`，全程后台静默出图。

**怎么把它配进 Claude Code、Cursor、OpenCode 或 Antigravity？**  
直接把仓库自带的 [`SKILL.md`](SKILL.md) 复制到对应客户端的技能目录即可，Agent 改完前端页面会自动调用。

---

## 赛博大表哥（supereric918）开源系列

**[关注赛博大表哥（@supereric918）](https://github.com/supereric918)** 获取后续开源更新 · 作者：**赛博大表哥 · SuperEric**（全网同名 · `supereric918@gmail.com`）· MIT License

### Wave 1（已发布）
| 仓库 | 中文名与定位 |
| --- | --- |
| [**visual-qa**](https://github.com/supereric918/visual-qa/blob/main/README.zh-CN.md) | **眼见为实** · ~2.5 秒四视口网页视觉走查拼图与 9 项 DOM/光学硬伤验收 |
| [**html-deck-to-pdf**](https://github.com/supereric918/html-deck-to-pdf/blob/main/README.zh-CN.md) | **一稿过** · 16:9 HTML 提案满版 PDF 渲染、Poppler 逐页体检与中英字体裁剪 |
| [**mcp-http-gateway**](https://github.com/supereric918/mcp-http-gateway/blob/main/README.zh-CN.md) | **MCP 中枢** · 零依赖 `stdio` → HTTP 共享网关，按需唤醒、闲时 0 MB 休眠 |
| [**nomos**](https://github.com/supereric918/nomos/blob/main/README.zh-CN.md) | **约法** · 给 Agent 的 ~9 KB 运行协议：8 条红线、CTO 叫停门与自动建档 |
| [**amber**](https://github.com/supereric918/amber/blob/main/README.zh-CN.md) | **琥珀** · 多 Agent 共享记忆与资产中枢（PostgreSQL 17 + pgvector），数据库层防篡改 · `AGPL-3.0 + Commercial` |

### 下一站预告
**`bbridge`** · `camera-tuner` · `quota-widget` · `mic-pause` · `macos-cu`

---

如果 `visual-qa` 帮你赶在用户发现前拦住过一次手机端错版，欢迎点一颗 **Star**，让更多开发者少踩一次盲交的坑。

## 开源协议

[MIT](LICENSE) © 2026-2027 赛博大表哥 · SuperEric
