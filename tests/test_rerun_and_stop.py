import pytest

from datafix.core import Action, Collector, Node, NodeState, Session, Validator


class CollectItems(Collector):
    items = []

    def collect(self):
        return list(self.items)


class Fix(Action):
    is_fix = True
    ran_on = []

    def action(self):
        self.ran_on.append(self.parent.data)
        CollectItems.items[CollectItems.items.index(self.parent.data)] = "good"


class ValidateGood(Validator):
    child_actions = [Fix]

    def validate(self, data):
        assert data == "good"


@pytest.fixture(autouse=True)
def reset_items():
    CollectItems.items = ["bad"]
    Fix.ran_on = []


def test_fix_ignores_results_of_an_older_run():
    class Gate(Validator):
        continue_on_fail = False
        is_open = True

        def validate(self, data):
            assert self.is_open

    session = Session()
    for node in (CollectItems, Gate, ValidateGood):
        session.append(node)
    session.run()

    CollectItems.items = ["new"]
    session.children[1].is_open = False
    with pytest.raises(AssertionError):
        session.run()

    assert session.children[2].children == []  # it did not run, so it has no results
    session.fix()
    assert Fix.ran_on == []


def test_rerun_collector_removes_results_of_deleted_data():
    session = Session()
    session.append(CollectItems)
    session.append(ValidateGood)
    session.run()
    collector, validator = session.children

    collector.actions[0].run()
    assert all(result.data_node in collector.data_nodes for result in validator.children)


def test_interrupted_session_is_not_a_success():
    class Interrupt(Validator):
        def validate(self, data):
            raise KeyboardInterrupt

    session = Session()
    session.append(CollectItems)
    session.append(Interrupt)
    with pytest.raises(KeyboardInterrupt):
        session.run()
    assert session.state != NodeState.SUCCEED


def test_fix_supports_validator_with_plain_child_nodes():
    class ValidateScene(Validator):
        def run(self):
            self.delete_children()
            Node(parent=self, name="scene units").state = NodeState.FAIL
            self.set_state_from_children()

    session = Session()
    session.append(ValidateScene)
    session.run()
    assert session.fix() == []


def test_fix_validates_again_if_a_fix_raises():
    class StrictFix(Fix):
        continue_on_fail = False

        def action(self):
            assert self.parent.data != "locked"
            super().action()

    class ValidateStrict(ValidateGood):
        child_actions = [StrictFix]

    CollectItems.items = ["bad", "locked"]
    session = Session()
    session.append(CollectItems)
    session.append(ValidateStrict)
    session.run()
    try:
        session.fix()
    except AssertionError:
        pass
    assert [result.data for result in session.children[1].children] == ["good", "locked"]


def test_explicit_data_type_excludes_other_validators():
    class MeshName: ...

    class CollectMeshNames(CollectItems):
        data_type = MeshName

    class ValidateString(Validator):
        required_type = str

        def validate(self, data): ...

    session = Session()
    session.append(CollectMeshNames)
    session.append(ValidateString)
    session.run()
    assert session.children[1].state == NodeState.SKIPPED


def test_direct_run_updates_state_and_message():
    class ValidateStop(ValidateGood):
        continue_on_fail = False

    CollectItems.items = []
    session = Session()
    session.append(CollectItems)
    session.append(ValidateStop)
    session.run()
    collector, validator = session.children

    CollectItems.items = ["good"]
    collector.run()
    validator.run()
    assert validator.message == ""

    CollectItems.items = ["bad"]
    collector.run()
    with pytest.raises(AssertionError):
        validator.run()
    assert validator.state == NodeState.FAIL


def test_session_that_checked_nothing_is_skipped():
    CollectItems.items = []
    session = Session()
    session.append(CollectItems)
    session.append(ValidateGood)
    session.run()
    assert session.state == NodeState.SKIPPED


def test_fix_returns_actions_if_validating_again_stops():
    class ValidateStop(ValidateGood):
        continue_on_fail = False

    CollectItems.items = ["bad", "bad"]
    session = Session()
    session.append(CollectItems)
    session.append(ValidateStop)
    with pytest.raises(AssertionError):
        session.run()
    assert len(session.fix()) == 1
    assert session.state == NodeState.FAIL


def test_falsy_data_keeps_its_name():
    CollectItems.items = [0, False]
    session = Session()
    session.append(CollectItems)
    session.run()
    assert [node.name for node in session.children[0].children] == ["0", "False"]
