from fastapi import FastAPI


from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler
from app.limiter import limiter

from app.database.connection import Base, engine
from app.models import user, refresh_token, password_reset_token
from app.routers import users

app = FastAPI()

Base.metadata.create_all(bind=engine)


app.state.limiter = limiter
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)

@app.get("/")
def home():
    return {
        "message" : "Welcome to my FastAPI project"
    }

app.include_router(users.router)