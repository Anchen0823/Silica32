# SilicaProgress · 可选的单人读档加速

适用环境为 **Minecraft Java 版 26.4.1、Java 25、原版启动器的独立安装配置**。存档本身可以直接用原版打开。该工具是一个可选的 Java agent。它在当前进程内修改启动阶段的进度查询频率，适用于使用同一启动配置打开的所有本地世界，建议给硅光单独建一份配置。

## 使用

1. 从 [V5 发行页](https://github.com/Anchen0823/Silica32/releases/tag/v5.0) 下载 `Silica32-V5-Progress.zip`，解压到没有空格的独立目录。不要放入世界或 mods 文件夹。Java agent 具有游戏进程的权限，请先核验来源、摘要或自行构建。
2. 在启动器的「安装配置」里复制原版 26.4.1 的配置，编辑副本。打开「更多选项」，在已有 JVM 参数**末尾加一个空格**，再添加下行，把路径改成实际位置。保留其他 JVM 参数。

```text
-javaagent:D:/Silica32/SilicaProgress.jar
```

3. 保存副本并启动。成功时日志含 `[Silica32] World loading progress sampled every 40 ms`。测试用最大堆为 8 GB。若要调整最大堆，修改已有的 `-Xmx` 值，给系统保留足够内存。
4. 停用时换回原配置，或删掉这一个参数再重启。移动或删除 JAR 前请先移除参数，避免找不到文件导致启动失败。

发行包中 `SilicaProgress.jar` 的 SHA-256 为 `e9477c35ddbc44e2b20721bf86ee45f3c852c1730570e216391eb4bb70b8a861`。在文件所在目录用 `Get-FileHash .\SilicaProgress.jar` 核对。自行打包时 ZIP 时间戳等元数据可能不同。

## 作用和边界

硅光 V5 有 11,104 个强加载区块。26.4.1 的原版载入循环频繁扫描尚未就绪的区块列表。在本机的一次普通进度统计测试中，约 14 分钟时进度为 21%，测试随后中断，未取得完整载入时间。

[Progress.java](Progress.java) 只匹配文件名为 `26.4.1.jar` 的 `MinecraftServer.prepareLevels()` 中两处计数调用。每隔至少 40 毫秒重查剩余数量。缓存只保留正数，必须由游戏自己的计数器报告零才能结束等待。该工具不增删加载票，不改变红石、游戏刻、CPU 时钟或存档文件。未测试模组、其他游戏版本或第三方启动器。

独立客户端副本测试中，启用发行版 JAR 后，从开始加载 15,270 个持久区块到玩家进入用时约 20 秒。15,270 是启动日志的计数，11,104 是存档中的强加载票数量。实测受设备、缓存和其他负载影响。测试客户端另有一个隐藏窗口及采集画面的工具，未使用其进度优化选项。

## 自行构建

用 JDK 25 在本目录执行下列命令，输出目录请选用空目录。源码只依赖 JDK，无需游戏 JAR。

```powershell
javac --release 25 -encoding UTF-8 -d build Progress.java
jar --create --file SilicaProgress.jar --manifest MANIFEST.MF -C build .
```
