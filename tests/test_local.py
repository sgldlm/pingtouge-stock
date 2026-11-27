"""运行本机版的页面及业务内控回归。"""
from pathlib import Path
import subprocess,sys
for suite in ['test_views.py','test_controls.py','test_integrated.py']:
 subprocess.run([sys.executable,str(Path(__file__).with_name(suite))],check=True)
