from __future__ import annotations
import logging
import textwrap
from enum import Enum
from typing import List, TYPE_CHECKING
from contextlib import contextmanager

if TYPE_CHECKING:
    import datafix.core.session


DEBUG_MODE = False
# Color console output by default, can be set to False to disable
COLOR_CONSOLE_OUTPUT = True


def color_text(text, state):
    """format text with color codes (green or red),
    to represent node states with colors in console & terminal output"""
    if state == NodeState.SUCCEED:
        text = f"\033[32m{text}\033[0m"  # green
    elif state == NodeState.FAIL:
        text = f"\033[31m{text}\033[0m"  # red
    elif state == NodeState.WARNING:
        text = f"\033[33m{text}\033[0m"  # yellow
    return text


# inspiration https://docs.aws.amazon.com/step-functions/latest/dg/amazon-states-language-map-state.html
# success could be 0, everything else is a failure/warning ...
class NodeState(Enum):
    INIT = "initialized"  # not run
    SUCCEED = "succeed"  # run and success, match AWS
    FAIL = "fail"  # run and exception, match AWS
    RUNNING = "running"  # run and running / in progress
    WARNING = "warning"  # warning
    SKIPPED = "skipped"  # ran, but there was nothing to check
    # PAUSED = "paused"
    # STOPPED = "stopped"
    # DISABLED = "disabled"
    # PASS
    # WAIT
    # CHOICE


def error_message(error: Exception) -> str:
    """readable reason for an exception, a bare assert has no text so fall back to the exception type"""
    return str(error) or type(error).__name__


