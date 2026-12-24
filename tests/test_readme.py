"""run the code in the README, so we notice if it stops working"""

import re
from pathlib import Path

import pytest

from datafix.core import NodeState

README = Path(__file__).parent.parent / "README.md"


def get_code(heading):
    """python code blocks in the section with this heading"""
    section = README.read_text(encoding="utf-8").split(f"\n## {heading}\n")[1].split("\n## ")[0]
    return re.findall(r"```python\n(.*?)```", section, re.DOTALL)


def test_quickstart():
    define, run, show, change_settings = get_code("Quickstart")
    scope = {}
    exec(define + run, scope)
    session = scope["session"]
    assert [node.state for node in session.children[1].children] == [NodeState.SUCCEED, NodeState.FAIL]

    exec(change_settings, scope)
    assert session.state == NodeState.SUCCEED


def test_quickstart_ui():
    pytest.importorskip("PySide6")
    from PySide6 import QtWidgets
    from datafix.ui import validator as ui

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])  # show() blocks if there is no app yet
    define, run, show, change_settings = get_code("Quickstart")
    scope = {}
    exec(define + show, scope)
    window = ui._window
    window.button_check.click()
    assert window.button_fix.text() == "Fix All (1)"
    window.button_fix.click()
    assert scope["session"].state == NodeState.SUCCEED
    window.close()
    app.processEvents()


def test_class_based_nodes():
    scope = {}
    exec("".join(get_code("Class-based nodes")), scope)
    session = scope["session"]
    assert session.state == NodeState.FAIL
    session.fix()
    assert session.state == NodeState.SUCCEED
