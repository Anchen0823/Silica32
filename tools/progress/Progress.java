package silica;

import java.lang.classfile.*;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.lang.invoke.*;
import static java.lang.constant.ConstantDescs.*;

/**
 * Optional startup helper for local vanilla Java 26.4.1 worlds.
 * Only throttle the progress queries from prepareLevels. No changes to
 * tickets, block ticks, saved files, or any redstone / display logic.
 */
public final class Progress implements ClassFileTransformer {
    private static final String SERVER = "net/minecraft/server/MinecraftServer";
    private static final ClassDesc COUNTER = ClassDesc.of("net.minecraft.server.level.ChunkLoadCounter");
    private static final ClassDesc SELF = ClassDesc.of("silica.Progress");
    private static final MethodTypeDesc POLL = MethodTypeDesc.of(CD_int, CD_Object);
    private static final long REFRESH = 40_000_000L;

    public static void premain(String args, Instrumentation vm) {
        vm.addTransformer(new Progress());
    }

    @Override
    public byte[] transform(ClassLoader loader, String name, Class<?> old, ProtectionDomain domain, byte[] bytes) {
        if (!SERVER.equals(name) || old != null || domain == null || domain.getCodeSource() == null) return null;
        var url = domain.getCodeSource().getLocation();
        if (url == null || !url.getPath().endsWith("/26.4.1.jar")) return null;
        try {
            var cf = ClassFile.of();
            var model = cf.parse(bytes);
            int[] sites = {0, 0};
            var result = cf.transformClass(model, ClassTransform.transformingMethodBodies(
                m -> m.methodName().equalsString("prepareLevels") && m.methodType().equalsString("()V"),
                (builder, element) -> {
                    if (element instanceof InvokeInstruction ins && ins.opcode() == Opcode.INVOKEVIRTUAL &&
                        COUNTER.equals(ins.owner().asSymbol()) && ins.type().equalsString("()I")) {
                        String method = ins.name().stringValue();
                        int i = switch (method) {
                            case "pendingChunks" -> 0;
                            case "readyChunks" -> 1;
                            default -> -1;
                        };
                        if (i >= 0) {
                            sites[i]++;
                            builder.invokestatic(SELF, method, POLL);
                            return;
                        }
                    }
                    builder.with(element);
                }));
            if (sites[0] != 1 || sites[1] != 1) return null;
            System.out.println("[Silica32] World loading progress sampled every 40 ms");
            return result;
        } catch (RuntimeException ex) {
            System.err.println("[Silica32] Startup helper inactive: " + ex);
            return null;
        }
    }

    // Only postpone a positive pending count. Never announce completion
    // until the original method actually reports zero.
    private static Object owner;
    private static MethodHandle pending, total;
    private static int last;
    private static long sampled;
    private static void bind(Object counter) throws ReflectiveOperationException {
        if (counter == owner) return;
        var lookup = MethodHandles.publicLookup();
        var type = MethodType.methodType(int.class);
        pending = lookup.findVirtual(counter.getClass(), "pendingChunks", type);
        total = lookup.findVirtual(counter.getClass(), "totalChunks", type);
        owner = counter;
        last = 0;
    }
    public static synchronized int pendingChunks(Object counter) throws Throwable {
        bind(counter);
        long now = System.nanoTime();
        if (last == 0 || now - sampled >= REFRESH) {
            last = (int) pending.invoke(counter);
            sampled = now;
            if (last == 0) owner = null;
        }
        return last;
    }
    public static synchronized int readyChunks(Object counter) throws Throwable {
        int count = pendingChunks(counter);
        return (int) total.invoke(counter) - count;
    }
}
