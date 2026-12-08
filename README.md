# WhereTo — Group Trip Workspace (INT253)

A plain Django 5.x + SQLite web application for planning group treks and trips: discover curated trip ideas with day-by-day itineraries, save favorites to a wishlist, create a trip workspace, invite friends by shareable link, track categorized expenses & stats, settle who owes whom, share a pack list, and follow the live trip activity feed.

## Features
- **Discover (`/`) & Idea Itineraries (`/ideas/<slug>/`)**: Browse 12 curated `TripIdea` cards with hand-drawn SVG doodles, filter via ORM `Q` search (`q`, `region`, `category`), remember the last category for 30 days in a cookie (`last_category`), paginate 9 per page, and preview read-only `IdeaStop` itineraries grouped by day (`{% regroup %}`). Starting a trip from an idea copies every `IdeaStop` into `ItineraryItem` via `bulk_create`.
- **Wishlist (`/saved/` & `/ideas/<slug>/save/`)**: Save or unsave ideas with a hand-drawn heart button (`saved_by` M2M) and safe `?next=` redirects.
- **My Trips (`/trips/`)**: Filter by `Upcoming` (default), `Ongoing`, `Past`, or `All` (`?show=`) computed from dates in the ORM, paginated 6 per page.
- **Trip Workspace (`/trips/<pk>/`)**:
  - **Invite Links**: Shareable `/join/<CODE>/` preview page for anyone; anonymous users redirect to login/signup with `?next=`. Organizers can reset or turn off the invite link (`invite_enabled`). Disabled/unknown codes return custom `404.html`.
  - **Timeline**: Day-by-day stops grouped with `{% regroup %}`, optional linked cost creating an `Expense` with matching category.
  - **Split**: ORM aggregation stats (`Sum`, `Count`, `annotate`, `values`) for total spent, remaining budget, category bars, per-member paid totals, and biggest expense; `ExpenseFilterForm` (category, member, sort); and greedy settle-up ledger excluding `rsvp="out"`.
  - **Pack list**: Shared gear with POST toggle and member assignment.
  - **Activity**: Latest 20 trip events rendered with `|timesince`.
- **Session Continuation**: Remembers `last_trip_id`, `last_tab`, and `last_day` in `request.session`.
- **Contact Page (`/contact/`)**: Public contact page showing `CONTACT_INFO` cards with clipboard copy pills, `ContactForm` with length validation and CSS-hidden honeypot, 30-second session throttle, and admin read/unread actions on `ContactMessage`.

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
All 9 models (`TripIdea`, `IdeaStop`, `Trip`, `Member`, `ItineraryItem`, `Expense`, `ChecklistItem`, `Activity`, `ContactMessage`) are registered in `/admin/`, with `IdeaStopInline` (`TabularInline`) inside `TripIdeaAdmin` and mark read/unread bulk actions on `ContactMessageAdmin`.

`seed_demo` creates the **`Catalogue editors`** group with **only** `trips | trip idea | Can change trip idea` (`change_tripidea`) so staff catalogue editors can update `TripIdea` entries without touching trips or expenses.

## INT253 Syllabus Coverage

| Unit | Syllabus Topic | Implementation in WhereTo |
| :--- | :--- | :--- |
| **Unit I** | Project, app, `manage.py` | `whereto/` project package, `trips/` app, `manage.py`, `seed_demo` management command |
| **Unit II** | Views, URL params, `re_path`, safe redirects, error handlers | Function-based views in `trips/views.py`, `<int:pk>`, `<slug:slug>`, `re_path(r'^join/(?P<code>[A-Z0-9]{6})/$')`, `url_has_allowed_host_and_scheme`, `handler404` & `handler403` |
| **Unit III** | Templates, inheritance, `regroup`, DTL tags/filters, debugging, tests | `base.html` inheritance, `{% regroup %}`, `\|timesince`, `\|intcomma`, `trips/templatetags/trip_extras.py`, `LOGGING` + `DEBUG.md`, `trips/tests.py` |
| **Unit IV** | GET/POST forms, CSRF, validation, POST-redirect-GET | `SearchForm` & `ExpenseFilterForm` (GET), `TripForm`, `ItineraryItemForm`, `ExpenseForm`, `ChecklistItemForm`, `ContactForm` (honeypot & length validation), `{% csrf_token %}`, PRG + `django.contrib.messages` |
| **Unit V** | Models, migrations, FK, M2M, O2O, ORM aggregation, inlines, groups | `TripIdea` (`saved_by` M2M), `IdeaStop` (`TabularInline`), `Trip`, `Member`, `ItineraryItem` (`OneToOneField` to `Expense`), `Expense`, `ChecklistItem`, `Activity`, `ContactMessage` (admin read/unread actions); `Q`, `Sum`, `Count`, `annotate`, `values`, `Catalogue editors` group |
| **Unit VI** | Sessions, cookies, users, login/logout, `login_required`, access control | `request.session` (`last_trip_id`, `last_tab`, `last_day`, `last_contact_ts` throttle), `set_cookie('last_category')`, `UserCreationForm` signup, `?next=` login redirects, `@login_required`, member-only 404 & organizer-only 403 |
