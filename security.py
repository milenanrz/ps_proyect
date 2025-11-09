from itsdangerous import URLSafeSerializer
from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from passlib.context import CryptContext

serializer = URLSafeSerializer("SECRET_KEY")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def set_session(response, data: dict):
    session_data = serializer.dumps(data)
    response.set_cookie(key="session", value=session_data, httponly=True)

def get_session_data(request: Request):
    cookie = request.cookies.get("session")
    if not cookie:
        return None
    try:
        return serializer.loads(cookie)
    except Exception:
        return None

def clear_session(response: Response):
    response.delete_cookie("session")

class AddUserMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request.state.user = get_session_data(request)
        response = await call_next(request)
        return response

app = FastAPI()

# 👇 Agrega el middleware
app.add_middleware(AddUserMiddleware)