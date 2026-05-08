# Wingz ride API (Django assessment)

REST API for **User**, **Ride**, and **RideEvent** with Django REST Framework. Only users with `role = "admin"` may call the API (Token or session auth). The ride list is optimized for **2 SQL queries** for data (plus **1** for the paginated `COUNT`).

**Requirements source:** The official `.docx` guide did not extract cleanly as plain text in this environment; behavior matches the Wingz **Python/Django Developer Test** brief (DRF models/serializers/viewsets, admin-only API, ride list filters/sorts/pagination, `todays_ride_events` within 24 hours without loading full event history, minimal queries, bonus SQL in this README).

## Features

- **CRUD** via DRF `ViewSet`s: `/api/users/`, `/api/rides/`, `/api/ride-events/`
- **Auth**: DRF Token; obtain token at `POST /api/auth/token/` with `email` + `password` (only `admin` role receives a token)
- **Ride list**:
  - Includes **`id_rider`** and **`id_driver`** (integer FKs) plus nested **`rider`** and **`driver`** user objects, and **`todays_ride_events`**: `RideEvent` rows for that ride with `created_at` in the **last 24 hours** only (not the full event history). Each event includes **`id_ride`** for traceability.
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

## Design / performance

### Query budget (ride list)

With pagination and the default `RideViewSet` queryset:

1. **`COUNT(*)`** on the filtered/sorted ride queryset (DRF pagination).
2. **One `SELECT`** for the page of rides with **`select_related("rider", "driver")`**.
3. **One `SELECT`** for **`Prefetch`** of events with  
   `RideEvent.objects.filter(created_at__gte=now-24h)` into `todays_ride_events_list`.

So **2 queries for rows** + **1 for count** (as required). We never load all `RideEvent` rows for a ride in SQL—only the last-24h subset.

### Sorting at scale

- **`pickup_time`**: order uses the indexed column; filters (`status`, `rider__email`) keep the scan selective.
- **`distance`**: PostgreSQL computes Haversine distance in SQL (`RawSQL` annotation) so ordering and pagination happen in the database. Because we cannot add a generated column in this exercise, a **materialized distance column** or **PostGIS** would be the next step in production.

### Authentication

`rides.permissions.IsAdminRole` is the global default for DRF. Users authenticate as usual; only `role == "admin"` passes.

## Bonus SQL — trips longer than 1 hour, by month and driver

Assumption: pickup and dropoff are recorded as `RideEvent` rows with descriptions **`Status changed to pickup`** and **`Status changed to dropoff`**.  
Per ride, we take the **earliest pickup** and **latest dropoff** timestamps. Duration is `dropoff - pickup`. We group by **calendar month of dropoff** and **driver name**.

Table names match Django defaults: `rides_ride`, `rides_rideevent`, `rides_user`. Driver name is `first_name || ' ' || last_name` (trimmed).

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

Includes a check that the ride list uses **three `SELECT`s total** (count + rides + prefetched events), not N+1.

## Admin site

`http://127.0.0.1:8000/admin/` — create a superuser with `createsuperuser` (you will be prompted for `email`, `password`, and **`role`**).
