"""Run the Mindset Arena CLI with a custom environment module pre-loaded.

Usage (from inside the example folder, e.g. examples/custom-env/flood):
    python ../run_with_env.py flood check storyboard.json
    python ../run_with_env.py flood render storyboard.json --out out.mp4
The first argument is the module name (flood or cliff); the rest go to arena.py.
"""
import importlib, os, runpy, sys
SKILL = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "skills", "mindset-arena"))
sys.path[:0] = [SKILL, os.getcwd()]
importlib.import_module(sys.argv[1])
sys.argv = [os.path.join(SKILL, "arena.py")] + sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")
