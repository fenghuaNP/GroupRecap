<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/branding/grouprecap-lockup-dark.svg">
    <img src="docs/branding/grouprecap-lockup.svg" width="420" alt="GroupRecap">
  </picture>
</p>

<h1 align="center">把群聊和好友私聊做成年度回顾</h1>

<p align="center">
  在本机整理 QQ 和 Windows 微信聊天记录，从作息、热词和表情包里挑出值得回看的故事。<br>
  生成群聊报告、个人回顾与双人好友年度，分享成网页、海报或独立 HTML。
</p>

<p align="center">
  <img src="web/src/assets/sample-duo.png" width="25%" alt="示例群互动搭档">
  <img src="web/src/assets/sample-4.png" width="25%" alt="群里常用的表情">
  <img src="web/src/assets/sample-person.png" width="25%" alt="个人群聊行为字母卡">
  <br>打开应用，点击「查看示例报告」就能体验虚构球友群的回顾，无需登录。
</p>

<p align="center">
  <a href="https://github.com/ZiHuixi/GroupRecap"><img alt="衍生自 ZiHuixi/GroupRecap" src="https://img.shields.io/badge/%E8%A1%8D%E7%94%9F%E8%87%AA-ZiHuixi%2FGroupRecap-237a70?style=flat-square"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square">
  <a href="LICENSE"><img alt="GPL-3.0-only" src="https://img.shields.io/badge/license-GPL--3.0--only-237a70?style=flat-square"></a>
</p>

