import QtQuick
import org.kde.layershell as LayerShell
import LegionKbdRgb

// Covers the screen so that a click outside the panel closes it.
Window {
    id: root
    width: Screen.width; height: Screen.height
    color: "transparent"
    visible: false
    flags: Qt.FramelessWindowHint
    LayerShell.Window.scope: "legion-kbd-rgb-picker"
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom
                               | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityExclusive
    // Newer layer-shell-qt only (Debian 13 has 6.3.4 without them): set if present.
    Component.onCompleted: {
        try { LayerShell.Window.wantsToBeOnActiveScreen = true } catch (e) {}
    }
    MouseArea { anchors.fill: parent; onPressed: wheel.accept() }
    // Size: SIZE in picker.py; the wheel grows taller itself while there is a wallpaper scheme.
    Wheel { id: wheel; objectName: "wheel"; width: 320; height: 508; anchors.centerIn: parent; focus: true }
}
