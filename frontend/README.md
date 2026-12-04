# MATCHPOINT Frontend

Authentication starter for the MATCHPOINT API (React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, React Hook Form, and Zod). UI primitives follow the shadcn/ui component pattern.

## Run locally

```sh
npm install
cp .env.example .env.local
npm run dev
```

Set `VITE_API_BASE_URL` to the origin serving the .NET API. Leave it empty when the UI and API share an origin. Authentication requests use the backend's `/api/v1/auth` routes and snake_case response envelope. The auth page is `/auth`; successful sign-in/register opens the protected `/app` route. `npm run build` creates a production bundle.

## Run with Docker Compose

From the repository root, run `docker compose up --build`. The frontend is served at `http://localhost:${FRONTEND_PORT:-5173}` and proxies `/api/*` requests to the backend service. Configure the database and JWT environment variables using the root `.env.example` before starting the full stack.
