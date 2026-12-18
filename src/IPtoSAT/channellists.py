import html
import glob
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime
from io import BytesIO
from zipfile import ZipFile


GIOPPYGIO_PAGE = "https://gioppygio.it/enigma2-1.html"
GIOPPYGIO_HEADERS = {"User-Agent": "IPToSAT/2.1"}
_GIOPPYGIO_URL = re.compile(
	r"https://gioppygio\.it/settings/e2/GioppyGio_E2_"
	r"([A-Za-z0-9+_-]+)_(\d{2}-\d{2}-\d{4})\.zip(?![A-Za-z0-9._/-])"
)
_RECOVERY_PREFIX = ".iptosat-list-recovery-"


def sorys_catalog(root):
	if not os.path.isdir(root):
		raise ValueError("Sorys repository directory not found: " + root)
	entries = []
	for directory in sorted(glob.glob(os.path.join(root, "Sorys-*"))):
		if not os.path.isdir(directory):
			continue
		name = os.path.basename(directory)
		date_files = sorted(glob.glob(os.path.join(directory, "*actualizacion*")))
		if len(date_files) > 1:
			raise ValueError("Multiple update dates for " + name)
		if not date_files:
			print("[IPToSAT] No update date for " + name)
			entries.append({"listtype": name})
			continue
		with open(date_files[0], encoding="utf-8") as file:
			date = file.read().strip()
		if not re.fullmatch(r"\d{2}-\d{2}-\d{4}", date):
			raise ValueError("Invalid update date for " + name)
		datetime.strptime(date, "%d-%m-%Y")
		entries.append({"listtype": name + "   " + date})
	if not entries:
		raise ValueError("No Sorys lists found")
	return entries


def is_gioppygio_url(url):
	return isinstance(url, str) and _GIOPPYGIO_URL.fullmatch(url) is not None


def gioppygio_catalog(page):
	page = html.unescape(html.unescape(page))
	entries = []
	seen = set()
	for found in _GIOPPYGIO_URL.finditer(page):
		variant, date = found.groups()
		datetime.strptime(date, "%d-%m-%Y")
		name = "GioppyGio-" + variant.replace("_", "-")
		if name in seen:
			raise ValueError("Duplicate GioppyGio list: " + name)
		seen.add(name)
		entries.append({"listtype": name + "   " + date, "url": found.group(0)})
	if not entries:
		raise ValueError("No GioppyGio lists found")
	return entries


def is_list_file(name):
	return ("/" not in name and "\\" not in name and not name.lower().endswith(".xml")
		and (name in ("lamedb", "lamedb5", "blacklist") or name.startswith("whitelist")
		or name.endswith((".tv", ".radio"))))


def stage_list(data, source, name, directory):
	if source in ("jungle", "sorys"):
		if not re.fullmatch(r"[A-Za-z0-9_.+-]+", name):
			raise ValueError("Invalid channel list name")
	elif source != "gioppygio":
		raise ValueError("Unknown channel list source")
	files = {}
	with ZipFile(BytesIO(data)) as archive:
		for info in archive.infolist():
			parts = info.filename.split("/")
			if source == "gioppygio":
				relative = parts if len(parts) == 1 else []
			elif source == "jungle":
				relative = parts[4:] if len(parts) == 5 and parts[1:4] == [name, "etc", "enigma2"] else []
			else:
				relative = parts[2:] if len(parts) == 3 and parts[1] == name else []
			if len(relative) != 1 or not is_list_file(relative[0]):
				continue
			filename = relative[0]
			if (filename in files or info.flag_bits & 1 or info.file_size > 16 * 1024 * 1024
					or (info.external_attr >> 16) & 0o170000 == 0o120000):
				raise ValueError("Invalid channel list file: " + filename)
			files[filename] = info
		if "lamedb" not in files or "bouquets.tv" not in files or not any(
				filename.startswith("userbouquet.") and filename.endswith(".tv") for filename in files):
			raise ValueError("Incomplete channel list")
		if sum(info.file_size for info in files.values()) > 64 * 1024 * 1024:
			raise ValueError("Channel list is too large")
		contents = {filename: archive.read(info) for filename, info in files.items()}
		if not contents["lamedb"].startswith(b"eDVB services /"):
			raise ValueError("Invalid channel database")
		index = contents["bouquets.tv"]
		references = re.findall(rb'FROM BOUQUET\s+"([^"]+)"', index, re.IGNORECASE)
		if not index.startswith(b"#NAME") or not references:
			raise ValueError("Invalid TV bouquet index")
		for reference in references:
			if reference.decode("utf-8") not in contents:
				raise ValueError("Missing TV bouquet: " + reference.decode("utf-8"))
		for filename, content in contents.items():
			with open(os.path.join(directory, filename), "wb") as target:
				target.write(content)


def install_staged(stage, destination):
	if any(name.startswith(_RECOVERY_PREFIX) for name in os.listdir(destination)):
		raise RuntimeError("Channel list recovery files exist in " + destination)
	new = set(os.listdir(stage))
	if not new or any(not is_list_file(name) or os.path.islink(os.path.join(stage, name))
			or not os.path.isfile(os.path.join(stage, name)) for name in new):
		raise ValueError("Invalid staged channel list")
	old = {name for name in os.listdir(destination) if is_list_file(name)}
	for name in old:
		path = os.path.join(destination, name)
		if os.path.islink(path) or not os.path.isfile(path):
			raise ValueError("Invalid existing channel list file: " + path)
	backup = tempfile.mkdtemp(prefix=_RECOVERY_PREFIX, dir=destination)
	changed = set()
	retain = False
	try:
		for name in old:
			shutil.copy2(os.path.join(destination, name), os.path.join(backup, name))
		for name in old:
			os.unlink(os.path.join(destination, name))
			changed.add(name)
		for name in new:
			changed.add(name)
			shutil.copy2(os.path.join(stage, name), os.path.join(destination, name))
	except OSError as error:
		failures = []
		for name in changed:
			try:
				path = os.path.join(destination, name)
				saved = os.path.join(backup, name)
				if os.path.exists(saved):
					shutil.copy2(saved, path)
				elif os.path.exists(path):
					os.unlink(path)
			except OSError as rollback_error:
				failures.append(str(rollback_error))
		if failures:
			retain = True
			raise OSError("Rollback failed; keep recovery files in %s: %s" %
				(backup, "; ".join(failures))) from error
		raise
	finally:
		if not retain:
			shutil.rmtree(backup)


def main(stage, destination, status):
	try:
		install_staged(stage, destination)
	except (OSError, ValueError, RuntimeError) as error:
		with open(status, "w", encoding="utf-8") as file:
			file.write(str(error))
		print("[IPToSAT] Channel list installation failed: %s" % error)
		return 1
	if os.path.exists(status):
		os.unlink(status)
	shutil.rmtree(stage)
	return 0


if __name__ == "__main__":
	sys.exit(main(*sys.argv[1:]))
