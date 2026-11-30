package foldcraft;

import java.util.List;
import org.joml.Vector3f;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertTrue;

class FoldTransformTest {
    @Test void allSixDirectionsFoldIntoParentAndHoldSharedPivot() {
        var directions = List.of(new Cell(1, 0, 0), new Cell(-1, 0, 0), new Cell(0, 1, 0),
                new Cell(0, -1, 0), new Cell(0, 0, 1), new Cell(0, 0, -1));
        for (Cell d : directions) {
            Vector3f center = new Vector3f(.5f, .5f, .5f);
            Vector3f parent = new Vector3f(center).sub(d.x(), d.y(), d.z());
            Vector3f pivot = FoldTransform.pivot(d);
            assertNear(parent, apply(FoldTransform.pose(d, 0), center));
            assertNear(center, apply(FoldTransform.pose(d, 1), center));
            for (float progress : new float[]{0, .25f, .5f, .75f, 1}) {
                assertNear(pivot, apply(FoldTransform.pose(d, progress), pivot));
                if (d.y() == 0) assertTrue(apply(FoldTransform.pose(d, progress), center).y() >= .4999f);
            }
        }
    }

    private Vector3f apply(FoldTransform.Pose pose, Vector3f point) {
        return pose.rotation().transform(new Vector3f(point)).add(pose.translation());
    }

    private void assertNear(Vector3f expected, Vector3f actual) {
        assertTrue(expected.distance(actual) < .0001f, () -> expected + " != " + actual);
    }
}
