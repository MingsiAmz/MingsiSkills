# MingsiSkills

MingsiAmz 的 Agent Skills 合集：一个仓库、每个技能一个 `skills/<name>/SKILL.md`。技能是给 AI 编码代理使用的可执行工作流，不是只给人类看的笔记；遇到与任务匹配的技能时，先读相应 `SKILL.md`。

| 技能 | 用来做什么 | 入口 |
|---|---|---|
| **minecraft-modeling-item-block** | Blockbench / Minecraft 物品、武器、方块与带刚性骨骼的生物；像素 UV、512² 贴图重绘、贴图不生效排错、刚体行走循环与 GLB/GIF 验证 | [SKILL.md](skills/minecraft-modeling-item-block/SKILL.md) · [实测演示](skills/minecraft-modeling-item-block/assets/cyborg-zombie-demo/README.md) |
| **android-dev** | Android / Kotlin / Gradle 工程：Views 与 Compose、状态与持久化、权限、前台服务、签名发布、性能与排错；标明 Cue 历史事实快照与未验证项 | [SKILL.md](skills/android-dev/SKILL.md) |
| **neoforge-dev** | NeoForge 1.21.1 模组开发：ModDevGradle、双事件总线、DeferredRegister、payload、datagen、配置、渲染、专用服务端隔离与排查；以目标版本 MDK 复核 | [SKILL.md](skills/neoforge-dev/SKILL.md) |

## 本次升级（2026-12-24）

- **从实战升级 Minecraft 技能**：不是只写一段“做动画”提示，而是补上生物/实体路线、贴图重绘与缓存排错、有实测数据的 `cyborg_zombie` 案例、新增两个独立只读审计工具及 7 个新增测试，并附可携带演示包。
- **真实案例**：108 cube / 8 组 / 648 个逐面 UV 的 `cyborg_zombie` 从 256² 扁平占位色重绘为 512² 分层像素贴图（0 重叠 UV，覆盖 61.8%），再在 Blockbench 原生保存 1.2 s / 20 fps 行走循环；导出 108 节点、1 个 clip 的 GLB。贴图与动画生成是两件事，技术验收与 Minecraft 实机认证也是两件事。
- **统一多技能结构**：把三个技能迁入标准 `skills/`，统一 `name` 与目录名，合并非标准 `whenToUse` 到 `description`，移除会和严格校验器冲突的字段，补充 MIT 许可与审计记录。
- **审计并修正会用错的知识**：Android 的无障碍导出、前台服务权限、Android 14 媒体投影同意/麦克风权限名/签名模板；NeoForge 的版本契约、Mixin 方法选择器、payload 默认线程、dist 隔离与渲染批次表述。逐项证据/未验证边界见 [审计报告](docs/SKILL-AUDIT.md)。

![cyborg_zombie 重绘前 v8 与重绘后 v9，同机位](skills/minecraft-modeling-item-block/assets/cyborg-zombie-demo/v9_before_after.png)

![cyborg_zombie 1.2 s 行走循环预览](skills/minecraft-modeling-item-block/assets/cyborg-zombie-demo/walk_v10.gif)

## 目录

```text
MingsiSkills/
├─ README.md
├─ LICENSE
├─ docs/SKILL-AUDIT.md
└─ skills/
   ├─ android-dev/SKILL.md
   ├─ minecraft-modeling-item-block/
   │  ├─ SKILL.md
   │  ├─ scripts/          # 审计/生成/验证工具
   │  ├─ references/       # 按需读取：工具边界、生物动画、贴图重绘、案例
   │  └─ assets/cyborg-zombie-demo/   # 可打开的真实 .bbmodel、512²、GLB、GIF
   └─ neoforge-dev/SKILL.md
```

## 安装 / 使用

克隆后，选你的代理扫描的一个**技能根目录**，把想要的技能文件夹完整复制过去（保留同级的 `scripts/`、`references/`、`assets/`）：

```powershell
git clone https://github.com/MingsiAmz/MingsiSkills.git
# 示例：复制 Minecraft 技能到当前用户的 DSH 技能目录
Copy-Item -Recurse -Force .\MingsiSkills\skills\minecraft-modeling-item-block "$env:USERPROFILE\.dsh\skills\minecraft-modeling-item-block"
```

- **DSH / Codex** 的常见用户技能路径分别是 `~/.dsh/skills/<name>/`、`~/.agents/skills/<name>/`（按你的安装与版本核对）。Claude 使用 `~/.claude/skills/<name>/`。宿主通常只扫描技能根目录的直接子目录，仓库里的 `skills/` 是发布约定，不代表任意宿主自动发现。
- 只复制 `skills/` 下的单个技能文件夹；不要复制 `docs/`、测试日志或 `.git` 到技能根目录。每个技能相对引用自己的 `references/` 与 `scripts/`。
- 本仓库是普通多技能库，不需要伪造 `plugin.json` / `marketplace.json`；若要发布为 Claude/Codex 插件，再分别补各自宿主规定的 manifest 并实机验证。
- `android-dev` 与 `neoforge-dev` 含工程示例/历史快照，默认只提供决策和排错经验；未在目标 Android/NeoForge 工程中执行完整编译。应用前按目标版本、官方文档与构建结果核对。

## 验证与边界

`minecraft-modeling-item-block` 的旧回归 `selftest.py` 12/12、`test_workflow.py` 21/21、新增 `test_creature_tools.py` 7/7、Node 矩阵 9/9 均通过。真实案例通用审计读取包内快照：108 cube、648 面/648 个不同 UV 矩形、0 重叠、覆盖 162,016 px（61.804%）；动画 8 组、11 通道、275 关键帧；案例 26 项验收全部通过（含 GLB/GIF/截面、贴图与 rig 保留；预览/静态检查不等同于 Minecraft 运行认证）。完整数字和未测范围见 [技能验证依据](skills/minecraft-modeling-item-block/references/sources.md) 与 [案例](skills/minecraft-modeling-item-block/references/case-cyborg-zombie.md)。

## License

[MIT](LICENSE) © 2026 MingsiAmz。第三方 Minecraft/NeoForge/Blockbench 商标与素材归各自权利人；仓库不含游戏本体或第三方美术素材。
