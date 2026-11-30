import gzip
import hashlib
from io import BytesIO
import os
import re
import tempfile
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree


PLAYLIST_URL = "https://www.tdtchannels.com/lists/tv.m3u8"
EPG_URL = "https://www.tdtchannels.com/epg/TV.xml.gz"
BOUQUET = "userbouquet.iptosat_tdtchannels.tv"
CHANNELS = "iptosat_tdtchannels.channels.xml"
SOURCES = "iptosat_tdtchannels.sources.xml"
EPG_DATA = "iptosat_tdtchannels.xml.gz"
SOURCE_DESCRIPTION = "TDT Channels (La Quay) - IPToSAT"
ID_PREFIX = "iptosat.tdtchannels."
MARKER = "IPToSAT TDTChannels managed file"
BOUQUET_ENTRY = '#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "%s" ORDER BY bouquet\n' % BOUQUET
MAX_PLAYLIST_BYTES = 4 * 1024 * 1024
MAX_EPG_BYTES = 8 * 1024 * 1024
MAX_XMLTV_BYTES = 24 * 1024 * 1024


def download_playlist():
	request = Request(PLAYLIST_URL, headers={"User-Agent": "Mozilla/5.0"})
	with urlopen(request, timeout=30) as response:
		data = response.read(MAX_PLAYLIST_BYTES + 1)
	if len(data) > MAX_PLAYLIST_BYTES:
		raise ValueError("TDTChannels playlist exceeds the size limit")
	return data.decode("utf-8-sig")


def download_epg():
	request = Request(EPG_URL, headers={"User-Agent": "Mozilla/5.0"})
	with urlopen(request, timeout=30) as response:
		data = response.read(MAX_EPG_BYTES + 1)
	if len(data) > MAX_EPG_BYTES:
		raise ValueError("TDTChannels EPG exceeds the compressed size limit")
	with gzip.GzipFile(fileobj=BytesIO(data)) as stream:
		xml = stream.read(MAX_XMLTV_BYTES + 1)
	if len(xml) > MAX_XMLTV_BYTES:
		raise ValueError("TDTChannels EPG exceeds the uncompressed size limit")
	if re.search(br"<!\s*(?:DOCTYPE|ENTITY)\b", xml, re.IGNORECASE):
		raise ValueError("TDTChannels XMLTV contains a prohibited declaration")
	output = BytesIO()
	programmes = 0
	depth = 0
	root = None
	with gzip.GzipFile(fileobj=output, mode="wb") as target:
		for event, element in ElementTree.iterparse(BytesIO(xml), events=("start", "end")):
			if event == "start":
				depth += 1
				if depth == 1:
					if element.tag != "tv":
						raise ValueError("Invalid TDTChannels XMLTV document")
					root = element
					header = ElementTree.tostring(ElementTree.Element(element.tag, element.attrib), encoding="utf-8")
					target.write(b'<?xml version="1.0" encoding="utf-8"?>\n' + header[:-3] + b">\n")
					target.write(b"<!-- " + MARKER.encode("ascii") + b" -->\n")
			else:
				if depth == 2:
					attribute = "id" if element.tag == "channel" else "channel" if element.tag == "programme" else None
					if attribute and element.get(attribute):
						element.set(attribute, ID_PREFIX + element.get(attribute).lower())
						if element.tag == "programme":
							programmes += 1
					target.write(ElementTree.tostring(element, encoding="utf-8"))
					root.clear()
				depth -= 1
		target.write(b"</tv>")
	if not programmes:
		raise ValueError("TDTChannels XMLTV has no programmes")
	return output.getvalue()


def encode_reference(value):
	return value.replace("%", "%25").replace(":", "%3a")


