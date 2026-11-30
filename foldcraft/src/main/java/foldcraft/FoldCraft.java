package foldcraft;

import java.io.IOException;
import java.util.*;
import org.bukkit.*;
import org.bukkit.command.*;
import org.bukkit.entity.BlockDisplay;
import org.bukkit.entity.Player;
import org.bukkit.event.*;
import org.bukkit.event.block.*;
import org.bukkit.event.entity.EntityExplodeEvent;
import org.bukkit.event.inventory.*;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.world.ChunkLoadEvent;
import org.bukkit.inventory.*;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.plugin.java.JavaPlugin;

public final class FoldCraft extends JavaPlugin implements Listener {
    static final String DISPLAY_TAG = "foldcraft_origami";
    private final Map<UUID, BuildSession> sessions = new LinkedHashMap<>();
    private final Map<Location, BuildSession> region = new HashMap<>();
    private final Set<UUID> pending = new HashSet<>();
    private Map<String, Schematics.Plan> plans = Map.of();
    private Schematics schematics;
    private final WebTransfer webTransfer = new WebTransfer();
    private final Set<UUID> importing = new HashSet<>();
    private NamespacedKey token;

    @Override public void onEnable() {
        saveDefaultConfig();
        token = new NamespacedKey(this, "building");
        try {
            schematics = new Schematics(this);
            plans = schematics.scan();
        } catch (IOException error) {
            throw new IllegalStateException("설계도 폴더를 열 수 없습니다.", error);
        }
        getServer().getPluginManager().registerEvents(this, this);
        getServer().getWorlds().forEach(world -> Arrays.stream(world.getLoadedChunks()).forEach(this::cleanDisplays));
        getServer().getScheduler().runTaskTimer(this, this::tick, 1, 1);
    }

    @Override public void onDisable() {
        for (BuildSession session : List.copyOf(sessions.values())) finish(session, true);
    }

    int limit(String name, int fallback) {
        return Math.max(1, getConfig().getInt("performance." + name, fallback));
    }

