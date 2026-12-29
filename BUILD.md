# 从源码验证和搭建硅光 32 V5

想直接使用计算机，可以下载[仓库首页](README.md)列出的存档。这里的 Python 和 Java 工具用于检查设计、批量放置电路、操作面板和读取方块。原版游戏打开成品存档时不加载这些工具。

## 1. 离线测试

准备 Python 3.11 或更高版本。以下命令均从仓库的 `src` 目录运行，使用 Python 标准库。请保留断言，不要设置 `PYTHONOPTIMIZE` 或使用 `-O`。模拟和静态检查可以在没有 Minecraft、JDK 或网络连接的环境中运行。

```powershell
Set-Location src
python -B -X utf8 gpucheck5.py
python -B -X utf8 bridge5.py
python -B -X utf8 sprite5.py
python -B -X utf8 raster5.py
python -B -X utf8 drawing_check5.py
python -B -X utf8 sim4.py --random 512 --retire 128
python -B -X utf8 validate5.py
```

| 入口 | 检查内容 |
|---|---|
| [gpucheck5.py](src/gpucheck5.py) | 用顺序解释器复核按序提交和绘图命令。覆盖连续写、分支冲刷、错误路径写入和清空队列。 |
| [bridge5.py](src/bridge5.py) | 检查 24 位命令总线、有效信号和时钟接线，估算锁存前后的稳定时间。 |
| [sprite5.py](src/sprite5.py) | 检查 4 × 4 精灵的行移动逻辑。 |
| [raster5.py](src/raster5.py) | 对照背景、精灵叠加和碰撞信号，每组核对 384 个像素。加 `--wires` 可额外遍历线路。 |
| [drawing_check5.py](src/drawing_check5.py) | 验证图形指令和按键组合对精灵、背景和碰撞的影响。 |
| [sim4.py](src/sim4.py) | 对照顺序解释器，检查 V5 使用的 CPU 门表、乱序执行和提交状态。 |
| [validate5.py](src/validate5.py) | 用 CPU 门表和图形参考模型重新计算 40 个已发布的采样结果，核对回放页面与数据一致。 |

### 核验下载的存档和回放

解压正式存档，先不要进入游戏。从 `src` 运行下面的命令。将最后一项换成包含 `level.dat` 的文件夹。此命令只读区块，与发布时的[初始状态](src/qa/initial5.json)比较。操作过的世界可能产生差异。

```powershell
python -B -X utf8 verify_save5.py --snapshot qa/initial5.json "path/to/Silica32-V5"
```

从仓库自带的 JSON 样本生成离线回放，用 `python -B -X utf8 records5.py`。运行 `node qa/view5-test.cjs` 可验证回放的按钮、逐像素显示方向和信号读数。只验证已有回放与样本时，直接运行 `validate5.py` 即可。实机重跑会更新 `qa` 下同名记录，建议使用独立的工作副本。

要检查编程助手，另装 Node.js 22 或更高版本，从 `src` 运行 `python -B -X utf8 helper5_test.py`。测试直接读取 `交付/硅光32V5编程助手.html` 内嵌的脚本和机器码，不需要安装 npm 软件包。`--sync` 会重新写入网页里的门表，只有调整 CPU 电路后才需要。

要核对时序，运行 `python -B -X utf8 check4time.py --phase 336 --width 22 --period 3720`。静态结果使用游戏刻，含跨板接线估计值。实机通断和按键响应需另行验证。文件名中保留的 `4` 表示来自上一代的模块，V5 的生成入口使用当前目录里的改版实现和 [qa/layout.json](src/qa/layout.json)。不要用旧版本的布局表替换。

## 2. 准备本地 Minecraft 测试环境

下面的世界生成步骤需要自己的 Minecraft Java 版 **26.4.1** 安装和完整的 **JDK 25**，包括 `java` 与 `javac`。公开仓库不附带游戏文件、依赖 JAR、账号或 EULA 文件。加载器只读取本地文件。

