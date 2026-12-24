---
name: android-dev
description: 通用 Android 应用开发手册与 Cue 项目事实快照：Kotlin DSL Gradle 工程、Views 与 Compose 选型、状态层+Android 适配层、SharedPreferences/Gson 持久化、前台服务与无障碍服务、运行时权限、JVM 单元测试、R8/签名发布、启动与内存优化、排查速查。用于新建或重构 Android 应用，处理 Gradle 同步失败、启动慢/ANR、前台服务、权限弹窗、测试或签名发布等问题；含 Compose/Hilt/Room/DataStore 选型建议。版本要求以目标 Play 政策与官方矩阵复核，Cue 的 API 34 仅作历史基线。
license: MIT
---

# 通用 Android 应用开发实战手册

> 2026-12-24 审计说明：Cue 的 Gradle 8.12 / AGP 8.5.2 / Kotlin 2.0.21 / compileSdk·targetSdk 34 是历史快照，不是新项目应照抄的当前下限。Google Play 对手机/平板新应用和更新的目标 API 要求会变化；截至审计记录，2026-08-31 起为 API 36，Wear OS / TV / XR 例外不同，落地前以 Play 官方页面与目标 SDK 为准。所有路径相对模块根目录；下文通用规则和 Cue 项目事实应分开理解。

---

## 0. 先判断版本与工具链（必读）

| 维度 | 推荐基线（Cue 事实值） | 说明 |
| --- | --- | --- |
| **Kotlin** | **2.0.21** | K2 编译器稳定；KSP 2.0 对应 |
| **AGP** | **8.5.2** | 支持 Kotlin 2.0、Build Analyzer |
| **Gradle** | **8.12** | wrapper `gradle-8.12-bin.zip`，华为云镜像源 |
| **JDK** | **17 (LTS)** | `sourceCompatibility/targetCompatibility = JavaVersion.VERSION_17`，`jvmTarget = "17"` |
| **compileSdk** | **34** | Android 14 SDK |
| **targetSdk** | **34（Cue 历史值）** | Android 14 起须适配前台服务类型、通知运行时权限；新发布的目标 API 以当前 Play 要求为准 |
| **minSdk** | **26** | 覆盖绝大多数设备；26+ 才有完整 PictureInPicture/NotificationChannel |
| **构建脚本** | **Kotlin DSL 优先** | `build.gradle.kts`、`settings.gradle.kts` 是新项目推荐写法；Groovy DSL 仍受官方支持，不应当作语法错误 |
| **依赖管理** | **版本硬编码** | Cue 未使用 Version Catalog；新工程建议用 `gradle/libs.versions.toml` |

### 事实基准：Cue 工程关键配置

