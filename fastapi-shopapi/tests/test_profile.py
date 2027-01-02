# tests/test_profile.py
def _cliente(client):
    client.post(
        "/api/auth/register/",
        json={"username": "ana", "email": "ana@test.com", "password": "clave12345", "password2": "clave12345"},
    )
    login = client.post("/api/auth/login/", json={"username": "ana", "password": "clave12345"})
    client.headers.update({"Authorization": f"Bearer {login.json()['access']}"})
    return client


def test_get_profile(client):
    cliente = _cliente(client)
    response = cliente.get("/api/users/profile/")
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "ana"
    assert body["num_orders"] == 0


def test_update_profile_json(client):
    cliente = _cliente(client)
    response = cliente.patch("/api/users/profile/", json={"first_name": "Ana María"})
    assert response.status_code == 200
    assert response.json()["first_name"] == "Ana María"


def test_update_profile_email_duplicado(client):
    client.post(
        "/api/auth/register/",
        json={"username": "otro", "email": "otro@test.com", "password": "clave12345", "password2": "clave12345"},
    )
    cliente = _cliente(client)
    response = cliente.patch("/api/users/profile/", json={"email": "otro@test.com"})
    assert response.status_code == 400
    assert response.json() == {"email": ["This email is already in use."]}


def test_change_password_correcto(client):
    cliente = _cliente(client)
    response = cliente.post(
        "/api/users/change-password/",
        json={"current_password": "clave12345", "new_password": "nuevaclave1", "new_password2": "nuevaclave1"},
    )
    assert response.status_code == 200
    assert response.json() == {"message": "Password updated. Please log in again."}

    relogin = client.post("/api/auth/login/", json={"username": "ana", "password": "nuevaclave1"})
    assert relogin.status_code == 200


def test_change_password_actual_incorrecta(client):
    cliente = _cliente(client)
    response = cliente.post(
        "/api/users/change-password/",
        json={"current_password": "incorrecta", "new_password": "nuevaclave1", "new_password2": "nuevaclave1"},
    )
    assert response.status_code == 400
    assert response.json() == {"current_password": ["Current password is incorrect."]}


def test_change_password_corta(client):
    cliente = _cliente(client)
    response = cliente.post(
        "/api/users/change-password/",
        json={"current_password": "clave12345", "new_password": "corta", "new_password2": "corta"},
    )
    assert response.status_code == 400
    assert response.json() == {"detail": "Ensure this field has at least 8 characters."}


def test_update_profile_email_invalido_responde_422(client):
    cliente = _cliente(client)
    response = cliente.patch("/api/users/profile/", json={"email": "no-es-un-email"})
    assert response.status_code == 422


def test_update_profile_avatar(client, tmp_path, monkeypatch):
    from app.infrastructure.config import settings

    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    cliente = _cliente(client)
    user_id = cliente.get("/api/users/profile/").json()["id"]

    response = cliente.patch(
        "/api/users/profile/",
        data={"last_name": "Robles"},
        files={"avatar": ("yo.png", b"contenido", "image/png")},
    )
    assert response.status_code == 200
    assert response.json()["last_name"] == "Robles"
    assert f"/media/avatars/user_{user_id}/" in response.json()["avatar_url"]

    rechazado = cliente.patch(
        "/api/users/profile/", files={"avatar": ("nota.txt", b"hola", "text/plain")}
    )
    assert rechazado.status_code == 400
    assert "avatar" in rechazado.json()
