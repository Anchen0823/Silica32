package gallery;

import it.unimi.dsi.fastutil.longs.Long2LongMap;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.VarHandle;
import java.util.function.BiConsumer;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.storage.ServerLevelData;
import net.minecraft.world.ticks.LevelTicks;

/**
 * Local test fixture for a quiescent, force-loaded 26.4.1 Overworld.
 * Only the vanilla scheduled-block phase runs. No entities, block entities,
 * fluids, random ticks, commands, piston events, weather or chunk management.
 * All block changes go through the normal ServerLevel.tickBlock callback.
 */
final class Fast {
    private static final VarHandle NEXT, HANDLING;
    private static final MethodHandle TICK_BLOCK;
    static {
        try {
            var lookup = MethodHandles.lookup();
            var level = MethodHandles.privateLookupIn(ServerLevel.class, lookup);
            var scheduler = MethodHandles.privateLookupIn(LevelTicks.class, lookup);
            NEXT = scheduler.findVarHandle(LevelTicks.class, "nextTickForContainer", Long2LongMap.class);
            HANDLING = level.findVarHandle(ServerLevel.class, "handlingTick", boolean.class);
            TICK_BLOCK = level.findVirtual(ServerLevel.class, "tickBlock",
                    MethodType.methodType(void.class, BlockPos.class, Block.class));
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }
    static long blocks, passes, skipped;

    private static void fire(ServerLevel level, BlockPos pos, Block block) {
        try {
            TICK_BLOCK.invokeExact(level, pos, block);
            ++blocks;
        } catch (Throwable ex) {
            // Never continue on a partial tick.
            throw new AssertionError("Block tick failed at " + pos, ex);
        }
    }

    static void advance(ServerLevel level, int ticks) {
        if (ticks < 0) throw new IllegalArgumentException("negative fast wait");
        if (ticks == 0) return;
        if (level.isHandlingTick() || !level.tickRateManager().runsNormally())
            throw new IllegalStateException("fast waits require a normal server tick boundary");
        var data = (ServerLevelData)level.getLevelData();
        var scheduled = level.getBlockTicks();
        var upcoming = (Long2LongMap)NEXT.get(scheduled);
        BiConsumer<BlockPos,Block> dispatch = (pos, block) -> fire(level, pos, block);
        long now = level.getGameTime();
        long end = Math.addExact(now, ticks);
        HANDLING.set(level, true);
        try {
            while (now < end) {
                // Read the vanilla queue's index without removing or reordering
                // anything. Work left over from the 65,536 limit runs next tick.
                long next = Long.MAX_VALUE;
                var it = upcoming.values().iterator();
                while (it.hasNext()) {
                    next = Math.min(next, it.nextLong());
                    if (next <= now + 1) break;
                }
                if (next > end) {
                    skipped += end - now;
                    data.setGameTime(end);
                    break;
                }
                next = Math.max(next, now + 1);
                skipped += next - now - 1;
                now = next;
                data.setGameTime(now);
                level.environmentAttributes().invalidateTickCache();
                scheduled.tick(now, 65536, dispatch);
                ++passes;
            }
        } finally {
            HANDLING.set(level, false);
        }
        if (level.getGameTime() != end) throw new AssertionError("game time mismatch");
    }
}
