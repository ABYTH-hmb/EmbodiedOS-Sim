import ast
from pathlib import Path
import sys

base, candidate = map(Path, sys.argv[1:3])
before = ast.parse(base.read_text())
after = ast.parse(candidate.read_text())

def budget_default(tree):
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PinocchioKinematics")
    constructor = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__")
    args = constructor.args
    for arg, value in list(zip(args.args[-len(args.defaults):], args.defaults)) + list(zip(args.kwonlyargs, args.kw_defaults)):
        if arg.arg == "time_budget_s":
            return value
    raise AssertionError("no wall-clock budget default")

original = budget_default(before)
experimental = budget_default(after)
assert ast.literal_eval(original) == 3.0
assert ast.literal_eval(experimental) == 24.0, "private simulation default must provide 24 s of search"
experimental.value = original.value
assert ast.dump(before) == ast.dump(after), "selection, numeric loop and all safety checks must remain identical"
print("24 s private default verified; identical AST after normalizing that one default")
