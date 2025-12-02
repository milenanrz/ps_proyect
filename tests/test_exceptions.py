def test_get_search_page(client):
    response = client.get("/web/search_photographer")
    assert response.status_code == 200
    assert "genre" in response.text
    assert "nationality" in response.text

def test_post_search_redirect(client):
    data = {}
    response = client.post("/web/search_photographer", data=data, follow_redirects=False)
    assert response.status_code == 303
    assert "/web/all_photographers" in response.headers["location"]


def test_post_search_with_filters_real_db(client):
    response = client.post(
        "/web/search_photographer",
        data={
            "photographer_genre": "Femenino",      # Debe coincidir con un valor de tu Enum Genre
            "photographer_nationality": "Estados Unidos",      # Debe coincidir con un valor de tu Enum Nationality
            "photographer_style": "Documental",        # Debe coincidir con un valor de tu Enum PhotographicStyle
            "is_alive": "true"
        }
    )
    assert response.status_code == 200
    # Opcional: validar que se muestra al menos un fotógrafo
    assert "photographer" in response.text