from typing import Type, Optional, Generator
from datafix.core.collector import Collector
from datafix.core.function import create_collector_class, create_validator_class
from datafix.core.node import Node, NodeState
from datafix.core.validator import Validator


class _ActiveSession:
    """class property, since chaining classmethod & property was removed in Python 3.13"""

    def __get__(self, instance, owner) -> "Session":
        return Session._active_session or owner(name="default session")


class Session(Node):
    """some kind of canvas or context, that contains plugins etc"""

    _active_session: "Optional[Session]" = None
    active: "Session" = _ActiveSession()  # The active session (the latest one created)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        Session._active_session = self
        self.adapters = []

    def append(self, node: Type[Node]):
        # convenience method to add a node to the session, unsure if i ll keep it
        return node(parent=self)

    def add_collector(self, function, name=None) -> Collector:
        """
        add a collector from a function that returns a list of data

        name: defaults to the function name
        """
        return self.append(create_collector_class(function, name=name))

    def add_check(
        self, function, fix=None, required_type=None, warning=False, docs_url=None, name=None, **settings
    ) -> Validator:
        """
        add a validator from a function that gets 1 collected item, and raises an error if it's wrong

        fix: optional function that gets the same item, and repairs it
        required_type: only check data of this type
        warning: if True, warn instead of fail
        docs_url: link to a page that explains the check, shown in the UI
        name: defaults to the function name
        settings: keyword arguments for the check, and for the fix if it has an argument with the same name.
            to change them later, edit the settings dict of the returned validator

        e.g. session.add_check(check_mesh_tri_count, fix=reduce_tris, max_tris=500)
        """
        return self.append(
            create_validator_class(
                function,
                settings,
                fix=fix,
                name=name,
                required_type=required_type,
                warning=warning,
                docs_url=docs_url,
            )
        )

    def iter_collectors(self, required_type=None) -> "Generator[Collector]":
        """return all collectors that collect the required type"""
        for node in self.children:
            if not isinstance(node, Collector):
                continue

            collector: Collector = node

            # todo support list of type x
            #  e.g. List[Type[Mesh]]

            if required_type:
                # if a type is required, only return collectors of matching type
                if collector.data_type and issubclass(collector.data_type, required_type):
                    yield collector
                # else:
                #     logging.info(f"collector '{collector}' does not match datatype '{required_type}'")
            else:
                # no required type, allow all collectors
                yield collector

    def run(self):
        self.state = NodeState.RUNNING
        for node in self.children:
            node.state = NodeState.INIT  # if a node stops the session, the next ones shouldn't show an old state
            node.message = ""
            if isinstance(node, Validator):
                node.delete_children()
        try:
            for node in self.children:
                with node.node_state_setter():
                    node.run()
        finally:
            # a node with continue_on_fail=False raises, don't stay stuck in RUNNING
            self.set_state_from_children()
            validators = [node for node in self.children if isinstance(node, Validator)]
            if validators and all(node.state == NodeState.SKIPPED for node in validators):
                if self.state == NodeState.SUCCEED:
                    self.state = NodeState.SKIPPED  # don't report success if we didn't check anything

    def fix(self):
        """
        run the fix actions of every failed result, and validate again. returns the actions that ran.
        we validate after each validator, since a fix can change the data. e.g. renaming a mesh
        """
        actions = []
        for node in list(self.children):
            if not isinstance(node, Validator):
                continue
            new_actions = node.get_fixes()
            if not new_actions:
                continue
            actions.extend(new_actions)
            try:
                node.fix()
            finally:
                # also validate again if a fix raised, since other fixes already changed the data
                try:
                    self.run()
                except Exception:
                    pass  # a validator stopped the session, the nodes already saved & logged the reason
        return actions

    def adapt(self, instance, required_type: "type"):
        if not required_type:
            # there is no required type, so we collect all instances
            return instance

        if isinstance(instance, required_type):
            # there is a required type, so we only collect instances of this type
            return instance

        # for all other instances not of the matching type, we attempt to adapt to type
        # validators already skipped data that has no adapter
        adapter = self.find_adapter(instance, required_type)
        return adapter.run(instance) if adapter else instance

    def find_adapter(self, instance, required_type: "type"):
        """get the adapter that converts this instance to the required type, None if there isn't any"""
        for adapter in self.adapters:
            if adapter.type_output == required_type and type(instance) in (adapter.input_types or ()):
                return adapter
        return None

    def register_adapter(self, adapter):
        self.adapters.append(adapter)

    def __str__(self) -> str:
        return f"Session({self.name})"