- `JAVA_HOME` 指向 JDK 根目录。如果系统搜索路径已有相应的 `java` 和 `javac`，可省略。
- `MC_HOME` 指向含 `versions` 和 `libraries` 的启动器游戏目录。该模式按版本 JSON 选取本机依赖，核对游戏 JAR 和库的大小及摘要。还需在 `libraries/org/ow2/asm` 下备齐 9.10.1 版的 `asm`、`asm-tree`、`asm-analysis`、`asm-commons`、`asm-util`，按 Maven 的 `模块名/9.10.1/模块名-9.10.1.jar` 存放。
- 也可以把 `MC_CLASSPATH` 设置为**完整类路径**，覆盖 `MC_HOME`。逐项列出本地 26.4.1 游戏 JAR、上述 ASM 库和适用于本系统的版本依赖，去掉重复或较旧的 ASM。Windows 用分号分隔，Linux 和 macOS 用冒号。请给出具体 JAR 文件，避免通配符。显式模式由提供者核对版本和来源。
- `RV4_HEAP` 控制 Java 最大堆，默认 `6G`。本次构建进程使用 `7G`。生成器还需要额外的 Python 内存和磁盘空间。整机测试请使用 64 位环境。

Windows PowerShell 示例，假设已配置 JDK，且游戏安装在启动器默认位置。

```powershell
$env:MC_HOME = Join-Path $env:APPDATA '.minecraft'
python -B -X utf8 runtime/mc.py build
```

这一步仅编译本仓库的测试工具。自编 Java agent 为专用的本机进程增加按刻暂停和文件批处理功能，并禁用 TCP 监听。它使用 Minecraft 26.4.1 的内部类，其他游戏版本可能不兼容。运行过程中只让可信程序写入 `runtime/server`，其中的批处理指令具有修改测试世界的权限。

## 3. 生成新的实验世界

请先阅读 [Minecraft EULA](https://www.minecraft.net/eula)。只有在同意条款后，才自行在 `src/runtime/server` 下创建 `eula.txt` 并按官方要求填写 `eula=true`。工具不会替你同意、生成或复制这份文件。

使用干净的构建目录。`runtime/server/SilicaV5` 将被写入大量方块，测试会改写程序和内存。该位置不得指向已有存档、正式服务器或重要数据。已有同名实验世界时请改用全新的工作副本。

打开两个终端，都进入 `src`。在终端一配置好环境变量后启动本地构建进程。

```powershell
$env:RV4_HEAP = '7G'
python -B -X utf8 runtime/mc.py start SilicaV5
```

等到终端一输出 `Accepting batches`，保持它运行。在终端二依次执行下列命令，确保每一步成功后再继续。

```powershell
python -B -X utf8 fabric4.py build
python -B -X utf8 fabric5.py install
python -B -X utf8 accept5.py cold buttons vanilla
python -B -X utf8 accept5.py pair demo
python -B -X utf8 commands5.py
python -B -X utf8 accept5.py checkout
python -B -X utf8 runtime/mc.py stop
```

1. `fabric4.py build` 搭建 V5 的 CPU、程序阵列、键盘和原始数码屏。`fabric5.py install` 搭建图形控制器、绘图命令接口、操作台和点阵屏。直接执行 `world5.py` 只会生成布局和引脚信息。
2. `cold` 读取初始状态，`buttons` 操作按键，`vanilla` 使用完整游戏刻检查右移。`demo` 和 `pair` 驱动 CPU 并核对命令、背景、屏幕和提交状态。批量测试中的 `@fast` 只执行原版计划方块刻。完整的 `@wait` 和加速模式各自的适用范围见[测试工具说明](src/runtime/README.md)。
3. `commands5.py` 直接驱动图形接口，检查 8 种操作码、9 个结果。临时信号源仅用于测试这块电路。CPU 指令提交由上一步的 `pair` 和 `demo` 单独验证。
4. `checkout` 恢复预装程序、显示内容和出生点，保存后应输出 `V5 PASSED`。等待 `stop` 完成并确认终端一正常退出，再读取或复制 `src/runtime/server/SilicaV5`。
5. 停服后运行 `python -B -X utf8 verify_save5.py runtime/server/SilicaV5`，与本次的关服前读数比对。运行 `python -B -X utf8 footprint.py runtime/server/SilicaV5` 统计方块数量、范围和强加载覆盖情况。若 `unforced_redstone_chunks` 非空，请先检查缺失的加载票。

生成和逐拍测试可能需要较长时间。若调用超时，已经送入服务端的命令可能仍在执行。先检查 `runtime/server/console.log`、`runtime/server/response` 和 `qa` 下的日志，避免重复发送同一批命令。仅使用本地生成的 `qa/pins.pkl` 和 `qa/graphics.pkl`，不要加载来自其他人的 pickle 文件。更换电路版本时应在新目录中重新生成。
