import html
import inspect
import logging

try:
    from shiboken6 import isValid
    from PySide6 import QtCore, QtWidgets  # pylint: disable=no-name-in-module
    from PySide6.QtGui import QAction
except ImportError:
    from shiboken2 import isValid
    from PySide2 import QtCore, QtWidgets
    from PySide2.QtWidgets import QAction

import datafix.core
from datafix.core.action import Run
from datafix.ui import view, qt_utils

# hookup states
qt_utils.States.INIT = datafix.core.NodeState.INIT
qt_utils.States.SUCCESS = datafix.core.NodeState.SUCCEED
qt_utils.States.FAIL = datafix.core.NodeState.FAIL
qt_utils.States.WARNING = datafix.core.NodeState.WARNING
qt_utils.States.SKIPPED = datafix.core.NodeState.SKIPPED

# keep a reference to the window, else Python deletes it right after show() when running inside a dcc
_window = None


class Ui_Form(view.Ui_Form):
    run_on_startup = False

    def __init__(self, parent=None, session=None, *args, **kwargs):
        super(Ui_Form, self).__init__(parent=parent, *args, **kwargs)
        self.session = None

        self.list_session_nodes.currentItemChanged.connect(self.session_node_selection_changed)
        self.list_child_nodes.currentItemChanged.connect(self.update_details)

        # Add context menu for session nodes list
        self.list_session_nodes.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.list_session_nodes.customContextMenuRequested.connect(self.show_session_context_menu)

        # Add context menu for child nodes list
        self.list_child_nodes.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.list_child_nodes.customContextMenuRequested.connect(self.show_child_context_menu)

        self.load_session(session)

        if self.run_on_startup:
            self.clicked_check()

    def load_session(self, session=None):
        self.session = session or datafix.core.Session.active
        self.refresh()

    # ---------------- update the UI ----------------

    def refresh(self):
        """update the lists to match the session, and keep the selection"""
        child_row = self.list_child_nodes.currentRow()
        self.fill_list(self.list_session_nodes, self.session.children, self.list_session_nodes.currentRow())
        self.fill_child_list(child_row)

        validators = [node for node in self.session.children if isinstance(node, datafix.core.Validator)]
        fix_count = sum(len(validator.get_fixes()) for validator in validators)
        self.button_fix.setEnabled(fix_count > 0)
        self.button_fix.setText(f"Fix All ({fix_count})" if fix_count else "Fix All")

    def fill_list(self, list_widget, nodes, row=-1):
        """fill the list with nodes, and select the row"""
        list_widget.blockSignals(True)  # prevent updates while the list is incomplete
        list_widget.clear()
        for node in nodes:
            item = QtWidgets.QListWidgetItem(node.name)
            item.setData(QtCore.Qt.UserRole, node)
            item.setToolTip(node.message)
            qt_utils.color_item(item, node.state)
            list_widget.addItem(item)
        list_widget.setCurrentRow(min(row, list_widget.count() - 1))
        list_widget.blockSignals(False)

    def fill_child_list(self, row=-1):
        session_node = self.get_selected_node(self.list_session_nodes)
        self.fill_list(self.list_child_nodes, session_node.children if session_node else [], row)
        self.update_details()

    def update_details(self, *args):
        """explain the state of the selected item"""
        session_node = self.get_selected_node(self.list_session_nodes)
        child_node = self.get_selected_node(self.list_child_nodes)
        lines = []
        if session_node and type(session_node).__doc__:
            lines.append(inspect.cleandoc(type(session_node).__doc__))
        if session_node and session_node.message:
            lines.append(session_node.message)
        if child_node:
            # a data node has no message itself, show why its validations failed
            for node in [child_node] + getattr(child_node, "result_nodes", []):
                if node.message:
                    prefix = "" if node is child_node else f"{node.parent.name}: "
                    lines.append(f"{prefix}{node.message}")
        self.text_details.setPlainText("\n".join(lines))

        docs_url = getattr(session_node, "docs_url", None)  # only validators have docs
        self.label_docs.setVisible(bool(docs_url))
        self.label_docs.setToolTip(docs_url or "")
        self.label_docs.setText(f'<a href="{html.escape(docs_url)}">Open documentation</a>' if docs_url else "")

    def select_first_problem(self):
        """select the first failed (or else warning) node, so the user directly sees what's wrong"""
        for state in (datafix.core.NodeState.FAIL, datafix.core.NodeState.WARNING):
            for row, node in enumerate(self.session.children):
                if node.state != state or isinstance(node, datafix.core.Collector) and not node.message:
                    continue
                self.list_session_nodes.setCurrentRow(row)
                child_states = [child.state for child in node.children]
                if state in child_states:
                    self.list_child_nodes.setCurrentRow(child_states.index(state))
                return

    @staticmethod
    def get_selected_node(list_widget):
        item = list_widget.currentItem()
        return item.data(QtCore.Qt.UserRole) if item else None

    # ---------------- user input ----------------

    def run_and_refresh(self, method):
        """run a method, and update the UI even if it raises. returns the result and the error"""
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            return method(), None
        except Exception as e:
            # a node with continue_on_fail=False stops the session. The node already saved & logged the reason
            logging.error(f"stopped early: {e}")
            return None, e
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
            if isValid(self):  # an action can close the window
                self.refresh()

    def clicked_check(self):
        # run validation
        self.run_and_refresh(self.session.run)
        self.select_first_problem()

    def clicked_fix(self):
        actions, error = self.run_and_refresh(self.session.fix)
        self.select_first_problem()
        self.show_failed_actions(actions or [])
        if error:
            self.text_details.appendPlainText(f"Fix All stopped early: {error}")

    def run_action(self, action):
        def run():
            action.run()
            is_new_data = isinstance(action, Run) and isinstance(action.parent, datafix.core.Collector)
            if action.is_fix or is_new_data:
                self.session.run()  # the data changed, so validate again

        self.run_and_refresh(run)
        if isValid(self):
            self.show_failed_actions([action])

    def show_failed_actions(self, actions):
        """a failed action isn't visible in the lists, so mention it in the details"""
        for action in actions:
            if action.state == datafix.core.NodeState.FAIL:
                self.text_details.appendPlainText(f"'{action.name}' failed: {action.message}")

    def show_session_context_menu(self, pos):
        self.show_context_menu(pos, self.list_session_nodes)

    def show_child_context_menu(self, pos):
        self.show_context_menu(pos, self.list_child_nodes)

    def show_context_menu(self, pos, list_widget):
        # Get the right-clicked item
        item = list_widget.itemAt(pos)
        if not item:
            return

        node = item.data(QtCore.Qt.UserRole)
        if not node.actions:
            return

        # Create the context menu
        menu = QtWidgets.QMenu(self)
        for action in node.actions:
            menu_action = QAction(action.name, self)
            menu_action.triggered.connect(lambda checked=None, a=action: self.run_action(a))
            menu.addAction(menu_action)

        # Show the menu at the cursor position
        menu.exec_(list_widget.viewport().mapToGlobal(pos))  # use exec_ to support pyside2

    def session_node_selection_changed(self, *args):
        self.fill_child_list()


def show(parent=None, session=None):
    global _window
    app = QtWidgets.QApplication.instance()

    new_app_created = False
    if not app:
        app = QtWidgets.QApplication([])
        new_app_created = True

    window = _window = Ui_Form(parent=parent, session=session)
    window.show()

    if new_app_created:
        app.exec_()  # exec_ to support pyside 2

    return window


if __name__ == "__main__":
    """test code to test UI with collectors, validators, and actions"""
    from tests.test_simple import setup_sample_pipeline

    setup_sample_pipeline()
    show()