    @Override public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (args.length == 1 && args[0].equalsIgnoreCase("reload")) {
            if (!sender.hasPermission("foldcraft.reload")) {
                sender.sendMessage("설계도 목록을 갱신할 권한이 없습니다.");
                return true;
            }
            try {
                plans = schematics.scan();
                sender.sendMessage("FoldCraft 설계도 " + plans.size() + "개를 불러왔습니다.");
            } catch (IOException error) {
                sender.sendMessage("설계도 검색 실패 — " + error.getMessage());
            }
            return true;
        }
        if (!(sender instanceof Player player)) {
            sender.sendMessage("게임 안에서 실행하세요.");
            return true;
        }
        if (args.length == 2 && args[0].equalsIgnoreCase("import")) {
            importPlan(player, args[1]);
            return true;
        }
        if (args.length == 0) {
            Menu menu = new Menu(List.copyOf(plans.values()));
            render(menu);
            player.openInventory(menu.inventory);
            return true;
        }
        if (args.length == 1 && args[0].equalsIgnoreCase("cancel")) {
            BuildSession session = sessions.get(player.getUniqueId());
            if (session == null) player.sendMessage("진행 중인 건축이 없습니다.");
            else finish(session, true);
            return true;
        }
        return false;
    }

    private void importPlan(Player player, String code) {
        if (!code.matches("[0-9A-Fa-f]{12}")) {
            player.sendMessage("웹에서 발급한 12자리 전송 코드를 입력하세요.");
            return;
        }
        UUID owner = player.getUniqueId();
        if (importing.size() >= 4 || !importing.add(owner)) {
            player.sendMessage("설계도를 받는 중입니다. 잠시 뒤 다시 시도하세요.");
            return;
        }

        String baseUrl = getConfig().getString("transfer.web-url", "http://127.0.0.1:8000");
        player.sendMessage("웹에서 설계도를 가져오는 중입니다.");
        getServer().getScheduler().runTaskAsynchronously(this, () -> {
            try {
                byte[] bytes = webTransfer.redeem(baseUrl, code);
                getServer().getScheduler().runTask(this, () -> installPlan(owner, bytes));
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                importFailed(owner, "가져오기가 중단됐습니다.");
            } catch (IOException | IllegalArgumentException error) {
                importFailed(owner, error.getMessage());
            }
        });
    }

    private void importFailed(UUID owner, String reason) {
        if (!isEnabled()) return;
        getServer().getScheduler().runTask(this, () -> {
            importing.remove(owner);
            Player player = Bukkit.getPlayer(owner);
            if (player != null) player.sendMessage("설계도 가져오기 실패 — " + reason);
        });
    }

    private void installPlan(UUID owner, byte[] bytes) {
        importing.remove(owner);
        Player player = Bukkit.getPlayer(owner);
        try {
            var plan = schematics.install(bytes);
            plans.put(plan.id(), plan);
            if (player != null) {
                player.sendMessage("설계도 등록 완료 — " + plan.id());
                Menu menu = new Menu(List.copyOf(plans.values()));
                menu.selected = plan;
                menu.page = (menu.entries.size() - 1) / 45;
                render(menu);
                player.openInventory(menu.inventory);
            }
        } catch (IOException | RuntimeException error) {
            getLogger().warning("가져온 설계도 등록 실패 — " + error.getMessage());
            if (player != null) player.sendMessage("설계도를 등록하지 못했습니다. 웹에서 새 코드를 발급하세요.");
        }
    }

    private final class Menu implements InventoryHolder {
        final List<Schematics.Plan> entries;
        final Inventory inventory = Bukkit.createInventory(this, 54, "FoldCraft");
        Schematics.Plan selected;
        int page;
        int speed = 1;
        boolean chain = true;

        Menu(List<Schematics.Plan> entries) {
            this.entries = entries;
            if (!entries.isEmpty()) selected = entries.get(0);
        }
        @Override public Inventory getInventory() { return inventory; }
    }

    private ItemStack item(Material type, String name, List<String> lore) {
        ItemStack item = new ItemStack(type);
        var meta = item.getItemMeta();
        meta.setDisplayName(name);
        meta.setLore(lore);
        item.setItemMeta(meta);
        return item;
    }

    private void render(Menu menu) {
        var inventory = menu.inventory;
        inventory.clear();
        for (int slot = 0; slot < 45 && menu.page * 45 + slot < menu.entries.size(); slot++) {
            var plan = menu.entries.get(menu.page * 45 + slot);
            inventory.setItem(slot, item(plan == menu.selected ? Material.MAP : Material.PAPER,
                    plan.id(), List.of(plan.dimensions(), plan.blocks().size() + " 블록")));
        }
        if (menu.page > 0) inventory.setItem(45, item(Material.ARROW, "이전", List.of()));
        if ((menu.page + 1) * 45 < menu.entries.size()) inventory.setItem(53, item(Material.ARROW, "다음", List.of()));
        inventory.setItem(47, item(Material.PISTON, menu.chain ? "동시 연쇄" : "순차", List.of()));
        inventory.setItem(48, item(Material.CLOCK, speedName(menu.speed), List.of()));
        if (menu.selected != null) inventory.setItem(49, item(Material.AMETHYST_BLOCK, "건축 블록 지급",
                List.of(menu.selected.id(), menu.selected.dimensions(), menu.selected.blocks().size() + " 블록")));
        inventory.setItem(51, item(Material.BARRIER, "닫기", List.of()));
    }

    private String speedName(int speed) {
        return List.of("느림", "보통", "빠름").get(speed);
    }

    @EventHandler public void click(InventoryClickEvent event) {
        if (!(event.getView().getTopInventory().getHolder() instanceof Menu menu)) return;
        event.setCancelled(true);
        int slot = event.getRawSlot();
        if (slot < 0 || slot >= 54 || !event.getClick().isLeftClick() || event.isShiftClick()) return;
        Player player = (Player) event.getWhoClicked();
        int index = menu.page * 45 + slot;
        if (slot < 45 && index < menu.entries.size()) menu.selected = menu.entries.get(index);
        if (slot == 45 && menu.page > 0) menu.page--;
        if (slot == 53 && (menu.page + 1) * 45 < menu.entries.size()) menu.page++;
        if (slot == 47) menu.chain = !menu.chain;
        if (slot == 48) menu.speed = (menu.speed + 1) % 3;
        if (slot == 49 && menu.selected != null) issue(player, menu);
        if (slot == 51) getServer().getScheduler().runTask(this, () -> {
            if (player.getOpenInventory().getTopInventory().getHolder() == menu) player.closeInventory();
        });
        render(menu);
    }

    @EventHandler public void drag(InventoryDragEvent event) {
        if (event.getView().getTopInventory().getHolder() instanceof Menu) event.setCancelled(true);
    }

    private void issue(Player player, Menu menu) {
        var plan = menu.selected;
        var item = item(Material.AMETHYST_BLOCK, "건축 블록: " + plan.id(),
                List.of(plan.dimensions(), plan.blocks().size() + " 블록",
                        menu.chain ? "동시 연쇄" : "순차", speedName(menu.speed), "설치하면 건축이 시작됩니다."));
        var meta = item.getItemMeta();
        meta.getPersistentDataContainer().set(token, PersistentDataType.STRING,
                String.join("\n", plan.id(), plan.digest(), Boolean.toString(menu.chain), Integer.toString(menu.speed)));
        item.setItemMeta(meta);
        if (!player.getInventory().addItem(item).isEmpty()) player.sendMessage("인벤토리에 공간이 없습니다.");
    }

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void place(BlockPlaceEvent event) {
        Location anchor = event.getBlock().getLocation();
        if (region.containsKey(anchor)) {
            event.setCancelled(true);
            return;
        }
        ItemStack item = event.getItemInHand();
        if (item.getType() != Material.AMETHYST_BLOCK || !item.hasItemMeta()) return;
        String value = item.getItemMeta().getPersistentDataContainer().get(token, PersistentDataType.STRING);
        if (value == null) return;
        event.setCancelled(true);
        Player player = event.getPlayer();
        UUID id = player.getUniqueId();
        if (!player.hasPermission("foldcraft.use") || !sessions.isEmpty() || !pending.isEmpty() || !pending.add(id)) {
            player.sendMessage("건축 권한이 없거나 서버에서 이미 건축이 진행 중입니다.");
            return;
        }
        var face = player.getFacing();
        var hand = event.getHand();
        ItemStack expected = item.clone();
        expected.setAmount(1);
        getServer().getScheduler().runTask(this, () -> {
            pending.remove(id);
            if (!player.isOnline() || player.getWorld() != anchor.getWorld() || !player.hasPermission("foldcraft.use")) return;
            var held = player.getInventory().getItem(hand);
            if (held == null || !held.isSimilar(expected)) return;
            try {
                String[] fields = value.split("\n", -1);
                if (fields.length != 4) throw new IOException("건축 블록을 다시 발급받으세요.");
                var plan = schematics.read(fields[0]);
                if (!plan.digest().equals(fields[1])) throw new IOException("설계도가 변경되었습니다. 건축 블록을 다시 발급받으세요.");
                int speed = Integer.parseInt(fields[3]);
                if (speed < 0 || speed > 2) throw new IOException("전개 속도가 잘못되었습니다.");
                var speeds = getConfig().getIntegerList("animation.speeds");
                int ticks = speeds.size() == 3 ? Math.max(4, Math.min(120, speeds.get(speed))) : List.of(12, 8, 4).get(speed);
                BuildSession session = new BuildSession(this, player, expected, anchor, face, plan,
                        Boolean.parseBoolean(fields[2]), ticks, region.keySet());
                held.setAmount(held.getAmount() - 1);
                player.getInventory().setItem(hand, held.getAmount() == 0 ? null : held);
                sessions.put(id, session);
                session.locations().forEach(location -> region.put(location, session));
                session.start();
            } catch (IOException | RuntimeException error) {
                BuildSession session = sessions.get(id);
                if (session != null) finish(session, true);
                player.sendMessage("건축 시작 실패 — " + error.getMessage());
            }
        });
    }

    @EventHandler public void quit(PlayerQuitEvent event) {
        BuildSession session = sessions.get(event.getPlayer().getUniqueId());
        if (session != null) session.hideProgress();
    }

    @EventHandler public void chunkLoad(ChunkLoadEvent event) {
        cleanDisplays(event.getChunk());
    }

    private void cleanDisplays(Chunk chunk) {
        for (var entity : chunk.getEntities()) {
            if (entity instanceof BlockDisplay && entity.getScoreboardTags().contains(DISPLAY_TAG)) entity.remove();
        }
    }

    @EventHandler(ignoreCancelled = true) public void protect(BlockBreakEvent event) {
        if (region.containsKey(event.getBlock().getLocation())) event.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true) public void protect(EntityExplodeEvent event) {
        event.blockList().removeIf(block -> region.containsKey(block.getLocation()));
    }

    @EventHandler(ignoreCancelled = true) public void protect(BlockExplodeEvent event) {
        event.blockList().removeIf(block -> region.containsKey(block.getLocation()));
    }

    private void tick() {
        int active = sessions.values().stream().mapToInt(BuildSession::active).sum();
        var budget = new BuildSession.Budget(limit("max-spawns-per-tick", 20),
                limit("max-block-placements-per-tick", 40), Math.max(0, limit("max-active-displays", 100) - active));
        for (BuildSession session : List.copyOf(sessions.values())) {
            try {
                if (session.tick(budget)) finish(session, false);
            } catch (RuntimeException error) {
                getLogger().log(java.util.logging.Level.SEVERE, "건축 실패", error);
                finish(session, true);
            }
        }
    }

    void releaseChunk(Chunk chunk) {
        if (sessions.values().stream().noneMatch(session -> session.chunks().contains(chunk))) {
            chunk.removePluginChunkTicket(this);
        }
    }

    private void finish(BuildSession session, boolean rollback) {
        sessions.remove(session.player().getUniqueId());
        try {
            session.close(rollback);
        } catch (RuntimeException error) {
            getLogger().log(java.util.logging.Level.SEVERE, "건축 정리 실패", error);
        } finally {
            session.locations().forEach(region::remove);

        }
    }
}
