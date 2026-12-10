# Dan's Car Lot

A small single-page app for managing a used car lot's inventory and finances, deployed as a single
Cloudflare Worker (serves the React SPA and the `/api/*` REST API from one origin).

## Tech stack

- **Frontend**: React 18 + TypeScript + Vite, React Router, TanStack Query, Tailwind CSS
- **Backend**: Cloudflare Worker (`worker/index.ts`) with a Durable Object (`CarStore`) holding all cars
- **Deployment**: Single Cloudflare Worker with a static assets binding
- **Not wired yet**: the D1 binding and `db/migrations` are a future storage option; the live API does not use them

## Pages

- `/dashboard` - stock count, inventory cost, asking value, aging, sales and profit trend, data-quality alerts
- `/` - inventory list
- `/add`, `/edit/:id`, `/cars/:id` - add, edit and view a car
- `/reports` - Profit & Loss and Balance Sheet by date range, printable
- `/financials` - per-vehicle statements with CSV export

## Local development

```bash
npm install
npm run dev           # Vite dev server for the frontend (http://localhost:5173)
npm run worker:dev    # Wrangler dev server for the Worker + API (http://localhost:8787)
```

## Build & deploy

```bash
npm run build   # tsc typecheck + vite build -> dist/
npm run deploy  # build, then wrangler deploy
```

Pushing to `main` also deploys through GitHub Actions (`.github/workflows/deploy.yml`), which needs the
`CLOUDFLARE_API_TOKEN` repository secret. Never commit credentials.

## API

All endpoints are same-origin under `/api`:

- `GET /api/cars` - list cars
- `GET /api/cars/:id` - get one car
- `POST /api/cars` - create a car (409 if the VIN already exists)
- `PUT /api/cars/:id` - update a car (409 if the VIN belongs to another car)
- `DELETE /api/cars/:id` - delete a car

VINs are stored uppercase. Dates must be `YYYY-MM-DD`. A car marked sold without a sold date gets today's date.

## Configuration

`wrangler.toml` defines the Worker name, the Durable Object binding, the static assets binding,
and the custom domain route. Update `zone_id` and the route pattern for your own Cloudflare zone
before deploying to a custom domain.
