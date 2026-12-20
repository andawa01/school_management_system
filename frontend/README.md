# Frontend

React 19, TypeScript, Vite, Tailwind CSS v4 and shadcn/ui for the School Management System.

## Requirements

- Node.js 22
- The backend API running on `http://localhost:8000`, or Docker Compose from the repository root

## Setup

```bash
npm install
npm run dev
```

Vite proxies `/api` and `/health` to `http://localhost:8000` in development. To call the API directly, set `VITE_API_URL` (for example `http://localhost:8000/api/v1`). The Docker Compose service sets this value.

The API uses HttpOnly cookies. Every request sends cookies (`credentials: 'include'`), and unsafe requests add the `X-CSRF-Token` header from the `csrf_token` cookie.

## API types

Types in `src/api/schema.d.ts` are generated from the FastAPI OpenAPI schema. Do not edit that file by hand. With the backend running:

```bash
npm run generate:api
```

## Scripts

| Command                | What it does                                  |
| ---------------------- | --------------------------------------------- |
| `npm run dev`          | Start the development server                  |
| `npm run build`        | Typecheck and build for production            |
| `npm run typecheck`    | Run the TypeScript compiler                   |
| `npm run lint`         | Run ESLint                                    |
| `npm run test`         | Run Vitest tests once                         |
| `npm run test:watch`   | Run Vitest in watch mode                      |
| `npm run format`       | Format with Prettier                          |
| `npm run format:check` | Check formatting                              |
| `npm run generate:api` | Regenerate API types from the running backend |

## Structure

| Path                     | Contents                                                     |
| ------------------------ | ------------------------------------------------------------ |
| `src/api/`               | Typed API client, error handling and generated schema types  |
| `src/app/`               | Router and sidebar navigation definitions                    |
| `src/components/ui/`     | shadcn/ui primitives                                         |
| `src/components/layout/` | App layout, sidebar, top bar, breadcrumbs and auth layout    |
| `src/components/`        | Reusable form field, data table, page header and placeholder |
| `src/lib/`               | Utilities and the TanStack Query client                      |
| `src/routes/`            | Route-level pages                                            |
| `src/features/`          | Feature modules, added per frontend phase                    |
