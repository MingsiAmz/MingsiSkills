---
name: neoforge-dev
description: NeoForge 模组开发的工程经验与排错手册，主基线为 NeoForge 1.21.1 / Java 21 / ModDevGradle，其他版本按目标 MDK 复核。覆盖 Gradle 工程与入口、@Mod 与双事件总线、DeferredRegister、网络 payload、Codec/AttachmentType/DataComponents、datagen、资源与模型、ModConfigSpec、客户端渲染/GUI/HUD、dedicated server 隔离、发布热重载。用于新建、改造或排错 NeoForge 模组；用户在制作方块/物品/实体/效果/创造标签页、网络包、配置、数据生成、GUI/HUD 或渲染时，以及出现 Mod loading failed、Dedicated server crash on startup、Missing texture / 紫黑方块、lang 显示成 key、recipe 不生效、Payload 未注册、datagen 输出没被加载、改了代码不热更等症状时使用。
license: MIT
---

# NeoForge 模组开发通用经验

> 适用范围：主要是 **NeoForge 1.21.1（21.1.x）+ Java 21 + ModDevGradle** 的工程经验。1.20.6 与 1.21.2+ 的 API 有变动，本册未逐版本验证，不把它们宣称为可直接照抄；先按目标版本官方 MDK 核对。所有路径均相对模组工程根目录。

## 0. 先判断版本与工具链

| 维度 | 1.21.1 的现实 |
| --- | --- |
| Java | 必须 **21**（运行时与编译都锁定 21，`java.toolchain.languageVersion = JavaLanguageVersion.of(21)`） |
| 构建插件 | 优先 `net.neoforged.moddev`（ModDevGradle，2.0.x）；老的 `net.neoforged.gradle.userdev`（NeoGradle）也能用但已不推荐 |
| 映射 | 官方 Mojang 映射 + Parchment（`parchment { mappingsVersion = '2024.11.17'; minecraftVersion = '1.21.1' }`），参数名才可读 |
| 依赖坐标 | NeoForge 版本形如 `21.1.160`；`neoForge { version = '21.1.160' }` |
| 客户端 | 开发期用 `runClient` 验 GUI/渲染；`runServer` 是 **dedicated server**：客户端类只能进入专职 client 类/包，在服务端加载或执行到这些类会报 `invalid dist DEDICATED_SERVER` |

**第一原则：先编译，并跑通与本模组相关的启动入口，再加功能。** 有客户端内容才必须验 `runClient`，有 datagen 才必须验 `runData`，纯服务端模组重点验 `runServer`，以免把环境和代码问题混在一起。

## 1. 工程骨架（结构清单；构建脚本从官方 MDK 取）

