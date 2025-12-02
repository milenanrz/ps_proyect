def test_get_registro_page(client):
    response = client.get("/web/registro")
    assert response.status_code == 200
    assert "Registro" in response.text  # algo que aparezca en tu HTML

def test_register_success(client):
    data = {
        "name": "milo",
        "genre": "Femenino",
        "nationality": "Colombia",
        "email": "milo@example.com",
        "password": "123456789"
    }

    response = client.post("/web/registro", data=data, follow_redirects=False)

    # Debe redirigir a login
    assert response.status_code == 303
    assert "/web/login?success=1" in response.headers["location"]

def test_register_duplicate_email(client):
    data = {
        "name": "milo",
        "genre": "Femenino",
        "nationality": "Colombia",
        "email": "milo@example.com",
        "password": "123456789"
    }

    # Primer registro ok
    client.post("/web/registro", data=data)

    # Segundo registro debe mostrar error en HTML
    response = client.post("/web/registro", data=data)

    assert response.status_code == 200
    assert "ya existente" in response.text

def test_get_login_page(client):
    response = client.get("/web/login")
    assert response.status_code == 200
    #assert "Iniciar sesión" in response.text  # texto del template

def test_login_success(client):
    # Crear usuario primero
    client.post("/web/registro", data={
        "name": "milo",
        "genre": "Femenino",
        "nationality": "Colombia",
        "email": "milo@example.com",
        "password": "123456789"
    })

    response = client.post("/web/login",
                           data={"email": "milo@example.com", "password": "123456789"},
                           follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] in ["/web/admin_dashboard", "/web/inicio"]

def test_login_wrong_password(client):
    # Crear usuario
    client.post("/web/registro", data={
        "name": "milo",
        "genre": "Femenino",
        "nationality": "Colombia",
        "email": "milo@example.com",
        "password": "123456789"
    })

    response = client.post("/web/login",
                           data={"email": "milo@example.com", "password": "wrong"},
                           follow_redirects=True)

    assert "Contraseña incorrecta" in response.text
