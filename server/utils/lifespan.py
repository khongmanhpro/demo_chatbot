from contextlib import asynccontextmanager

from fastapi import FastAPI

from server.services import tasker

# TODO:[Đã hoàn thành]Sử dụng lifespan để quản lý vòng đời thống nhất


@asynccontextmanager
async def lifespan(app: FastAPI):
    await tasker.start()
    """FastAPI lifespan event manager"""
    yield
    await tasker.shutdown()
