import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
import time
import unittest
from unittest.mock import patch, Mock

from main import Window, create
from providers import Codex

app = create()


class LoginTests(unittest.TestCase):
    def test_browser_callback(self):
        client = Codex()
        client.call = Mock(side_effect=[{"account": None},
            {"authUrl": "https://auth.openai.com/authorize", "loginId": "active"}])
        client.event = Mock(side_effect=[
            {"method":"account/login/completed","params":{"loginId":"different","success":False}},
            {"method":"account/login/completed","params":{"loginId":"active","success":True}}])
        browser = Mock(return_value=True)
        client.sign_in(browser)
        browser.assert_called_once_with("https://auth.openai.com/authorize")
        self.assertEqual(client.event.call_count,2)

    def test_reject_untrusted_page(self):
        client = Codex()
        client.call = Mock(side_effect=[{"account":None},
            {"authUrl":"https://auth.openai.com.example.org","loginId":"id"},{}])
        browser = Mock()
        with self.assertRaises(RuntimeError):
            client.sign_in(browser)
        browser.assert_not_called()
        client.call.assert_called_with("account/login/cancel",{"loginId":"id"})

    def test_preserve_other_login(self):
        client = Codex()
        client.call = Mock(return_value={"account":{"type":"apiKey"}})
        with self.assertRaises(RuntimeError):
            client.sign_in(self.fail)
        self.assertEqual(client.call.call_count,1)

    def test_existing_profile(self):
        client = Codex()
        client.call = Mock(return_value={"account":{"type":"chatgpt"}})
        client.sign_in(self.fail)
        self.assertEqual(client.call.call_count,1)

    def test_button_flow(self):
        def wait():
            end=time.monotonic()+3
            while w.login_stop or w.checking:
                app.processEvents()
                self.assertLess(time.monotonic(),end)
        with patch("providers.Codex") as manager, patch("providers.models",return_value=[]):
            client=manager.return_value.__enter__.return_value
            client.limits.return_value={"primary":{"usedPercent":25,"resetsAt":time.time()+500},
                                        "credits":{"hasCredits":False}}
            client.catalog.return_value=["model-a"]
            w=Window(False,example=True)
            w.login_btn.click()
            wait()
            self.assertTrue(w.allow.isChecked())
            self.assertEqual(w.cloud,["model-a"])
            w.login_btn.click()
            wait()
            self.assertFalse(w.allow.isChecked())
            self.assertEqual(w.cloud,[])
            w.close()
