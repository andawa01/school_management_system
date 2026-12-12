"""Application entry point.

Minimal for P0 so the development service starts.
The app factory, /health endpoint, /api/v1 router and CORS arrive in P1.
"""

from fastapi import FastAPI

app = FastAPI(title="School Management System")
