from uuid import uuid4


def verified(client, values):
    token, _ = client.app.state.documents.issue(uuid4().hex+"@example.org", "verify")
    return dict(values, token=token)
