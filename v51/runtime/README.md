# V5 原版红石离线验收

本目录只供 26.4.1 生成和验收使用。交付时复制处于停机状态的世界文件夹。玩家端无需安装 Java agent、模组或数据包。脚本只读本机启动器安装的官方 JAR 和依赖，世界与日志写入本目录下的 server。

在此目录开两个 PowerShell 终端。第一个终端执行 `python -B mc.py start MyTest`。默认 JVM 最大堆为 6G，需要时可先设置 `$env:RV4_HEAP='4G'`。第二个终端执行 `python -B mc.py run commands.txt`，结束后执行 `python -B mc.py stop`。

## 批处理

下例在搭建电路前准备区块。坐标单位是方块，两端均包含。

```text
tick rate 2500
gamerule minecraft:random_tick_speed 0
@load -256 -256 255 255
@sync 5000
@tickets -256 -256 255 255
@stats gc
```

- `@load` 和 `@unload` 使用原版永久强加载票。多个区域可一次申请，再统一 `@sync`。已有世界重开后也应先 `@sync`。
- `@sync N` 最多执行 N 个**完整游戏刻**等待所有强加载区块可以处理方块更新。省略 N 时上限为 5000。已经就绪时不推进时间。输出给出实际经过的当前批内刻数。建议在机器停止、尚未施加测试脉冲时调用。
- `@tickets x1 z1 x2 z2` 验证区域内每个区块都持有强加载票且可处理更新。缺票或尚未就绪会报告错误。
- `@stats` 报告总游戏时间、票数、可运行区块、含外围在内的已加载区块、待调度方块数及 JVM 堆。加上 `gc` 会先请求垃圾回收。fastPasses、fastBlocks、skipped 为本次进程累计值。
- `@wait N` 按原版运行完整 N 刻。用于最终验收、需要完整世界行为的测试和存档前收尾。
- `@fast N` 推进主世界 gameTime 并执行原版方块计划刻。直接调用原版 LevelTicks.tick 和 ServerLevel.tickBlock，按调度器记录的下一到期时间跳过空刻，保留每刻 65536 的上限、优先级和相同时间内的顺序。未完成强加载时拒绝执行。适用于静止平坦世界中的红石线、火把、中继器、比较器、灯、按钮和拉杆。
- 加速过程不执行生物、方块实体、液体、随机刻、活塞事件、区块管理、昼夜变化和其他维度。涉及这些机制时用 `@wait`。区块同步、存盘和关闭均使用完整服务器。
- Python 的 `mc.run` 可接收字符串、字符串列表或逐行生成器，适合百万行以上命令。保持单发送者，确认返回尾部 `errors=0`。超时不取消已经送入游戏的操作。

## 可重复的差分测试

只对独立试验世界执行。在一个终端运行 `python -B mc.py start FastQA`，在另一个终端执行下列命令。

```powershell
python -B check_fast.py
python -B check_fast.py --reload --burst
python -B mc.py stop
```

第一项申请 14880 个区块，对九条相隔较远且跨区块的电路比较完整逐刻、加速逐刻、加速跳步、交替推进。第二项同时触发 65540 个中继器，验证延迟到期的前 65536 个任务与余下 4 个任务分布在相邻两刻。重开同一世界可用 `python -B check_fast.py --reload` 只核验持久票并重测电路，不重新申请票。
