"""A refused /ws handshake must close with 1008, not an HTTP 403.

The browser clients refresh their token only on close code 1008; a 403 during
the handshake reaches them as 1006 and they retry forever with a stale token.
"""
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import main


@pytest.mark.parametrize("query", ["", "?token=not-a-jwt"])
def test_bad_token_is_accepted_then_closed_with_1008(query):
    with TestClient(main.app) as client:
        with client.websocket_connect(f"/ws{query}") as ws:
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_text()
    assert exc.value.code == 1008
