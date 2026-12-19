from pydantic import BaseModel
from typing import Any,Literal 


class ToolRequest(BaseModel):
    caller_id:str
    role:Literal["teen","parent","coach"]
    args:dict[str,Any]
    
    
    
                 