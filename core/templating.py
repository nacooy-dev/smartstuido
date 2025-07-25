from fastapi.templating import Jinja2Templates

# Initialize the templates object in a central location.
templates = Jinja2Templates(directory="templates")