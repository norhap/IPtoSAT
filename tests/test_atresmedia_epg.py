import ast
import importlib
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree


SOURCE = Path(__file__).resolve().parents[1] / "src" / "IPtoSAT"
package = ModuleType("_iptosat_epg_test")
package.__path__ = [str(SOURCE)]
sys.modules[package.__name__] = package
atresmedia = importlib.import_module(package.__name__ + ".atresmedia")


class EPGFilesTests(unittest.TestCase):
	def setUp(self):
		self.temporary = tempfile.TemporaryDirectory()
		self.addCleanup(self.temporary.cleanup)
		self.directory = Path(self.temporary.name) / "epgimport"

	def test_fresh_install_without_rytec_or_provider(self):
		self.assertTrue(atresmedia.ensure_epg(str(self.directory)))
		source = ElementTree.parse(self.directory / "iptosat.sources.xml")
		es1 = source.find("./sourcecat[@sourcecatname='IPToSAT EPG']/source")
		self.assertEqual(es1.findtext("description"), "epgshare01-Spain")
		self.assertIn("epg_ripper_ES1.xml.gz", es1.findtext("url"))
		channels = ElementTree.parse(self.directory / "iptosat.channels.xml")
		entries = [(slug, "https://atres-live.atresmedia.com/" + "a" * 40 +
			"_ES_1700000000_1700007200/live.m3u8") for slug, name in atresmedia.CANALES]
		bouquet, _ = atresmedia.build_bouquet(entries, 1700000100)
		for line in bouquet.decode().splitlines():
			if line.startswith("#SERVICE "):
				header = ":".join(line[len("#SERVICE "):].split(":")[:10]) + ":"
				self.assertEqual(sum(channel.text.startswith(header)
					for channel in channels.findall("channel")), 1)

	def test_old_map_preserves_custom_content_and_source(self):
		self.directory.mkdir()
		personal = ElementTree.Element("channel", {"id": "My.Antena"})
		personal.text = atresmedia.service_reference("antena3") + "https%3a//custom.example/live"
		old_map = (b'<?xml version="1.0"?>\n<channels>\n<!-- personal -->\n'
			b'<channel id="My.channel">4097:0:1:123:456:789:0:0:0:0:http%3a//</channel>\n'
			+ ElementTree.tostring(personal) + b'\n</channels>\n<!-- trailing comment -->\n')
		map_path = self.directory / "iptosat.channels.xml"
		map_path.write_bytes(old_map)
		source_path = self.directory / "iptosat.sources.xml"
		source_path.write_bytes(b"<sources><!-- custom source --></sources>")
		self.assertTrue(atresmedia.ensure_epg(str(self.directory)))
		updated = map_path.read_bytes()
		self.assertTrue(updated.startswith(old_map.split(b"</channels>")[0]))
		self.assertTrue(updated.endswith(b"</channels>\n<!-- trailing comment -->\n"))
		self.assertEqual(len(ElementTree.fromstring(updated).findall("channel")), 7)
		self.assertIn(ElementTree.tostring(personal), updated)
		self.assertEqual(source_path.read_bytes(), b"<sources><!-- custom source --></sources>")
		self.assertFalse(atresmedia.ensure_epg(str(self.directory)))
		self.assertEqual(map_path.read_bytes(), updated)

	def test_missing_source_is_repaired_without_rewriting_current_map(self):
		atresmedia.ensure_epg(str(self.directory))
		map_path = self.directory / "iptosat.channels.xml"
		original = map_path.read_bytes()
		(self.directory / "iptosat.sources.xml").unlink()
		self.assertTrue(atresmedia.ensure_epg(str(self.directory)))
		self.assertEqual(map_path.read_bytes(), original)
		self.assertTrue((self.directory / "iptosat.sources.xml").exists())

	def test_invalid_existing_map_is_not_overwritten(self):
		self.directory.mkdir()
		map_path = self.directory / "iptosat.channels.xml"
		map_path.write_bytes(b"<channels><broken>")
		with self.assertRaisesRegex(ValueError, "EPG"):
			atresmedia.ensure_epg(str(self.directory))
		self.assertEqual(map_path.read_bytes(), b"<channels><broken>")
		self.assertFalse((self.directory / "iptosat.sources.xml").exists())


