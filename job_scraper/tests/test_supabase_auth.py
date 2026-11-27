import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from backend.database import LocalDatabase
from backend.services.security import get_current_user


class SupabaseAuthTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = LocalDatabase(str(Path(self.temp_dir.name) / "localdb.json"))
        self.settings = SimpleNamespace(
            supabase_url="https://project.supabase.co/",
            supabase_publishable_key="public-publishable-key",
        )
        self.settings_patcher = patch("backend.services.security.get_settings", return_value=self.settings)
        self.database_patcher = patch("backend.services.security.get_database", return_value=self.database)
        self.settings_patcher.start()
        self.database_patcher.start()
        self.addCleanup(self.settings_patcher.stop)
        self.addCleanup(self.database_patcher.stop)
        self.credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="supabase-access-token")

    def tearDown(self):
        self.temp_dir.cleanup()

    async def test_valid_supabase_user_creates_profile_without_storing_password(self):
        response = Mock(status_code=200, ok=True)
        response.json.return_value = {
            "id": "supabase-user-id",
            "email": "Person@Example.com",
            "user_metadata": {"name": "Example Person"},
        }

        with patch("backend.services.security.requests.get", return_value=response) as auth_request:
            user = await get_current_user(self.credentials)

        self.assertEqual(user["_id"], "supabase-user-id")
        self.assertEqual(user["name"], "Example Person")
        self.assertEqual(user["email"], "person@example.com")
        self.assertNotIn("hashedPassword", user)
        auth_request.assert_called_once_with(
            "https://project.supabase.co/auth/v1/user",
            headers={
                "apikey": "public-publishable-key",
                "Authorization": "Bearer supabase-access-token",
            },
            timeout=10,
        )

    async def test_rejected_supabase_token_is_unauthorized(self):
        response = Mock(status_code=401, ok=False)

        with patch("backend.services.security.requests.get", return_value=response):
            with self.assertRaises(HTTPException) as error:
                await get_current_user(self.credentials)

        self.assertEqual(error.exception.status_code, 401)

    async def test_supabase_network_failure_is_reported_as_unavailable(self):
        with patch(
            "backend.services.security.requests.get",
            side_effect=requests.ConnectionError("network unavailable"),
        ):
            with self.assertRaises(HTTPException) as error:
                await get_current_user(self.credentials)

        self.assertEqual(error.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
