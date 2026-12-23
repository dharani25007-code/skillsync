from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from database import get_db
from models import User, JobSeekerProfile, RecruiterProfile
from schemas import UserRegister, UserLogin, TokenResponse
from jose import jwt, JWTError
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
import bcrypt
import os

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_BASE_DIR, ".env"))

router = APIRouter(prefix="/auth", tags=["Authentication"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

SECRET_KEY = os.getenv("SECRET_KEY") or "skillsync-super-secret-key-2026"
ALGORITHM = os.getenv("ALGORITHM") or "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES") or "10080")


def get_current_user(token: str = Depends(oauth2_scheme)) -> int:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        if sub is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return int(sub)
    except (JWTError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token. Please login again.")


def hash_password(password: str) -> str:
    pwd_bytes = password.encode("utf-8")
    if len(pwd_bytes) > 72:
        raise HTTPException(status_code=400, detail="Password must be 72 bytes or fewer")
    return bcrypt.hashpw(pwd_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        pwd_bytes = plain.encode("utf-8")
        if len(pwd_bytes) > 72:
            return False
        return bcrypt.checkpw(pwd_bytes, hashed.encode("utf-8"))
    except Exception:
        return False


def create_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


@router.post("/register", response_model=TokenResponse)
def register(user: UserRegister, db: Session = Depends(get_db)):
    email = user.email.strip().lower()
    name = user.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Full name is required")
    if len(user.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")

        hashed = hash_password(user.password)
        new_user = User(name=name, email=email, password=hashed, role=user.role.value)
        db.add(new_user)
        db.flush()

        # Auto-initialize empty profiles in the same transaction
        if new_user.role == "jobseeker":
            profile = JobSeekerProfile(
                user_id=new_user.id,
                skills=[],
                experience=[],
                education=[],
                certifications=[],
                languages=[],
                projects=[],
            )
            db.add(profile)
        elif new_user.role == "recruiter":
            profile = RecruiterProfile(user_id=new_user.id)
            db.add(profile)

        db.commit()
        db.refresh(new_user)
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email already registered")
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=503, detail="Database is temporarily unavailable. Please try again.")

    token = create_token({"sub": str(new_user.id), "role": new_user.role})
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        role=new_user.role,
        name=new_user.name,
        user_id=new_user.id,
    )


@router.post("/login", response_model=TokenResponse)
def login(user: UserLogin, db: Session = Depends(get_db)):
    email = user.email.strip().lower()
    try:
        db_user = db.query(User).filter(User.email == email).first()
        if not db_user and email != user.email.strip():
            db_user = db.query(User).filter(User.email == user.email.strip()).first()
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database is temporarily unavailable. Please try again.")

    if not db_user or not verify_password(user.password, db_user.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_token({"sub": str(db_user.id), "role": db_user.role})
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        role=db_user.role,
        name=db_user.name,
        user_id=db_user.id,
    )


@router.get("/me")
def get_me(user_id: int = Depends(get_current_user)):
    return {"message": "Auth working", "user_id": user_id}