from datafix.core.node import Node
from datafix.core.datanode import DataNode


class ResultNode(Node):
    """
    stores the results of a DataNode validation

    the reason we don't set the state on the DataNode itself,
    is that a DataNode can be validated by multiple Validators.
    This allows tracking which validator produced which result.
    """

    # there is overlap between a resultnode, and a outcome saved in the state. SUCCESS / FAIL / WARNING
    # POLISH: maybe combine in future?

    def __init__(self, data_node, state, warning, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.data_node: DataNode = data_node
        data_node.result_nodes.append(self)  # creates bi-directional link
        self.state = state
        self.warning = warning

    def __str__(self):
        return f"ResultNode({self.data_node.data})"

    @property
    def fixes(self):
        """actions that can repair this result, defined by the validator that created it"""
        return [action for action in self.actions if action.is_fix and action.parent is self]

    def delete(self):
        # the DataNode bases its state on its results, so an outdated result has to be removed there too
        if self in self.data_node.result_nodes:
            self.data_node.result_nodes.remove(self)
        super().delete()

    @property
    def data(self):
        # the result node doesnt store data, but runs on a data node
        # so for convenience, return the data from the data node
        return self.data_node.data
