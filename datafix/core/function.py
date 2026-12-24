"""
turn plain functions into node classes, used by Session.add_collector() & Session.add_check()

every function gets its own class, named after the function, as if you wrote that class yourself.
so the report, UI & logs don't need to know about functions.
"""

import inspect

from datafix.core.action import Action
from datafix.core.collector import Collector
from datafix.core.validator import Validator


def _create_class(base, function, name=None, **attributes):
    # not every callable has a name. e.g. functools.partial
    name = name or getattr(function, "__name__", type(function).__name__)
    return type(name, (base,), {"__doc__": function.__doc__, **attributes})


def _setting_names(function):
    """names of all arguments, except the first one since that's the data"""
    try:
        return list(inspect.signature(function).parameters)[1:]
    except ValueError:  # some builtin functions have no signature
        return []


def _check_settings(function, settings, reserved):
    """raise directly if the settings don't match the function, instead of failing on every data node"""
    try:
        signature = inspect.signature(function)
    except ValueError:  # some builtin functions have no signature
        return
    signature.bind(None, **settings)
    clashes = reserved.intersection(_setting_names(function))
    if clashes:
        raise TypeError(f"rename the check's argument(s) {sorted(clashes)}, add_check() already uses that name")


def create_collector_class(function, name=None):
    def collect(self):
        return function()

    return _create_class(Collector, function, name, collect=collect)


def create_fix_class(function):
    setting_names = _setting_names(function)

    def action(self):
        validator = self.parent.parent
        # the fix gets the same data as the check, and the settings it has an argument for
        data = self.session.adapt(self.parent.data, validator.required_type)
        function(data, **{key: value for key, value in validator.settings.items() if key in setting_names})

    return _create_class(Action, function, is_fix=True, action=action)


def create_validator_class(function, settings, fix=None, name=None, **attributes):
    _check_settings(function, settings, reserved={"function", "fix", "name", *attributes})

    def validate(self, data):
        # a check should raise, but don't report success if someone returns the outcome instead
        if function(data, **self.settings) is False:
            raise ValueError("the check returned False")

    child_actions = [create_fix_class(fix)] if fix else []
    attributes.update(validate=validate, settings=settings, child_actions=child_actions)
    return _create_class(Validator, function, name, **attributes)
