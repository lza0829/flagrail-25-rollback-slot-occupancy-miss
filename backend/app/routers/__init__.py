from fastapi import APIRouter

from app.routers.核心 import 路由 as 核心路由
from app.routers.回滚槽 import 路由 as 槽路由
from app.routers.回滚槽 import 根路由 as 槽根路由


api = APIRouter()
api.include_router(核心路由)   
api.include_router(槽路由)     
api.include_router(槽根路由)   
