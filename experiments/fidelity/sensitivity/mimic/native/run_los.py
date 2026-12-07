import sys
import runpy
from pathlib import Path

root = Path(sys.argv[1])
sys.path.insert(0, str(Path.cwd()))

from src import conf

conf["weavehr_project_path"] = str(root / "project")
conf["out_dir"] = str(root / "yaib-results")

sys.argv = ["los.py", "--src", "mimic-iv"]
runpy.run_path("los.py", run_name="__main__")

print("YAIB_LOS_COMPLETE", flush=True)
