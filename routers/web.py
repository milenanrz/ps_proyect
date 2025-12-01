from email.policy import default
from enum import verify
from typing import Optional

from fastapi import APIRouter, Request, Query, Depends, Form, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, FileResponse
from fastapi.templating import Jinja2Templates

from sqlmodel import Session, select
from sqlalchemy import cast, String, or_

from models import UserSQL, PhotographerSQL, PhotoSQL
from db_connection import get_session
from dbimg_connection import upload_img_supabase
import operations as crud
from security import *
from terms import *
from datetime import datetime, timedelta

router = APIRouter()
templates = Jinja2Templates(directory="templates")

max_intentos = 3
tiempo_bloqueo = 15
default_photo = "/images/default_photo.jpeg"

@router.get("/", response_class=HTMLResponse)
async def home(request:Request, session: Session = Depends(get_session)):
    logout = request.query_params.get("logout")
    print("logout =", logout)
    message = "Sesión cerrada exitosamente." if logout == "1" else None

    photographers_query = (select(PhotographerSQL)
                     .where(PhotographerSQL.is_deleted == False)
                     .order_by(PhotographerSQL.id)
                     .limit(4))
    photographers = (await session.scalars(photographers_query)).all()

    photos_query = (select(PhotoSQL)
                    .where(PhotoSQL.is_deleted == False)
                    .order_by(PhotoSQL.id)
                    .limit(4))
    photos = (await session.scalars(photos_query)).all()

    return templates.TemplateResponse("home.html", {"request": request,
                                                    "message": message,
                                                    "photographers": photographers,
                                                    "photos": photos})


@router.get("/search", response_class=HTMLResponse)
async def search(request: Request, query: str = "", session: Session = Depends(get_session)):
    # Si no hay texto, muestra resultados vacíos
    if not query:
        return templates.TemplateResponse("search.html", {"request": request, "photos": [], "photographers": [], "query": query})

    # Buscar en la base de datos (por nombre o descripción, por ejemplo)
    stmt = select(PhotoSQL).where(
        or_(
        PhotoSQL.title.ilike(f"%{query}%"),
        cast(PhotoSQL.category, String).ilike(f"%{query}%"),
        PhotoSQL.photographer_name.ilike(f"%{query}%")
    ))
    photos = (await session.scalars(stmt)).all()

    # Si también quieres buscar fotógrafos:
    stmt_fotografos = select(PhotographerSQL).where(
        or_(
        PhotographerSQL.name.ilike(f"%{query}%"),
        cast(PhotographerSQL.genre, String).ilike(f"%{query}%"),
        cast(PhotographerSQL.nationality, String).ilike(f"%{query}%"),
        cast(PhotographerSQL.photographic_style_name, String).ilike(f"%{query}%")
    ))
    photographers = (await session.scalars(stmt_fotografos)).all()

    return templates.TemplateResponse(
        "search.html",
        {
            "request": request,
            "query": query,
            "photos": photos,
            "photographers": photographers
        }
    )


@router.get("/suggestions")
async def suggestions(query: str = "", session: Session = Depends(get_session)):
    if not query:
        return JSONResponse([])

    # Buscar coincidencias de fotos
    stmt_photos = select(PhotoSQL.title).where(
        or_(
            PhotoSQL.title.ilike(f"%{query}%"),
            cast(PhotoSQL.category, String).ilike(f"%{query}%"),
            PhotoSQL.photographer_name.ilike(f"%{query}%")
        )
    ).limit(5)
    photos = (await session.scalars(stmt_photos)).all()

    # Buscar coincidencias de fotógrafos
    stmt_photographers = select(PhotographerSQL.name).where(
        or_(
            PhotographerSQL.name.ilike(f"%{query}%"),
            cast(PhotographerSQL.genre, String).ilike(f"%{query}%"),
            cast(PhotographerSQL.nationality, String).ilike(f"%{query}%"),
            cast(PhotographerSQL.photographic_style_name, String).ilike(f"%{query}%")
        )
    ).limit(5)
    photographers = (await session.scalars(stmt_photographers)).all()

    # Combinar y eliminar duplicados
    suggestions = list(set(photos + photographers))
    return JSONResponse(suggestions)

#----------------------------------------------------------------- USERS AND ADMIN ENDPOINTS

