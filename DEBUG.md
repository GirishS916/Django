# Debugging Guide (`WhereTo`)

`DEBUG = True` and console `LOGGING` are enabled in `whereto/settings.py` for local development.

## 1. Using `runserver` Error Pages
Run the development server:
```powershell
.\.venv\Scripts\python.exe manage.py runserver
```
When an unhandled exception occurs with `DEBUG = True`, Django renders the yellow traceback page showing:
- The failing URL pattern and view function
- Local variables inside each stack frame
- Template line highlights for DTL errors (e.g., `TemplateSyntaxError`, `NoReverseMatch`)

## 2. Inspecting Data with the Django Shell
```powershell
.\.venv\Scripts\python.exe manage.py shell
```
Useful commands:
```python
from trips.models import Trip, TripIdea
from trips.services import calculate_settle_up

trip = Trip.objects.first()
print(trip.join_code, trip.status(), trip.days_to_go())
print(calculate_settle_up(trip))
```

## 3. Using `print()`, `LOGGING`, and `pdb`
- Console `LOGGING` (`StreamHandler` at `INFO` level) prints server output directly in your terminal.
- Quick inspection inside a view or `trips/services.py`:
  ```python
  import logging
  logger = logging.getLogger(__name__)
  logger.info("Active tab=%s day=%s", active_tab, selected_day)
  ```
- Interactive breakpoint with Python's built-in debugger:
  ```python
  breakpoint()  # pauses runserver in the terminal (n=next, c=continue, p var=print)
  ```
