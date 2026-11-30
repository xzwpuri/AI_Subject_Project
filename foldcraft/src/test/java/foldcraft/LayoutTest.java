package foldcraft;

import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class LayoutTest {
    @Test void anchorUsesSmallerMiddleCoordinate() {
        assertEquals(new Cell(2, 0, 3), Layout.anchor(new Cell(6, 20, 7)));
    }

    @Test void rotatesCoordinatesClockwise() {
        Cell north = new Cell(0, 2, -3);
        assertEquals(new Cell(3, 2, 0), north.rotate(1));
        assertEquals(new Cell(0, 2, 3), north.rotate(2));
        assertEquals(new Cell(-3, 2, 0), north.rotate(3));
    }

    @Test void startsAtClosestSolidCellAndKeepsDisconnectedComponents() {
        Cell start = new Cell(1, 0, 0);
        Cell child = new Cell(1, 1, 0);
        Cell detached = new Cell(10, 0, 0);
        var roots = Layout.roots(List.of(detached, child, start), new Cell(0, 0, 0));
        assertEquals(List.of(start, detached), roots.stream().map(Layout.Node::cell).toList());
        assertEquals(child, roots.get(0).children().get(0).cell());
        assertTrue(roots.get(1).children().isEmpty());
    }

    @Test void squareHasSingleDeterministicParentForEachCell() {
        Cell start = new Cell(0, 0, 0);
        Cell east = new Cell(1, 0, 0);
        Cell south = new Cell(0, 0, 1);
        Cell diagonal = new Cell(1, 0, 1);
        var roots = Layout.roots(List.of(south, diagonal, east, start), start);
        assertEquals(1, roots.size());
        var children = roots.get(0).children();
        assertEquals(List.of(east, south), children.stream().map(Layout.Node::cell).toList());
        assertEquals(diagonal, children.get(0).children().get(0).cell());
        assertTrue(children.get(1).children().isEmpty());
    }
}
