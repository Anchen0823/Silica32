package gallery;

import java.io.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import net.minecraft.commands.CommandSource;
import net.minecraft.commands.arguments.blocks.BlockStateParser;
import net.minecraft.commands.arguments.blocks.BlockInput;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;

/** Commands in one batch execute at a tick barrier. @wait and @sync run
 * complete server ticks. @fast runs only the scheduled-block phase. */
public final class Batch {
    static Path inbox = Path.of("inbox");
    static Path active = Path.of("active");
    static Path incomplete = Path.of("response.tmp");
    static Path response = Path.of("response");
    static PrintWriter out;
    static BufferedReader lines;
    static int line, tick, delay, errors, placements, checks, syncing;
    static boolean ready, quiet, verified;
    static final Map<String,BlockStateParser.BlockResult> parsed = new HashMap<>();
    static final Map<BlockState,String> stateNames = new IdentityHashMap<>();
    static final CommandSource messages = new CommandSource() {
        public void sendSystemMessage(Component text) {
            if (out != null) {
                if (quiet) error("COMMAND " + text.getString());
                else out.println("MSG " + tick + " " + text.getString());
            }
        }
        public boolean acceptsSuccess() {return !quiet;}
        public boolean acceptsFailure() {return true;}
        public boolean shouldInformAdmins() {return false;}
    };
    static void error(String msg) {
        ++errors;
        if (errors<=40) out.println("ERROR tick="+tick+" line="+line+" "+msg);
    }
    static int n(String[] a,int i) {return Integer.parseInt(a[i]);}
    static BlockPos pos(String[] a,int i) {return new BlockPos(n(a,i),n(a,i+1),n(a,i+2));}
    static String name(BlockState s) {
        return stateNames.computeIfAbsent(s, v -> {
            String text=BlockStateParser.serialize(v).replaceFirst("^minecraft:","");
            int cut=text.indexOf('[');
            if (cut<0) return text;
            String[] fields=text.substring(cut+1,text.length()-1).split(",");
            Arrays.sort(fields);
            return text.substring(0,cut+1)+String.join(",",fields)+"]";
        });
    }
    static BlockStateParser.BlockResult parse(ServerLevel w,String state) throws Exception {
        var value=parsed.get(state);
        if (value==null) {
            value=BlockStateParser.parseForBlock(w.registryAccess().lookupOrThrow(Registries.BLOCK),state,false);
            parsed.put(state,value);
        }
        return value;
    }
    static void show(ServerLevel w,BlockPos p,boolean includeAir) {
        var s=w.getBlockState(p);
        if(includeAir || !s.isAir())
            out.println("BLOCK "+tick+" "+p.getX()+" "+p.getY()+" "+p.getZ()+" "+name(s));
    }
    static void command(MinecraftServer server, String cmd) {
        if (cmd.startsWith("forceload ")) verified=false;
        quiet=cmd.startsWith("setblock ") || cmd.startsWith("fill ") || cmd.startsWith("clone ");
        var source=server.createCommandSourceStack().withSource(messages);
        server.getCommands().performPrefixedCommand(source,cmd);
        quiet=false;
    }
    static boolean live(ServerLevel w, long key) {
        return w.shouldTickBlocksAt(key) && w.isPositionTickingWithEntitiesLoaded(key);
    }
    static boolean verify(ServerLevel w) {
        var it=w.getChunkSource().getForceLoadedChunks().iterator();
        while (it.hasNext()) if (!live(w,it.nextLong())) return verified=false;
        return verified=true;
    }
    static void sync(ServerLevel w, int budget) {
        syncing=0;
        if (verify(w)) {
            out.println("SYNC "+tick+" forced="+w.getChunkSource().getForceLoadedChunks().size());
        } else if (budget>0) {
            delay=1;
            syncing=budget;
        } else error("forced chunks not block-ticking yet; use @sync with a larger budget");
    }
    static void stats(ServerLevel w, boolean gc) {
        if (gc) System.gc();
        var vm=Runtime.getRuntime();
        var source=w.getChunkSource();
        var forced=source.getForceLoadedChunks();
        int liveCount=0;
        var it=forced.iterator();
        while(it.hasNext()) if (live(w,it.nextLong())) ++liveCount;
        out.println("STATS "+tick+" game="+w.getGameTime()+" forced="+forced.size()
                +" active="+liveCount+" loaded="+source.getLoadedChunksCount()
                +" pending="+w.getBlockTicks().count()+" fastPasses="+Fast.passes
                +" fastBlocks="+Fast.blocks+" skipped="+Fast.skipped
                +" heapMiB="+((vm.totalMemory()-vm.freeMemory())>>20)
                +" committedMiB="+(vm.totalMemory()>>20)+" maxMiB="+(vm.maxMemory()>>20));
    }
    static void execute(MinecraftServer server,String cmd) throws Exception {
        if (cmd.isBlank() || cmd.startsWith("#")) return;
        if (cmd.startsWith("/")) cmd=cmd.substring(1);
        if (!cmd.startsWith("@")) {command(server,cmd);return;}
        var w=server.overworld();
        String[] a=cmd.split("\\s+");
        switch (a[0]) {
            case "@wait" -> {
                int count=n(a,1);
                if(count<0) throw new IllegalArgumentException("negative wait");
                delay=count;
                verified=false;
            }
            case "@sync" -> sync(w,a.length>1?n(a,1):5000);
            case "@stats" -> stats(w,a.length>1 && a[1].equals("gc"));
            case "@fast" -> {
                int count=n(a,1);
                if (!verified && !verify(w))
                    throw new IllegalStateException("forced chunks not ready; call @sync first");
                Fast.advance(w,count);
                tick+=count;
            }
            case "@echo" -> out.println("ECHO "+tick+" "+cmd.substring(5).trim());
            case "@load", "@unload", "@tickets" -> {
                int x1=n(a,1)>>4,z1=n(a,2)>>4,x2=n(a,3)>>4,z2=n(a,4)>>4;
                boolean load=a[0].equals("@load");
                boolean inspect=a[0].equals("@tickets");
                int count=0, missing=0, inactive=0;
                var source=w.getChunkSource();
                var forced=source.getForceLoadedChunks();
                ArrayList<ChunkPos> pending=new ArrayList<>(128);
                if (!inspect) verified=false;
                for(int x=Math.min(x1,x2);x<=Math.max(x1,x2);x++)
                    for(int z=Math.min(z1,z2);z<=Math.max(z1,z2);z++) {
                        var pos=new ChunkPos(x,z);
                        if (inspect) {
                            if (!forced.contains(pos.pack())) ++missing;
                            else if (!live(w,pos.pack())) ++inactive;
                        } else {
                            // Same permanent tickets as ServerLevel.setChunkForced.
                            // Queue a small stripe before waiting for world generation.
                            source.updateChunkForced(pos,load);
                            if (load) pending.add(pos);
                            if (pending.size()==128) {
                                for (var p:pending) w.getChunk(p.x(),p.z());
                                pending.clear();
                            }
                        }
                        count++;
                    }
                for (var p:pending) w.getChunk(p.x(),p.z());
                if (missing+inactive>0) error("tickets missing="+missing+" inactive="+inactive);
                out.println("CHUNKS "+tick+" "+a[0]+" "+count);
            }
            case "@read" -> show(w,pos(a,1),true);
            case "@box", "@boxall" -> {
                boolean all=a[0].equals("@boxall");
                for(var p:BlockPos.betweenClosed(pos(a,1),pos(a,4))) show(w,p,all);
            }
            case "@put","@quiet" -> {
                BlockPos p=pos(a,1);
                var s=parse(w,a[4]).blockState();
                if (w.getBlockState(p)!=s) {
                    int flags=a[0].equals("@put") ? Block.UPDATE_ALL : Block.UPDATE_CLIENTS | Block.UPDATE_SKIP_ALL_SIDEEFFECTS | Block.UPDATE_KNOWN_SHAPE;
                    if (!w.setBlock(p,s,flags)) error("placement failed "+cmd);
                    else placements++;
                }
            }
            case "@update" -> {
                var p=pos(a,1);
                w.updateNeighborsAt(p,w.getBlockState(p).getBlock());
            }
            case "@refresh" -> {
                var p=pos(a,1);
                var s=w.getBlockState(p);
                var fresh=Block.updateFromNeighbourShapes(s,w,p);
                if (s!=fresh) w.setBlock(p,fresh,Block.UPDATE_ALL);
            }
            case "@expect" -> {
                var p=pos(a,1);
                var v=parse(w,a[4]);
                var input=new BlockInput(v.blockState(),v.properties().keySet(),null);
                ++checks;
                if(!input.test(w,p)) error(cmd+" got "+name(w.getBlockState(p)));
            }
            case "@use" -> {
                var p=pos(a,1);
                var s=w.getBlockState(p);
                if(s.getBlock() instanceof LeverBlock lever) lever.pull(s,w,p,null);
                else if(s.getBlock() instanceof ButtonBlock button) {
                    if (!s.getValue(BlockStateProperties.POWERED)) button.press(s,w,p,null);
                    else out.println("BUSY "+tick+" "+p.toShortString());
                } else throw new IllegalArgumentException("Not a lever or button: "+name(s));
            }
            default -> throw new IllegalArgumentException("Unknown directive "+cmd);
        }
    }
    static void publish() throws IOException {
        out.println("DONE ticks="+tick+" lines="+line+" placed="+placements+" checked="+checks+" errors="+errors);
        out.close();
        lines.close();
        Files.delete(active);
        out=null;lines=null;
        Files.move(incomplete,response,StandardCopyOption.REPLACE_EXISTING);
    }
    public static void tick(MinecraftServer server) {
        try {
            if (!ready) {
                Files.writeString(Path.of("ready"),Long.toString(ProcessHandle.current().pid()));
                ready=true;
            }
            if(delay>0) {tick++; if(--delay>0)return;}
            if(syncing>0) {
                sync(server.overworld(),syncing-1);
                if(delay>0)return;
            }
            while(server.isRunning()) {
                if (lines==null) {
                    if(!Files.isRegularFile(inbox)) {Thread.sleep(12);continue;}
                    Files.move(inbox,active,StandardCopyOption.REPLACE_EXISTING);
                    lines=Files.newBufferedReader(active,StandardCharsets.UTF_8);
                    out=new PrintWriter(Files.newBufferedWriter(incomplete,StandardCharsets.UTF_8));
                    line=tick=delay=errors=placements=checks=0;
                }
                while(delay==0) {
                    String text=lines.readLine();
                    if(text==null)break;
                    line++;
                    text=text.strip();
                    if(text.equals("@stop")) {
                        publish();
                        server.halt(false);
                        return;
                    }
                    try { execute(server,text); }
                    catch(Exception ex) {error(text+" :: "+ex.toString());}
                }
                if(delay>0) return;
                publish();
            }
        } catch(Throwable failure) {
            failure.printStackTrace();
            server.halt(false);
        }
    }
}
