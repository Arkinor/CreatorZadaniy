import os
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

import win32service

from service_creator import config_store, launcher, paths, scm
from service_creator.models import ServiceConfig, validate_service_name
from service_creator.ui import theme
from service_creator.ui.main_window import MainWindow


class RegressionTests(unittest.TestCase):
    def test_reserved_names(self):
        for name in ("con.log", "cOm1", "LPT9.txt", "nul"):
            self.assertTrue(validate_service_name(name))
        self.assertIsNone(validate_service_name("COM10"))

    def test_host_identity(self):
        host = paths.host_dir() / "ServiceCreatorHost_123456abcdef.exe"
        self.assertTrue(paths.is_our_image_path(f'"{host}" --svc-host'))
        self.assertFalse(paths.is_our_image_path(r'"C:\other\ServiceCreator.exe" --svc-host'))
        self.assertFalse(paths.is_our_image_path(f'"{host}" --svc-host-extra'))

    @patch.object(win32service, "QueryServiceConfig", return_value=(0, 0, 0, "other.exe"))
    def test_foreign_service(self, query):
        with self.assertRaises(RuntimeError):
            scm._require_managed(object())

    def test_stop_timeout(self):
        with self.assertRaises(RuntimeError):
            scm._wait_state(None, win32service.SERVICE_STOPPED, 0)

    @patch.dict(os.environ, {"SC_TARGET": r"C:\Test Files\sample.cmd"})
    def test_expanded_paths(self):
        cfg = ServiceConfig(name="Test", target="%SC_TARGET%", log_path="out.log")
        self.assertEqual(launcher.build_command(cfg).launcher, "cmd")
        self.assertEqual(launcher.effective_log_path(cfg), Path(r"C:\Test Files\out.log"))

    def test_exit_code(self):
        cfg = ServiceConfig(name="Test", target=launcher.find_cmd(), arguments="/d /c exit 7")
        ok, message = launcher.test_command(cfg)
        self.assertFalse(ok)
        self.assertIn("7", message)

    def test_failed_replace_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(config_store, "config_dir", return_value=Path(tmp)):
            cfg = ServiceConfig(name="Example", target="first.exe")
            config_store.save_config(cfg)
            cfg.target = "second.exe"
            with patch.object(os, "replace", side_effect=PermissionError), self.assertRaises(PermissionError):
                config_store.save_config(cfg)
            self.assertEqual(config_store.load_config(cfg.name).target, "first.exe")
            self.assertEqual(len(list(Path(tmp).iterdir())), 1)

    def test_search_and_poll(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        theme.apply_theme(root)
        window = MainWindow(root, enable_tray=False)
        rows = [
            scm.ServiceRow("One", "Первая", win32service.SERVICE_RUNNING, ServiceConfig(name="One")),
            scm.ServiceRow("Two", "Вторая", win32service.SERVICE_STOPPED, ServiceConfig(name="Two")),
        ]
        with patch.object(scm, "list_services", return_value=rows):
            window.refresh()
            window.search_var.set("ВТОР")
            self.assertEqual(window.selected_name, "Two")
            self.assertIn("работают: 1", window.count_label.cget("text"))
            window.search_var.set("нет совпадений")
            self.assertIsNone(window.selected_name)
            window.search_var.set(rows[0].state_label)
            with patch.object(scm, "poll_states", return_value={"One": 4, "Two": 4}):
                window._poll_once()
            self.assertEqual(window.tree.get_children(), ("One", "Two"))
