try:
    from PySide6 import QtCore, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtWidgets


class Ui_Form(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super(Ui_Form, self).__init__(parent)
        self.create_ui()

    def create_ui(self):
        self.setWindowTitle("Datafix")
        self.resize(700, 450)
        # self.set_dark_theme()

        # self.dropdown_families = QtWidgets.QComboBox()
        # self.dropdown_validators = QtWidgets.QComboBox()
        self.list_session_nodes = QtWidgets.QListWidget()
        self.list_child_nodes = QtWidgets.QListWidget()
        self.button_check = QtWidgets.QPushButton("Check All")
        self.button_fix = QtWidgets.QPushButton("Fix All")
        self.button_fix.setToolTip("Run the fix of every failed result, then check again. Skips warnings.")

        # explains why the selected item failed
        self.text_details = QtWidgets.QPlainTextEdit()
        self.text_details.setReadOnly(True)
        self.text_details.setPlaceholderText("Select an item to see why it failed. Right-click it for actions.")
        self.text_details.setMaximumHeight(90)

        # link to the documentation of the selected check, hidden if it has none
        self.label_docs = QtWidgets.QLabel()
        self.label_docs.setTextFormat(QtCore.Qt.RichText)
        self.label_docs.setTextInteractionFlags(QtCore.Qt.TextBrowserInteraction)
        self.label_docs.setOpenExternalLinks(True)
        self.label_docs.hide()

        # get list of collector plugins we just ran
        # self.collectors = list(p for p in self.plugins if pyblish.lib.inrange(
        #     number=p.order,
        #     base=pyblish.api.CollectorOrder))

        vlayout_instances = QtWidgets.QVBoxLayout()
        # vlayout_instances.addWidget(self.dropdown_families)
        vlayout_instances.addWidget(self.list_session_nodes)
        vlayout_instances.addWidget(self.button_check)

        vlayout_validators = QtWidgets.QVBoxLayout()
        # vlayout_validators.addWidget(self.dropdown_validators)
        vlayout_validators.addWidget(self.list_child_nodes)
        vlayout_validators.addWidget(self.button_fix)

        hlayout = QtWidgets.QHBoxLayout()
        hlayout.addLayout(vlayout_instances)
        hlayout.addLayout(vlayout_validators)

        layout = QtWidgets.QVBoxLayout()
        layout.addLayout(hlayout)
        layout.addWidget(self.text_details)
        layout.addWidget(self.label_docs)
        self.setLayout(layout)

        # connect
        self.button_check.clicked.connect(self.clicked_check)
        self.button_fix.clicked.connect(self.clicked_fix)

        # disable fix, until there is something to fix
        self.button_fix.setEnabled(False)

    # todo use action.on to filter when to show. ex. "failedOrWarning"

    def clicked_check(self): ...

    def clicked_fix(self): ...


def show(parent=None):
    app = QtWidgets.QApplication.instance()

    new_app_created = False
    if not app:
        app = QtWidgets.QApplication([])
        new_app_created = True

    window = Ui_Form(parent=parent)
    window.show()

    if new_app_created:
        app.exec()

    return window


if __name__ == "__main__":
    """empty UI test code, use datafix.ui.validator.show() instead to test the populated UI"""
    window = show()
