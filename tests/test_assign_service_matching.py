import ast
import json
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "src" / "IPtoSAT" / "plugin.py"
tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
functions = {"removeAccents", "cleanChannelName", "cleanIptvDisplayName", "findSubscriptionChannels"}
nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in functions]
screen_class = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "AssignService")
nodes.append(next(node for node in screen_class.body if isinstance(node, ast.FunctionDef) and node.name == "getChannels"))


class Widget:
	def __init__(self):
		self.l = self
		self.items = []

	def hide(self):
		pass

	def show(self):
		pass

	def setList(self, items):
		self.items = items

	def moveToIndex(self, index):
		pass


class Screen:
	def __init__(self, name):
		self.name = name
		self.widgets = {key: Widget() for key in ("status", "list2", "please")}

	def __getitem__(self, key):
		return self.widgets[key]

	def getSref(self):
		return self.name

	def left(self):
		pass

	def right(self):
		pass


class Reference:
	def __init__(self, name):
		self.name = name

	def getServiceName(self):
		return self.name


namespace = {"sub": re.sub, "loads": json.loads, "ServiceReference": Reference, "sleep": lambda _: None}
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)


def results(name, channels):
	screen = Screen(name)
	namespace["getChannels"](screen, json.dumps(channels))
	return screen.channels


class AssignServiceMatchingTests(unittest.TestCase):
	def test_numbered_variants_are_filtered_and_exact_name_is_first(self):
		channels = [
			{"name": "Canal Cine HD", "stream_id": 1},
			{"name": "Sky Showtime 1 FHD", "stream_id": 2},
			{"name": "Sky Showtime 2 HD", "stream_id": 3},
			{"name": "ES | Sky Showtime UHD", "stream_id": 4},
		]
		self.assertEqual(results("SKY SHOWTIME HD", channels), [
			("ES | Sky Showtime UHD", "4"),
			("Sky Showtime 1 FHD", "2"),
			("Sky Showtime 2 HD", "3"),
		])

	def test_numbered_receiver_channel_is_not_confused_with_another(self):
		channels = [
			{"name": "La 2 HD", "stream_id": 2},
			{"name": "LA 1 FHD", "stream_id": 1},
		]
		self.assertEqual(results("La 1 HD", channels), [("LA 1 FHD", "1")])

	def test_accents_and_legacy_fallback(self):
		channels = [
			{"name": "CANAL ACCIÓN FHD", "stream_id": 1},
			{"name": "Otro canal", "stream_id": 2},
		]
		self.assertEqual(results("Canal Accion HD", channels), [("CANAL ACCIÓN FHD", "1")])
		self.assertEqual(results("Desconocido", channels), [
			("CANAL ACCIÓN FHD", "1"),
			("Otro canal", "2"),
		])


if __name__ == "__main__":
	unittest.main()
