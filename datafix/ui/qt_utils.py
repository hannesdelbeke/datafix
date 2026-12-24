try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets


class States:
    INIT = 0
    SUCCESS = 1
    FAIL = 3
    WARNING = 4
    DISABLED = 5
    SKIPPED = 6


def _state_style(state):
    """return the color and symbol of a state"""
    if state == States.INIT:
        return "lightgray", ""
    if state == States.FAIL:
        return "red", "cross"
    if state == States.WARNING:
        return "orange", "exclamation"
    if state == States.SUCCESS:
        return "limegreen", "check"
    if state in (States.DISABLED, States.SKIPPED):
        return "gray", "dash"
    return "magenta", "exclamation"  # unknown state


def state_icon(state, size=32) -> QtGui.QIcon:
    """
    a colored circle with a symbol, so states don't rely on color alone.
    drawn instead of using emojis, since those are invisible if the app has no emoji font
    """
    color, symbol = _state_style(state)
    pixmap = QtGui.QPixmap(size, size)
    pixmap.fill(QtCore.Qt.transparent)

    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    painter.scale(size / 32, size / 32)
    painter.setPen(QtCore.Qt.NoPen)
    painter.setBrush(QtGui.QColor(color))
    painter.drawEllipse(3, 3, 26, 26)

    pen = QtGui.QPen(QtGui.QColor("white"), 4)
    pen.setCapStyle(QtCore.Qt.RoundCap)
    painter.setPen(pen)
    lines = {
        "cross": [(11, 11, 21, 21), (21, 11, 11, 21)],
        "check": [(10, 17, 14, 21), (14, 21, 22, 12)],
        "exclamation": [(16, 9, 16, 17), (16, 23, 16, 23)],
        "dash": [(11, 16, 21, 16)],
    }
    for x1, y1, x2, y2 in lines.get(symbol, []):
        painter.drawLine(QtCore.QPointF(x1, y1), QtCore.QPointF(x2 + 0.01, y2))  # offset draws a dot if x1,y1 == x2,y2
    painter.end()

    # same icon when selected, else Qt tints it with the selection color
    icon = QtGui.QIcon(pixmap)
    icon.addPixmap(pixmap, QtGui.QIcon.Selected)
    return icon


def color_item(item: QtWidgets.QListWidgetItem, state=States.INIT, color_text=False, add_icon=True):
    """color a qlist widget item based on state

    color_text: if True, color the text of the item, if not rely on the color of the icon
    add_icon: if True, adds a state icon to the item
    """
    if not item:
        raise ValueError("item is None")

    color = QtGui.QColor(_state_style(state)[0])

    if add_icon:
        item.setIcon(state_icon(state))

    # color the text
    if color_text:
        # text color will always work, but might clash with selection colors of stylesheets
        # icons do not clash with stylesheet colors
        item.setForeground(color)

    if not add_icon and not color_text:
        # if we don't color the text, we can set the background color as a backup
        item.setBackground(color)


if __name__ == "__main__":
    """Test code for the color_item function in a QListWidget"""
    import sys

    app = QtWidgets.QApplication(sys.argv)
    widget = QtWidgets.QListWidget()
    states = {name: value for name, value in vars(States).items() if name.isupper()}
    states["UNKNOWN"] = 99
    for color_text in (False, True):
        for name, value in states.items():
            item = QtWidgets.QListWidgetItem(name.lower())
            widget.addItem(item)
            color_item(item, value, color_text=color_text)
    widget.show()

    sys.exit(app.exec_())