> **衍生项目说明**：本仓库是 [ZiHuixi/GroupRecap](https://github.com/ZiHuixi/GroupRecap) 的衍生修改版，基于原项目学习参考，增加好友私聊年度总结及聊天记录读取稳定性修复。感谢原作者 **ZiHuixi** 与协作者 **yujingkun1** 以 **GPL-3.0-only** 开源原项目。本仓库不是原作者的官方发布版，原项目的版权与第三方声明均予保留。

<p align="center">
  <a href="#核心特色">核心特色</a> ·
  <a href="#内置主题">内置主题</a> ·
  <a href="#使用指南">使用指南</a> ·
  <a href="#好友年度使用指南">好友年度</a> ·
  <a href="#报告可以看什么">分析内容</a> ·
  <a href="#隐私与数据">隐私与数据</a> ·
  <a href="#技术与开发">技术与开发</a>
</p>

## 核心特色

- **多来源支持（QQ 与 Windows 微信）**。Windows 完整包内置托管 NapCat（QQ）与 Windows 微信 4.x 原生只读采集；macOS / Linux 可从源码运行，并通过外部 NapCat 桥接获取 QQ 群聊。好友年度目前使用 QQ 私聊记录。
- **群聊、个人与好友三重视角**。群聊与个人回顾覆盖 **24 个域、162 个分析项**；好友年度把两人的私聊整理成 **34 页**报告，包含时间节奏、双方性格侧写、关系阶段、主要话题、互动纪录和值得纪念的节点。
- **好友记录可续传，报告可单独导出**。在好友页面直接连接 QQ、读取好友列表并选择年份；支持暂停、断点续传和重新获取。报告可翻页预览、点击高频词查看双方使用次数，并导出为独立 HTML。
- **统计可追溯，文字可以校对**。在「文字审核」查原文、核对计数，调整合词、拆分、归并和排除规则。常用合词可存入本机群词库，供同一群下次分析使用。
- **表情包和原图可以补取**。分析区分自带表情、商城表情、群友发过的表情包和 Unicode Emoji。采集时可预取素材，也可在编辑器按版式、榜单和导出容量补取。内置主题同时随包提供 QQ 与微信自带表情素材（`qq-faces` / `wechat-faces`），微信自定义贴纸支持按档位按需拉取。
- **挑主题、拖模块、预览后分享**。分别调整群聊和个人版式，可导出静态站点 ZIP 或生成 PNG 海报。分析在本机完成，分析快照与分享内容分别设置隐私。
- **AI 文案按需开启**。可以用 OpenAI 兼容接口生成，也可把提示词或任务 ZIP 交给外部工具。应用内可逐批查看发送内容及预算，采用的文案才会随报告导出。默认版式可直接导出。
- **多来源脱敏诊断与本机反馈**。出错时可一键复制脱敏诊断信息或按编号排查，聊天正文、账号与凭据留在本地边界。
- **可以自己做主题**。在编码 Agent 中打开仓库，说「我想做一个报告模板」，从合成样例、交互样张一路做到验收和发布。[主题开发套件](templates/_toolkit/README.md)

## 内置主题

以下画面从同一份合成样例渲染，表情包榜使用实际聊天中出现的示例贴纸。

### 群聊纪事

默认主题。用简洁的留白、头像地图和图表串起群聊时间线。[主题说明](templates/standard/README.md)

![群聊纪事的封面、表情包榜、行为字母卡、媒体总览和个人回顾末页](docs/branding/showcase-standard.webp)

| 群聊海报 | 个人海报 |
| --- | --- |
| <a href="docs/branding/poster-standard-group.png"><img src="docs/branding/poster-standard-group.png" width="210" alt="群聊纪事群聊海报"></a> | <a href="docs/branding/poster-standard-person.png"><img src="docs/branding/poster-standard-person.png" width="210" alt="群聊纪事个人海报"></a> |

### 表情现场

用立体 Emoji、醒目的版式和群友名片呈现同一份聊天记录。

![表情现场的封面、表情包榜、常用表达、互动搭档和个人回顾末页](docs/branding/showcase-emoji-pop.webp)

| 群聊海报 | 个人海报 |
| --- | --- |
| <a href="docs/branding/poster-emoji-pop-group.png"><img src="docs/branding/poster-emoji-pop-group.png" width="210" alt="表情现场群聊海报"></a> | <a href="docs/branding/poster-emoji-pop-person.png"><img src="docs/branding/poster-emoji-pop-person.png" width="210" alt="表情现场个人海报"></a> |

## 使用指南


1. **下载并启动 Windows 完整包（推荐）**。从[本衍生版 Releases](https://github.com/fenghuaNP/GroupRecap/releases)下载 `GroupRecap-v1.1.4-win64.zip`，完整解压到普通目录后双击 `GroupRecap.exe`，无需安装 Python 或 Node.js。请保留同级运行文件，不要只复制 exe。需要修改源码时，准备 Python 3.10+ 和 Node.js 22，按[从源码运行](#从源码运行)安装依赖、构建前端并启动。浏览器未自动打开时，访问控制台显示的本机地址。
2. **获取群聊记录（QQ / Windows 微信）**。
   - **QQ**：先正常退出另行启动的 QQ。到「聊天记录 → 从 QQ 获取」点「启动连接」，在 QQ 窗口登录。点「读取群列表」，选群和北京时间日期（含起止两天），可勾选「同时预取报告素材」，再点「获取聊天记录」。[获取与续传](docs/NAPCAT_USAGE.md#获取聊天记录) · [外部 NapCat 桥接](docs/NAPCAT_USAGE.md#macos--linux-外部-napcat-桥接模式可选)
   - **Windows 微信**：保持已登录的 Windows 微信 4.x 运行。到「聊天记录 → 从微信获取」点「连接微信并读取群列表」（或选择已有可读的 SQLite 快照清单），选群和日期，预览后确认归档；明文副本按所选群裁剪且退出时自动清理，本机密钥由 Windows DPAPI 保护。[微信获取说明](docs/WECHAT_SNAPSHOT.md)
3. **分析并确认文字结果**。在已保存的记录里点「开始分析」，设置日期、规则和分析快照隐私。完成后进入「文字审核」，用「查原文」抽查热词和表达，修正误分词后点「确认文字结果，继续」。[审核与编辑](docs/NAPCAT_USAGE.md#审核与编辑)
4. **选主题并编辑两套版式**。选中主题后点「使用此模板，进入编辑」。在「版式编辑」切换群聊与个人报告，增删或调整模块，切换成员核对预览。需要表情包或图片时打开「报告素材」，微信来源默认推荐仅含群聊页贴纸的轻量档位。可按需加 AI 文案。[补图指南](docs/NAPCAT_USAGE.md#报告素材与缺图处理)
5. **核对范围并导出**。点「导出报告」，检查分享范围，再点「导出站点 ZIP」。公开传播仍保留统计词语和梗，外传前请解压打开 `index.html` 核对成品。在「导出中心」可以直接打开成品、保存群聊海报或定位 ZIP 文件。[隐私与导出](docs/NAPCAT_USAGE.md#隐私分享与导出)

6. **上传站点，把链接发给群友**。导出的报告可以发布到你选择的任何兼容静态托管服务，这里以[花生壳 Drop](https://hsk.oray.com/drop) 为例。打开 Drop，将导出的站点 ZIP 拖入上传区。发布后，用手机或浏览器的无痕窗口打开生成的公网链接，检查翻页、图片和允许公开的个人回顾入口，确认内容适合分享后，再把链接发给群友。[贝锐静态托管说明](https://service.oray.com/question/57314.html)

遇到采集、分析或导出异常时，可点击界面中的「复制诊断」或在「设置 → 诊断与反馈」按编号排查。[诊断与反馈](docs/DIAGNOSTICS.md)

### 好友年度使用指南

好友年度复用原项目的本机 QQ 连接，不需要把聊天记录上传到第三方服务。请使用 Windows，并按上节先启动应用。

1. **打开好友年度并连接 QQ**。进入左侧「好友年度」，点击「启动连接」，在打开的 QQ 窗口中登录并按提示完成验证。也可以先正常退出另行启动的 QQ，再从这里启动。页面会显示当前连接状态。
2. **读取并选择好友**。登录后点「读取好友列表」，可按昵称、备注或账号搜索。选择一位好友和要回顾的年份，再点「获取聊天记录」。日期按该自然年统计，读取时长取决于记录数量与 QQ 返回速度。
3. **等待读取，必要时续传**。读取过程中可暂停；中断后回到相同好友与年份的任务，点击继续即可从本机已保存位置续传。发现历史记录有缺口时，可重新获取以补全，不要为了赶进度反复新建任务。
4. **打开并翻阅 34 页报告**。任务完成后点「打开年度报告」。报告包含年度总览、完整日历、双方聊天节奏、性格侧写、关系轮廓与阶段、共同词汇、戳拍互动、主要话题、表情与图片、聊天纪录及纪念节点。使用报告底部按钮翻页，或从目录跳转到对应章节。
5. **查看词语详情并导出**。在高频词云页点击词语可查看总次数和双方使用拆分。点「导出独立 HTML」得到可离线打开的单文件报告；**默认不包含聊天原句**，只有主动勾选「包含聊天原句」后才会导出原句。

好友报告由本机统计生成，**不调用 AI**。其中性格与关系内容只是根据聊天行为生成的趣味画像，不是心理诊断，也不是对现实性格或两人关系的定论。样本过少时，部分页面会显示样本不足或保留空白，这是正常结果。

## 报告可以看什么

项目分析目录涵盖 **24 个域、162 个分析项**。下表按使用场景给出报告中的代表性问题。每个域内的项目、计数方式、样本条件和输出都可在[分析项目录](docs/ANALYSIS_CATALOG.md#按域查找)逐项查阅。

| 想回看什么 | 对应分析域 |
| --- | --- |
| 群里有多少消息、哪些天热闹、谁常出现？ | [群级元信息](docs/ANALYSIS_CATALOG.md#domain-group)、[时间作息](docs/ANALYSIS_CATALOG.md#domain-time)、[生命周期](docs/ANALYSIS_CATALOG.md#domain-life)、[对比排名](docs/ANALYSIS_CATALOG.md#domain-cmp) |
| 大家怎么发消息、主要和谁聊、发过哪些语音或分享？ | [消息行为](docs/ANALYSIS_CATALOG.md#domain-msg)、[社交网络](docs/ANALYSIS_CATALOG.md#domain-social)、[关系情感](docs/ANALYSIS_CATALOG.md#domain-rel)、[行为画像](docs/ANALYSIS_CATALOG.md#domain-person)、[分享内容](docs/ANALYSIS_CATALOG.md#domain-share) |
| 聊过什么话题、流行过哪些口头禅和复读？ | [语言文本](docs/ANALYSIS_CATALOG.md#domain-word)、[话题语义](docs/ANALYSIS_CATALOG.md#domain-topic)、[梗文化](docs/ANALYSIS_CATALOG.md#domain-meme)、[群史考古](docs/ANALYSIS_CATALOG.md#domain-hist) |
| 常发哪些图片、表情和表情包？ | [媒体文件](docs/ANALYSIS_CATALOG.md#domain-media)、[表情总览](docs/ANALYSIS_CATALOG.md#domain-emote)、[自带表情](docs/ANALYSIS_CATALOG.md#domain-face)、[商城表情](docs/ANALYSIS_CATALOG.md#domain-market)、[表情包](docs/ANALYSIS_CATALOG.md#domain-pack)、[Unicode 表情](docs/ANALYSIS_CATALOG.md#domain-emoji) |
| 有哪些群聊纪录和趣味比较？ | [极端纪录](docs/ANALYSIS_CATALOG.md#domain-rec)、[可玩性](docs/ANALYSIS_CATALOG.md#domain-play)、[跨维度](docs/ANALYSIS_CATALOG.md#domain-cross) |
| 数据里有哪些消息结构、覆盖和缺失情况？ | [结构统计](docs/ANALYSIS_CATALOG.md#domain-struct)、[数据质量](docs/ANALYSIS_CATALOG.md#domain-qa) |

例如，群聊行为字母卡用 **E/I**、**N/S**、**F/T**、**J/P** 表示成员在主动互动、长消息、视觉表达和活跃日覆盖上的群内相对位置，供趣味回顾。样本不足时可能没有字母结果。各维度的分母、分界和样本门槛见[行为字母卡的统计口径](docs/ANALYSIS_CATALOG.md#item-play-mbti)。

## 隐私与数据

**请妥善保管原始聊天记录、本地分析结果，以及导出的站点 ZIP、海报、好友年度 HTML 和分享链接。** 涉及其他群成员或好友的消息、图片、昵称、账号及可识别信息时，请先取得相关人员的许可，再用于分析或分享。发布前请预览并核对实际导出的内容，移除不宜公开的群名、昵称、头像、原文和图片。即使隐藏了名字，独特的措辞、图片或互动统计也可能让熟人认出当事人；不确定能否分享时，请不要公开。

**链接未公开，不代表内容受访问控制。** 上传到第三方静态托管、网盘或外部 AI 服务前，请确认平台的可见范围、访问限制、数据留存和删除规则。公开链接可能被转发，内容可能被搜索引擎收录、缓存或下载；撤下原页面也不一定能收回已有副本。第三方服务由各自的平台运营，不属于 GroupRecap；本项目无法控制平台如何保存、处理或传播你上传的内容。请自行确认分享范围并管理已上传的版本。

分析快照隐私决定本地快照保留哪些字段，原始归档继续保存在实际数据目录。分享隐私应用于本次预览和导出。隐藏原文后，热词、梗和汇总统计仍可能展示。变更已经发出的报告时，请重新导出，并更新或撤下已上传的版本。

连接 QQ 或读取 Windows 微信、在线补取素材、加载远程头像、使用外部 AI 或静态托管时会访问对应服务或读取本机客户端数据。从 Windows 微信读取时，应用只读打开快照并按所选群裁剪明文副本（退出时自动清理），本机密钥由 Windows DPAPI 保护，联系人备注不进入报告字段；应用生成的脱敏诊断信息也不含聊天正文、账号或凭据。发布公网链接前，请解压核对实际可见范围。开启 AI 内容联动或识图时，可逐批检查将发送的节选和图片。[隐私选项](docs/NAPCAT_USAGE.md#隐私分享与导出) · [微信数据边界](docs/WECHAT_SNAPSHOT.md#受控范围) · [诊断与反馈](docs/DIAGNOSTICS.md) · [AI 发送内容](docs/AI-COST.md#发送内容) · [数据位置](docs/CORPUS-OPERATIONS.md#数据位置)

## 技术与开发

| 部分 | 实现 |
| --- | --- |
| 本机工作台 | Python 3.10+、FastAPI、Uvicorn、Pydantic v2。前端使用 Vue 3、TypeScript、Vite 和 vue-draggable-plus。 |
| 消息库和分析 | SQLite WAL、Zstandard 分块压缩、jieba-fast 分词，多进程执行与派生产物复用。 |
| 主题和交付 | 原生 HTML、CSS、JavaScript，随包的 Apache ECharts 6、Pillow，导出静态站点和 PNG 海报。 |
| 多源采集和发行 | QQ（NapCat Framework 与外部桥接）、Windows 微信（SQLCipher 4 只读裁剪与 Windows DPAPI 密钥保存）、PyInstaller、Ed25519 签名校验的 Windows 更新包。 |

Windows 提供完整桌面发行包（内置 QQ 托管 NapCat 与 Windows 微信原生只读读取）；macOS 与 Linux 可从源码运行分析、编辑、导出，并通过外部 NapCat 桥接采集 QQ 群聊。CI 在 Windows 上运行，后端覆盖 Python 3.10–3.12，前端使用 Node.js 22。[CI 配置](.github/workflows/ci.yml)

```text
QQ（NapCat）/ Windows 微信采集 → 版本化消息库 → 冻结数据集
   → 能力裁剪与数据源 → 指标与配方 → Analysis → 文字审核
   → Plan → Scene → 分享隐私 → 静态站点与 PNG 海报
```

`Analysis` 保存计算结果，`Plan` 保存编辑选择，`Scene` 将展示数据绑定到主题模块。[分析架构与数据契约](docs/ANALYSIS_ARCHITECTURE.md)

### 从源码运行

准备 Python 3.10+ 和 Node.js 22，在仓库根目录运行以下命令。

```powershell
python -m pip install -e ".[dev]"
npm --prefix web ci
npm --prefix web run build
python -m app.main
```

| 参数或环境变量 | 用途 |
| --- | --- |
| `--port 8765` | 固定本机端口，默认自动选择空闲端口。 |
| `--no-browser` | 启动时由用户自行打开浏览器。 |
| `--version` | 打印当前版本并退出。 |
| `--data-dir`、`GROUPREPORT_DATA_DIR` | 命令行参数优先，其次为环境变量、程序旁可写的 `data/`、系统本地应用数据目录。 |
| `GROUPREPORT_API` | Vite 开发代理的 API 地址，默认 `http://127.0.0.1:8765`。 |

### 仓库入口与验证

| 目录 | 用途 |
| --- | --- |
| [`app/`](app/) | `providers / napcat / wechat / ingest / corpus` 负责多源采集与归档，`friends` 负责好友记录续传和双人年度报告，`declare / measure` 定义和计算指标，`view / compose / deliver` 负责展示与交付。 |
| [`web/`](web/) | Vue 工作台、报告编辑器、素材和导出界面。 |
| [`templates/`](templates/) | 两套内置主题、共享运行时和主题开发套件。 |
| [`tools/`](tools/) 和 [`tests/`](tests/) | 开发工具、打包、数据维护和回归测试。 |
| [`docs/`](docs/) | QQ 与微信获取指南、诊断说明、分析目录和开发文档。 |

```powershell
python -m pytest
python -m ruff check app/
node --test tests/napcat-plugin.test.mjs
npm --prefix web test
python tools/theme.py check standard
python tools/theme.py check emoji-pop
python tools/build_analysis_methods.py --check-catalog
```

Ruff 由 `.[lint]` 安装。前后端联调、浏览器检查、签名与 Windows 打包见[开发说明](docs/DEVELOPMENT.md)。仓库内的 Agent 协作流程见 [AGENTS.md](AGENTS.md)。

## 原项目开发协作

原项目由 **GPT-6.2-sol**、**GPT-6.1-sol**、**DeepSeek-V4.1-Flash-1017**、**GPT-6-Astra**、**Gemini-4-Hydrogen**、**Gemini-4-Neon** 和 **Claude-Opus-5.5** 参与开发。**ZiHuixi** 和 **yujingkun1** 在旁协助。好友年度及本仓库后续修改请见本仓库提交记录。

## 许可、致谢与反馈

本衍生仓库继续采用 **GNU GPL v3.0（GPL-3.0-only）**。原项目版权所有 © 2026 **ZiHuixi** 与 **yujingkun1**。[许可证正文](LICENSE)

**特别感谢原项目 [ZiHuixi/GroupRecap](https://github.com/ZiHuixi/GroupRecap)**。本仓库以其源码、群聊分析流程、NapCat 连接方式和报告设计为学习参考，在其基础上增加好友私聊年度总结。上游项目与本衍生版本相互独立，问题反馈请分别提交到对应仓库。

感谢 [NapCat](app/napcat/NAPCAT-LICENSE)、[jieba-fast](https://github.com/deepcs233/jieba_fast)、[FastAPI](https://fastapi.tiangolo.com/)、[Vue.js](https://vuejs.org/)、[python-zstandard](https://python-zstandard.readthedocs.io/)、[Pillow](https://python-pillow.org/)、[Apache ECharts](templates/_shared/CHARTS-NOTICES.txt)、[qrcode-generator](templates/standard/vendor/qrcode-LICENSE.txt)、[QFace](templates/_shared/assets/qq-faces/NOTICE.md)、[微信自带表情](templates/_shared/assets/wechat-faces/NOTICE.md)、[Unicode Emoji 数据](app/measure/toolkit/UNICODE-LICENSE.txt)、[Fluent Emoji](templates/emoji-pop/assets/FLUENT-EMOJI-LICENSE.txt)、[Inter](templates/standard/assets/fonts/OFL.txt)、[Noto Sans SC](templates/standard/assets/fonts/NotoSansSC-OFL.txt) 和 [tiktoken](app/deliver/ai_data/TIKTOKEN-LICENSE.txt)。第三方组件与素材随各自声明分发。

[本衍生版问题与建议](https://github.com/fenghuaNP/GroupRecap/issues) · [原项目](https://github.com/ZiHuixi/GroupRecap) · [安全反馈](SECURITY.md) · [更新记录](docs/CHANGELOG.md)
