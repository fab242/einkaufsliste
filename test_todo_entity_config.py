"""Regression checks for selecting a valid Home Assistant todo entity.

These tests use AST so they run in the lightweight CI without Home Assistant.
"""
import ast
from pathlib import Path
import unittest

BASE = Path(__file__).parent / "custom_components" / "einkaufsliste"


class TodoEntityConfigurationTests(unittest.TestCase):
    def test_flow_uses_todo_entity_selector(self):
        source = (BASE / "config_flow.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn("selector.EntitySelectorConfig(domain=\"todo\")", source)
        self.assertNotIn('"todo.shopping_list"', source)

    def test_flow_rejects_entity_not_in_state_registry(self):
        source = (BASE / "config_flow.py").read_text(encoding="utf-8")
        self.assertIn("self.hass.states.get(values[CONF_TODO]) is None", source)
        self.assertIn('errors[CONF_TODO] = "invalid_todo"', source)

    def test_coordinator_checks_before_service_call(self):
        source = (BASE / "coordinator.py").read_text(encoding="utf-8")
        ast.parse(source)
        check = source.index("if self.hass.states.get(entity) is None:")
        call = source.index('self.hass.services.async_call(')
        self.assertLess(check, call)
        self.assertIn("Bitte eine vorhandene todo-Entität konfigurieren.", source)


if __name__ == "__main__":
    unittest.main()