class EPGSchedulerTests(unittest.TestCase):
	def setUp(self):
		node = next(node for node in ast.parse((SOURCE / "plugin.py").read_text(encoding="utf-8")).body
			if isinstance(node, ast.ClassDef) and node.name == "AtresmediaUpdate")
		self.cache = {}
		self.importer = Mock()
		self.importer.isImportRunning.return_value = False
		epg_package = ModuleType("Plugins.Extensions.EPGImport")
		epg_package.plugin = SimpleNamespace(epgimport=self.importer)
		epg_package.EPGConfig = SimpleNamespace(channelCache=self.cache)
		modules = patch.dict(sys.modules, {"Plugins": ModuleType("Plugins"),
			"Plugins.Extensions": ModuleType("Plugins.Extensions"),
			"Plugins.Extensions.EPGImport": epg_package})
		modules.start()
		self.addCleanup(modules.stop)
		self.namespace = {
			"config": SimpleNamespace(plugins=SimpleNamespace(IPToSAT=SimpleNamespace(
				atresmedia=SimpleNamespace(value=True)))),
			"atresmedia": atresmedia, "eTimer": Mock,
			"categoriesUpdateInProgress": lambda: False,
			"isPluginInstalled": Mock(return_value=True),
			"FOLDER_EPGIMPORT": "/etc/epgimport/", "join": str_join,
			"log": Mock(), "AddPopup": Mock(),
			"language": SimpleNamespace(get=lambda *args: "error"), "lang": "en",
			"MessageBox": SimpleNamespace(TYPE_ERROR=1),
			"deferToThread": Mock(),
		}
		exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE / "plugin.py"), "exec"),
			self.namespace)
		self.scheduler = self.namespace["AtresmediaUpdate"]()
		ensure = patch.object(atresmedia, "ensure_epg", return_value=True)
		self.ensure = ensure.start()
		self.addCleanup(ensure.stop)

	def test_enabled_without_subscription_prepares_epg_and_invalidates_cache(self):
		self.cache.update({"/etc/epgimport/iptosat.channels.xml": object(),
			"iptosat.channels.xml": object(), "other.channels.xml": object()})
		self.scheduler.run()
		self.ensure.assert_called_once_with("/etc/epgimport/")
		self.assertEqual(list(self.cache), ["other.channels.xml"])
		self.namespace["deferToThread"].assert_called_once_with(atresmedia.download_channels)

	def test_busy_import_defers_preparation(self):
		self.importer.isImportRunning.return_value = True
		self.scheduler.run()
		self.ensure.assert_not_called()
		self.namespace["deferToThread"].assert_not_called()
		self.scheduler.timer.startLongTimer.assert_called_with(30)

	def test_without_epgimport_bouquet_download_still_starts(self):
		self.namespace["isPluginInstalled"].return_value = False
		self.scheduler.run()
		self.ensure.assert_not_called()
		self.namespace["deferToThread"].assert_called_once_with(atresmedia.download_channels)

	def test_preparation_failure_is_reported_and_retried(self):
		self.ensure.side_effect = OSError("read-only filesystem")
		self.scheduler.run()
		self.namespace["AddPopup"].assert_called_once()
		self.namespace["log"].assert_called_once_with(
			"Atresmedia update failed: read-only filesystem")
		self.scheduler.timer.startLongTimer.assert_called_with(900)
		self.namespace["deferToThread"].assert_not_called()


def str_join(*parts):
	return "/".join(part.rstrip("/") for part in parts)


if __name__ == "__main__":
	unittest.main()
