import QtQuick
import org.kde.taskmanager as TaskManager

// Counts the maximized and full screen windows that hide the wallpaper.
Item {
    id: c
    property var wall
    TaskManager.TasksModel { id: tasks; groupMode: TaskManager.TasksModel.GroupDisabled }
    Instantiator {
        model: c.wall ? tasks : null
        delegate: QtObject {
            required property var model
            readonly property bool covers: (model.IsMaximized || model.IsFullScreen) && !model.IsMinimized
            onCoversChanged: c.wall.covering += covers ? 1 : -1
            Component.onDestruction: if (covers) c.wall.covering -= 1
        }
    }
}
