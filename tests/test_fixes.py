import pytest

from datafix.core import Action, Adapter, Collector, NodeState, Session, Validator


class CollectNames(Collector):
    names = ["good", "bad"]

    def collect(self):
        return list(self.names)


class Rename(Action):
    is_fix = True

    def action(self):
        names = CollectNames.names
        names[names.index(self.parent.data)] = "good"


class ValidateName(Validator):
    child_actions = [Rename]

    def validate(self, data):
        assert data == "good", f"{data} is not a good name"


@pytest.fixture(autouse=True)
def reset_names():
    CollectNames.names = ["good", "bad"]


def make_session(*nodes):
    session = Session()
    for node in nodes:
        session.append(node)
    return session


def test_fix_repairs_and_validates_again():
    session = make_session(CollectNames, ValidateName)
    session.run()
    assert session.state == NodeState.FAIL

    actions = session.fix()
    assert len(actions) == 1
    assert CollectNames.names == ["good", "good"]
    assert session.state == NodeState.SUCCEED
    assert session.fix() == []


def test_fix_skips_warnings():
    class WarnName(ValidateName):
        warning = True

    session = make_session(CollectNames, WarnName)
    session.run()
    assert session.fix() == []
    assert CollectNames.names == ["good", "bad"]


def test_rerun_validator_clears_old_result_on_data_node():
    class ValidateToggle(Validator):
        is_valid = False

        def validate(self, data):
            assert self.is_valid

    session = make_session(CollectNames, ValidateToggle)
    session.run()
    collector, validator = session.children
    assert collector.data_nodes[0].state == NodeState.FAIL

    validator.is_valid = True
    validator.run()
    assert collector.data_nodes[0].state == NodeState.SUCCEED
    assert len(collector.data_nodes[0].result_nodes) == 1


def test_failure_message():
    session = make_session(CollectNames, ValidateName)
    session.run()
    result_good, result_bad = session.children[1].children
    assert result_good.message == ""
    assert "bad is not a good name" in result_bad.message
    assert "bad is not a good name" in session.report()


def test_validator_without_data_is_skipped():
    class CollectCrash(Collector):
        def collect(self):
            raise RuntimeError("no scene")

    session = make_session(CollectCrash, ValidateName)
    session.run()
    assert session.children[0].message == "no scene"
    assert session.children[1].state == NodeState.SKIPPED
    assert session.state == NodeState.FAIL


def test_required_type_checks_every_item():
    class CollectMixed(Collector):
        def collect(self):
            return [1, "text", 2]

    class ValidateInt(Validator):
        required_type = int

        def validate(self, data):
            assert isinstance(data, int)

    session = make_session(CollectMixed, ValidateInt)
    session.run()
    assert [node.data for node in session.children[1].children] == [1, 2]


def test_adapter_is_used():
    class LengthAdapter(Adapter):
        input_types = [str]
        type_output = int

        def adapt(self, data):
            return len(data)

    class ValidateLength(Validator):
        required_type = int

        def validate(self, data):
            assert data == 4, f"length is {data}"

    session = make_session(CollectNames, ValidateLength)
    session.register_adapter(LengthAdapter())
    session.run()
    states = [node.state for node in session.children[1].children]
    assert states == [NodeState.SUCCEED, NodeState.FAIL]


def test_stop_on_fail_keeps_result_and_state():
    class ValidateStop(ValidateName):
        continue_on_fail = False

    session = make_session(CollectNames, ValidateStop, ValidateName)
    with pytest.raises(AssertionError):
        session.run()
    assert session.state == NodeState.FAIL
    assert session.children[1].children[-1].state == NodeState.FAIL
    assert session.children[2].state == NodeState.INIT


def test_active_session():
    session = Session()
    assert Session.active is session


def test_child_actions_are_not_shared():
    validator = ValidateName()
    validator.child_actions.append(Action)
    assert ValidateName.child_actions == [Rename]
