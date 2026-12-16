from fastapi.testclient import TestClient as Client


def TestClient(app):
    return Client(app, headers={"Authorization": "Bearer " + app.state.session_token})
