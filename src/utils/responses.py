def error_response(code: str, message: str):
    return {"ok": False, "error": {"code": code, "message": message}}
