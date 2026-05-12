# Wingz ride API (Django REST Framework)

This repository implements the **Django REST API** portion of the **Wingz Software Engineer (Django + React Native)** assessment (`Wingz_Assessment_Guide_Professional.docx`). The graded objective in that guide is a **RESTful API** for ride information; this repository does not include a React Native client.

REST API for **User**, **Ride**, and **RideEvent** with Django REST Framework. Only users with `role = "admin"` may call the API (Token or session auth). The ride list is optimized for **two `SELECT` queries** for row data (plus **one** for the paginated `COUNT`).

## Guide requirements (traceability)

| Requirement | Implementation |
|---------------|----------------|
| DRF models: Ride, User, RideEvent | `rides/models.py` — table/column names aligned with the guide (`rides_ride`, `rides_user`, `rides_rideevent`, `id_ride`, `id_user`, `id_ride_event`, etc.). |
| Serializers + JSON | `rides/serializers.py` |
| ViewSets + CRUD | `rides/views.py`, `rides/urls.py` — `/api/users/`, `/api/rides/`, `/api/ride-events/` |
| Only `admin` role may use the API | `rides/permissions.IsAdminRole` (default in `config/settings.py`); token endpoint rejects non-admins (`AdminObtainAuthToken`). |
| Ride list: riders/drivers, events, pagination | Each ride includes `id_rider`, `id_driver`, nested `rider` and `driver`, and **`todays_ride_events`** (events in the **last 24 hours** only). Pagination: `?page=`, `?page_size=` (max 100). |
| Filters: status, rider email | `?status=`, `?rider_email=` (case-insensitive exact match on rider email) via `rides/filters.py`. |
| Sort: `pickup_time` and distance to a GPS point | `?ordering=pickup_time` / `-pickup_time`; `?ordering=distance` / `-distance` **requires** `?lat=` and `?lon=` — Haversine in **PostgreSQL** (`rides/geo.py`) so ordering and pagination stay in the database. |
| No full `RideEvent` history in list SQL | `Prefetch` + `to_attr=todays_ride_events_list` with `created_at__gte(now - 24h)`; serializer reads only that list. |
| Query budget for ride list | `select_related("rider", "driver")` + one batched prefetch for last-24-hour events → **2 row queries + 1 count** (see tests). |

## Features

- **CRUD** via DRF `ViewSet`s: `/api/users/`, `/api/rides/`, `/api/ride-events/`
- **Auth**: DRF Token; obtain token at `POST /api/auth/token/` with `email` + `password` (only `admin` role receives a token)
- **Ride list**:
  - **`todays_ride_events`**: `RideEvent` rows for that ride with `created_at` in the **last 24 hours** only (not the full event history). Each event includes **`id_ride`** for traceability.
  - **Pagination**: `?page=`, `?page_size=` (max 100)
  - **Filters**: `?status=`, `?rider_email=` (case-insensitive exact match on rider email)
  - **Sort**:
    - `?ordering=pickup_time` or `?ordering=-pickup_time` (indexed `pickup_time`)
    - `?ordering=distance` or `?ordering=-distance` **requires** `?lat=` and `?lon=` — uses **PostgreSQL** Haversine expression on `pickup_latitude` / `pickup_longitude` (efficient for large tables when combined with indexes on filter columns). Latitude/longitude are validated (-90…90 / -180…180).

## Quick start (SQLite, local)

SQLite is enough for development **except** distance ordering (that path requires PostgreSQL).

**Payload aliases:** Create rides with either `rider`/`driver` or **`id_rider`/`id_driver`** (User PK). Create ride events with `ride` or **`id_ride`** (Ride PK).

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux

pip install -r requirements.txt
copy .env.example .env          # optional
python manage.py migrate
python manage.py bootstrap_admin   # default admin@example.com / adminpass123
python manage.py runserver
```

Obtain a token:

```http
POST http://127.0.0.1:8000/api/auth/token/
Content-Type: application/json

