# WhereTo — Group Trip Workspace (INT253)

A plain Django 5.x + SQLite web application for planning group treks and trips: browse curated trip ideas, create a trip workspace, invite friends by join code, plan a day-by-day itinerary, track shared expenses, settle who owes whom, and coordinate a shared pack list.

## Features
- **Discover (`/`)**: Browse curated `TripIdea` cards, search via ORM `Q` filters (`q`, `region`, `category`), and remember the last chosen category for 30 days in a cookie (`last_category`).
- **Session Continuation**: Remembers `last_trip_id`, `last_tab`, and `last_day` in `request.session` and displays a `"Continue planning"` pill on Discover.
- **Trip Workspace (`/trips/<pk>/`)**: Segmented tabs for **Timeline** (grouped by day with `{% regroup %}`, optional linked expense per stop), **Split** (extras budget bar, group members, RSVP updates, and greedy settle-up ledger), and **Pack list** (POST toggle + assignee).
- **Invite by Join Code (`/join/<CODE>/`)**: Auto-generated 6-character `A-Z0-9` code confirmed via `POST`.
- **Permissions**: Non-members receive `404` on all trip pages; organizer-only actions (`edit`, `delete`, `remove member`) return `403`.

## Local Setup
```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```
Demo accounts created by `seed_demo` (password `demo12345`): `aman` (organizer), `riya`, `karan`, `meera`.

Run tests:
```powershell
.\.venv\Scripts\python.exe manage.py test trips
```

## Admin & Groups (`Catalogue editors`)
All 6 models (`TripIdea`, `Trip`, `Member`, `ItineraryItem`, `Expense`, `ChecklistItem`) are registered in `/admin/` with `list_display`, `list_filter`, and `search_fields`.

The `seed_demo` command also creates the **`Catalogue editors`** group with **only** `trips | trip idea | Can change trip idea` (`change_tripidea`) so staff catalogue editors can update `TripIdea` entries without modifying trips, members, or expenses.

## Pages Overview
- **Discover (`/`)**: Navy ridge hero, overlapping rounded search bar, category pills, CSS-gradient glow idea cards (`dome`, `sphere`, `lantern`, `sun`, `peak`), and 4-point feature strip.
- **Idea Detail (`/ideas/<slug>/`)**: Large glow visual, duration/difficulty/budget summary, and `"Start a trip"` CTA pre-filling `/trips/new/?idea=<id>`.
- **My Trips (`/trips/`)**: Trip cards with status, dates, stacked 30px initials avatars, and `days_to_go`.
- **Trip Workspace (`/trips/<pk>/`)**: Title with single amber hand-drawn scribble, countdown focal point, avatar stack + join-code pill + RSVP dropdown, segmented tabs, Day dropdown, `"Add"` dropdown, Timeline / Split / Pack list panels.

## INT253 Syllabus Coverage

| Unit | Syllabus Topic | Implementation in WhereTo |
| :--- | :--- | :--- |
| **Unit I** | Project, app, `manage.py` | `whereto/` project package, `trips/` app, `manage.py`, `seed_demo` management command |
| **Unit II** | Views, URL params, `re_path`, error handlers | Function-based views in `trips/views.py`, `<int:pk>`, `<slug:slug>`, `re_path(r'^join/(?P<code>[A-Z0-9]{6})/$')`, `handler404` & `handler403` |
| **Unit III** | Templates, inheritance, `regroup`, DTL tags, debugging, tests | `base.html` inheritance, `{% regroup itinerary_items by day %}`, `{% widthratio %}`, custom template filters (`trips/templatetags/trip_extras.py`), `LOGGING` + `DEBUG.md`, `trips/tests.py` |
| **Unit IV** | GET/POST forms, CSRF, validation, POST-redirect-GET | `SearchForm` (GET), `TripForm`, `ItineraryItemForm`, `ExpenseForm`, `ChecklistItemForm` with `clean()` checks, `{% csrf_token %}`, PRG + `django.contrib.messages` |
| **Unit V** | Models, migrations, FKs, ORM, shell, admin, groups/permissions | `TripIdea`, `Trip`, `Member`, `ItineraryItem` (`OneToOneField` to `Expense`), `Expense`, `ChecklistItem`; `Q` queries, `Sum`, `admin.py`, `Catalogue editors` group |
| **Unit VI** | Sessions, cookies, users, login/logout, `login_required` | `request.session` (`last_trip_id`, `last_tab`, `last_day`), `set_cookie('last_category')`, `UserCreationForm` signup, `django.contrib.auth.urls`, `@login_required` |
