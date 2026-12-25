import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import health, sales

logging.basicConfig(level=logging.INFO)

settings = get_settings()

app = FastAPI(
    title="GetLeads",
    description="Sales prospecting with DeepSeek + Apify",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(sales.router)


@app.get("/")
def root():
    return {"app": "GetLeads", "docs": "/docs"}
