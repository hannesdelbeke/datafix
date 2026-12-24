from datafix.core import Collector, Session, Validator
from datafix.core.node import Node, NodeState


def test_set_state_from_children():
    node: Node = Node()
    node.children = [Node(), Node()]
    node.children[0].state = NodeState.SUCCEED
    node.children[1].state = NodeState.FAIL
    state = node.set_state_from_children()

    assert state == NodeState.FAIL

    node.children[0].state = NodeState.SUCCEED
    node.children[1].state = NodeState.INIT
    state = node.set_state_from_children()

    assert state == NodeState.SUCCEED


def test_warning():
    node: Node = Node()
    node.state = NodeState.FAIL
    node.warning = True
    assert node.state == NodeState.WARNING


def test_warning_2_nodes():
    # since we use a class variable ensure it doesn't affect all classes
    node1: Node = Node()
    node2: Node = Node()
    node1.state = NodeState.FAIL
    node2.state = NodeState.FAIL
    node1.warning = True
    assert node2.warning == False
    assert node2.state == NodeState.FAIL


def test_class_name_attribute_is_used():
    """actions set a readable name on the class, to show in the UI menu"""

    class SelectNodeByName(Node):
        name = "Select Node"

    assert SelectNodeByName().name == "Select Node"
    assert SelectNodeByName(name="custom").name == "custom"
    assert Node().name == "Node"


def test_report_uses_readable_names():
    class Mesh:
        """an object without a readable text, like most objects from a dcc"""

    class CollectMeshes(Collector):
        name = "Scene meshes"

        def collect(self):
            return [Mesh()]

        def run(self):
            super().run()
            self.children[0].name = "rock"

    class ValidateMesh(Validator):
        def validate(self, data): ...

    session = Session()
    session.append(CollectMeshes)
    session.append(ValidateMesh)
    session.run()
    report = session.report()
    assert "Scene meshes: " in report
    assert "DataNode(rock)" in report
    assert "ResultNode(rock)" in report
