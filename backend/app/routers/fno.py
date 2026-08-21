from fastapi import APIRouter, Depends

from .. import models, stock_data, auth

router = APIRouter(prefix="/api/fno", tags=["fno"])


@router.get("/indices")
def indices(user: models.User = Depends(auth.get_current_user)):
    return {"indices": [stock_data.get_quote(s) for s in stock_data.FNO_INDEX_UNIVERSE]}


@router.get("/chain/{symbol}")
def chain(symbol: str, user: models.User = Depends(auth.get_current_user)):
    return stock_data.get_fno_chain(symbol.upper())
