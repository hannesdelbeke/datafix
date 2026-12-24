import functools

import pytest

from datafix.core import Adapter, NodeState, Session


class Mesh:
    def __init__(self, tris):
        self.tris = tris


def check_tris(mesh, max_tris=200):
    """meshes should be low poly"""
    assert mesh.tris <= max_tris, f"{mesh.tris} tris"


def reduce_tris(mesh, max_tris=200):
    mesh.tris = max_tris


def make_session(*data):
    session = Session()
    session.add_collector(lambda: data, name="collect")
    return session


def test_names_and_docs_come_from_the_function():
    def collect_meshes():
        """get all meshes"""
        return [Mesh(300)]

    session = Session()
    collector = session.add_collector(collect_meshes)
    check = session.add_check(check_tris, fix=reduce_tris)
    session.run()

    assert (collector.name, type(collector).__doc__) == ("collect_meshes", "get all meshes")
    assert (check.name, type(check).__doc__) == ("check_tris", "meshes should be low poly")
    assert [action.name for action in check.children[0].fixes] == ["reduce_tris"]
    assert "collect_meshes: " in session.report()
    assert "check_tris: " in session.report()


def test_settings_can_change_and_are_not_shared():
    session = make_session(Mesh(300))
    strict = session.add_check(check_tris, name="strict")
    loose = session.add_check(check_tris, name="loose", max_tris=500)
    session.run()
    assert (strict.state, loose.state) == (NodeState.FAIL, NodeState.SUCCEED)

    strict.settings["max_tris"] = 400
    session.run()
    assert strict.state == NodeState.SUCCEED
    assert loose.settings == {"max_tris": 500}


def test_fix_gets_the_settings_of_the_check():
    mesh = Mesh(300)
    session = make_session(mesh)
    session.add_check(check_tris, fix=reduce_tris, max_tris=50)
    session.run()
    session.fix()
    assert mesh.tris == 50
    assert session.state == NodeState.SUCCEED


def test_fix_without_settings():
    def delete_tris(mesh):
        mesh.tris = 0

    mesh = Mesh(300)
    session = make_session(mesh)
    session.add_check(check_tris, fix=delete_tris, max_tris=50)
    session.run()
    session.fix()
    assert mesh.tris == 0


def test_check_and_fix_get_adapted_data():
    meshes = {"rock": Mesh(300)}

    class NameToMesh(Adapter):
        input_types = [str]
        type_output = Mesh

        def adapt(self, data):
            return meshes[data]

    session = make_session("rock", 1)  # there is no adapter for 1, so it isn't checked
    session.register_adapter(NameToMesh())
    check = session.add_check(check_tris, fix=reduce_tris, required_type=Mesh)
    session.run()
    assert [node.state for node in check.children] == [NodeState.FAIL]
    session.fix()
    assert meshes["rock"].tris == 200
    assert session.state == NodeState.SUCCEED


def test_warning():
    mesh = Mesh(300)
    session = make_session(mesh)
    session.add_check(check_tris, fix=reduce_tris, warning=True)
    session.run()
    assert session.state == NodeState.WARNING
    assert session.fix() == []


def test_returning_false_is_not_a_success():
    session = make_session(Mesh(300))
    check = session.add_check(lambda mesh: mesh.tris < 200, name="is_low_poly")
    session.run()
    assert check.state == NodeState.FAIL


def test_wrong_settings_raise_directly():
    def check_name(mesh, name="rock"): ...

    session = make_session(Mesh(300))
    with pytest.raises(TypeError, match="max_triz"):
        session.add_check(check_tris, max_triz=5)
    with pytest.raises(TypeError, match="rename"):
        session.add_check(check_name, name="tree")  # sets the node name, so the check would silently use "rock"
    assert len(session.children) == 1


def test_functions_without_name_or_signature():
    session = Session()
    session.add_collector(functools.partial(sorted, "ba"))
    check = session.add_check(str)  # inspect can't read the signature of str
    session.run()
    assert [node.data for node in check.children] == ["a", "b"]
    assert session.state == NodeState.SUCCEED