{"email": "admin@example.com", "password": "adminpass123"}
```

Example ride list:

```http
GET http://127.0.0.1:8000/api/rides/?status=pickup&rider_email=rider@example.com&ordering=-pickup_time
Authorization: Token <your-token>
```

Distance sort (PostgreSQL only):

```http
GET http://127.0.0.1:8000/api/rides/?ordering=distance&lat=37.77&lon=-122.42
Authorization: Token <your-token>
```

## PostgreSQL (recommended for production / distance sort)

Set `DATABASE_URL` in `.env`:

```env
DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/wingz
```

Then:

```bash
python manage.py migrate
python manage.py bootstrap_admin
```

## Design, performance, and implementation challenges

### Query budget (ride list)

With pagination and the default `RideViewSet` queryset:

1. **`COUNT(*)`** on the filtered/sorted ride queryset (DRF pagination).
2. **One `SELECT`** for the page of rides with **`select_related("rider", "driver")`**.
3. **One `SELECT`** for **`Prefetch`** of events with  
   `RideEvent.objects.filter(created_at__gte=now-24h)` into `todays_ride_events_list`.

So **two queries for rows** + **one for count** (as required). We never load all `RideEvent` rows for a ride in SQL—only the last-24h subset.

### Sorting at scale

- **`pickup_time`**: order uses the indexed column; filters (`status`, `rider__email`) keep the scan selective.
- **`distance`**: PostgreSQL computes Haversine distance in SQL (`RawSQL` annotation) so ordering and pagination happen in the database. The guide notes that storing distance on `Ride` would be ideal in production; without schema changes, annotating per request is the practical approach (with PostgreSQL as the documented backend for this sort).

### Authentication

`rides.permissions.IsAdminRole` is the global default for DRF. Users authenticate as usual; only `role == "admin"` passes.

### Implementation challenges (notes for reviewers)

- **Distance on SQLite**: Haversine ordering is implemented only for PostgreSQL to keep SQL semantics and performance predictable; local SQLite runs use pickup-time ordering instead, and the API returns a **400** with a clear message if `ordering=distance` is used without PostgreSQL.
- **`todays_ride_events` vs. full history**: Exposing only a 24-hour window while keeping serializers intuitive is done with a **named prefetch `to_attr`** so the list view never touches the full `events` relation in ORM code paths used for the ride list.
- **Bonus SQL**: Trip duration is derived from **pickup** and **dropoff** `RideEvent` rows (`Status changed to pickup` / `Status changed to dropoff`) as described in the guide; we do not assume extra columns on `rides_ride`.

## Submission checklist (from the guide)

- Source in version control (e.g. GitHub).
- Meaningful commit history (maintained by the author).
- This README: setup instructions, design notes, and challenges (above).
- Bonus SQL for trips longer than one hour, by month and driver (below).

## Bonus SQL — trips longer than 1 hour, by month and driver

Assumption (from the guide): pickup and dropoff are recorded as `RideEvent` rows with descriptions **`Status changed to pickup`** and **`Status changed to dropoff`**.  
Per ride, we take the **earliest pickup** and **latest dropoff** timestamps. Duration is `dropoff - pickup`. We group by **calendar month of dropoff** and a **short driver label** (first name plus first initial of last name), matching the example shape (e.g. `Chris H`).

Table names match Django defaults: `rides_ride`, `rides_rideevent`, `rides_user`.

```sql
WITH per_ride AS (
    SELECT
        r.id_ride,
        r.id_driver,
        MIN(CASE
                WHEN e.description = 'Status changed to pickup'
                THEN e.created_at
            END) AS pickup_at,
        MAX(CASE
                WHEN e.description = 'Status changed to dropoff'
                THEN e.created_at
            END) AS dropoff_at
    FROM rides_ride AS r
    JOIN rides_rideevent AS e ON e.id_ride = r.id_ride
    GROUP BY r.id_ride, r.id_driver
    HAVING MIN(CASE
                   WHEN e.description = 'Status changed to pickup'
                   THEN e.created_at
               END) IS NOT NULL
       AND MAX(CASE
                   WHEN e.description = 'Status changed to dropoff'
                   THEN e.created_at
               END) IS NOT NULL
)
SELECT
    to_char(p.dropoff_at, 'YYYY-MM') AS month,
    trim(
        both ' '
        FROM coalesce(u.first_name, '')
            || ' '
            || left(coalesce(u.last_name, ''), 1)
    ) AS driver,
    COUNT(*) AS count_of_trips_over_1_hr
FROM per_ride AS p
JOIN rides_user AS u ON u.id_user = p.id_driver
WHERE p.dropoff_at > p.pickup_at
  AND p.dropoff_at - p.pickup_at > interval '1 hour'
GROUP BY 1, 2
ORDER BY 1, 2;
```

## Tests

```bash
python manage.py test rides.tests
```

Includes checks for the ride list **query count** (count + rides + prefetched events) and for **distance ordering** parameter validation.

## Admin site

`http://127.0.0.1:8000/admin/` — create a superuser with `createsuperuser` (you will be prompted for `email`, `password`, and **`role`**).
