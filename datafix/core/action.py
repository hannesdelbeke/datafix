from datafix.core.node import Node


class Action(Node):
    """
    An Action is a Node that can run a method, and saves the result

    is_fix: set to True if this action repairs the data it runs on.
        Add it to Validator.child_actions, and Session.fix() (Fix All in the UI) runs it on every failed result.
        The UI validates again after running a fix.
    """

    is_fix = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # hack remove from parent children, to prevent infinite recursion bug
        if self.parent:
            self.parent.children.remove(self)

    def run(self):
        with self.node_state_setter():
            self.action()

    def action(self):
        """a action runs on a node"""
        raise NotImplementedError

    # actions usually run on collector nodes, or instances, or result nodes.

    # run on validator. e.g. select all wrong instances (material, mesh, ...)
    # run on result node from validator. select all wrong faces., select instance (mesh)
    # validator can assign actions to result nodes.
    # result nodes can auto inherit actions from their instance/data-node. wouldnt work for face ids though

    # makes more sense for validator to assign action to result node.


class Run(Action):
    """Action to re-run a Node, e.g. re-validate a validator."""

    def run(self):
        # track the state, a node that overrides run() can raise
        with self.parent.node_state_setter():
            self.parent.run()
