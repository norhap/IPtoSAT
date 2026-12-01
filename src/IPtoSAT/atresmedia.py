import hashlib
import json
import os
import re
from time import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from .bouquetfiles import check_owned, encode_reference, index_data, write_transaction


CANALES = (
	("antena3", "Antena 3"),
	("lasexta", "laSexta"),
	("neox", "Neox"),
	("nova", "Nova"),
	("mega", "Mega"),
	("atreseries", "Atreseries"),
)
BOUQUET = "userbouquet.iptosat_atresmedia.tv"
MARKER = "IPToSAT Atresmedia managed file"
BOUQUET_ENTRY = '#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "%s" ORDER BY bouquet\n' % BOUQUET
MAX_RESPONSE_BYTES = 1024 * 1024
REFRESH_INTERVAL = 3600
EXPIRY_MARGIN = 600


def validate_url(url, host):
	if not isinstance(url, str) or any(character.isspace() for character in url):
		raise ValueError("Invalid official Atresmedia URL")
	parsed = urlsplit(url)
	if parsed.scheme != "https" or parsed.netloc != host or parsed.fragment:
		raise ValueError("Official Atresmedia server or URL format changed")
	return parsed


def download(url, host):
	validate_url(url, host)
	request = Request(url, headers={"User-Agent": "IPToSAT-Atresmedia/1.0"})
	try:
		with urlopen(request, timeout=20) as response:
			validate_url(response.geturl(), host)
			data = response.read(MAX_RESPONSE_BYTES + 1)
	except HTTPError as error:
		raise RuntimeError("Official Atresmedia request: HTTP %d" % error.code) from None
	except URLError:
		raise RuntimeError("Official Atresmedia connection, DNS or TLS failure") from None
	if len(data) > MAX_RESPONSE_BYTES:
		raise ValueError("Official Atresmedia response exceeds the size limit")
	return data.decode("utf-8-sig")


def api(url):
	data = json.loads(download(url, "api.atresplayer.com"))
	if not isinstance(data, dict):
		raise ValueError("Official Atresmedia API format changed")
	return data


def expiry(url, now):
	parsed = validate_url(url, "atres-live.atresmedia.com")
	# Expiry is carried in the signed path published by the official player.
	token = re.match(r"^/([0-9a-f]{40})_[A-Z]{2}_(\d{10})_(\d{10})/", parsed.path)
	if token is None:
		raise ValueError("Cannot determine official Atresmedia link expiry")
	start, end = int(token.group(2)), int(token.group(3))
	if start >= end or start > now + 300 or end <= now + EXPIRY_MARGIN:
		raise ValueError("Official Atresmedia link is not valid long enough; check receiver clock")
	return end


def download_channels():
	entries = []
	for slug, name in CANALES:
		try:
			route = api("https://api.atresplayer.com/client/v1/url?" + urlencode({"href": "/directos/%s/" % slug}))
			page = api(route.get("href"))
			player = api(page.get("urlVideo"))
			sources = player.get("sourcesLive")
			if not isinstance(sources, list):
				raise ValueError("Official API has no live sources")
			url = next((source.get("src") for source in sources
				if isinstance(source, dict) and source.get("type") == "application/vnd.apple.mpegurl"
				and source.get("src")), None)
			if url is None:
				raise ValueError("Official API has no supported HLS source")
			expiry(url, time())
			playlist = download(url, "atres-live.atresmedia.com")
			if not playlist.startswith("#EXTM3U") or not any(
					line.startswith(("#EXT-X-STREAM-INF:", "#EXTINF:")) for line in playlist.splitlines()):
				raise ValueError("Official source did not return a valid HLS playlist")
			entries.append((slug, url))
		except (OSError, ValueError, RuntimeError) as error:
			raise RuntimeError("%s: %s" % (name, error)) from None
	return entries


def service_reference(slug):
	digest = hashlib.sha256(("iptosat.atresmedia." + slug).encode("ascii")).digest()
	sid, tsid, onid = (int.from_bytes(digest[n:n + 2], "big") for n in (0, 2, 4))
	namespace = int.from_bytes(digest[6:10], "big")
	return "4097:0:1:%X:%X:%X:%X:0:0:0:" % (sid, tsid, onid, namespace)