class Node:
    """
    warning: if True, warn instead of fail. A warning implies accepted failure.
    continue_on_fail: if True, continue running even if this node fails
    """

    continue_on_fail = True  # if self or any children fail, continue running
    warning = False  # set state to WARNING if this node FAILS
    # action_classes = []

    # Action-classes, that will be added to self.actions on instance
    # the main reason we instance on init, is so each node has it's own action
    # so we can track fail success of actions per node
    # E.G. a select mesh action, defined by a mesh collector, is auto added to all mesh-Nodes
    child_actions = None  # should be empty list but mutate bug
    name = None

    def __init__(self, parent: "Node|None" = None, name=None):
        self.actions = []  # instanced action nodes, that can be run on this node
        self.children: "List[Node]" = []  # nodes created by this node
        self.parent = parent  # node that created this node

        # copy, so appending to an instance never changes the class (and every other instance)
        self.child_actions = list(self.child_actions or [])

        self.message = ""  # why this node failed, shown in the report and UI

        if name is not None and str(name):  # don't use "if name", data like 0 is a valid name
            self.name = str(name)
        elif self.name is None:  # a subclass can set a name
            self.name = self.__class__.__name__

        if parent:
            if parent is self:
                raise ValueError(f"Node '{self}' cannot be its own parent")

            # add any node created by another node, to the parent's children
            parent.children.append(self)

            # add any child actions defined in the parent, to this node
            for action in parent.child_actions:
                self.actions.append(action(parent=self))

        self._state = NodeState.INIT

    @property
    def state(self):
        if self._state == NodeState.FAIL and self.warning:
            return NodeState.WARNING
        return self._state

    @state.setter
    def state(self, state):
        self._state = state

    def set_state_from_children(self):
        """fail or warn if a child Node failed or warned"""
        # a validator fails if any of the DataNodes it runs on fails
        # or if the validator itself fails
        if self.state == NodeState.FAIL:
            self.state = NodeState.FAIL

        child_states = [child_node.state for child_node in self.children]

        if NodeState.FAIL in child_states:
            # a child failed
            self.state = NodeState.FAIL
        elif NodeState.WARNING in child_states:
            # a child has a warning
            self.state = NodeState.WARNING
        # elif all([state == NodeState.SUCCEED for state in child_states]):
        else:
            # all children succeeded
            self.state = NodeState.SUCCEED
        # else:
        # some children are still running, or didn't run, or other ...
        # this shouldn't happen unless maybe if nodes are still running
        # this can also trigger if you used reload AFAIK
        # raise NotImplementedError(f"Node {self} has children in state {child_states}")

        return self.state

    @property
    def session(self) -> "datafix.core.session.Session":
        """get the session this node belongs to (the top node)"""
        if self.parent:
            return self.parent.session
        else:
            return self

    def run(self, *args, **kwargs):
        raise NotImplementedError

    def report(self) -> str:
        """ "create a report of this node and it's children"""
        txt = f"{self.pp_state}\n"

        for child in self.children:
            txt_child = child.report()
            txt += textwrap.indent(txt_child, "  ")
        return txt

    @property
    def pp_state(self) -> str:
        """
        return a pretty print string for this Node & it's state
        e.g. 'DataNode(Hello): succeed'
        """
        if COLOR_CONSOLE_OUTPUT:
            state = color_text(state=self.state, text=self.state.value)
        else:
            state = self.state.value
        message = f" - {self.message}" if self.message else ""
        return f"{self}: {state}{message}"

    def __str__(self):
        return self.name

    def __repr__(self):
        return f"{self.__class__.__name__}"

    def log_error(self, text):
        if self.warning:
            logging.warning(text)
        else:
            logging.error(text)

    def __getitem__(self, item: "str|Node"):
        """get a child-node by name, returns first node if multiple
        e.g. session["collector_name"]"""
        for node in self.children:
            if node.name == item:
                return node
        return None

    def get(self, item: "str|Node", default=None):
        """get a child-node by name, returns first node if multiple
        e.g. session.get("collector_name")"""
        return self[item] or default

    # def __setitem__(self, key, value):
    #     """ set a child-node by name, doesn't overwrite existing nodes but creates multiple of same name
    #     shouldn't use this tbh, use CollectorNode(parent=self, name="collector_name") instead
    #     e.g. session["collector_name"] = collector_node """
    #     value.name = key
    #     value.parent = self

    # def __delitem__(self, key: "str|Node"):
    #     """ remove a child-node by name or node-instance
    #     e.g. del session["collector_name"] """
    #     if isinstance(key, str):
    #         for node in self.children:
    #             if node.name == key:
    #                 self.children.remove(node)
    #                 return
    #     else:
    #         self.children

    def delete(self):
        """delete self and all child-nodes, remove self from parent"""
        self.delete_children()
        if self.parent:
            self.parent.children.remove(self)
            self.parent = None  # Clear parent reference

    def delete_children(self):
        """delete all child-nodes, keep self"""
        for child in list(self.children):  # list so we can delete while iterating
            child.delete()

    # def __iter__(self):
    #     return iter(self.children)

    # def __len__(self):
    #     return len(self.children)

    # def __contains__(self, item: "str|Node"):
    #    confusing if len returns child length,
    #    but the contains method recursively checks children (bigger than len)
    #     """ recursively check if a node is a child. Takes either a node-instance or node-name
    #     e.g. "collector_name" in session """
    #     if isinstance(item, str):
    #         for child in self.children:
    #             if item == child.name or item in child:
    #                 return True
    #     else:
    #         for child in self.children:
    #             if item == child or item in child:
    #                 return True

    @contextmanager
    def node_state_setter(self):
        """
        a context manager to set the state of a node, and handle exceptions

        usage:
        > with self.node_state_setter():
        >     # do something that might fail
        >     ...
        """
        try:
            # Set the node state to RUNNING at the start
            self._state = NodeState.RUNNING
            self.message = ""
            yield  # Logic inside the 'with' block executes here
            # check state is not fail or warning, in case something set it to fail while it ran
            if self.state == NodeState.RUNNING:
                self._state = NodeState.SUCCEED
        except BaseException as e:  # also catch Ctrl+C, else an interrupted node isn't marked as failed
            # On exception, set the node state to FAIL and log the error
            self._state = NodeState.FAIL
            self.message = error_message(e)
            self.log_error(f"'{self.__class__.__name__}' failed running: '{e}'")
            if DEBUG_MODE or not self.continue_on_fail or not isinstance(e, Exception):
                raise e  # Rethrow the exception if continue_on_fail is False