```kotlin
// gradle/wrapper/gradle-wrapper.properties
distributionUrl=http\://mirrors.huaweicloud.com/gradle/gradle-8.12-bin.zip
```

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "Cue"
include(":app")
```

```kotlin
// build.gradle.kts（根）
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "2.0.21" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.21" apply false
    id("org.jetbrains.kotlin.plugin.serialization") version "2.0.21" apply false
}
```

```kotlin
// app/build.gradle.kts（节选，事实值）
android {
    namespace = "com.mingsiamz.cue"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.wonderfultools.cue"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "0.1"
    }

    signingConfigs {
        getByName("debug") {
            storeFile = file("debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
        debug {
            signingConfig = signingConfigs.getByName("debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.6.1")
    implementation("com.google.android.material:material:1.11.0")
    implementation("com.google.code.gson:gson:2.10.1")
    testImplementation("junit:junit:4.13.2")
    androidTestImplementation("androidx.test.ext:junit:1.1.5")
    androidTestImplementation("androidx.test.espresso:espresso-core:3.5.1")
}
```

**决策树：**
- 需要声明式 UI、跨屏复用、Jetpack 库最优先支持 → **Compose** + `org.jetbrains.kotlin.plugin.compose`
- 团队已有 View 积累、轻量工具类应用、对二进制体积敏感 → **Views** + AppCompat/Material（如 Cue）
- 需要 DI → **Hilt**（KSP，替代 KAPT）；轻量可手写注入容器/单例 object
- 需要结构化数据、关系查询、迁移 → **Room**；键值配置/简单对象缓存 → **DataStore Preferences** 或 **SharedPreferences + Gson**（如 Cue）

---

## 1. 工程骨架

1. `settings.gradle.kts`：只声明仓库与 `include`，不写版本号。
2. 根 `build.gradle.kts`：以 `id("...") version "..." apply false` 声明 AGP/Kotlin 插件，子模块 `id("...")` 使用。
3. `gradle.properties`：开启 AndroidX、Jetifier、JVM 内存与 `gradle.user.home`（如 Cue 指向本地目录避免 C 盘膨胀）。
4. `gradle-wrapper.properties`：固定 `distributionUrl`，建议使用国内镜像，锁定 `validateDistributionUrl=true`。
5. `local.properties`：仅本地存在，不提交版本控制，记录 `sdk.dir`。
6. 包名与命名空间分离：`namespace` 用于 R 类/资源 ID 生成，`applicationId` 用于应用标识，两者可不同（Cue 即为例）。

---

## 2. UI 选型：Views 与 Compose

**Views（Cue 实践）：**
- 基类 `AppCompatActivity`，主题继承 `Theme.Cue`（`res/values/themes.xml`）。
- 使用 Material 3 组件：`MaterialButton`、`MaterialCardView`、`Snackbar`。
- 布局 XML 放在 `res/layout/`，通过 ViewBinding（推荐）或 `findViewById` 引用。
- 适合：轻量工具、悬浮窗/浮动球（`WindowManager`）、系统集成深的页面。

**Compose：**
- 在 `build.gradle.kts` 添加 Compose BOM 与 `compose-bom` 版本管理，启用 `buildFeatures { compose = true }`。
- Activity 继承 `ComponentActivity`，`setContent { ... }`。
- 适合：复杂列表、动画、跨模块 UI 复用、新建中大型应用。

**混用的权衡（不是语言禁令）：** Views 与 Compose 可由官方互操作支持，在纯 Views 工程中引入 Compose 会增大 APK 体积与构建时间；在纯 Compose 工程中大量嵌入 `AndroidView` 会增加维护成本。建议选一个为主，另一个仅作例外，并实测包体与启动成本。

---

## 3. 架构：纯状态层 + Android 适配层（Cue 模式）

Cue 的核心设计可复制到任何 Android 工程：

1. **纯 Kotlin 状态层（无 Android 依赖）：** `CueSession`、`TriggerRule`、`DetectorConfig`、`HSVRange` 等纯数据类与规则类，可在 JVM 上直接单元测试，无需 Robolectric/设备。
2. **Android 适配层（object 单例）：** `CueRuntime` 持有 `Context` 与 `session`，所有跨组件动作（启动 Service、发送广播、吐 Toast、权限跳转）由 `CueRuntime` 执行，返回 `CueEffect` 供 UI/Service 消费。
3. **Application 初始化：** `CueApp : Application()` 在 `onCreate()` 中初始化 `CueRuntime`，创建 `NotificationChannel`。
4. **配置持久化：** `CalibrationProfileRepository` 基于 `SharedPreferences` + Gson，数据类实现 `Parcelable` 并加 `@SerializedName`，支持跨进程/Intent 传递。

**优势：** 业务逻辑可在纯 JVM 测试中跑通，Android 层只负责适配，测试快、可移植、易调试。

---

## 4. 持久化

| 方案 | 适用场景 | Cue 是否使用 |
| --- | --- | --- |
| SharedPreferences + Gson | 键值配置、简单对象缓存 | 是（`CalibrationProfileRepository`） |
| DataStore Preferences | 异步、协程友好的键值存储 | 否（推荐新工程优先） |
| Room | 结构化数据、关系查询、迁移 | 否 |
| DataStore Proto 类型安全 | 类型安全的结构化偏好 | 否 |

**模板（SharedPreferences + Gson 仓库）：**

```kotlin
class CalibrationProfileRepository(private val preferences: SharedPreferences) {
    private val gson = Gson()
    private const val KEY_PROFILE = "calibration_profile"

    fun save(profile: CalibrationProfile) {
        preferences.edit().putString(KEY_PROFILE, gson.toJson(profile)).apply()
    }

    fun load(): CalibrationProfile? {
        val json = preferences.getString(KEY_PROFILE, null)
        return json?.let { gson.fromJson(it, CalibrationProfile::class.java) }
    }
}
```

**注意：** `SharedPreferences.Editor.apply()` 异步写入、`commit()` 同步；多进程场景使用 `MODE_MULTI_PROCESS` 已废弃，建议改用 DataStore 或 ContentProvider。

---

## 5. 后台任务与服务

Android 14 对前台服务管控严格，必须在清单中声明 `foregroundServiceType`，并在启动时调用 `startForeground()`。

**服务类型与使用场景（Cue 事实值）：**

| 服务 | foregroundServiceType | 权限 | 用途 |
| --- | --- | --- | --- |
| `CaptureService` | `mediaProjection` | `FOREGROUND_SERVICE_MEDIA_PROJECTION` | 整屏捕获 |
| `FloatingBallService` | `specialUse` | `FOREGROUND_SERVICE_SPECIAL_USE` | 悬浮球控制面板 |
| `ClickAccessibilityService` | 无 | `BIND_ACCESSIBILITY_SERVICE` | 无障碍点击注入（免 root） |

**清单声明模板：**

```xml
<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PROJECTION" />
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_SPECIAL_USE" />
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
<uses-permission android:name="android.permission.WAKE_LOCK" />
<uses-permission android:name="android.permission.SYSTEM_ALERT_WINDOW" />

<service
    android:name=".CaptureService"
    android:foregroundServiceType="mediaProjection"
    android:exported="false" />

<service
    android:name=".FloatingBallService"
    android:foregroundServiceType="specialUse"
    android:exported="false">
    <!-- 只供本应用启动。确需跨应用时另加 signature 级权限和调用方校验。 -->
    <property
        android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
        android:value="floating control panel for an explicitly enabled user feature" />
</service>

<service
    android:name=".accessibility.ClickAccessibilityService"
    android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE"
    android:exported="true">
    <intent-filter>
        <action android:name="android.accessibilityservice.AccessibilityService" />
    </intent-filter>
    <meta-data
        android:name="android.accessibilityservice"
        android:resource="@xml/accessibility_service_config" />
</service>
```

**启动前台服务：**

```kotlin
// 媒体投屏：必须先由用户逐次同意 createScreenCaptureIntent() 的结果，
// 再把 consent data 放入 service intent 并以 mediaProjection 类型启动服务。
// 服务收到有效 consent 后尽快：
ServiceCompat.startForeground(
    this, NOTIFICATION_ID, notification,
    ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION
)
```

**避坑：**
- Android 10+ 后台启动 Activity 受限，需 `SYSTEM_ALERT_WINDOW` 或无障碍服务才能弹悬浮窗。
- `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` 和直接请求豁免仅适用于 Play 接受的特殊用例（如闹钟），不是通用 FGS 建议；普通场景只引导到系统设置，且豁免不保证进程永不被杀。`specialUse` 还要按当前 Play 政策说明用途并填写 subtype property。
- 通知渠道只须在 `startForeground()` / 发布通知之前存在，推荐提前在 `Application.onCreate()` 集中创建；不是 API 强制必须在该方法里。

---

## 6. 运行时权限

Android 14 必须动态申请的常见权限：

- `POST_NOTIFICATIONS`（仅 API 33+；低版本应跳过请求并按已授予处理）
- `CAMERA`、`RECORD_AUDIO`（录音常量不是 `MICROPHONE`；麦克风型 FGS 还需要 `FOREGROUND_SERVICE_MICROPHONE`）
- `ACCESS_FINE_LOCATION` / `ACCESS_COARSE_LOCATION`
- `READ_MEDIA_IMAGES` / `READ_MEDIA_VIDEO` / `READ_MEDIA_AUDIO`（替代废弃的 `READ_EXTERNAL_STORAGE`）

**请求模板（ActivityResultContracts.RequestMultiplePermissions）：**

```kotlin
val requestPermissionLauncher =
    registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { granted ->
        if (granted.values.all { it }) {
            // 全部同意，执行业务
        } else {
            // 部分拒绝，引导设置或降级功能
        }
    }

// 调用
val requested = buildList {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) add(Manifest.permission.POST_NOTIFICATIONS)
    add(Manifest.permission.CAMERA)
}
requestPermissionLauncher.launch(requested.toTypedArray())
```

**特殊权限需通过 Intent 跳转系统设置页：**
- `SYSTEM_ALERT_WINDOW` → `Settings.ACTION_MANAGE_OVERLAY_PERMISSION`
- 电池优化豁免：仅符合 Google Play 明确允许的用例才可用 `Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` 直接请求；普通应用引导用户到系统电池设置页，不要把豁免当成通用保活手段。
- 无障碍服务 → `Settings.ACTION_ACCESSIBILITY_SETTINGS`

---

## 7. 构建、混淆与签名发布

**Release 签名配置（不要在代码硬编码生产密码，应通过 `gradle.properties` 或环境变量注入）：**

```kotlin
// 放在 build.gradle.kts 顶层。密码来自用户级 ~/.gradle/gradle.properties 或 CI 密钥，
// 绝不能提交进仓库；gradle.properties 不属于加密凭据库。
fun requiredSecret(name: String): String =
    providers.gradleProperty(name).orNull ?: System.getenv(name)
        ?: error("Missing signing property: $name")

signingConfigs {
    create("release") {
        storeFile = rootProject.file(requiredSecret("RELEASE_STORE_FILE"))
        storePassword = requiredSecret("RELEASE_STORE_PASSWORD")
        keyAlias = requiredSecret("RELEASE_KEY_ALIAS")
        keyPassword = requiredSecret("RELEASE_KEY_PASSWORD")
    }
}

buildTypes {
    release {
        isMinifyEnabled = true
        proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        signingConfig = signingConfigs.getByName("release")
    }
}
```

**R8 混淆规则（按项目实际反射/JNI 面裁剪，非无条件全集）：**

```proguard
# Gson 反射模型：替换成你的真实模型包；也可用 @SerializedName 编码字段名后仅保留必要成员。
# Cue 的 com.mingsiamz.cue.config.** 只属于 Cue，不能复制到其他应用。
-keep class your.package.model.** { *; }
-keepnames class * implements android.os.Parcelable
-keepclassmembers class * implements android.os.Parcelable {
    public static final android.os.Parcelable$Creator *;
}

# 反射与 JNI
-keepclasseswithmembers class * {
    native <methods>;
}

# WebView（如有）
-keepclassmembers class * extends android.webkit.WebViewClient {
    public void *(android.webkit.WebView, java.lang.String);
}

# Activity/Service 入口
-keep public class * extends android.app.Activity
-keep public class * extends android.app.Service
-keep public class * extends android.app.Application
```

**构建命令：**

```bash
./gradlew assembleDebug          # Debug APK
./gradlew assembleRelease        # Release APK
./gradlew bundleRelease          # Release AAB（用于 Play 上传）
./gradlew installDebug           # 安装到连接设备
./gradlew signingReport          # 查看签名指纹（Play Console/App Gallery 所需）
./gradlew lint                   # 静态分析
```

**发布前核对：**
- `versionCode` 递增、`versionName` 更新
- 签名密钥备份（丢失则无法更新已发布应用）
- `targetSdk` 达到目标渠道的当前要求（Cue 的 34 是历史值；2026-12-24 审计记录：手机/平板新应用与更新自 2026-08-31 起为 API 36，提交前复核官方政策）
- 隐私政策链接、权限用途说明

---

## 8. 测试

**纯 JVM 单元测试（Cue 模式，无需设备）：**

```bash
./gradlew test
```

Cue 的 `CueSessionTest`、`CalibrationProfileCodecTest` 即为纯 JVM 测试，直接跑在本地 JVM 上，快速反馈。

**仪器化测试（需设备/模拟器）：**

```bash
./gradlew connectedAndroidTest
```

- `src/androidTest/`：UI 测试（Espresso）、集成测试。
- `src/test/`：纯 JVM 单元测试（JUnit 4/5）。

**避坑：**
- 纯业务逻辑不要放在 Activity/Service 里，否则无法做纯 JVM 测试。
- Flaky 测试多来自主线程 IO、固定超时、设备状态依赖，优先用 `CountingIdlingResource` 或协程测试替代 `Thread.sleep()`。

---

## 9. 性能、启动与电量优化

- **启动优化：** `Application.onCreate()` 只做最小初始化，非关键工作延迟（`Handler.postDelayed` / WorkManager）；避免在启动路径做反射、大量类加载。
- **内存：** 避免在非静态内部类/匿名类中持有 Activity 引用，使用 `WeakReference`；Bitmap 与大对象及时回收。
- **ANR：** 主线程禁止 IO、数据库、网络；耗时操作放工作线程/协程。
- **电量：** 前台服务用完及时 `stopForeground(STOP_FOREGROUND_REMOVE)`（`true` 已废弃）；精确闹钟用 AlarmManager，WorkManager 只用于可延迟、保证最终执行的后台工作。
- **Baseline Profile：** 使用 Macrobenchmark 生成并打包，改善冷启动；需要先配置 `androidx.baselineprofile` 生成模块/插件，不是任意工程开箱即有的任务。

**排查命令：**

```bash
adb logcat -c && adb logcat -s MyTag:* *:E
adb shell dumpsys activity activities | grep -A5 "Run #"
adb shell dumpsys batterystats --checkin
# 仅测试设备、临时诊断：不要照搬到发布建议。
adb shell cmd appops set com.example.app PROJECT_MEDIA allow
# ... 用完复位：adb shell cmd appops set com.example.app PROJECT_MEDIA default
adb shell am force-stop com.example.app   # 冷启动前结束指定应用；“am kill-all”只清理可杀后台进程
```

---

## 附录：常用命令速查

```bash
# 构建与安装
./gradlew assembleDebug
./gradlew assembleRelease
./gradlew installDebug
./gradlew uninstallAll
./gradlew signingReport

# 测试
./gradlew test
./gradlew connectedAndroidTest
./gradlew lint

# 依赖与诊断
./gradlew dependencies --configuration debugRuntimeClasspath
./gradlew --scan

# 设备调试
adb logcat -c && adb logcat -s MyTag:* *:E
adb shell dumpsys activity activities
# 测指定应用冷启动（仅调试设备）：结束该包，而不是清理所有后台进程
adb shell am force-stop com.example.app
adb shell pm list packages
adb install -r app-debug.apk

# 性能
# 已配置 Baseline Profile 生成模块时，任务名以 ./gradlew tasks 为准
./gradlew :app:generateBaselineProfile
```

---

## 参考资料（权威来源）

- [Android Developers - 官方指南](https://developer.android.com/guide)
- [Kotlin 2.0 迁移指南](https://kotlinlang.org/docs/whatsnew20.html)
- [AGP 8.5 发布说明](https://developer.android.com/studio/releases/gradle-plugin)
- [Room 迁移最佳实践](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [WorkManager 文档](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Compose 性能](https://developer.android.com/jetpack/compose/performance)
- [Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles)
- [Play Console 发布要求](https://support.google.com/googleplay/android-developer/answer/9859152)
- [Android 安全最佳实践](https://developer.android.com/topic/security/best-practices)