本册不是完整可编译模板。优先从与目标版本匹配的官方 MDK（例如 [MDK-1.21.1-ModDevGradle](https://github.com/NeoForgeMDKs/MDK-1.21.1-ModDevGradle)）起步，复制它的 `build.gradle`、`settings.gradle`、Gradle wrapper 和 neoforge 元数据，再按模组名/ID 改名；不要从目录树手写构建文件。

```
build.gradle            # 以官方 MDK 为准：ModDevGradle、Java 21 toolchain、run* 配置
gradle.properties       # mod_id / mod_name / 版本区间 / 映射 / 依赖版本
settings.gradle(.kts)   # 以官方 MDK 为准：pluginManagement 仓库、toolchain resolver；1.21.1 MDK 用 Groovy 也可
src/main/java/.../MyMod.java
src/main/templates/META-INF/neoforge.mods.toml   # 用 ${} 占位，构建时展开
src/main/resources/     # 原样进 jar 的运行期资源
src/generated/resources/ # datagen 输出，作为 main 的资源目录加入
```

关键点：

- `neoforge.mods.toml` 建议放 `src/main/templates/`，用 `ProcessResources` + `expand` 把 `${mod_id}`、`${mod_version}`、`${neo_version}` 展开到 `build/generated/sources/modMetadata`，再 `sourceSets.main.resources.srcDir` 加进去。这样版本号只有一处（gradle.properties）。
- `src/generated/resources` 必须 `srcDir('src/generated/resources')`，否则 datagen 出来的 lang/model/recipe 不进包。
- `parse` 失败的排查：`processResources` 会把展开结果写进 `build/generated/...`，直接看那个文件最快。
- `./gradlew runData` 才会跑 datagen；`runClient` 不会。datagen 的入口是 `GatherDataEvent`。
- 依赖 Modrinth 模组：`maven { url = "https://api.modrinth.com/maven"; content { includeGroup "maven.modrinth" } }`，坐标 `maven.modrinth:<projectId>:<versionId>`。

## 2. 入口与两条事件总线（最容易搞错的部分）

```java
@Mod(MyMod.MODID)
public class MyMod {
    public static final String MODID = "mymod";

    public MyMod(IEventBus modBus, ModContainer container) {
        RegisterBlocks.register(modBus);      // 1) 注册类必须先 register
        RegisterItems.register(modBus);
        modBus.addListener(this::commonSetup); // 2) mod 总线：注册期/加载期事件
        NeoForge.EVENT_BUS.register(this);     // 3) 游戏总线：运行时事件
        container.registerConfig(ModConfig.Type.COMMON, Config.SPEC, MODID + "/" + MODID + ".toml");
    }
}
```

| 总线 | 典型事件 | 用途 |
| --- | --- | --- |
| **mod 事件总线**（构造函数注入的 `IEventBus`） | `FMLCommonSetupEvent`、`FMLClientSetupEvent`、`RegisterPayloadHandlersEvent`、`EntityAttributeCreationEvent`、`RegisterKeyMappingsEvent`、`RegisterGuiLayersEvent`、`EntityRenderersEvent.*`、`GatherDataEvent` | 注册与初始化，**每个 mod 一条** |
| **游戏事件总线** `NeoForge.EVENT_BUS` | `PlayerEvent.*`、`LivingDeathEvent`、`EntityTickEvent`、`ServerStartingEvent`、`PlayerTickEvent`、`LevelEvent.*` | 运行时行为，**全局共享** |

约定：

- 静态注册表类用 `@EventBusSubscriber(modid = MODID)`；只在客户端跑的用 `@EventBusSubscriber(modid = MODID, value = Dist.CLIENT)`。
- 客户端专用入口类用 `@Mod(value = MODID, dist = Dist.CLIENT)`，这样 **dedicated server 不会类加载它**，是防崩最有效的手段。
- `FMLCommonSetupEvent` 是并行触发的，任何“往全局注册表塞东西”的操作要 `event.enqueueWork(() -> ...)`。
- 不要在 `static` 初始化块里 `DeferredHolder.get()` 或访问 `Minecraft.getInstance()`；前者要等注册完成，后者只在客户端 dist 可用，必须隔离到 client 专用类。

## 3. 注册体系（DeferredRegister）

```java
public class RegisterItems {
    public static final DeferredRegister.Items ITEMS = DeferredRegister.createItems(MyMod.MODID);
    public static final DeferredItem<Item> FOO = ITEMS.registerItem("foo", Item::new);
    public static final DeferredItem<BlockItem> FOO_BLOCK =
        ITEMS.registerSimpleBlockItem("foo_block", RegisterBlocks.FOO_BLOCK);
    public static void register(IEventBus bus) { ITEMS.register(bus); }
}
```

要点：

- 方块 **先注册 Block，再注册 BlockItem**（`registerSimpleBlockItem` 依赖前者的 holder 已存在，两者在同一个 registry 事件里按声明顺序安全，但别跨类互相在构造期 `.get()`）。
- `DeferredRegister.create(Registries.ENTITY_TYPE, MODID)` 这类泛型写法用于所有原版 registry；NeoForge 自己的 registry 用 `NeoForgeRegistries.*`（如 `ATTACHMENT_TYPES`）。
- 实体：`EntityType.Builder.of(Factory, MobCategory.MISC).sized(w,h).build("mymod:my_entity")`，**build 的字符串必须是 `modid:name`**，否则注册名与 id 不一致；属性必须另注册：

```java
modBus.addListener((EntityAttributeCreationEvent e) -> e.put(MY_ENTITY.get(), MyEntity.createAttributes().build()));
```

- 生物效果/药水/创造标签页：`DeferredRegister.create(Registries.MOB_EFFECT / POTION / CREATIVE_MODE_TAB, MODID)`；往已有标签页塞物品用 `BuildCreativeModeTabContentsEvent`。
- 自定义 registry（1.20.5+ 推荐）：`NewRegistryEvent` + `RegistryBuilder`，元素实现 `Codec`；不要再用旧的 `SimpleRegistry` 手动登记。
- `AttachmentType`（1.20.5+ 取代 Capability 存数据）：
  `AttachmentType.builder(() -> new MyData()).serialize(MyData.CODEC).sync(MyData.STREAM_CODEC).build()`。
  `serialize` 决定存盘，`sync` 决定自动同步到客户端；只读客户端数据可不 `sync`。
- `DataComponents`（1.20.5+ 取代 ItemStack NBT）：`DeferredRegister.DataComponents`，`DataComponentType.<T>builder().persistent(codec).networkSynchronized(streamCodec).build()`。

## 4. 网络（1.20.5+ 的 payload 体系）

```java
public record MyPacket(int value) implements CustomPacketPayload {
    public static final Type<MyPacket> TYPE = new Type<>(ResourceLocation.fromNamespaceAndPath(MODID, "my_packet"));
    public static final StreamCodec<RegistryFriendlyByteBuf, MyPacket> CODEC =
        StreamCodec.composite(ByteBufCodecs.VAR_INT, MyPacket::value, MyPacket::new);
    @Override public Type<? extends CustomPacketPayload> type() { return TYPE; }
}

// 注册（mod 总线）
@SubscribeEvent
static void register(RegisterPayloadHandlersEvent event) {
    PayloadRegistrar reg = event.registrar("1");   // 版本号：协议不兼容时自增
    reg.playToServer(MyPacket.TYPE, MyPacket.CODEC, (pkt, ctx) ->
        handle(pkt, ctx.player()));
}
```

- 客户端 → 服务端用 `PacketDistributor.sendToServer(pkt)`；服务端 → 玩家用 `PacketDistributor.sendToPlayer(player, pkt)`。
- **默认 payload handler 在逻辑主线程执行**（本技能基线）；不要在主线程做阻塞/重活。只有显式改为 `HandlerThread.NETWORK` 或自行另开线程时，才需 `ctx.enqueueWork(...)` 切回主线程；落地前按目标版本 MDK/源码再核默认值。
- 包体只放可序列化的小数据；`RegistryFriendlyByteBuf` 才能用带 registry 的 codec（ItemStack、BlockState 等）。
- 忘记注册 = 客户端/服务端收到未知 payload 直接断连；版本号不一致 = `Payload may not be registered`。
- 大对象（整份配置/存档数据）不要每个 tick 发；用脏标记 + 变化时才发。

## 5. 数据、Codec 与持久化

- 新代码统一用 **Codec**（`RecordCodecBuilder` / `Codec.STRING.fieldOf(...)`），而不是手写 Gson；Codec 能同时服务 JSON、NBT、网络（`StreamCodec`）。
- 存盘数据：`SavedData`（`level.getDataStorage().computeIfAbsent(Factory, "name")`），`save(CompoundTag, HolderLookup.Provider)` 里写版本号，读的时候兼容旧版本。
- 实体/玩家数据优先 `AttachmentType`；只在服务端写，`sync` 后客户端自动拿到。
- 迁移兼容：字段增删用 `Optional`/默认值读，**永远不要假设存档里字段齐全**；改 Codec 字段名等于存档不兼容。
- `ResourceLocation` 一律 `ResourceLocation.fromNamespaceAndPath(ns, path)`；1.21 起构造器已私有，`new ResourceLocation(...)` 编不过。

## 6. 数据生成（datagen）

```java
@EventBusSubscriber(modid = MODID, value = Dist.CLIENT, bus = EventBusSubscriber.Bus.MOD)
public class MyDataGen {
    @SubscribeEvent
    static void gather(GatherDataEvent event) {
        var gen = event.getGenerator();
        var out = gen.getPackOutput();
        gen.addProvider(event.includeClient(), new MyLang(out));     // LanguageProvider
        gen.addProvider(event.includeClient(), new MyBlockStates(out, event.getExistingFileHelper()));
        gen.addProvider(event.includeServer(), new MyRecipes(out, event.getLookupProvider()));
    }
}
```

- `runData` 的 programArguments 要写全：`--mod <modid> --all --output src/generated/resources --existing src/main/resources`，否则 datagen 会覆盖/漏读手写资源。
- 语言文件键：物品 `item.<modid>.<name>`、方块 `block.<modid>.<name>`、实体 `entity.<modid>.<name>`、效果 `effect.<modid>.<name>`、GUI 自定义键随意但要成对（en_us 缺失就会显示原始 key）。
- 模型/方块状态：1.21.1 的物品模型仍走 `item/generated` + `models/item/*.json`；**没有 model 的物品在创造栏里是紫黑方块**。
- 标签：`TagsProvider` + `IntrinsicHolderTagsProvider`（方块/物品），输出到 `data/<ns>/tags/...`。
- 配方/战利品/进度：`data/<ns>/recipe/*.json`、`loot_table/*.json`、`advancement/*.json`；改完要么重开世界，要么 `/reload`（数据包），客户端资源要 `F3+T`。
- datagen 产物要提交进版本库，否则别人 clone 下来没模型/没语言。

## 7. 资源与数据包的目录契约

```
src/main/resources/
  assets/<modid>/lang/en_us.json          # 必须存在 en_us
  assets/<modid>/models/item/foo.json
  assets/<modid>/models/block/foo.json
  assets/<modid>/blockstates/foo.json
  assets/<modid>/textures/item/foo.png    # 全小写、下划线
  assets/<modid>/sounds.json
  data/<modid>/recipe|advancement|loot_table|tags|damage_type/...
  META-INF/neoforge.mods.toml（或 templates 展开产物）
```

- 文件名**大小写敏感**，Windows 上不报错、打包到 Linux 服务器/别人机器就 404；一律小写。
- 贴图路径在模型 json 里不带扩展名：`"layer0": "mymod:item/foo"`。
- 音频要 `sounds.json` + `sounds/<name>.ogg`。
- 方块模型缺 `blockstates` → 隐形/紫黑；物品缺 `models/item` → 紫黑。

## 8. 配置（ModConfigSpec）

```java
public static final ModConfigSpec.IntValue MAX_LEVEL =
    BUILDER.comment("最大等级").defineInRange("max_level", 10, 1, 100);
static final ModConfigSpec SPEC = BUILDER.build();
// 入口：container.registerConfig(ModConfig.Type.COMMON, SPEC, "mymod/mymod.toml");
```

- 类型：`COMMON`（逻辑通用，服务端加载）、`CLIENT`（纯客户端）、`SERVER`（进服务器世界）。
- 配置对象在**加载期**才可用：监听 `ModConfigEvent.Loading/Reloading` 做缓存刷新；直接在静态字段里读会拿到默认值或抛异常。
- 想在游戏内改配置界面：`container.registerExtensionPoint(IConfigScreenFactory.class, ConfigurationScreen::new)`。
- 文件落在 `run/config/<modid>/<modid>.toml`（开发期）或实例 `config/`。

## 9. 客户端：渲染、GUI、HUD、按键

```java
@Mod(value = MyMod.MODID, dist = Dist.CLIENT)
@EventBusSubscriber(modid = MyMod.MODID, value = Dist.CLIENT)
public class MyClient {
    @SubscribeEvent static void keys(RegisterKeyMappingsEvent e) { e.register(MY_KEY); }
    @SubscribeEvent static void renderers(EntityRenderersEvent.RegisterRenderers e) {
        e.registerEntityRenderer(MY_ENTITY.get(), MyRenderer::new);
    }
    @SubscribeEvent static void tick(ClientTickEvent.Post e) {
        while (MY_KEY.consumeClick()) Minecraft.getInstance().setScreen(new MyScreen());
    }
}
```

- HUD 层：`RegisterGuiLayersEvent#registerAbove(VanillaGuiLayers.HOTBAR, id, (guiGraphics, delta) -> ...)`；隐藏原版层用 `RenderGuiLayerEvent.Pre` 里 `event.setCanceled(true)`（比较 `event.getName()` 与 `VanillaGuiLayers.*`）。
- `KeyMapping` 的类别翻译键：`key.<modid>.<name>` 与 `key.<modid>.keys`（类别）。
- 屏幕：`Screen` + `AbstractContainerScreen` + `MenuType`（服务端容器要注册 `MenuType` 并在 `IMenuTypeExtension`/`create` 里构造）。
- 任何 `net.minecraft.client.*` 只能在客户端包/客户端类里出现；`Dist.CLIENT` 的 `@Mod` 类 + `@EventBusSubscriber(value = Dist.CLIENT)` 是最稳的隔离。
- 自定义渲染：`PoseStack` 的 push/pop 必须成对；结束提交应在 `MultiBufferSource.BufferSource` 等缓冲源上调用 `endBatch()`（`RenderType` / `VertexConsumer` 自身没有此方法）；渲染线程里**不要**加载文件/建纹理。

## 10. 专用服务端崩溃（最常见的一类）

症状：`runServer` 启动即崩，栈里出现 `java.lang.RuntimeException: Attempted to load class net/minecraft/client/... for invalid dist DEDICATED_SERVER`。

原因与修法：

1. common 代码直接引用客户端类，或 common 类的字段/方法签名、验证阶段暴露客户端类型 → 抽到 `client` 包并只在 `@Mod(dist = CLIENT)` 类里引用。**仅 import 不必然触发加载**，真正的风险是运行时加载/链接/执行到了客户端符号。
2. 事件订阅类没标 `value = Dist.CLIENT`，服务端也去类加载它 → 标 `Dist.CLIENT`。
3. 只在同一 common 方法里用 `FMLEnvironment.dist == Dist.CLIENT` 分支仍不够稳：分支所在的类/方法签名可能已被验证解析而加载客户端类型。必须把客户端引用隔离到单独类，用专职入口/安全分发延迟加载；不要用“import 即崩/引用即加载”的绝对说法定位，按栈与类加载日志判断。
4. `@Mod` 类构造函数里访问 `Minecraft.getInstance()` 或做客户端初始化 → 改为 client 专用入口；服务端没有客户端 dist，不要触碰。
5. 依赖只有客户端版本（比如动画库/渲染库）→ 在 `neoforge.mods.toml` 里把该依赖声明为 `side="CLIENT"`。

自检命令：`./gradlew runServer --offline`，崩了先看栈顶第一个 `net.minecraft.client` 类是从哪个类引出来的。

## 11. IDE / Gradle / 环境排错

| 症状 | 根因 | 修法 |
| --- | --- | --- |
| `runClient` 卡 5 分钟在依赖解析 | 某个 maven 仓库 TCP 连不上，Gradle 对每个依赖做 HTTP HEAD 校验，每个等 30s | `--offline`；或 `systemProp.org.gradle.internal.http.connectionTimeout=3000`、`socketTimeout=8000`；有条件换镜像 |
| IDEA 里编译通过、runClient 用的还是旧代码 | IDEA 编译输出到 `out/`，Gradle 用 `build/classes` | 让 IDEA 委托 Gradle 构建，或改完跑 `gradlew compileJava` |
| `Unsupported class file major version` | 用了 JDK 17/22 跑 | toolchain 固定 21，`gradlew -version` 确认 |
| 改了 `neoforge.mods.toml` 不生效 | 改的是 `src/main/templates` 但没重新 `processResources` | `gradlew processResources`，看 `build/generated/sources/modMetadata` |
| `Caused by: java.lang.NoSuchMethodError` / `NoClassDefFoundError` | 依赖版本与 NeoForge 不匹配（常见于第三方模组 API） | 对齐 `neo_version` 与库的 1.21.1 版本；用 `--offline` 避免半下载的坏 jar |
| 启动时报 mixin 找不到 refmap | mixins.json 没在 `neoforge.mods.toml` 的 `[[mixins]]` 里声明 | 补 `[[mixins]] config="modid.mixins.json"`，并确保 annotationProcessor 配好 |

## 12. Java 21 写法建议（正确性与可测性能分开判断）

- 数据类优先 `record`（`CustomPacketPayload`、配置快照、只读模型）；可变状态才用普通类。
- `switch` 用模式匹配 + `yield`，替代长 `instanceof` 链；`sealed interface` 表达“只有这几种”。
- `Optional` 只做返回值，不做字段/参数；集合返回空集合而不是 null。
- 热路径（tick、渲染）里**避免未经测量的**链式 `Stream`、`String.format`、每帧大对象与每 tick 日志；用 profiler/基准证实后再优化，不要当作语言禁令。日志用参数化 `LOGGER.debug("x={}", x)`，且别每 tick 打。
- 随机数用 `ThreadLocalRandom.current()`（服务端多线程场景），不要共享 `Random`。
- 世界/实体引用不要放 `static Map<Entity, ...>`（内存泄漏 + 跨维度残留）；用 `AttachmentType` 或 `WeakHashMap`，并在 `PlayerEvent.PlayerLoggedOutEvent` 清理。
- 网络 handler、事件 handler 里捕获异常并**记录**，别吞（`catch (Exception ignored) {}` 是 Bug 温床）。
- `ResourceLocation`、`BlockPos` 等小对象可以放心用；但别在每 tick 里 `new BlockPos` 循环几万次。
- GC/JIT 参数先以实际 JDK、启动脚本与测量为准，不要凭“祖传参数”覆盖默认。

## 13. 发布与兼容性

- `jarJar` 嵌依赖：`jarJar(implementation("..."))`，嵌套 jar 在 `META-INF/jarjar/`；只嵌“私有且不对外暴露”的库，公共 API 库应声明为依赖。
- Access Transformer：`src/main/resources/META-INF/accesstransformer.cfg`；成员行使用目标版本 Mojang 映射里的真实类与成员名（不是字面 `field_xxx`），按 MDK 重新生成/刷新依赖。
- Mixin：`mixins.json` 的 `compatibilityLevel` 写 `JAVA_21`；开发环境方法选择器写源码/官方映射的最终方法名，生产混淆由 annotation processor/refmap 重映射；Parchment 主要补参数名/文档，不是方法选择器的命名来源。核对 MDK 的 refmap 配置。
- 版本区间：声明的支持范围必须与实测一致；`minecraft_version_range="[1.21.1]"` 只接受 1.21.1，不是整个 1.21.x。若验证过整个 1.21.x 才用范围（例如 `[1.21.1,1.22)`）；跨小版本（1.21.1 → 1.21.4）必须重编译并按目标源码处理 API 变更，不沿用本册旧接口。
- 发布平台用 `minotaur`（Modrinth）/`cursegradle`，凭据走环境变量；CI 上 `gradlew build --offline` 先保证能离线构建。

## 14. 排错速查（按症状）

| 症状 | 优先检查 |
| --- | --- |
| 模组不加载 / 列表里没有 | `neoforge.mods.toml` 的 `modId` 与 `@Mod(MODID)` 是否一致；`mods {}` 块是否绑定 sourceSet |
| 物品/方块存在但没贴图 | `assets/<ns>/models/item|block`、`blockstates`、`textures` 路径与大小写 |
| 显示 `item.mymod.foo` 原键 | 缺 `en_us.json` 条目或 lang 文件没进 jar（`processResources`/`sourceSets`） |
| 实体召唤出来是隐形的 | 没注册 `EntityRenderersEvent.RegisterRenderers`，或模型层/贴图缺失 |
| 网络包发送后断连 | 忘了 `playToServer/playToClient` 注册、`TYPE` 的 id 冲突、codec 与写入顺序不一致 |
| 配置读出来永远是默认值 | 在注册阶段就读了 value；改到 `ModConfigEvent` 里读 |
| 数据包/配方改完不生效 | 服务端 `/reload`；客户端资源 `F3+T`；确认在 `data/` 而不是 `assets/` |
| datagen 跑了没变化 | `runData` 参数里的 `--output` 指错；或 `src/generated/resources` 没进 sourceSet |
| 服务端崩在 `invalid dist DEDICATED_SERVER` | 见第 10 节 |
| 改了代码没热更 | 见第 15 节 |

## 15. 开发期热重载（可选，但很省时间）

JVM 自带 HotSwap 只能改方法体；想加字段/方法需要 **DCEVM/JBR**，再配 hot-reload agent（如 Remold）。要点：

- 编译输出目录必须与 agent 监听目录一致（Gradle 是 `build/classes/java/main` + `build/resources/main`，IDEA 默认 `out/` 不一致）。
- 结构变更需要 JVM 带 `-XX:+AllowEnhancedClassRedefinition`（DCEVM 系）；没有它只报 `NO-ENHANCED-REDEFINE`。
- 资源（lang/贴图/模型）**不会**自动重载：先 `gradlew processResources`，游戏内 `F3+T` 或 `/reload`。
- 新增类、注册项、mixin 配置变更一律要重启；只存盘不编译不生效。
- 只做方法体迭代时，`gradlew compileJava -t` 持续编译 + agent 防抖（数百 ms）就够用。
