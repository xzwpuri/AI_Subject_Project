package foldcraft;

import com.sk89q.worldedit.bukkit.BukkitAdapter;
import com.sk89q.worldedit.extent.clipboard.io.ClipboardFormats;
import java.io.*;
import java.nio.file.*;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.*;
import org.bukkit.block.data.BlockData;

final class Schematics {
    record Plan(String id, String digest, Cell size, Map<Cell, BlockData> blocks) {
        String dimensions() { return size.x() + " × " + size.y() + " × " + size.z(); }
    }

    private final FoldCraft plugin;
    private final Path directory;

    Schematics(FoldCraft plugin) throws IOException {
        this.plugin = plugin;
        directory = Files.createDirectories(plugin.getDataFolder().toPath().resolve("schematics"));
    }

    Map<String, Plan> scan() throws IOException {
        var plans = new LinkedHashMap<String, Plan>();
        try (var files = Files.list(directory)) {
            for (Path file : files.sorted().toList()) {
                String name = file.getFileName().toString();
                if (!name.endsWith(".schem") || !Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) continue;
                String id = name.substring(0, name.length() - ".schem".length());
                try {
                    plans.put(id, read(id));
                } catch (IOException | RuntimeException error) {
                    plugin.getLogger().warning(id + " — " + error.getMessage());
                }
            }
        }
        return plans;
    }

    Plan install(byte[] data) throws IOException {
        String id = "web-" + UUID.randomUUID().toString().substring(0, 12);
        Path file = directory.resolve(id + ".schem");
        Files.write(file, data, StandardOpenOption.CREATE_NEW);
        try {
            return read(id);
        } catch (IOException | RuntimeException error) {
            Files.deleteIfExists(file);
            throw error;
        }
    }

    Plan read(String id) throws IOException {
        if (id == null || id.isBlank() || id.equals(".") || id.equals("..")
                || id.indexOf('/') >= 0 || id.indexOf('\\') >= 0
                || id.chars().anyMatch(Character::isISOControl)) {
            throw new IOException("잘못된 설계도 ID");
        }
        Path file = directory.resolve(id + ".schem");
        if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS) || Files.size(file) > 32 * 1024 * 1024) {
            throw new IOException("설계도가 없거나 파일이 너무 큽니다.");
        }
        byte[] bytes = Files.readAllBytes(file);
        var format = ClipboardFormats.findByFile(file.toFile());
        if (format == null) throw new IOException("지원하지 않는 설계도 형식");
        try (var reader = format.getReader(new ByteArrayInputStream(bytes))) {
            var clipboard = reader.read();
            var dimensions = clipboard.getDimensions();
            var size = new Cell(dimensions.getBlockX(), dimensions.getBlockY(), dimensions.getBlockZ());
            long volume = (long) size.x() * size.y() * size.z();
            if (volume <= 0 || volume > plugin.limit("max-schematic-volume", 2000000)) {
                throw new IOException("설계도 부피 제한 초과");
            }
            if (!clipboard.getEntities().isEmpty()) throw new IOException("엔티티가 있는 설계도는 지원하지 않습니다.");
            Map<Cell, BlockData> blocks = new LinkedHashMap<>();
            var min = clipboard.getMinimumPoint();
            int maximum = plugin.limit("max-schematic-blocks", 50000);
            for (var point : clipboard.getRegion()) {
                var block = clipboard.getFullBlock(point);
                if (block.getBlockType().getMaterial().isAir()) continue;
                if (block.hasNbtData()) throw new IOException("블록 엔티티가 있는 설계도는 지원하지 않습니다.");
                if (blocks.size() >= maximum) throw new IOException("설계도 블록 수 제한 초과");
                var offset = point.subtract(min);
                blocks.put(new Cell(offset.getBlockX(), offset.getBlockY(), offset.getBlockZ()), BukkitAdapter.adapt(block.toImmutableState()));
            }
            if (blocks.isEmpty()) throw new IOException("빈 설계도입니다.");
            return new Plan(id, hash(bytes), size, blocks);
        }
    }

    private String hash(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }
}
