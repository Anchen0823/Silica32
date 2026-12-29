package gallery;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

/** Add a file-driven tick barrier. No world content depends on this agent. */
public final class Hook implements ClassFileTransformer, Opcodes {
    public static void premain(String opts, Instrumentation inst) {
        inst.addTransformer(new Hook());
    }
    @Override public byte[] transform(ClassLoader loader, String name, Class<?> old,
            ProtectionDomain protection, byte[] code) {
        if (!"net/minecraft/server/MinecraftServer".equals(name)
            && !"net/minecraft/server/network/ServerConnectionListener".equals(name)) return null;
        ClassReader reader = new ClassReader(code);
        ClassNode cls = new ClassNode(ASM9);
        reader.accept(cls, 0);
        for (MethodNode m : cls.methods) {
            if (m.name.equals("tickServer")) {
                InsnList before = new InsnList();
                before.add(new VarInsnNode(ALOAD, 0));
                before.add(new MethodInsnNode(INVOKESTATIC, "gallery/Batch", "tick", "(L"+name+";)V", false));
                m.instructions.insert(before);
            } else if (m.name.equals("startTcpServerListener")) {
                // This local simulation does not need a listening socket.
                m.instructions.clear();
                m.tryCatchBlocks.clear();
                m.localVariables = null;
                m.instructions.add(new InsnNode(RETURN));
            }
        }
        ClassWriter out = new ClassWriter(reader, ClassWriter.COMPUTE_MAXS);
        cls.accept(out);
        return out.toByteArray();
    }
}