@router.get("/inicio", response_class=HTMLResponse)
async def inicio(request:Request, session: Session = Depends(get_session)):
    session_data = get_session_data(request)
    if not session_data:
        return RedirectResponse("/web/login", status_code=303)

    photographers_query = (select(PhotographerSQL).where(PhotographerSQL.is_deleted == False))
    photographers = (await session.scalars(photographers_query)).all()

    photos_query = (select(PhotoSQL).where(PhotoSQL.is_deleted == False))
    photos = (await session.scalars(photos_query)).all()

    return templates.TemplateResponse("user_operations/inicio.html", {"request": request,
                                                                      "name": session_data.get("name"),
                                                                      "photographers": photographers,
                                                                      "photos": photos})

@router.get("/registro", response_class=HTMLResponse)
async def registro(request:Request):
    return templates.TemplateResponse("autentication/registro.html",
                                      {"request": request,
                                       "genres":[genre.value for genre in Genre],
                                       "nationalities":[nationality.value for nationality in Nationality]})

@router.post("/registro", response_class=HTMLResponse)
async def registro_process(
        request:Request,
        name:str = Form(...),
        genre:Optional[Genre] = Form(None),
        nationality:Optional[Nationality] = Form(None),
        email:Optional[str] = Form(None),
        password:Optional[str] = Form(None),
        session:Session = Depends(get_session)
):
    existing_email = await session.scalar(select(UserSQL).where(UserSQL.email == email))
    existing_username = await session.scalar(select(UserSQL).where(UserSQL.name == name))

    if existing_email or existing_username:
        return templates.TemplateResponse(
            "autentication/registro.html",
            {"request": request,
             "error": "Email o username ya existente",
             "genres": [genre.value for genre in Genre],
             "nationalities": [nationality.value for nationality in Nationality]}
        )

    user_data = UserSQL(
        name=name,
        genre=genre,
        nationality=nationality,
        email=email,
        password=password
    )

    user = await crud.create_user(session, user_data)
    session.add(user)

    response = RedirectResponse("/web/login?success=1", status_code=303)
    return response

@router.get("/login", response_class=HTMLResponse)
async def login(request:Request):
    success = request.query_params.get("success")
    message = "Registro exitoso. Ahora puedes iniciar sesión." if success else None
    return templates.TemplateResponse(
        "autentication/login.html",
        {"request": request, "message": message}
    )

