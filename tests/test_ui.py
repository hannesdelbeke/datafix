import gc

import pytest

pytest.importorskip("PySide6")

from PySide6 import QtWidgets  # noqa: E402

from datafix.core import Action, Collector, NodeState, Session, Validator  # noqa: E402
from datafix.ui import validator as ui  # noqa: E402


class CollectNames(Collector):
    names = []

    def collect(self):
        return list(self.names)


class Rename(Action):
    is_fix = True

    def action(self):
        names = CollectNames.names
        names[names.index(self.parent.data)] = "good"


class BrokenFix(Action):
    is_fix = True

    def action(self):
        raise RuntimeError("mesh is locked")


class ValidateName(Validator):
    """names should be good"""

    child_actions = [Rename]

    def validate(self, data):
        assert data != "|group|bad", "rename this mesh"


@pytest.fixture
def window():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    CollectNames.names = ["good", "|group|bad"]
    session = Session()
    session.append(CollectNames)
    session.append(ValidateName)
    window = ui.Ui_Form()
    window.load_session(session)
    yield window
    window.close()
    app.processEvents()


def texts(list_widget):
    return [list_widget.item(i).text() for i in range(list_widget.count())]


def test_names_are_not_changed(window):
    window.button_check.click()
    window.button_check.click()
    assert texts(window.list_child_nodes) == ["good", "|group|bad"]


def test_check_selects_and_explains_first_problem(window):
    window.button_check.click()
    assert window.get_selected_node(window.list_child_nodes).data == "|group|bad"
    assert "names should be good" in window.text_details.toPlainText()
    assert "rename this mesh" in window.text_details.toPlainText()


def test_fix_all(window):
    assert not window.button_fix.isEnabled()
    window.button_check.click()
    assert window.button_fix.text() == "Fix All (1)"

    window.button_fix.click()
    assert CollectNames.names == ["good", "good"]
    assert window.session.state == NodeState.SUCCEED
    assert texts(window.list_child_nodes) == ["good", "good"]
    assert not window.button_fix.isEnabled()


def test_run_single_fix_validates_again(window):
    window.button_check.click()
    result_node = window.get_selected_node(window.list_child_nodes)
    window.run_action(result_node.fixes[0])
    assert window.session.state == NodeState.SUCCEED
    assert window.get_selected_node(window.list_child_nodes).state == NodeState.SUCCEED


def test_failed_fix_is_shown(window):
    window.session.children[1].child_actions = [BrokenFix]
    window.button_check.click()
    window.button_fix.click()
    assert "mesh is locked" in window.text_details.toPlainText()
    assert window.session.state == NodeState.FAIL


def test_stopped_session_updates_ui(window):
    window.session.children[1].continue_on_fail = False
    window.button_check.click()
    assert "rename this mesh" in window.text_details.toPlainText()


def test_show_keeps_window_alive(window):
    ui.show(session=window.session)
    gc.collect()
    others = [w for w in QtWidgets.QApplication.topLevelWidgets() if isinstance(w, ui.Ui_Form) and w is not window]
    assert others and others[0].isVisible()
    others[0].close()


def test_function_check_shows_docstring_and_docs_link(window):
    def check_name(name):
        """names should be short"""

    window.session.add_check(check_name, docs_url="https://example.com/?a=1&b=2")
    window.refresh()
    window.list_session_nodes.setCurrentRow(2)
    assert window.text_details.toPlainText() == "names should be short"
    assert not window.label_docs.isHidden()
    assert 'href="https://example.com/?a=1&amp;b=2"' in window.label_docs.text()

    for row in (0, 1):  # a collector, and a validator without docs
        window.list_session_nodes.setCurrentRow(row)
        assert window.label_docs.isHidden()