def parse_playlist(text):
	if not text.lstrip("\ufeff \t\r\n").startswith("#EXTM3U"):
		raise ValueError("Invalid TDTChannels playlist header")
	entries = []
	info = None
	options = {}
	for line in text.splitlines():
		line = line.strip()
		if line.startswith("#EXTINF:"):
			if info is not None:
				raise ValueError("TDTChannels playlist entry has no stream URL")
			match = re.search(r'(?:^|\s)tvg-id="([^"]*)"', line, re.IGNORECASE)
			channel_id = match.group(1).strip() if match else ""
			quoted = False
			separator = -1
			for index, character in enumerate(line):
				if character == '"':
					quoted = not quoted
				elif character == "," and not quoted:
					separator = index
					break
			name = line[separator + 1:].strip() if separator >= 0 else ""
			if not name:
				raise ValueError("TDTChannels playlist entry has no name")
			info = (channel_id, name)
			options = {}
		elif line.startswith("#EXTVLCOPT:") and info is not None:
			key, separator, value = line[len("#EXTVLCOPT:"):].partition("=")
			if not separator or key not in ("http-user-agent", "http-referrer") or not value or "&" in value or "#" in value:
				raise ValueError("Unsupported TDTChannels stream option: " + line)
			options["User-Agent" if key == "http-user-agent" else "Referer"] = value
		elif line and not line.startswith("#"):
			if info is None:
				raise ValueError("TDTChannels stream URL has no metadata")
			parsed = urlsplit(line)
			if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.fragment:
				raise ValueError("Unsupported TDTChannels stream URL")
			entries.append((info[0], info[1], line, options))
			info = None
	if info is not None or not entries:
		raise ValueError("Incomplete or empty TDTChannels playlist")
	return entries


def build_files(entries, epg_dir, occupied=()):
	occupied = set(occupied)
	owners = {}
	bouquet = ["#NAME TDT Channels (La Quay)\n", "# %s\n" % MARKER]
	channels = ElementTree.Element("channels")
	channels.append(ElementTree.Comment(MARKER))
	mapped = set()
	for channel_id, name, url, options in entries:
		identity = "id:" + channel_id.lower() if channel_id else "url:" + url
		digest = hashlib.sha256(identity.encode("utf-8")).digest()
		key = tuple(int.from_bytes(digest[n:n + 2], "big") for n in (0, 2, 4))
		if key in occupied or (key in owners and owners[key] != identity):
			raise ValueError("TDTChannels EPG reference collision for " + name)
		owners[key] = identity
		sid, tsid, onid = key
		path = url
		if options:
			path += "#" + "&".join(key + "=" + value for key, value in options.items())
		ref = "4097:0:1:%X:%X:%X:0:0:0:0:%s:%s" % (
			sid, tsid, onid, encode_reference(path), encode_reference(name))
		bouquet.append("#SERVICE %s\n#DESCRIPTION %s\n" % (ref, name))
		if channel_id and identity not in mapped:
			ElementTree.SubElement(channels, "channel", {"id": ID_PREFIX + channel_id.lower()}).text = ref
			mapped.add(identity)
	source = ElementTree.Element("sources")
	source.append(ElementTree.Comment(MARKER))
	category = ElementTree.SubElement(source, "sourcecat", {"sourcecatname": "TDT Channels (La Quay)"})
	item = ElementTree.SubElement(category, "source", {"type": "gen_xmltv", "nocheck": "1", "channels": CHANNELS})
	ElementTree.SubElement(item, "description").text = SOURCE_DESCRIPTION
	ElementTree.SubElement(item, "url").text = os.path.join(epg_dir, EPG_DATA)
	return (
		"".join(bouquet).encode("utf-8"),
		ElementTree.tostring(channels, encoding="utf-8", xml_declaration=True),
		ElementTree.tostring(source, encoding="utf-8", xml_declaration=True),
	)


def occupied_keys(enigma_dir, epg_dir):
	ref_pattern = re.compile(r"(?:^|[> ])\d+:0:[0-9a-f]+:([0-9a-f]+):([0-9a-f]+):([0-9a-f]+):", re.IGNORECASE | re.MULTILINE)
	lamedb_pattern = re.compile(r"^(?:s:)?([0-9a-f]{1,4}):[0-9a-f]{1,8}:([0-9a-f]{1,4}):([0-9a-f]{1,4}):", re.IGNORECASE | re.MULTILINE)
	result = set()
	for directory in (enigma_dir, epg_dir):
		if not os.path.isdir(directory):
			continue
		for name in os.listdir(directory):
			if name in (BOUQUET, CHANNELS) or not (name.endswith((".tv", ".radio", ".channels.xml")) or name in ("lamedb", "lamedb5")):
				continue
			with open(os.path.join(directory, name), "r", encoding="utf-8", errors="strict") as source:
				data = source.read()
			if name.endswith(".channels.xml") and re.search(r'<channel\s+[^>]*\bid\s*=\s*["\']' + re.escape(ID_PREFIX), data, re.IGNORECASE):
				raise ValueError("TDTChannels XMLTV ID namespace already used in " + name)
			pattern = lamedb_pattern if name in ("lamedb", "lamedb5") else ref_pattern
			for match in pattern.finditer(data):
				result.add(tuple(int(value, 16) & 0xffff for value in match.groups()))
	return result


