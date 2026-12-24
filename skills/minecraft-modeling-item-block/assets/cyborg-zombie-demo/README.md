# cyborg_zombie · 可复核演示包

这是实际 Blockbench 项目的稳定快照，不是概念图或空壳示例。模型与动画为本次工作区 `AdvancendMob` 的产物，授权沿用本仓库 MIT；未包含第三方模型/贴图。

| 文件 | 用途 |
|---|---|
| `cyborg_zombie.bbmodel` | Blockbench 5.2.2 原生保存的可编辑工程：108 cube、8 个刚性骨骼组、648 逐面 UV、512² 内嵌贴图、`animation.cyborg_zombie.walk` 循环 |
| `cyborg_zombie_512.png` | 可独立检查的 512×512 RGB 重绘贴图，与工程内嵌 RGBA 的 RGB 一致 |
| `cyborg_zombie_walk.glb` | 刚体层级动画的便携导出，108 个非蒙皮节点，1 个 1.2 s clip，贴图内嵌；不是 Minecraft 模组运行包 |
| `walk_v10.gif` | 720×720、30 帧、40 ms/帧、无限循环的真实 clip 离线预览 |
| `walk_v10_poses.png` | 一个周期六个时刻的姿态板 |
| `walk_v10_hero.png` | 1200×1200 动态关键姿态图 |
| `v9_hero.png` / `v9_before_after.png` | v9 静态主图 / v8 重绘前与 v9 后同机位对照 |

## 在 Blockbench 查看

1. 用 Blockbench 5.2.2 打开 `cyborg_zombie.bbmodel`，先确认编辑模式有彩色贴图而非整只橄榄绿。
2. 切到动画模式，选择 `animation.cyborg_zombie.walk` 并播放。源动画为 20 fps、1.2 s、loop；预览停在非零时刻是时间线状态，不影响 rest pose。
3. 模型仅有髋部、无膝踝，动作是整腿刚性弧线摆步。不是蒙皮骨骼，移动速度/滑步/碰撞需由目标游戏运行时处理。
4. 本包未提供 Minecraft Java/Bedrock 资源包或模组运行时代码；`.modded_entity` codec 不会自动带上逐面 UV 或此动画。

## 只读复核

在本技能目录：

```sh
python scripts/audit_atlas_uv.py assets/cyborg-zombie-demo/cyborg_zombie.bbmodel --texture assets/cyborg-zombie-demo/cyborg_zombie_512.png --compare-pixels
python scripts/audit_rig_animation.py assets/cyborg-zombie-demo/cyborg_zombie.bbmodel --fps 20 --samples 241
```

这些通用审计验证 UV/clip 结构与数据，不替代脚底接触、软件渲染或 Minecraft 实机验收。案例说明与限制见 [cyborg_zombie 记录](../../references/case-cyborg-zombie.md)。
