def test_create_photographer(client):
    # Archivo simulado
    file = ("test.jpg", b"fake image bytes", "image/jpeg")

    data = {
        "name": "Ansel Adams",
        "genre": "Masculino",
        "nationality": "Estados Unidos",
        "photographic_style_name": "Paisaje",
        "is_alive": "true",
    }

    response = client.post(
        "/web/new_photographer",
        data=data,
        files={"photographer_image": file},
        follow_redirects=False
    )

    assert response.status_code == 303
    assert "/web/all_photographers" in response.headers["location"]

def test_create_photographer_without_image(client):
    data = {
        "name": "Test User",
        "genre": "Masculino",
        "nationality": "Estados Unidos",
        "photographic_style_name": "Retrato",
        "is_alive": "true",
    }

    response = client.post("/web/new_photographer", data=data)

    assert response.status_code == 400
    assert response.json()["detail"] == "Debes subir una imagen"


def test_update_photographer(client, sample_photographer):
    photographer_id = sample_photographer.id

    file = ("new_img.jpg", b"fake bytes", "image/jpeg")

    data = {
        "name": "Updated Name",
        "genre": "Femenino",
        "nationality": "Mexico",
        "photographic_style_name": "Callejero",
        "is_alive": "false"
    }

    response = client.post(
        f"/web/update_photographer/{photographer_id}",
        data=data,
        files={"photographer_image": file},
        follow_redirects=False
    )

    assert response.status_code == 303
    assert "/web/all_photographers" in response.headers["location"]


async def test_update_photographer(client, create_photographer):

    photographer = await create_photographer(
        name="Original Name",
        genre="Male",
        nationality="Colombia",
        photographic_style_name="Portrait",
        is_alive=True,
        photographer_image_path="initial.jpg"
    )

    photographer_id = photographer.id

    response = client.post(
        f"/web/update_photographer/{photographer_id}",
        data={
            "name": "Updated Name",
            "genre": "Female",
            "nationality": "Mexico",
            "photographic_style_name": "Street",
            "is_alive": "false"
        }
    )

    assert response.status_code == 303


def test_delete_photographer(client, sample_photographer):
    photographer_id = sample_photographer.id

    response = client.post(
        "/web/delete_photographer",
        data={"photographer_id": photographer_id},
        follow_redirects=False
    )

    assert response.status_code == 303
    assert "/web/all_photographers" in response.headers["location"]
