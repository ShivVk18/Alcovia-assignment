
from fastapi import APIRouter

router = APIRouter()

@router.get("/tools")
def get_tools():
    return {"tools": []}

@router.post("/tools/{tool_name}")
def call_tool():
    return {"message":"Tool called successfully!"}

@router.post("/reset")
def reset_tools():
    return {"message":"Tools reset successfully!"}



