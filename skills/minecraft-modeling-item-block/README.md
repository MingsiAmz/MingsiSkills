# minecraft-modeling-item-block

Blockbench / Minecraft 模型制作技能。面向 Agent，覆盖物品、武器、工具、方块装饰，以及带刚体骨骼的生物、实体与 NPC；强调能执行、能对照、能回读的证据，而不只是一段提示词。

- **物品/方块**：三维灰模、像素上色、逐面 UV、普通外发光/描边、特效纹理、Java 物品与资源包兼容边界。
- **生物/实体**：轮廓与连接、关节枢轴、父子层级、逐面独立 UV、像素画贴图重绘、刚体行走/待机循环、GLB 预览。
- **贴图优化**：无损图集重排与重绘严格区分；诊断“磁盘已改但 Blockbench 未更新”的缓存/旧 UV 问题。
- **校验工具**：模型结构/图像对照/资源包打包，以及新增的 `audit_atlas_uv.py` 和 `audit_rig_animation.py`。
- **真实案例**：`assets/cyborg-zombie-demo/` 含 108 cube 的机械改造僵尸 `.bbmodel`、512² 重绘贴图、1.2 s 行走 GIF/GLB，以及前后对照图。

从 [SKILL.md](SKILL.md) 开始；按任务选择底部路由表里的参考。关键新文档：[生物实体与刚体动画](references/creature-animation.md)、[贴图重绘与排错](references/texture-redraw.md)、[cyborg_zombie 实测案例](references/case-cyborg-zombie.md)。

## 安装与调用

将本目录放入 Agent 技能目录，目录名应与 `SKILL.md` 的 `name: minecraft-modeling-item-block` 一致。标准多技能仓库的安装见根 [README](../../README.md)。技能加载后可用 `$minecraft-modeling-item-block` 或 `@minecraft-modeling-item-block` 调用，取决于客户端。

Python 脚本需要 Python 3.10+ 与 Pillow；矩阵验证需要 Node.js。实时 Blockbench 工具需要运行中的 Blockbench MCP，配置见 [MCP 接入](references/mcp-setup.md)。模型用途和版本边界见 [运行时配置](references/runtime-profiles.md)。

## 验证

在技能目录运行：

```sh
python scripts/selftest.py
python scripts/test_workflow.py
python scripts/test_creature_tools.py
node scripts/test_motion.js
```

当前版本：Python 旧回归 33 项（12 selftest + 21 workflow）、新增生物工具 7 项、Node 9 项矩阵断言。真实项目验证包括 Blockbench 5.2.2 / MCP 1.10.1 的 cyborg_zombie：108 cube、8 组、648 独立 UV、512²、1.2 s 行走循环。详细范围与未认证项见 [验证依据](references/sources.md)。

编辑器预览不等于目标游戏动画支持；组件减少不等于游戏 FPS 提升；高分辨率重绘不等于性能优化。没有实测 Minecraft 客户端或某个 Bedrock/Java 导出格式时，不宣称认证通过。
