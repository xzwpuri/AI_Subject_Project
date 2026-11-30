package foldcraft;

import org.joml.Quaternionf;
import org.joml.Vector3f;

final class FoldTransform {
    record Pose(Vector3f translation, Quaternionf rotation) {}

    static Pose pose(Cell direction, float progress) {
        Vector3f pivot = pivot(direction);
        Vector3f axis = direction.y() == 0
                ? new Vector3f(-direction.z(), 0, direction.x())
                : new Vector3f(0, 0, -direction.y());
        var rotation = new Quaternionf().fromAxisAngleRad(axis, (float) (Math.PI / 2 * (1 - progress)));
        return new Pose(new Vector3f(pivot).sub(rotation.transform(new Vector3f(pivot))), rotation);
    }

    static Vector3f pivot(Cell direction) {
        if (direction.y() == 0) {
            return new Vector3f((1 - direction.x()) * .5f, 0, (1 - direction.z()) * .5f);
        }
        return new Vector3f(0, (1 - direction.y()) * .5f, .5f);
    }
}
