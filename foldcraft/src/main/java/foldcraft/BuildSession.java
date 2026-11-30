package foldcraft;

import java.util.*;
import org.bukkit.*;
import org.bukkit.block.BlockFace;
import org.bukkit.block.BlockState;
import org.bukkit.block.structure.StructureRotation;
import org.bukkit.boss.*;
import org.bukkit.entity.BlockDisplay;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.util.Transformation;
import org.joml.Quaternionf;
import org.joml.Vector3f;

final class BuildSession {
    static final class Budget {
        int spawns, placements, displays;
        Budget(int spawns, int placements, int displays) {
            this.spawns = spawns;
            this.placements = placements;
            this.displays = displays;
        }
    }

    private record Job(Layout.Node node, Cell parent) {}
    private record Flight(Job job, BlockDisplay display, int started) {}

    private final FoldCraft plugin;
    private final Player player;
    private final ItemStack token;
    private final Location anchor;
    private final boolean chain;
    private final int duration;
    private final Map<Cell, org.bukkit.block.data.BlockData> blocks = new LinkedHashMap<>();
    private final Map<Location, BlockState> backups = new LinkedHashMap<>();
    private final List<Location> placed = new ArrayList<>();
    private final Set<Chunk> chunks = new HashSet<>();
    private final Queue<Job> ready = new ArrayDeque<>();
    private final List<Flight> flights = new ArrayList<>();
    private BossBar bar;
    private int tick;

    BuildSession(FoldCraft plugin, Player player, ItemStack token, Location anchor, BlockFace direction,
            Schematics.Plan plan, boolean chain, int duration, Set<Location> occupied) {
        this.plugin = plugin;
        this.player = player;
        this.token = token;
        this.anchor = anchor;
        this.chain = chain;
        this.duration = duration;
        int turns = switch (direction) {
            case EAST -> 1;
            case SOUTH -> 2;
            case WEST -> 3;
            default -> 0;
        };
        var rotation = StructureRotation.values()[turns];
        Cell center = Layout.anchor(plan.size());
        World world = anchor.getWorld();
        for (var entry : plan.blocks().entrySet()) {
            Cell relative = entry.getKey().minus(center).rotate(turns);
            Location target = position(relative);
            if (target.getBlockY() < world.getMinHeight() || target.getBlockY() >= world.getMaxHeight()
                    || !world.getWorldBorder().isInside(target.clone().add(.5, .5, .5))) {
                throw new IllegalArgumentException("월드 높이 또는 경계 밖입니다.");
            }
            if (occupied.contains(target)) throw new IllegalArgumentException("다른 건축 영역과 겹칩니다.");
            var data = entry.getValue().clone();
            data.rotate(rotation);
            blocks.put(relative, data);
        }

        Layout.roots(blocks.keySet(), new Cell(0, 0, 0)).forEach(node -> ready.add(new Job(node, null)));
        for (Cell cell : blocks.keySet()) {
            Location target = position(cell);
            backups.put(target, target.getBlock().getState());
            chunks.add(target.getChunk());
        }
    }

    private Location position(Cell cell) { return anchor.clone().add(cell.x(), cell.y(), cell.z()); }
    Set<Location> locations() { return backups.keySet(); }
    Player player() { return player; }
    int active() { return flights.size(); }
    void hideProgress() { if (bar != null) bar.removePlayer(player); }

    void start() {
        chunks.forEach(chunk -> chunk.addPluginChunkTicket(plugin));
        bar = Bukkit.createBossBar("FoldCraft 건축 중", BarColor.PURPLE, BarStyle.SOLID);
        bar.setProgress(0);
        bar.addPlayer(player);
        sound(anchor, Sound.BLOCK_AMETHYST_BLOCK_CHIME, 1);
    }

