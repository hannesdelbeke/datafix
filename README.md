# Still Work in Progress! early version

Use Datafix to create a validation pipeline to ensure correct data, and help the user find & clean up bad data.  
Great for asset validation in a game-dev pipeline.

## Quickstart

Install Datafix, and PySide6 for the UI. You can skip PySide6 if your app already has PySide2 or PySide6, like Maya.

```
pip install git+https://github.com/hannesdelbeke/datafix pyside6
```

A check is just a function that raises an error if the data is wrong. Save this as `check_meshes.py`:

```python
from datafix.core import Session


# sample data, replace this with the meshes in your scene
class Mesh:
    def __init__(self, name, tris):
        self.name = name
        self.tris = tris

    def __str__(self):
        return self.name


scene = [Mesh("rock", 120), Mesh("tree", 900)]


def collect_meshes():
    """get all meshes in the scene"""
    return scene


def check_mesh_tri_count(mesh, max_tris=200):
    """meshes need a low triangle count to run well in the game"""
    assert mesh.tris <= max_tris, f"{mesh.tris} tris, the maximum is {max_tris}"


def reduce_tris(mesh, max_tris=200):
    mesh.tris = max_tris


session = Session()
session.add_collector(collect_meshes)
session.add_check(check_mesh_tri_count, fix=reduce_tris, max_tris=500)
```

Run it without a UI and print a report, by adding this at the end:

```python
session.run()
print(session.report())  # tree fails
```

Or open the UI. Click `Check All`, then `Fix All` to repair the tree:

```python
from datafix.ui.validator import show

show(session=session)
```

`add_check` options, all optional:
- `fix`: function that repairs the data. Also run by `session.fix()`
- `required_type`: only check data of this type, e.g. `required_type=Mesh`
- `warning=True`: warn instead of fail. `Fix All` skips warnings
- `docs_url`: link to a page that explains the check, shown in the UI
- `name`: defaults to the function name

Any other keyword is a setting, passed to the check. The fix also gets it if it has an argument with the same name.
You can change settings later, without editing the check:

```python
check = session["check_mesh_tri_count"]
check.settings["max_tris"] = 1000
session.run()
```

## Class-based nodes

Functions are turned into nodes for you. Write the node classes yourself if you need more control,
e.g. custom right-click actions. You can mix both in 1 session.

```python
from datafix.core import Action, Collector, Session, Validator

names = ["SM_rock", "tree"]


class CollectNames(Collector):
    def collect(self):
        return names


class AddPrefix(Action):
    is_fix = True  # run by Fix All, leave this out for a normal right-click action

    def action(self):
        name = self.parent.data
        names[names.index(name)] = f"SM_{name}"


class ValidatePrefix(Validator):
    """names should start with SM_"""

    required_type = str
    child_actions = [AddPrefix]

    def validate(self, data):
        assert data.startswith("SM_"), "missing prefix SM_"


session = Session()
session.append(CollectNames)
session.append(ValidatePrefix)
session.run()
print(session.report())
```

## Overview

worflow:
1. collect datanodes (e.g. meshes, materials, textures)
2. validate your DataNodes, saving the validation outcome (SUCCESS, WARN, FAIL) in resultNodes
3. create a report, or use UI to see the outcome.

features:
- all nodes are linked to easily query each other for advanced pipelines.
- modular to enable reusable nodes for multiple pipelines. or reuse actions between nodes.
- support headless mode, completely de-coupled from the UI
- open source, easy to extend.
- dcc-independent. can run in any app, or standalone.


|Console |UI |
|--|--|
![image](https://github.com/user-attachments/assets/27622962-97ca-45f7-9784-47fda764a7f2) |![image](https://github.com/user-attachments/assets/2fd3e1d9-e92f-496e-961f-0efbfc763309) | 
