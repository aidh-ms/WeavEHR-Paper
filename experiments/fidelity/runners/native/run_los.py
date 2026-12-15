"""Run the YAIB length-of-stay task for a WeavEHR project."""

import runpy
import sys
from pathlib import Path

dataset, project, output = sys.argv[1:]

sys.path.insert(0, str(Path.cwd()))

from src import conf

conf["weavehr_project_path"] = str(Path(project).resolve())
conf["out_dir"] = str(Path(output).resolve())

sys.argv = ["los.py", "--src", dataset]
runpy.run_path("los.py", run_name="__main__")
