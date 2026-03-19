from fastapi import APIRouter
from app.interfaces.api.v1.endpoints import agent, classify, calculate, jurisdictions, transactions

router = APIRouter(prefix="/v1")
router.include_router(agent.router, tags=["agent"])
router.include_router(transactions.router, tags=["transactions"])
router.include_router(classify.router, tags=["classify"])
router.include_router(calculate.router, tags=["tax"])
router.include_router(jurisdictions.router, tags=["jurisdictions"])
