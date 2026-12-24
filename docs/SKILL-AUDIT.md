# MingsiSkills 技能审计与升级记录

日期：2026-12-24。范围：原仓库的三个技能 `android-dev`、`neoforge-dev`、`minecraft-modeling-item-block`。方法是只读审阅正文、按 Agent Skills 规范检查包结构、实际运行 Minecraft 技能的离线工具/案例、记录目标运行时未实测项。Android/NeoForge 没有随仓库附带完整工程，因此下面的“已修正”指**文档层面改正**，不表示在真实 Android/NeoForge 工程中编译/启动通过；文中行号均指**审计前原文件**。

## 1. 规范与仓库结构

依据 [Agent Skills specification](https://agentskills.io/specification)：必需 `name`（1–64、小写字母数字连字符、与父目录一致）与 `description`（1–1024、写清做什么与何时用）；公共可选键只有 `license`、`compatibility`、`metadata`、`allowed-tools`。不同宿主支持额外字段，但 claude.ai 上传等严格路径可能拒绝未知键。

| 发现（升级前） | 处置 |
|---|---|
| 三个技能散落根目录，不是标准多技能布局 | 迁入 `skills/android-dev/`、`skills/neoforge-dev/`、`skills/minecraft-modeling-item-block/`；不添加非必需的插件 marketplace manifest |
| `android-dev`、`neoforge-dev` 使用非标准 camelCase `whenToUse`，严格校验器不认，宽松宿主可能直接忽略 | 把触发症状并入 `description`，删去 `whenToUse`；保留合法 `name`，补充 `license: MIT` |
| Minecraft 原 frontmatter 名 `minecraft-modeling-item` 与文件夹 `minecraft-modeling-item-block` 不一致 | 统一为新版目录/名称 `minecraft-modeling-item-block`，描述扩展至物品、生物与刚体动画；保留原资产路径兼容 |
| 仓库缺根许可、入口与审计说明 | 新增 `LICENSE`（MIT）、根 `README.md`、`.gitignore` 与本报告 |

校验：三个 `SKILL.md` 的 YAML 类 key 仅 `name`、`description`、`license`；name 与目录匹配、description 非空且小于 1024 字符；Minecraft 技能含原有生成/审核脚本、新增两个通用只读审计入口与可运行测试；包内无私有绝对路径或凭据。

## 2. minecraft-modeling-item-block：从经验到可执行资产

### 实际升级

- 正文扩充为物品/方块/生物双路线：交付前先定 Java 物品、Modded Entity、Bedrock 或其它运行时；原版 Java 物品不要承诺任意 bbmodel 骨骼动画。生物路线强调轮廓、关节枢轴、parent 层级、逐面独立 UV、贴图重绘与刚性步态；更新路由表、`tools.md`、`sources.md` 和技能 README/agents 元数据。
- 新增 `scripts/audit_atlas_uv.py`：只读 `.bbmodel` 与 PNG，审计 UV 边界/零面积/透明采样/重复/重叠/覆盖/内嵌与外部图片一致性。对 `cyborg_zombie`：108 cube、648 face、648 个不同 UV 矩形、0 像素重叠、162,016 px（61.804%），内嵌与外部 RGB 一致。
- 新增 `scripts/audit_rig_animation.py`：读原生 `animators[group_uuid].keyframes[].data_points`，检查骨骼映射、通道/时间/有限值/线性/首尾闭合/范围/采样突跳、非动画组。案例：8 组、11 通道、275 关键帧、0 非动画组；通用工具是结构审计，不替代案例专用接地/渲染验证。
- 新增 `references/creature-animation.md`、`references/texture-redraw.md`、`references/case-cyborg-zombie.md`，记录缓存不生效的根因（磁盘 JSON 与活动 Blockbench 是两套状态）、UV 四角与打包，以及 v8→v9→v10 的实测过程。演示资产在 `assets/cyborg-zombie-demo/`，并已随包提供通用审计复现命令。
- 案例 v9：256² 重采样占位色→512² 重绘（腐绿皮肤、分层枪灰装甲、黄黑警示、冰青发光、机械臂编号）；保留 108 cubes/8 groups。v10：在同一原生工程写入 1.2 s、20 fps、loop 的行走循环；8 组旋转 + 3 组位移，共 275 个线性的关键帧，无足底穿地、有支撑脚，武器次摆。原生保存回读、GLB 108 节点/1 clip/内嵌贴图、GIF/WebP 各 30 帧 40 ms 无限循环。软件预览、GLB、通用审计都不等同 Minecraft 客户端实测。

### 验证

在技能目录用 Python 3.10+/Pillow 与 Node：`selftest.py` 12/12、`test_workflow.py` 21/21、`test_creature_tools.py` 7/7、`test_motion.js` 9/9。旧测试只在 Windows 主机无符号链接权限时跳过该条；不得把跳过计为通过。案例专用 26 项校验最终 26 PASS/0 FAIL，v9 的 20 项校验曾全部通过。未测 Minecraft 实机、真实模组运行/FPS、Bedrock 完整导入、任意骨骼的通用动画生成。

## 3. android-dev：审计发现、修正与边界

原文件 451 行，技能目录只有 `SKILL.md`。保留其大量工程速查价值，但对会直接导致崩溃、审核失败或误导的片段做定向修复；不把 Cue 项目的 2024 配置冒充 2026 通用推荐。

| 严重度 / 原行号 | 已确认的问题 | 状态 |
|---|---|---|
| 高 L232–235、L219 | 无障碍 service `exported=false` 系统不能绑定；把 `BIND_ACCESSIBILITY_SERVICE` 当 uses-permission 无意义 | 已改 `exported=true` 并保留 service 的 signature 级 permission、删除误用 uses-permission |
| 高 L227–230 | `FloatingBallService` exported=true 且无保护，其他应用可启动前台服务 | 改 exported=false，补 `PROPERTY_SPECIAL_USE_FGS_SUBTYPE` property 并注明跨应用需额外约束 |
| 高 L4 | 非标准 `whenToUse`，触发词可能不进路由或被拒 | 并入 description 并移除 |
| 高 L359/L9/L15 | 把 API 34 说成“当前必须”，截至审计 Play 新手机/平板要求已为 API 36，且 Wear/TV/XR 例外 | 历史 Cue 基线/政策日期/以官方要求为准，表格也改标 Cue 历史值；**未核对用户下次发布时的最新政策** |
| 中 L206–253 | mediaProjection 示例未提用户 consent、FGS 类型启动；specialUse property 缺失 | 已补用户逐次同意/类型启动说明与 property |
| 中 L217/L257/L292 | 把忽略电池优化当通用保活；权限可能受 Play 限制 | 标明仅 Play 明确允许用例，普通应用只引导设置页，不保证保活 |
| 中 L267/L284 | 错把 `MICROPHONE` 当运行时权限；低版本仍请求 POST_NOTIFICATIONS | 改 `RECORD_AUDIO` 与 API 33+ gate；保留 mic FGS 额外权限说明 |
| 中 L324/L88/L304 | 反射 keep 写死 Cue 包名；示例关闭 R8 却写必须 keep；`property()?:"默认"` 不会回退 | 用占位模型包与 `providers.gradleProperty().orNull ?: getenv`，缺凭据显式报错，模板 R8 开启并注明凭据不进仓库 |
| 中 L403/L404/L394 等 | appops allow 无警告；`am kill-all` 被当冷启动清理；精确闹钟交 WorkManager；废弃 `stopForeground(true)` | 标记测试专用/复位，冷启动用指定包 `am force-stop`；AlarmManager 与 WorkManager 分用途；用 `STOP_FOREGROUND_REMOVE` |
| 低 L258/L350/L24/L149/L408/L436 | 通知渠道必须在 Application 的绝对说法、assembleRelease=AAB、Groovy禁用、Views/Compose 不可混用、Baseline Profile 任务泛化 | 相应改为条件表述、分别列 `assembleRelease` APK / `bundleRelease` AAB、兼容 Groovy、解释互操作权衡、注明先配置 generator 模块 |

**残留与未验证（非“已修好”）：** `SKILL.md` 仍是一份长单文件，尚未按审计建议拆出 `references/cue-baseline.md` 等按需阅读分支；Cue 真实工程文件、测试类与 Gradle 8.12/AGP 8.5.2/Kotlin 2.0.21/JDK17 兼容矩阵未实测；Release 的 Gradle/R8 模板未经实际构建；Play 目标 API 为带日期的静态记录，可能随政策过期。以上在文首/相关段落已标明边界，但不应把 Android 技能当成自动验证过的构建模板。

## 4. neoforge-dev：审计发现、修正与边界

原文件 280 行、20,807 字节，技能目录只有 `SKILL.md`。主基线是 NeoForge 1.21.1 / Java 21 / ModDevGradle；未编译其 Java 示例。

| 严重度 / 原行号 | 已确认的问题 | 状态 |
|---|---|---|
| 高 L4 | `whenToUse` camelCase 非标准 | 触发词并入 description；只留 name/description/license |
| 高 L9/L13–18/L254 | 宣称 1.20.6+/1.21.x 却给 1.21.1 单版事实；“会标出差异”失实；`[1.21.1]` 只接受该单版本 | 明示 1.21.1 主基线与其它版本逐目标 MDK 复核；删除不实承诺，解释版本区间语义并取消未实测的跨版本扩展 |
| 高 L26 等标题 | 称“最小可跑”并写 `build.gradle #见下` 但无构建脚本 | 改为结构清单，删假引用，明确从匹配版本的官方 MDK 起步；**未在此仓库实测生成工程** |
| 高 L253 | 把 1.21.1 Mixin 方法选择器说成混淆名、Parchment 提供方法名 | 改为开发期源码名，生产重映射靠 refmap/annotation processor；Parchment 只补参数名；AT 示例也改真实映射成员 |
| 中 L120 | 断言 payload handler 必须 enqueueWork 因非主线程 | 改为默认主线程、重活勿阻塞、显式 NETWORK 才切回，并注明按目标版本源码复核；示例移除多余 enqueueWork |
| 中 L19/L218/L220 | import 即崩/引用即加载/服务端 null 的绝对且不精确原因 | 改为 dist 隔离、类加载/链接/验证到客户端类型才崩；去掉 import 即崩，构造器改 client 专用入口 |
| 中 L210 | 让 `RenderType`/`VertexConsumer` 调 `endBatch()`，API 归属错误 | 改为 `MultiBufferSource.BufferSource` 等缓冲源负责结束提交 |
| 低 L21/L237–247/L230–235 | 所有模组先验 runClient/runData；把性能微优化列正确性硬禁令；排错当单一确定根因 | 验相关入口；性能建议改测量驱动、删硬绝对；修正主线程/版本提示，排错表仍主要保留优先排查项 |

**残留与未验证：** 尚未把注册/网络/渲染/配置/排错拆为 `references/*.md` 渐进披露，也未内嵌经测试的最小 `build.gradle`；payload 默认线程、`@EventBusSubscriber`、`AttachmentType` 等代码片段与 `run*` 任务名需要在用户目标 NeoForge 版本实际编译/启动确认。本报告仅把已改正的表述列为修正，没有把旧行号中未实测的 Java/Gradle 模板变成已认证代码。

## 5. 结论

三个技能已统一到标准多技能仓库和许可；Minecraft 技能有新增代码、测试、参考、真实可打开的模型/贴图/GLB/GIF 作为证据。Android 与 NeoForge 的价值是经验手册，本轮清理了会误导 agent 的高/中危指令并显式标注版本/验证边界，**没有声称完成原工程的真实构建验收**。复平时优先查本报告列出的“残留与未验证”。