def ensure_epg(epg_dir):
	channel_name, source_name = "iptosat.channels.xml", "iptosat.sources.xml"
	channel_path = os.path.join(epg_dir, channel_name)
	source_path = os.path.join(epg_dir, source_name)
	with open(os.path.join(os.path.dirname(__file__), channel_name), "rb") as stream:
		bundled = stream.read()
	changes = []
	try:
		references = {service_reference(slug).lower() for slug, name in CANALES}
		required = [channel for channel in ElementTree.fromstring(bundled).findall("channel")
			if channel.text and any(channel.text.lower().startswith(ref) for ref in references)]
		if len(required) != len(CANALES):
			raise ValueError("Incomplete bundled Atresmedia EPG channel map")
		if os.path.exists(channel_path):
			with open(channel_path, "rb") as stream:
				current = stream.read()
			root = ElementTree.fromstring(current)
			if root.tag != "channels":
				raise ValueError("Invalid IPToSAT EPG channel map root")
			mapped = {":".join(channel.text.strip().lower().split(":")[:10]) + ":"
				for channel in root.findall("channel") if channel.text}
			missing = [channel for channel in required
				if not any(channel.text.lower().startswith(ref) for ref in mapped)]
			if missing:
				before, closing, after = current.rpartition(b"</channels>")
				if not closing:
					raise ValueError("Cannot locate IPToSAT EPG channel map closing tag")
				additions = b"\n<!-- Atresmedia / Atresplayer - directos oficiales | EPGShare ES1 -->\n"
				additions += b"".join(ElementTree.tostring(channel, encoding="utf-8") for channel in missing)
				updated = before + additions + closing + after
				if len(ElementTree.fromstring(updated).findall("channel")) != len(root.findall("channel")) + len(missing):
					raise ValueError("Updating Atresmedia EPG changed the channel map structure")
				changes.append((channel_path, updated))
		else:
			changes.append((channel_path, bundled))
	except ElementTree.ParseError as error:
		raise ValueError("Invalid IPToSAT EPG channel map: %s" % error) from error
	if not os.path.exists(source_path):
		with open(os.path.join(os.path.dirname(__file__), source_name), "rb") as stream:
			changes.append((source_path, stream.read()))
	if changes:
		os.makedirs(epg_dir, exist_ok=True)
		write_transaction(changes)
	return bool(changes)


def build_bouquet(entries, now):
	if [slug for slug, url in entries] != [slug for slug, name in CANALES]:
		raise ValueError("Incomplete or unexpected Atresmedia channel list")
	expires = min(expiry(url, now) for slug, url in entries)
	lines = ["#NAME Atresmedia - directos oficiales\n", "# %s\n" % MARKER, "# Expires: %d\n" % expires]
	for (slug, url), (channel, name) in zip(entries, CANALES):
		ref = service_reference(slug) + encode_reference(url) + ":" + encode_reference(name)
		lines.append("#SERVICE %s\n#DESCRIPTION %s\n" % (ref, name))
	return "".join(lines).encode("utf-8"), expires


def install(entries, enigma_dir):
	bouquet_path = os.path.join(enigma_dir, BOUQUET)
	check_owned(bouquet_path, MARKER)
	bouquet, expires = build_bouquet(entries, time())
	index = os.path.join(enigma_dir, "bouquets.tv")
	write_transaction(((bouquet_path, bouquet), (index, index_data(index, BOUQUET_ENTRY, True))))
	return expires


def uninstall(enigma_dir):
	bouquet_path = os.path.join(enigma_dir, BOUQUET)
	check_owned(bouquet_path, MARKER)
	index = os.path.join(enigma_dir, "bouquets.tv")
	changes = []
	if os.path.exists(index):
		with open(index, "rb") as stream:
			original = stream.read()
		updated = index_data(index, BOUQUET_ENTRY, False)
		if updated != original:
			changes.append((index, updated))
	if os.path.exists(bouquet_path):
		changes.append((bouquet_path, None))
	write_transaction(changes)
	return bool(changes)
