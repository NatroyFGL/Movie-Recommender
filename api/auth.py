"""Logins with JWT tokens.

    POST /users          sign up (username + password, the password is stored as a bcrypt hash)
           |
    POST /auth/login     username + password  ->  token (a signed note: "user 7, valid for 60 minutes")
           |
    any protected request sends the header   Authorization: Bearer <token>
           |
           v
    current_user()   checks the signature and the expiry  -> the User, or 401
    admin_user()     also checks is_admin                 -> the User, or 403

What needs a login:
    rate a movie (only as yourself), explained picks, chat     -> any logged-in user
    add / edit / delete movies                                 -> admins (python -m scripts.make_admin NAME)

JWT_SECRET in .env signs the tokens. Without it, a random one is made at start-up,
so everyone has to log in again after every restart.
"""
import os
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlmodel import Session, select

from api.database import User, get_session

ALGORITHM = 'HS256'
TOKEN_MINUTES = 60
BCRYPT_ROUNDS = int(os.getenv('BCRYPT_ROUNDS', '12'))   #higher = slower to guess. tests use 4 to run fast
SECRET = os.getenv('JWT_SECRET') or secrets.token_urlsafe(32)
if not os.getenv('JWT_SECRET'):
    print('JWT_SECRET is not set: using a random one, so logins end when the server restarts')

router = APIRouter(prefix='/auth', tags=['auth'])

#tells FastAPI (and the Authorize button in /docs) where to get a token
token_from_header = OAuth2PasswordBearer(tokenUrl='/auth/login', auto_error=False)


def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt(BCRYPT_ROUNDS)).decode('utf-8')


def check_password(password, password_hash):
    if not password_hash:
        return False
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))


def create_token(user_id, minutes=TOKEN_MINUTES):
    expires = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({'sub': str(user_id), 'exp': expires}, SECRET, algorithm=ALGORITHM)


#the user id inside a token, or None if it was changed, signed with another secret or has expired
def user_id_from_token(token):
    try:
        return int(jwt.decode(token, SECRET, algorithms=[ALGORITHM])['sub'])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def not_logged_in(detail):
    return HTTPException(status_code=401, detail=detail, headers={'WWW-Authenticate': 'Bearer'})


def current_user(token: str | None = Depends(token_from_header), session: Session = Depends(get_session)):
    if token is None:
        raise not_logged_in('Log in first')
    user_id = user_id_from_token(token)
    user = session.get(User, user_id) if user_id is not None else None
    if user is None:
        raise not_logged_in('Your login is invalid or has expired. Log in again')
    return user


def admin_user(user: User = Depends(current_user)):
    if not user.is_admin:
        raise HTTPException(status_code=403, detail='Only admins can do this')
    return user


class Token(BaseModel):
    access_token: str
    token_type: str


#username + password (sent as a form, which is what the /docs Authorize button uses) -> token
@router.post('/login', response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.username == form.username)).first()
    if user is None or not check_password(form.password, user.password_hash):
        raise not_logged_in('Wrong username or password')
    return {'access_token': create_token(user.id), 'token_type': 'bearer'}