def atomic_write(path, data):
	directory = os.path.dirname(path)
	fd, temporary = tempfile.mkstemp(prefix=".iptosat-tdt-", dir=directory)
	try:
		with os.fdopen(fd, "wb") as stream:
			stream.write(data)
		os.replace(temporary, path)
	finally:
		if os.path.exists(temporary):
			os.unlink(temporary)


def check_owned(path):
	if os.path.exists(path):
		with open(path, "rb") as stream:
			if MARKER.encode("ascii") not in stream.read(1024):
				raise ValueError("Refusing to overwrite an unmanaged file: " + path)


def check_epg_owned(path):
	if os.path.exists(path):
		with gzip.open(path, "rb") as stream:
			if MARKER.encode("ascii") not in stream.read(4096):
				raise ValueError("Refusing to overwrite unmanaged EPG data: " + path)


def index_data(path, enabled):
	if os.path.exists(path):
		with open(path, "r", encoding="utf-8") as stream:
			lines = stream.readlines()
	else:
		lines = ["#NAME Bouquets (TV)\n"]
	lines = [line for line in lines if line.strip() != BOUQUET_ENTRY.strip()]
	if enabled:
		if lines and not lines[-1].endswith("\n"):
			lines[-1] += "\n"
		lines.append(BOUQUET_ENTRY)
	return "".join(lines).encode("utf-8")


def write_transaction(changes):
	previous = {}
	for path, data in changes:
		if os.path.exists(path):
			with open(path, "rb") as stream:
				previous[path] = stream.read()
		else:
			previous[path] = None
	written = []
	try:
		for path, data in changes:
			if data is None:
				if os.path.exists(path):
					os.unlink(path)
			else:
				atomic_write(path, data)
			written.append(path)
	except OSError as error:
		rollback_errors = []
		for path in reversed(written):
			try:
				if previous[path] is None:
					if os.path.exists(path):
						os.unlink(path)
				else:
					atomic_write(path, previous[path])
			except OSError as rollback_error:
				rollback_errors.append("%s: %s" % (path, rollback_error))
		if rollback_errors:
			raise OSError("%s; rollback failed: %s" % (error, "; ".join(rollback_errors))) from error
		raise


def install(entries, enigma_dir, epg_dir, epg_available, epg_data=None):
	bouquet_path = os.path.join(enigma_dir, BOUQUET)
	channel_path = os.path.join(epg_dir, CHANNELS)
	source_path = os.path.join(epg_dir, SOURCES)
	epg_path = os.path.join(epg_dir, EPG_DATA)
	for path in (bouquet_path, channel_path, source_path):
		check_owned(path)
	check_epg_owned(epg_path)
	bouquet, channels, source = build_files(entries, epg_dir, occupied_keys(enigma_dir, epg_dir))
	changes = []
	epg_ready = epg_available and (epg_data is not None or os.path.exists(epg_path))
	if epg_ready:
		os.makedirs(epg_dir, exist_ok=True)
		if epg_data is not None:
			changes.append((epg_path, epg_data))
		changes.extend(((channel_path, channels), (source_path, source)))
	changes.append((bouquet_path, bouquet))
	index = os.path.join(enigma_dir, "bouquets.tv")
	changes.append((index, index_data(index, True)))
	write_transaction(changes)
	return epg_ready


def uninstall(enigma_dir, epg_dir):
	paths = [os.path.join(enigma_dir, BOUQUET), os.path.join(epg_dir, CHANNELS), os.path.join(epg_dir, SOURCES)]
	for path in paths:
		check_owned(path)
	epg_path = os.path.join(epg_dir, EPG_DATA)
	check_epg_owned(epg_path)
	paths.append(epg_path)
	index = os.path.join(enigma_dir, "bouquets.tv")
	changes = []
	if os.path.exists(index):
		with open(index, "rb") as stream:
			original = stream.read()
		updated = index_data(index, False)
		if updated != original:
			changes.append((index, updated))
	changes.extend((path, None) for path in paths if os.path.exists(path))
	write_transaction(changes)
	return bool(changes)