    boolean tick(Budget budget) {
        tick++;
        for (var iterator = flights.iterator(); iterator.hasNext();) {
            Flight flight = iterator.next();
            int elapsed = tick - flight.started();
            if (elapsed <= duration) animate(flight, elapsed);
            if (elapsed <= duration || budget.placements == 0) continue;
            Cell cell = flight.job().node().cell();
            Location location = position(cell);
            placed.add(location);
            location.getBlock().setBlockData(blocks.get(cell), false);
            flight.display().remove();
            iterator.remove();
            budget.placements--;
            budget.displays++;
            flight.job().node().children().forEach(child -> ready.add(new Job(child, cell)));
            if (plugin.getConfig().getBoolean("animation.particles", true) && placed.size() % 8 == 0) {
                location.getWorld().spawnParticle(Particle.END_ROD, location.clone().add(.5, .5, .5), 2, .2, .2, .2, 0);
            }
            if (placed.size() % 16 == 0) sound(location, Sound.BLOCK_AMETHYST_BLOCK_PLACE, 1.4f);
        }
        while (!ready.isEmpty() && budget.spawns > 0 && budget.displays > 0 && (chain || flights.isEmpty())) {
            Job job = ready.remove();
            Cell cell = job.node().cell();
            BlockDisplay display = anchor.getWorld().spawn(position(cell), BlockDisplay.class, entity -> {
                entity.setPersistent(false);
                entity.addScoreboardTag(FoldCraft.DISPLAY_TAG);
                entity.setBlock(blocks.get(cell));
                entity.setTransformation(transform(job, 0));
            });
            flights.add(new Flight(job, display, tick));
            budget.spawns--;
            budget.displays--;
        }
        bar.setProgress((double) placed.size() / blocks.size());
        bar.setTitle("FoldCraft " + placed.size() + " / " + blocks.size());
        return placed.size() == blocks.size();
    }

    private void animate(Flight flight, int elapsed) {
        float progress = (float) elapsed / duration;
        flight.display().setInterpolationDelay(0);
        flight.display().setInterpolationDuration(1);
        flight.display().setTransformation(transform(flight.job(), progress * progress * (3 - 2 * progress)));
    }

    private Transformation transform(Job job, float progress) {
        Cell cell = job.node().cell();
        if (job.parent() != null) {
            var pose = FoldTransform.pose(cell.minus(job.parent()), progress);
            return new Transformation(pose.translation(), pose.rotation(), new Vector3f(1, 1, 1), new Quaternionf());
        }
        float remaining = 1 - progress;
        var translation = new Vector3f(-cell.x() * remaining, -cell.y() * remaining, -cell.z() * remaining);
        var rotation = new Quaternionf();
        return new Transformation(translation, rotation, new Vector3f(1, 1, 1), new Quaternionf());
    }

    private void sound(Location location, Sound sound, float pitch) {
        if (plugin.getConfig().getBoolean("animation.sound", true)) {
            location.getWorld().playSound(location, sound, .65f, pitch);
        }
    }

    void close(boolean rollback) {
        try {
            flights.forEach(flight -> flight.display().remove());
            if (rollback) {
                boolean restored = true;
                for (int index = placed.size() - 1; index >= 0; index--) {
                    restored &= backups.get(placed.get(index)).update(true, false);
                }
                if (restored) {
                    for (ItemStack extra : player.getInventory().addItem(token).values()) {
                        anchor.getWorld().dropItemNaturally(anchor, extra);
                    }
                    player.sendMessage("건축을 취소하고 기존 블록을 복구했습니다.");
                } else {
                    player.sendMessage("일부 블록을 복구하지 못했습니다.");
                }
            } else {
                sound(anchor, Sound.BLOCK_AMETHYST_BLOCK_CHIME, 1.5f);
                player.sendMessage("FoldCraft 건축 완료");
            }
        } finally {
            if (bar != null) bar.removeAll();
            chunks.forEach(plugin::releaseChunk);
        }
    }

    Set<Chunk> chunks() { return chunks; }
}
