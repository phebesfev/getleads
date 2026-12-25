from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.config import get_settings
from app.models.schemas import SalesRun, SalesRunCreate
from app.services.sales import execute_sales_run
from app.services.store import store

router = APIRouter(prefix="/api/sales", tags=["sales"])


@router.post("/runs", response_model=SalesRun)
def create_run(body: SalesRunCreate, background_tasks: BackgroundTasks) -> SalesRun:
    run = store.create(icp=body.icp, name=body.name)
    background_tasks.add_task(execute_sales_run, run.id, get_settings())
    return run


@router.get("/runs", response_model=list[SalesRun])
def list_runs() -> list[SalesRun]:
    return store.list()


@router.get("/runs/{run_id}", response_model=SalesRun)
def get_run(run_id: str) -> SalesRun:
    run = store.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run
