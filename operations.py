from sqlalchemy import func

from sqlmodel import Session, select, update
from sqlmodel.ext.asyncio.session import AsyncSession
from datetime import datetime
from typing import Dict, Any
from models import UserSQL, PhotographerSQL, PhotoSQL
from terms import *
import random

#----------------------------------------------------------- USERS OPERATIONS
async def create_user(session: Session, user: UserSQL):
    db_user = UserSQL.model_validate(user, from_attributes=True)
    db_user.created_at = datetime.now()
    session.add(db_user)
    await session.commit()
    await session.refresh(db_user)
    return db_user

async def get_users(session: Session, offset:int, limit:int):
    result = await session.execute(select(UserSQL).offset(offset).limit(limit))
    return result.scalars().all()

async def count_users(session: Session) -> int:
    result = await session.execute(select(func.count()).select_from(UserSQL))
    return result.scalar_one()

async def get_user_by_id(session: Session, user_id: int):
    result = await session.execute(select(UserSQL).where(UserSQL.id == user_id))
    return result.scalar_one_or_none()

#update photographer
async def update_user(session:Session, user_id:int, user_update:Dict[str, Any]):
    user = await session.get(UserSQL, user_id)
    if user is None:
        return None

    user_data = user.dict()
    for key, value in user_update.items():
        if value is not None:
            user_data[key]=value

    user_data["updated_at"] = datetime.now()

    for key, value in user_data.items():
        setattr(user, key, value)

    session.add(user)
    await session.commit()
    await session.refresh(user)

    return user


async def filter_user(
        session:Session,
        user_genre:Genre,
        user_nationality:Nationality,
        user_email:str,
        user_estado:bool
):

    query = select(UserSQL)

    if user_genre:
        query = query.where(UserSQL.genre == user_genre)

    if user_nationality:
        query = query.where(UserSQL.nationality == user_nationality)

    if user_email:
        query = query.where(UserSQL.email == user_email)

    if user_estado is not None:
        query = query.where(UserSQL.estado == user_estado)

    query = query.where(UserSQL.is_deleted == False)

    results = await session.execute(query)
    users = results.scalars().all()
    return users

youtube_channels = [
    {"name": "Peter McKinnon", "url": "https://www.youtube.com/user/petermckinnon24", "ratio": 5},
    {"name": "Mango Street", "url": "https://www.youtube.com/c/MangoStreetLab", "ratio": 3},
    {"name": "The Art of Photography", "url": "https://www.youtube.com/user/theartofphotography", "ratio": 4},
    {"name": "Jessica Kobeissi", "url": "https://www.youtube.com/c/JessicaKobeissi", "ratio": 2},
    {"name": "Photography Pro", "url": "https://www.youtube.com/c/PhotographyPro", "ratio": 1},
    {"name": "Panto", "url": "https://www.youtube.com/@Pantounno", "ratio": 1},
    {"name": "Hanns", "url": "https://www.youtube.com/@HannsSchmelzer", "ratio": 1},
]

def weighted_choice(items):
    opciones = []
    for item in items:
        opciones.extend([item] * item["ratio"])
    return random.choice(opciones)

def get_random_youtube_channel():
    return weighted_choice(youtube_channels)
#------------------------------------------------------------------ PHOTOGRAPHERS OPERATIONS

#Creation of one photographer in DB
async def create_photographer(session: Session, photographer:PhotographerSQL):
    db_photographer = PhotographerSQL.model_validate(photographer, from_attributes=True)
    db_photographer.created_at = datetime.now()

    session.add(db_photographer)
    await session.commit()
    await session.refresh(db_photographer)

    return db_photographer

#Get photographer by the id
async def get_photographer(session:Session, photographer_id:int):
    query = select(PhotographerSQL).where(
        PhotographerSQL.id == photographer_id,
        PhotographerSQL.is_deleted == False
    )

    result = await session.execute(query)
    return result.scalar_one_or_none()


