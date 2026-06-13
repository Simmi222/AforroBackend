# Aforro - Backend Developer Assignment

This is a complete backend module demonstrating Django, REST API design, data modeling, query optimization, asynchronous processing, caching, and containerized development.

## 🚀 Setup & Run Instructions

### Prerequisites
- Docker and Docker Compose installed on your system.

### Running the Application

1. **Clone the repository**
   ```bash
   git clone https://github.com/Simmi222/AforroBackend.git
   cd AforroBackend
   ```

2. **Start the Docker containers**
   ```bash
   docker-compose up --build
   ```
   *This will start PostgreSQL, Redis, Django API, Celery Worker, and Celery Beat.*

3. **Seed the database with dummy data**
   Open a new terminal in the project directory and run:
   ```bash
   docker-compose exec api python manage.py seed_data
   ```

4. **Run the Automated Tests**
   ```bash
   docker-compose exec api python manage.py test tests --settings=config.settings_test
   ```

### Accessing the APIs
- **Products Search:** `http://localhost:8000/api/search/products/?q=keyword`
- **Autocomplete Suggestions:** `http://localhost:8000/api/search/suggest/?q=key`
- **Inventory for Store 1:** `http://localhost:8000/stores/1/inventory/`
- **Create Order:** `POST http://localhost:8000/orders/`
- **Store 1 Orders:** `http://localhost:8000/stores/1/orders/`

## 🧠 Approach & Architecture

### Data Modeling & Database Optimization
- Implemented robust data models using Django ORM with proper relationships (Foreign Keys) and `unique_together` constraints (e.g., `Store` and `Product` in `Inventory`).
- Used `select_for_update()` inside `transaction.atomic()` during order creation to handle high-concurrency race conditions and prevent negative inventory.
- Added database indexes (`db_index=True`) on frequently queried fields like `status` and `created_at` for faster read operations.

### Caching & Rate Limiting (Redis)
- **Caching:** The Inventory API (`/stores/<id>/inventory/`) and Products Search API are cached using Redis for 5 minutes. Cache is automatically invalidated upon order creation or stock modification.
- **Rate Limiting:** Implemented a custom sliding-window rate limiter for the Autocomplete API (`/api/search/suggest/`) restricting users to 20 requests per minute per IP to prevent abuse.

### Full-Text Search
- Integrated PostgreSQL's `SearchVector` and `SearchQuery` for efficient full-text searching across product titles and descriptions.
- Results are annotated with a relevance rank and ordered accordingly.
- The Autocomplete API uses a dual-query approach (`istartswith` followed by `icontains`) to prioritize prefix matches while ensuring fast response times.

### Asynchronous Processing (Celery + Redis)
- **Background Tasks:** Order confirmations are processed asynchronously via a Celery worker (`send_order_confirmation`) to ensure the main API thread remains unblocked and fast.
- **Scheduled Jobs (Cron):** A Celery Beat task runs periodically to aggregate and log inventory reports.

## 📝 Assumptions Made

1. **Authentication:** The assignment focused on core backend architecture, so user authentication (JWT/Session) was bypassed. Endpoints assume the consumer is authorized.
2. **Order Fulfillment:** It is assumed that an order is fulfilled entirely from a single store. Cross-store order fulfillment logic was intentionally omitted for simplicity.
3. **Database Selection:** PostgreSQL was chosen as the primary database due to its advanced concurrency controls (`select_for_update`) and powerful Full-Text Search capabilities required by the assignment.
4. **Seed Data:** Fake data generation is handled via the `faker` library, producing randomized stock quantities. Random stock generation may occasionally yield zero availability for certain products.
