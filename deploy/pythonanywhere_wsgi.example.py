"""Copy into PythonAnywhere's Web > WSGI configuration after approval."""
from pathlib import Path
import sys

project = Path('/home/YOUR_USERNAME/lawcourt')
sys.path.insert(0, str(project))
from deploy.pythonanywhere_wsgi import load_application

application = load_application(Path.home() / '.config/lawcourt/pythonanywhere.config.json')