#Get all photographers of the list
async def count_photographers(session: Session) -> int:
    photographers = select(func.count()).select_from(PhotographerSQL).where(PhotographerSQL.is_deleted == False)
    result = await session.scalar(photographers)
    return result


async def get_photographers_paginated(session: Session, offset: int, limit: int):
    query = (select(PhotographerSQL)
             .where(PhotographerSQL.is_deleted == False)
             .offset(offset)
             .limit(limit))
    result = await session.execute(query)
    return result.scalars().all()

#update photographer
async def update_photographer(session:Session, photographer_id:int, photographer_update:Dict[str, Any]):
    photographer = await session.get(PhotographerSQL, photographer_id)
    if photographer is None:
        return None

    photographer_data = photographer.dict()
    for key, value in photographer_update.items():
        if value is not None:
            photographer_data[key]=value

    photographer_data["updated_at"] = datetime.now()

    for key, value in photographer_data.items():
        setattr(photographer, key, value)

    session.add(photographer)
    await session.commit()
    await session.refresh(photographer)

    return photographer

#Modify photographer status.
"""async def mark_photographer_inactive(session:Session, photographer_id:int):
    return await update_photographer(session, photographer_id, {"is_alive":False})"""

async def filter_photographer(
        session:Session,
        photographer_genre:Genre,
        photographer_nationality:Nationality,
        photographer_style:PhotographicStyle,
        is_alive:bool
):

    query = select(PhotographerSQL)

    if photographer_genre:
        query = query.where(PhotographerSQL.genre == photographer_genre)

    if photographer_nationality:
        query = query.where(PhotographerSQL.nationality == photographer_nationality)

    if photographer_style:
        query = query.where(PhotographerSQL.photographic_style_name == photographer_style)

    if is_alive is not None:
        query = query.where(PhotographerSQL.is_alive == is_alive)

    query = query.where(PhotographerSQL.is_deleted == False)

    results = await session.execute(query)
    photographers = results.scalars().all()
    return photographers


#------------------------------------------------------------------ PHOTOS OPERATIONS

#Creation of one photo in DB
async def create_photo(session: Session, photo:PhotoSQL):
    db_photo = PhotoSQL.model_validate(photo, from_attributes=True)
    db_photo.created_at = datetime.now()

    session.add(db_photo)
    await session.commit()
    await session.refresh(db_photo)

    return db_photo

#Get photo by the id
async def get_photo(session:Session, photo_id:int):
    query = select(PhotoSQL).where(
        PhotoSQL.id == photo_id,
        PhotoSQL.is_deleted == False
    )

    result = await session.execute(query)
    return result.scalar_one_or_none()


#update photo
async def update_photo(session:Session, photo_id:int, photo_update:Dict[str, Any]):
    photo = await session.get(PhotoSQL, photo_id)
    if photo is None:
        return None

    photo_data = photo.dict()
    for key, value in photo_update.items():
        if value is not None:
            photo_data[key]=value

    photo_data["updated_at"] = datetime.now()

    for key, value in photo_data.items():
        setattr(photo, key, value)

    session.add(photo)
    await session.commit()
    await session.refresh(photo)

    return photo


async def filter_photographer_photo(session:Session, select_category:PhotographicStyle):
    query = (select(PhotoSQL).where(PhotoSQL.category == select_category, PhotoSQL.is_deleted == False))
    result = await session.execute(query)
    photo_category = result.scalars().all()
    return photo_category

#Get all photos of the list
async def count_photos(session: Session) -> int:
    result = await session.execute(select(func.count()).select_from(PhotoSQL))
    return result.scalar_one()


async def get_photos_paginated(session: Session, offset: int, limit: int):
    query = (select(PhotoSQL)
             .where(PhotoSQL.is_deleted == False)
             .offset(offset)
             .limit(limit))
    result = await session.execute(query)
    return result.scalars().all()