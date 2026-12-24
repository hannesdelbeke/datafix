from datafix.core.resultnode import ResultNode
from datafix.core.node import Node, NodeState, error_message
from datafix.core.collector import Collector
from datafix.core.action import Run


class Validator(Node):
    """
    A Validator node validates all collected instance nodes,
    with the option of only validating a specific type of data. e.g. meshes, textures, ...

    to implement, override self.validate(data)
    results are saved in self.children
    if there is no matching data to validate, the state is SKIPPED

    docs_url: optional link to a page that explains this check, shown in the UI
    """

    required_type = None
    docs_url = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.actions = [Run(parent=self)]

    def _adapt_and_validate_data(self, data):
        """validate the data in the DataNode"""
        adapted_data = self.session.adapt(data, self.required_type)
        # todo validator shouldn't care about adapter, node or session mngr should handle this
        return self.validate(adapted_data)

    def validate(self, data):
        """the logic to validate the data, override this"""
        raise NotImplementedError()

    def _validate_data_node(self, data_node):
        """override this instead of validate() if you need the DataNode, e.g. to compare it to other DataNodes"""
        return self._adapt_and_validate_data(data=data_node.data)

    def validate_data_node(self, data_node):
        # public method, don't override this
        # atm not used by anything else except private datafix logic,
        # but will be used by UI to right-click revalidate
        """run the validation logic on a DataNode, and save the result in a ResultNode"""
        error = None
        try:
            self._validate_data_node(data_node)
            # # todo how to support return value and fail/raise error at same time
            state = NodeState.SUCCEED
        except Exception as e:
            self.log_error(f"'{data_node}' failed validation `{self.__class__.__name__}`:'{e}'")
            state = NodeState.FAIL
            error = e
        result_node = ResultNode(
            data_node=data_node, parent=self, state=state, warning=self.warning, name=data_node.name
        )
        result_node.message = error_message(error) if error else ""

        # add actions from data node to result node. e.g. select mesh
        # as a convenience method for better UX in the UI
        for action in data_node.actions:
            result_node.actions.append(action)

        # raise after saving the result, so we can still see which data stopped the validation
        if error and not self.continue_on_fail:
            raise error

        return result_node

    def get_fixes(self):
        """get the fix actions of all failed results (not warnings)"""
        actions = []
        for node in self.children:
            # a validator that overrides run() can have other child nodes
            if isinstance(node, ResultNode) and node.state == NodeState.FAIL:
                actions.extend(node.fixes)
        return actions

    def fix(self):
        """run the fix actions of all failed results (not warnings), returns the actions that ran"""
        actions = self.get_fixes()
        for action in actions:
            action.run()
        return actions

    def run(self):
        """run the validator on all collected DataNodes, and save the results in ResultNodes"""
        self.delete_children()
        self.message = ""
        try:
            for result_node in self._iter_validate_data_nodes():
                ...
        except Exception:
            self.state = NodeState.FAIL
            raise
        if self.children:
            self.set_state_from_children()
        else:
            # don't report success if we didn't check anything
            self.state = NodeState.SKIPPED
            self.message = "no matching data to validate"

    def _iter_validate_data_nodes(self):
        for data_node in self._iter_data_nodes():
            result_node = self.validate_data_node(data_node)
            yield result_node

    def _iter_data_nodes(self):
        """find matching data nodes of supported type"""
        # default behaviour is to implicitly find any data node of required type
        # override this method if you explicitly want to control collector input.
        for collector in self.session.iter_collectors():
            for data_node in collector.data_nodes:
                if self._supports(collector, data_node):
                    yield data_node

    def _supports(self, collector, data_node) -> bool:
        """can we validate this data: it has the required type, or can be adapted to it"""
        if not self.required_type:
            return True
        # a collector can override data_type to explicitly declare what it collects, else check each item
        is_explicit = type(collector).data_type is not Collector.data_type
        data_type = collector.data_type if is_explicit else None
        if issubclass(data_type or type(data_node.data), self.required_type):
            return True
        return self.session.find_adapter(data_node.data, self.required_type) is not None
