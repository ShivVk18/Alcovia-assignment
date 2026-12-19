from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from src.api.routes import router
from src.services.data_service import DataService
from src.services.authorization_service import AuthorizationService
from src.services.action_service import ActionService
from src.utils.responses import error_response
data_service = DataService()


app = FastAPI(
    title="My FastAPI Application",
    version="1.0.0"
)

authorization_service = AuthorizationService(data_service)



app.state.data_service = data_service
app.state.authorization_service = authorization_service
app.state.action_service = ActionService(data_service)

app.include_router(router,  tags=["API Endpoints"],)

@app.exception_handler(RequestValidationError)
def handle_invalid_request(request, exc):
    # Keep malformed bodies in the same envelope (and HTTP 200) as other tool errors
    fields = ", ".join(str(e["loc"][-1]) for e in exc.errors())
    return JSONResponse(error_response("invalid_request", f"Invalid request body: {fields}"))


@app.get("/")
def read_root():
    return {"message": "Welcome to the FastAPI application!"}


