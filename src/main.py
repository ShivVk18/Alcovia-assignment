from fastapi import FastAPI
from src.api.routes import router
from src.services.data_service import DataService

data_service = DataService()


app = FastAPI(
    title="My FastAPI Application",
    version="1.0.0"
)

app.state.data_service = data_service

app.include_router(router, prefix="/", tags=["API Endpoints"],)

@app.get("/")
def read_root():
    return {"message": "Welcome to the FastAPI application!"}


