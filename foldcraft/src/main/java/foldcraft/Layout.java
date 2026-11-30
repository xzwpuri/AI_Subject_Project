package foldcraft;

import java.util.*;

record Cell(int x, int y, int z) {
    Cell plus(Cell p) { return new Cell(x + p.x, y + p.y, z + p.z); }
    Cell minus(Cell p) { return new Cell(x - p.x, y - p.y, z - p.z); }

    Cell rotate(int turns) {
        return switch (turns) {
            case 1 -> new Cell(-z, y, x);
            case 2 -> new Cell(-x, y, -z);
            case 3 -> new Cell(z, y, -x);
            default -> this;
        };
    }

    long distanceSquared(Cell p) {
        Cell d = minus(p);
        return (long)d.x * d.x + (long)d.y * d.y + (long)d.z * d.z;
    }
}

final class Layout {
    record Node(Cell cell, List<Node> children) {
        Node(Cell cell) { this(cell, new ArrayList<>()); }
    }

    private static final List<Cell> NEIGHBORS = List.of(new Cell(1, 0, 0), new Cell(-1, 0, 0),
            new Cell(0, 1, 0), new Cell(0, -1, 0), new Cell(0, 0, 1), new Cell(0, 0, -1));

    static Cell anchor(Cell size) {
        return new Cell((size.x() - 1) / 2, 0, (size.z() - 1) / 2);
    }

    static List<Node> roots(Collection<Cell> cells, Cell anchor) {
        var remaining = new LinkedHashSet<>(cells);
        var roots = new ArrayList<Node>();
        Cell start = remaining.stream().min(Comparator.comparingLong(p -> p.distanceSquared(anchor))).orElseThrow();
        while (!remaining.isEmpty()) {
            if (!remaining.remove(start)) {
                var iterator = remaining.iterator();
                start = iterator.next();
                iterator.remove();
            }
            Node root = new Node(start);
            roots.add(root);
            var queue = new ArrayDeque<Node>();
            queue.add(root);
            while (!queue.isEmpty()) {
                Node parent = queue.remove();
                for (Cell direction : NEIGHBORS) {
                    Cell next = parent.cell().plus(direction);
                    if (!remaining.remove(next)) continue;
                    Node child = new Node(next);
                    parent.children().add(child);
                    queue.add(child);
                }
            }
        }
        return roots;
    }
}
