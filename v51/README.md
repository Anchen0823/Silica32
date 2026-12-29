# V5.1 复现与验收

[游玩和编程](../docs/v51.md) · [发行包](https://github.com/Anchen0823/Silica32/releases/tag/v5.1) · [核心控制器布线调整](cpu51plan.py) · [专用游戏板门电路](crystal.py) · [重力程序](交付/重力.s)

本目录包含独立的 V5.1 实现，旧版本保留在 ../src。以下命令均在 v51 目录运行，使用 Python 3.11 及以上，保持断言开启。网页测试需要 Node.js 22 或更高版本。运行离线对照无需游戏。

## 复查采样记录

```powershell
python -B -X utf8 validate5.py
python -B -X utf8 validate51.py
python -B -X utf8 check_crystal.py
python -B -X utf8 helper5_test.py
node qa/shards-check.cjs
node qa/view5-test.cjs
```

- [主机回放](交付/V51实机回放.html) 由 records5.py 从 40 帧采样生成。validate5.py 构造参考状态，逐拍比对 CPU、背景、精灵和命令。
- [39 帧棋盘记录](qa/play51.json) 含开机、37 次按键和复位。[结束测试](qa/stack51.json) 从空盘连续下落。validate51.py 重新计算棋盘并比对这些采样，还用 [8 拍重力记录](qa/gravity51.json) 检查 CPU 状态和 [结果](qa/gravity_result.json)。记录的棋盘状态在采样程序确认所有 1,518 个方块与期望值一致后输出。
- check_crystal.py 对照网页和 NAND 门图。2,187 步来自连续操作，另有 512 个设定初态的结算测试，每组 3 步。此处的计分回绕和连续消行属于模型测试。
- 重新运行静态分析可用 `python -B check4time.py --phase 336 --period 3360 --width 22`、`python -B gputime.py` 和 `python -B crystal_time.py`。布局输入为 qa/layout.json 和 qa/game-layout.json。cpu51plan.py 根据 ../src/qa/layout.json 重新生成主机布局，会改写文件。只查布局差异可运行 cpu51audit.py。
- [CPU 时序](qa/cpu51sixth.txt) 含跨板连接延迟的估计。[显示时序](qa/gputime51.txt) 中的静态忙灯预测为 3,154 游戏刻，[左移实测](qa/wave51.txt) 按 4 刻间隔采样，第 3,156 刻读到熄灭。以实测和操作手册给出的余量为准。

用下列命令对照尚未操作的已解压世界。改过程序、按过按键的世界会有差异。

```powershell
python -B -X utf8 verify_save5.py --snapshot qa/initial51.json "path/to/Silica32-V51"
python -B -X utf8 verify_save5.py --snapshot qa/initialArcade.json "path/to/Silica32-V51-Arcade"
```

## 在隔离构建目录重新搭建

先阅读 [JDK、游戏依赖和本地进程的准备步骤](../BUILD.md) 与 [批处理说明](runtime/README.md)。游戏为 Java 版 26.4.1，使用 JDK 25。把旧说明中的工作目录 src 换成 v51。仅在同意 [Minecraft EULA](https://www.minecraft.net/eula) 后自行准备 v51/runtime/server/eula.txt。勿指向个人存档。脚本会向全新的构建世界写入大量方块，验收会改写程序和数据。只使用本机构建生成的引脚文件，不加载外来的 pickle。

第一个终端运行以下命令，等到 Accepting batches。

```powershell
$env:RV4_HEAP = '7G'
python -B -X utf8 runtime/mc.py start SilicaV51
```

在第二个终端依次运行，每一步成功后再进行下一步。

```powershell
python -B -X utf8 fabric4.py build
python -B -X utf8 fabric5.py install
python -B -X utf8 accept5.py cold buttons vanilla
python -B -X utf8 measure51.py
python -B -X utf8 commands5.py
python -B -X utf8 accept5.py pair demo checkout
python -B -X utf8 runtime/mc.py stop
python -B -X utf8 verify_save5.py runtime/server/SilicaV51
```

两端都退出后，保留原主机。若需要游戏版，在第一个终端创建新的副本并启动。

```powershell
if (Test-Path runtime/server/SilicaV51Arcade) { throw 'Use a fresh build directory' }
Copy-Item -LiteralPath runtime/server/SilicaV51 -Destination runtime/server/SilicaV51Arcade -Recurse
python -B -X utf8 runtime/mc.py start SilicaV51Arcade
```

等到 Accepting batches 后，在第二个终端运行以下命令。若要单独运行 stress，从已复位且 CPU 停机的棋盘开始。

```powershell
python -B -X utf8 crystal_world.py install
python -B -X utf8 arcade_qa.py play stress gravity checkout
python -B -X utf8 runtime/mc.py stop
python -B -X utf8 verify_save5.py --log qa/checkoutArcade.log runtime/server/SilicaV51Arcade
```

游戏板的状态在 stress 后为 OVER，进行 gravity 前需恢复初态。构建工具在这两个测试之间自动执行复位。checkout 写回出厂程序和对应说明书，最后关闭 CPU 并保存。自建世界使用内部名称，发行版另有中文世界名与客户端图标。原版无需加载测试工具。
