"""Tests for System 5: Automation Engine."""

from __future__ import annotations

import pytest

from reva.automation.os_tools import OSAutomationService
from reva.automation.tools import open_app_tool, run_python_tool


class TestOSAutomation:
    def test_run_python_script_success(self):
        code = "print(2 + 2)"
        res = OSAutomationService.run_python_script(code)

        assert res["exit_code"] == "0"
        assert "4" in res["stdout"]

    def test_run_python_script_error(self):
        code = "raise ValueError('Test Exception')"
        res = OSAutomationService.run_python_script(code)

        assert res["exit_code"] != "0"
        assert "ValueError" in res["stderr"]

    def test_file_operations(self, tmp_path):
        test_file = tmp_path / "test.txt"

        # Write
        w_res = OSAutomationService.file_operations("write", str(test_file), "Hello Reva")
        assert w_res["status"] == "success"

        # Read
        r_res = OSAutomationService.file_operations("read", str(test_file))
        assert r_res["status"] == "success"
        assert r_res["content"] == "Hello Reva"

        # Delete
        d_res = OSAutomationService.file_operations("delete", str(test_file))
        assert d_res["status"] == "success"


class TestAutomationTools:
    def test_run_python_tool(self):
        out = run_python_tool.invoke({"code": "print('Tool Test')"}).strip()
        assert "Tool Test" in out

    def test_open_app_tool(self):
        out = open_app_tool.invoke({"app_name": "calculator"})
        assert isinstance(out, str)