@router.post("/login", response_class=HTMLResponse)
async def login_process(
        request:Request,
        email:Optional[str] = Form(None),
        password:Optional[str] = Form(None),
        session:Session = Depends(get_session)
):


    user = await session.scalar(select(UserSQL).where(UserSQL.email == email))


    # Validar campos vacíos
    if not email or not password:
        return templates.TemplateResponse(
            "autentication/login.html",
            {
                "request": request,
                "error": "Por favor ingresa correo y contraseña",
            }
        )

    if not user:
        return templates.TemplateResponse(
            "autentication/login.html",
            {
                "request": request,
                "error": "Usuario no encontrado. Verifica el correo o regístrate, por favor",
            }
        )

    #revisa si la cuenta está bloqueada
    if user.bloqueo and datetime.now() < user.bloqueo:
        remaining = int((user.bloqueo - datetime.now()).total_seconds() // 60)
        return templates.TemplateResponse("autentication/login.html",
                                          {"request": request,
                                           "error": f"Intenta nuevamente en {remaining} minutos"})

    # Validar usuario y contraseña
    if not user or user.password != password:
        user.intentos += 1
        if user.intentos >= max_intentos:
            user.bloqueo = datetime.now() + timedelta(minutes=tiempo_bloqueo)
            user.intentos = 0
            await session.commit()
            return templates.TemplateResponse(
                "autentication/login.html",
                {
                    "request": request,
                    "error": "Demasiados intentos fallidos. Tu cuenta ha sido bloqueada por 15 minutos."
                }
            )
        await session.commit()
        return templates.TemplateResponse(
            "autentication/login.html",
            {
                "request": request,
                "error": f"Contraseña incorrecta. Intento {user.intentos} de {max_intentos}."
            }
        )

    user.intentos = 0
    user.bloqueo = None
    await session.commit()

    if email.endswith("@capacitation.com"):
        response = RedirectResponse("/web/admin_dashboard", status_code=303)
    else:
        response = RedirectResponse("/web/inicio", status_code=303)

    set_session(response, {"email": user.email, "name": user.name})
    return response

@router.get("/change_password", response_class=HTMLResponse)
async def change_password(request:Request):
    return templates.TemplateResponse("user_operations/change_password.html",
                                      {"request": request})

@router.post("/change_password", response_class=HTMLResponse)
async def change_password_process(
        request:Request,
        email: str = Form(...),
        new_password: str = Form(...),
        confirm_password: str = Form(...),
        session:Session = Depends(get_session),
):
    result = await session.execute(select(UserSQL).where(UserSQL.email == email))
    user = result.scalar_one_or_none()

    if not user:
        message = "El correo no está registrado"
        return templates.TemplateResponse("user_operations/change_password.html",
                                          {"request": request,
                                           "message": message})


    if new_password != confirm_password:
        message = "Las contraseñas no coinciden."
        return templates.TemplateResponse("user_operations/change_password.html",
                                          {"request": request,
                                           "message": message})

    if user.password == new_password:
        message = "La nueva contraseña no puede ser igual a la anterior"
        return templates.TemplateResponse("user_operations/change_password.html",
                                          {"request": request,
                                           "message": message})

    user.password = new_password
    await session.commit()

    response = templates.TemplateResponse("autentication/login.html",
                                      {"request": request,
                                       "message": "Constraseña actualizada correctamente!"})

    clear_session(response)
    return response


@router.get("/admin_dashboard", response_class=HTMLResponse)
async def admin_dashboard(request:Request):
    session_data = get_session_data(request)
    if not session_data:
        return RedirectResponse("/web/login", status_code=303)
    return templates.TemplateResponse("admin_operations/admin_dashboard.html", {"request": request, "name": session_data.get("name")})


@router.get("/all_users", response_class=HTMLResponse)
async def users_list(
        request: Request,
        page: int = Query(1, ge=1),
        per_page: int = Query(10, ge=1),
        session: Session = Depends(get_session)
):
    total = await crud.count_users(session)
    offset = (page - 1) * per_page
    users = await crud.get_users(session, offset, limit=per_page)
    total_pages = (total + per_page - 1) // per_page
    return templates.TemplateResponse("admin_operations/users_list.html",
                                      {"request": request,
                                       "users": users,
                                       "page": page,
                                       "total_pages": total_pages})

@router.get("/update_user/{user_id}", response_class=HTMLResponse)
async def modify_user(request: Request, user_id: int, session: Session = Depends(get_session)):
    user = await session.get(UserSQL, user_id)

    if not user:
        raise  HTTPException(status_code=404, detail="Usuario no encontrado")

    return templates.TemplateResponse("admin_operations/update.html",
                                      {"request": request,
                                       "user": user,
                                       "genres": [genre.value for genre in Genre],
                                       "nationalities": [nationality.value for nationality in Nationality]})

@router.post("/update_user/{user_id}", response_class=HTMLResponse)
async def modify_user_process(
        request: Request,
        user_id: int,
        name: str = Form(...),
        genre: Optional[Genre] = Form(None),
        nationality: Optional[Nationality] = Form(None),
        description: Optional[str] = Form(None),
        user_image:Optional[UploadFile] = File(None),
        session: Session = Depends(get_session)
):

    user = await session.get(UserSQL, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")


    if user_image and user_image.filename:
        image_url = await upload_img_supabase(user_image, subfolder="users")
        user.user_image_path = image_url

    user_data = UserSQL(
        name=name,
        genre=genre,
        nationality=nationality,
        description=description
    )

    user = await crud.update_user(session, user_id, user_data.dict(exclude_unset=True))
    session.add(user)
    return RedirectResponse("/web/all_users", status_code=303)

@router.post("/inactive_user", response_class=HTMLResponse)
async def inactive_user(
        request: Request,
        user_id: Optional[int] = Form(...),
        session: Session = Depends(get_session)
):
    await crud.update_user(session, user_id, {"estado": False})
    return RedirectResponse("/web/all_users", status_code=303)

@router.post("/delete_user", response_class=HTMLResponse)
async def remove_user(
        request: Request,
        user_id: Optional[int] = Form(...),
        session: Session = Depends(get_session)
):
    await crud.update_user(session, user_id, {"is_deleted": True})
    return RedirectResponse("/web/all_users", status_code=303)


@router.get("/search_user", response_class=HTMLResponse)
async def get_search(request: Request):
    return templates.TemplateResponse("admin_operations/search.html",
                                      {"request": request,
                                       "genres":[genre.value for genre in Genre],
                                       "nationalities": [nationality.value for nationality in Nationality]})

@router.post("/search_user", response_class=HTMLResponse)
async def get_search_process(
        request: Request,
        user_genre: Optional[str] = Form(None),
        user_nationality: Optional[str] = Form(None),
        user_email: Optional[str] = Form(None),
        user_estado: Optional[str] = Form(None),
        session: Session = Depends(get_session)
):

    if not user_genre and not user_nationality and not user_email and not user_estado:
        return RedirectResponse("/web/all_users", status_code=303)


    genre_enum = Genre(user_genre) if user_genre else None
    nationality_enum = Nationality(user_nationality) if user_nationality else None

    if user_estado == "true":
        estado_bool = True
    elif user_estado == "false":
        estado_bool = False
    else:
        estado_bool = None

    user = await crud.filter_user(session, genre_enum, nationality_enum, user_email, estado_bool)
    return templates.TemplateResponse("admin_operations/search.html",
                                      {"request": request,
                                       "user": user,
                                       "genres":[genre.value for genre in Genre],
                                       "nationalities":[nationality.value for nationality in Nationality]})

@router.get("/logout", response_class=HTMLResponse)
async def logout():
    response = RedirectResponse("/web/?logout=1", status_code=303)
    clear_session(response)
    return response

#all photographers
@router.get("/photographers_list", response_class=HTMLResponse)
async def photographers_list(
        request: Request,
        page: int = Query(1, ge=1),
        per_page: int = Query(10, ge=1),
        session: Session = Depends(get_session)
):

    total = await crud.count_photographers(session)
    offset = (page - 1) * per_page
    photographers = await crud.get_photographers_paginated(session, offset, limit = per_page)
    total_pages = (total + per_page - 1) // per_page
    return templates.TemplateResponse("user_operations/photographers_list.html",
                                      {"request": request,
                                       "photographers": photographers,
                                       "page": page,
                                       "total_pages": total_pages,
                                       })

#all photos
@router.get("/photos_list", response_class=HTMLResponse)
async def photos_list(
        request: Request,
        page: int = Query(1, ge=1),
        per_page: int = Query(10, ge=1),
        session: Session = Depends(get_session)
):
    total = await crud.count_photos(session)
    offset = (page - 1) * per_page
    photos = await crud.get_photos_paginated(session, offset, limit=per_page)
    total_pages = (total + per_page - 1) // per_page
    return templates.TemplateResponse("user_operations/photos_list.html",
                                      {"request": request,
                                       "photos": photos,
                                       "page": page,
                                       "total_pages": total_pages})


@router.get("/photographers_filter", response_class=HTMLResponse)
async def get_search(request: Request):
    return templates.TemplateResponse("user_operations/photographers_filter.html",
                                      {"request": request,
                                       "genres":[genre.value for genre in Genre],
                                       "nationalities": [nationality.value for nationality in Nationality],
                                       "photographic_styles_name":[photographic_style_name.value for photographic_style_name in PhotographicStyle]})

@router.post("/photographers_filter", response_class=HTMLResponse)
async def get_search_process(
        request: Request,
        photographer_genre: Optional[str] = Form(None),
        photographer_nationality: Optional[str] = Form(None),
        photographer_style: Optional[str] = Form(None),
        is_alive: Optional[str] = Form(None),
        session: Session = Depends(get_session)
):

    if not photographer_genre and not photographer_nationality and not photographer_style and not is_alive:
        return RedirectResponse("/web/photographers_list", status_code=303)


    genre_enum = Genre(photographer_genre) if photographer_genre else None
    nationality_enum = Nationality(photographer_nationality) if photographer_nationality else None
    style_enum = PhotographicStyle(photographer_style) if photographer_style else None

    if is_alive == "true":
        is_alive_bool = True
    elif is_alive == "false":
        is_alive_bool = False
    else:
        is_alive_bool = None

    photographer = await crud.filter_photographer(session, genre_enum, nationality_enum, style_enum, is_alive_bool)
    return templates.TemplateResponse("user_operations/photographers_filter.html",
                                      {"request": request,
                                       "photographer": photographer,
                                       "genres":[genre.value for genre in Genre],
                                       "nationalities":[nationality.value for nationality in Nationality],
                                       "photographic_styles_name":[photographic_style_name.value for photographic_style_name in PhotographicStyle]})


@router.get("/photos_filter", response_class=HTMLResponse)
async def get_photo_search(request: Request):
    return templates.TemplateResponse("user_operations/photos_filter.html",
                                      {"request": request,
                                       "categories": [category.value for category in PhotographicStyle]})

@router.post("/photos_filter", response_class=HTMLResponse)
async def get_photo_search_process(
        request: Request,
        select_category: Optional[str] = Form(None),
        session: Session = Depends(get_session)
):

    if not select_category:
        return RedirectResponse("/web/photos_list", status_code=303)

    category_enum = PhotographicStyle(select_category) if select_category else None

    photo = await crud.filter_photographer_photo(session, category_enum)
    return templates.TemplateResponse("user_operations/photos_filter.html",
                                      {"request": request,
                                       "photo": photo,
                                       "categories":[category.value for category in PhotographicStyle]})

@router.get("/perfil", response_class=HTMLResponse)
async def perfil(request: Request, session: Session = Depends(get_session)):
    user_session = request.state.user
    if not user_session:
        return RedirectResponse("/web/login", status_code=303)

    stmt = select(UserSQL).where(UserSQL.email == user_session["email"])
    user = (await session.exec(stmt)).first()

    foto = user.user_image_path or default_photo
    canal = crud.get_random_youtube_channel()

    return templates.TemplateResponse(
        "user_operations/perfil.html",
        {"request": request,
         "user": user,
         "foto": foto,
         "canal": canal}
    )

@router.get("/perfil/editar", response_class=HTMLResponse)
async def editar_perfil(request: Request, session: Session = Depends(get_session)):
    user_session = request.state.user
    if not user_session:
        return RedirectResponse("/web/login", status_code=303)

    stmt = select(UserSQL).where(UserSQL.email == user_session["email"])
    user = (await session.exec(stmt)).first()

    foto = user.user_image_path or default_photo

    return templates.TemplateResponse("user_operations/editar_perfil.html",
                                      {"request": request,
                                       "user": user,
                                       "foto": foto,
                                       "genres": [genre.value for genre in Genre],
                                       "nationalities": [nationality.value for nationality in Nationality]
                                       })


@router.post("/perfil/editar", response_class=HTMLResponse)
async def actualizar_perfil(
        request: Request,
        name: str = Form(...),
        genre: Optional[Genre] = Form(None),
        nationality: Optional[Nationality] = Form(None),
        user_image:Optional[UploadFile] = File(None),
        session: Session = Depends(get_session)
):
    user_session = request.state.user
    if not user_session:
        return RedirectResponse("/web/login", status_code=303)

    # Obtener usuario desde la BD
    stmt = select(UserSQL).where(UserSQL.email == user_session["email"])
    user = (await session.exec(stmt)).first()

    user.name = name
    user.genre = genre
    user.nationality = nationality

    if user_image and user_image.filename:
        image_url = await upload_img_supabase(user_image, subfolder="users")
        user.user_image_path = image_url

    user.updated_at = datetime.utcnow()
    await session.commit()

    response = RedirectResponse("/web/perfil", status_code=303)
    user_session["name"] = name
    set_session(response, user_session)

    return response

@router.post("/perfil/eliminar_foto", response_class=HTMLResponse)
async def eliminar_foto(request: Request, session: Session = Depends(get_session)):
    user_session = request.state.user
    if not user_session:
        return RedirectResponse("/web/login", status_code=303)

    stmt = select(UserSQL).where(UserSQL.email == user_session["email"])
    user = (await session.exec(stmt)).first()

    user.user_image_path = default_photo
    user.updated_at = datetime.utcnow()

    await session.commit()
    await session.refresh(user)

    response = RedirectResponse("/web/perfil", status_code=303)
    set_session(response, user_session)
    return response

#--------------------------------------------------------- PHOTOGRAPHERS ENDPOINTS

#all photographers
@router.get("/all_photographers", response_class=HTMLResponse)
async def photographers_list(
        request: Request,
        page: int = Query(1, ge=1),
        per_page: int = Query(10, ge=1),
        session: Session = Depends(get_session)
):
    total = await crud.count_photographers(session)
    offset = (page - 1) * per_page
    photographers = await crud.get_photographers_paginated(session, offset, limit = per_page)
    total_pages = (total + per_page - 1) // per_page
    return templates.TemplateResponse("photographers/list.html",
                                      {"request": request,
                                       "photographers": photographers,
                                       "page": page,
                                       "total_pages": total_pages,
                                       })

@router.get("/new_photographer", response_class=HTMLResponse)
async def add_photographer(request: Request):
    return templates.TemplateResponse("photographers/create.html",
                                      {"request": request,
                                       "genres":[genre.value for genre in Genre],
                                       "nationalities":[nationality.value for nationality in Nationality],
                                       "photographic_styles_name":[photographic_style_name.value for photographic_style_name in PhotographicStyle]})

@router.post("/new_photographer", response_class=HTMLResponse)
async def add_photographer_process(
        request: Request,
        name: str = Form(...),
        genre: Optional[Genre] = Form(None),
        nationality: Optional[Nationality] = Form(None),
        photographic_style_name: Optional[PhotographicStyle] = Form(None),
        is_alive:Optional[bool] = Form(None),
        photographer_image:Optional[UploadFile] = File(None),
        session: Session = Depends(get_session)
):
    if not photographer_image:
        raise HTTPException(status_code=400, detail="Debes subir una imagen")

    image_url = await upload_img_supabase(photographer_image, subfolder="photographers")

    photographer_data = PhotographerSQL(
        name=name,
        genre=genre,
        nationality=nationality,
        photographic_style_name=photographic_style_name,
        is_alive=is_alive,
        photographer_image_path=image_url
    )

    photographer = await crud.create_photographer(session, photographer_data)

    session.add(photographer)

    return RedirectResponse("/web/all_photographers", status_code=303)


@router.get("/search_photographer", response_class=HTMLResponse)
async def get_search(request: Request):
    return templates.TemplateResponse("photographers/search.html",
                                      {"request": request,
                                       "genres":[genre.value for genre in Genre],
                                       "nationalities": [nationality.value for nationality in Nationality],
                                       "photographic_styles_name":[photographic_style_name.value for photographic_style_name in PhotographicStyle]})

@router.post("/search_photographer", response_class=HTMLResponse)
async def get_search_process(
        request: Request,
        photographer_genre: Optional[str] = Form(None),
        photographer_nationality: Optional[str] = Form(None),
        photographer_style: Optional[str] = Form(None),
        is_alive: Optional[str] = Form(None),
        session: Session = Depends(get_session)
):

    if not photographer_genre and not photographer_nationality and not photographer_style and not is_alive:
        return RedirectResponse("/web/all_photographers", status_code=303)


    genre_enum = Genre(photographer_genre) if photographer_genre else None
    nationality_enum = Nationality(photographer_nationality) if photographer_nationality else None
    style_enum = PhotographicStyle(photographer_style) if photographer_style else None

    if is_alive == "true":
        is_alive_bool = True
    elif is_alive == "false":
        is_alive_bool = False
    else:
        is_alive_bool = None

    photographer = await crud.filter_photographer(session, genre_enum, nationality_enum, style_enum, is_alive_bool)
    return templates.TemplateResponse("photographers/search.html",
                                      {"request": request,
                                       "photographer": photographer,
                                       "genres":[genre.value for genre in Genre],
                                       "nationalities":[nationality.value for nationality in Nationality],
                                       "photographic_styles_name":[photographic_style_name.value for photographic_style_name in PhotographicStyle]})

@router.get("/search_photographer_by_ID", response_class=HTMLResponse)
async def read_photographer(request:Request):
    return templates.TemplateResponse("photographers/search_by_id.html", {"request": request})

@router.post("/search_photographer_by_ID", response_class=HTMLResponse)
async def read_photographer_process(
        request: Request,
        photographer_id: Optional[int] = Form(None),
        session: Session = Depends(get_session)
):

    if not photographer_id:
        return RedirectResponse("/web/all_photographers", status_code=303)


    photographer = await crud.get_photographer(session, photographer_id)

    return templates.TemplateResponse("photographers/search_by_id.html",
                                      {"request": request,
                                       "photographer": photographer})

@router.get("/update_photographer/{photographer_id}", response_class=HTMLResponse)
async def modify_photographer(request: Request, photographer_id: int, session: Session = Depends(get_session)):
    photographer = await session.get(PhotographerSQL, photographer_id)

    if not photographer:
        raise HTTPException(status_code=404, detail="Fotógrafo no encontrado")

    return templates.TemplateResponse("photographers/update.html",
                                      {"request": request,
                                       "photographer": photographer,
                                       "genres": [genre.value for genre in Genre],
                                       "nationalities": [nationality.value for nationality in Nationality],
                                       "photographic_styles_name": [photographic_style_name.value for
                                                                    photographic_style_name in PhotographicStyle]
                                       })

@router.post("/update_photographer/{photographer_id}", response_class=HTMLResponse)
async def modify_photographer_process(
        request: Request,
        photographer_id: int,
        name: str = Form(...),
        genre: Optional[Genre] = Form(None),
        nationality: Optional[Nationality] = Form(None),
        photographic_style_name: Optional[PhotographicStyle] = Form(None),
        is_alive:Optional[bool] = Form(None),
        photographer_image:Optional[UploadFile] = File(None),
        session: Session = Depends(get_session)
):

    photographer = await session.get(PhotographerSQL, photographer_id)
    if not photographer:
        raise HTTPException(status_code=404, detail="Fotógrafo no encontrado")


    if photographer_image and photographer_image.filename:
        image_url = await upload_img_supabase(photographer_image, subfolder="photographers")
        photographer.photographer_image_path = image_url


    photographer_data = PhotographerSQL(
        name=name,
        genre=genre,
        nationality=nationality,
        photographic_style_name=photographic_style_name,
        is_alive=is_alive
    )

    photographer = await crud.update_photographer(session, photographer_id, photographer_data.dict(exclude_unset=True))
    session.add(photographer)
    return RedirectResponse("/web/all_photographers", status_code=303)

@router.post("/inactive_photographer", response_class=HTMLResponse)
async def inactive_photographer(
        request: Request,
        photographer_id: Optional[int] = Form(...),
        session: Session = Depends(get_session)
):
    await crud.update_photographer(session, photographer_id, {"is_alive": False})
    return RedirectResponse("/web/all_photographers", status_code=303)

@router.post("/delete_photographer", response_class=HTMLResponse)
async def remove_photographer(
        request: Request,
        photographer_id: Optional[int] = Form(...),
        session: Session = Depends(get_session)
):
    await crud.update_photographer(session, photographer_id, {"is_deleted": True})
    return RedirectResponse("/web/all_photographers", status_code=303)


@router.get("/photographer_deleted", response_class=HTMLResponse)
async def get_deleted_photographer(
        request: Request,
        session: Session = Depends(get_session)
):
    query = select(PhotographerSQL).where(PhotographerSQL.is_deleted == True)
    results = await session.execute(query)
    deleted_photographers = results.scalars().all()

    return templates.TemplateResponse("photographers/deleted_list.html",
                                      {"request": request,
                                       "photographers": deleted_photographers})

#--------------------------------------------------------- PHOTOS ENDPOINTS

#all photos
@router.get("/all_photos", response_class=HTMLResponse)
async def photos_list(
        request: Request,
        page: int = Query(1, ge=1),
        per_page: int = Query(10, ge=1),
        session: Session = Depends(get_session)
):
    total = await crud.count_photos(session)
    offset = (page - 1) * per_page
    photos = await crud.get_photos_paginated(session, offset, limit=per_page)
    total_pages = (total + per_page - 1) // per_page
    return templates.TemplateResponse("photos/list.html",
                                      {"request": request,
                                       "photos": photos,
                                       "page": page,
                                       "total_pages": total_pages})


@router.get("/new_photo", response_class=HTMLResponse)
async def add_photo(request: Request):
    return templates.TemplateResponse("photos/create.html",
                                      {"request": request,
                                       "categories":[category.value for category in PhotographicStyle]})

@router.post("/new_photo", response_class=HTMLResponse)
async def add_photo_process(
        request: Request,
        photographer_name: str = Form(...),
        title: Optional[str] = Form(None),
        category: Optional[PhotographicStyle] = Form(None),
        photo_created_at:Optional[int] = Form(None),
        photo_image:Optional[UploadFile] = File(None),
        session: Session = Depends(get_session)
):

    if not photo_image:
        raise HTTPException(status_code=400, detail="Debe subir una imagen")

    image_url = await upload_img_supabase(photo_image, subfolder="photos")

    photo_data = PhotoSQL(
        photographer_name=photographer_name,
        title=title,
        category=category,
        photo_created_at=photo_created_at,
        photo_image_path=image_url
    )

    photo = await crud.create_photo(session, photo_data)

    session.add(photo)

    return RedirectResponse("/web/all_photos", status_code=303)


@router.get("/search_photo_by_ID", response_class=HTMLResponse)
async def read_photo(request: Request):
    return templates.TemplateResponse("photos/search_by_id.html", {"request": request})

@router.post("/search_photo_by_ID", response_class=HTMLResponse)
async def read_photo_process(
        request: Request,
        photo_id: Optional[int] = Form(None),
        session: Session = Depends(get_session)
):
    if not photo_id:
        return RedirectResponse("/web/all_photos", status_code=303)

    photo = await crud.get_photo(session, photo_id)

    return templates.TemplateResponse("photos/search_by_id.html", {"request": request, "photo": photo})

@router.get("/search_photo_by_category", response_class=HTMLResponse)
async def get_photo_search(request: Request):
    return templates.TemplateResponse("photos/search.html",
                                      {"request": request,
                                       "categories": [category.value for category in PhotographicStyle]})

@router.post("/search_photo_by_category", response_class=HTMLResponse)
async def get_photo_search_process(
        request: Request,
        select_category: Optional[str] = Form(None),
        session: Session = Depends(get_session)
):

    if not select_category:
        return RedirectResponse("/web/all_photos", status_code=303)

    category_enum = PhotographicStyle(select_category) if select_category else None

    photo = await crud.filter_photographer_photo(session, category_enum)
    return templates.TemplateResponse("photos/search.html",
                                      {"request": request,
                                       "photo": photo,
                                       "categories":[category.value for category in PhotographicStyle]})


@router.get("/update_photo/{photo_id}", response_class=HTMLResponse)
async def modify_photo(request: Request, photo_id: int, session: Session = Depends(get_session)):
    photo = await session.get(PhotoSQL, photo_id)

    if not photo:
        raise HTTPException(status_code=404, detail="Fotografía no encontrada")

    return templates.TemplateResponse("photos/update.html",
                                      {"request": request,
                                       "photo": photo,
                                       "categories":[category.value for category in PhotographicStyle]})

@router.post("/update_photo/{photo_id}", response_class=HTMLResponse)
async def modify_photo_process(
        request: Request,
        photo_id: int,
        photographer_name: str = Form(...),
        title: Optional[str] = Form(None),
        category: Optional[PhotographicStyle] = Form(None),
        photo_created_at:Optional[int] = Form(None),
        photo_image:Optional[UploadFile] = File(None),
        session: Session = Depends(get_session)
):
    photo = await session.get(PhotoSQL, photo_id)

    if not photo:
        raise HTTPException(status_code=400, detail="Fotografía no encontrada")

    if photo_image and photo_image.filename:
        image_url = await upload_img_supabase(photo_image, subfolder="photos")
        photo.photo_image_path = image_url

    photo_data = PhotoSQL(
        photographer_name=photographer_name,
        title=title,
        category=category,
        photo_created_at=photo_created_at
    )

    photo = await crud.update_photo(session, photo_id, photo_data.dict(exclude_unset=True))
    session.add(photo)
    return RedirectResponse("/web/all_photos", status_code=303)


@router.post("/delete_photo", response_class=HTMLResponse)
async def remove_photo(
        request: Request,
        photo_id: Optional[int] = Form(...),
        session: Session = Depends(get_session)
):
    await crud.update_photo(session, photo_id, {"is_deleted": True})
    return RedirectResponse("/web/all_photos", status_code=303)


@router.get("/photo_deleted", response_class=HTMLResponse)
async def get_deleted_photo(
        request: Request,
        session: Session = Depends(get_session)
):
    query = select(PhotoSQL).where(PhotoSQL.is_deleted == True)
    results = await session.execute(query)
    deleted_photos = results.scalars().all()

    return templates.TemplateResponse("photos/deleted_list.html",
                                      {"request": request,
                                       "photos": deleted_photos})