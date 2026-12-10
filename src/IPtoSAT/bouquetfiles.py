import os
import re
import shutil
import tempfile


def encode_reference(value):
	return value.replace("%", "%25").replace(":", "%3a")


def check_owned(path, marker):
	if os.path.exists(path):
		with open(path, "rb") as stream:
			if marker.encode("ascii") not in stream.read(1024):
				raise ValueError("Refusing to overwrite an unmanaged file: " + path)


def index_data(path, entry, enabled):
	if os.path.exists(path):
		with open(path, "r", encoding="utf-8") as stream:
			lines = stream.readlines()
	else:
		lines = ["#NAME Bouquets (TV)\n"]
	lines = [line for line in lines if line.strip() != entry.strip()]
	if enabled:
		if lines and not lines[-1].endswith("\n"):
			lines[-1] += "\n"
		lines.append(entry)
	return "".join(lines).encode("utf-8")


def atomic_write(path, data):
	directory = os.path.dirname(path)
	fd, temporary = tempfile.mkstemp(prefix=".iptosat-", dir=directory)
	try:
		with os.fdopen(fd, "wb") as stream:
			stream.write(data)
		os.replace(temporary, path)
	finally:
		if os.path.exists(temporary):
			os.unlink(temporary)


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


_IPTOSAT_BOUQUET = re.compile(r"userbouquet\.iptosat_norhap(?:_[^/\\]+)?\.tv(?:\.del)?\Z")
_IPTOSAT_REFERENCE = re.compile(
	r'FROM\s+BOUQUET\s+"userbouquet\.iptosat_norhap(?:_[^"/\\]+)?\.tv"', re.IGNORECASE)
_RECOVERY_PREFIX = ".iptosat-bouquets-"


def _iptosat_bouquets(directory):
	return {name for name in os.listdir(directory) if _IPTOSAT_BOUQUET.fullmatch(name)}


def with_iptosat_cleanup(directory, index_path, operation):
	if any(name.startswith(_RECOVERY_PREFIX) for name in os.listdir(directory)):
		raise RuntimeError("Bouquet recovery files exist in " + directory)
	names = _iptosat_bouquets(directory)
	paths = [os.path.join(directory, name) for name in names]
	for path in paths + [index_path]:
		if os.path.islink(path) or (os.path.exists(path) and not os.path.isfile(path)):
			raise ValueError("Invalid bouquet file: " + path)
	index_exists = os.path.exists(index_path)
	if index_exists:
		with open(index_path, "r", encoding="utf-8") as file:
			lines = file.readlines()
		index_data = "".join(line for line in lines if not (
			line.lstrip().startswith("#SERVICE ") and _IPTOSAT_REFERENCE.search(line))).encode("utf-8")
	backup = tempfile.mkdtemp(prefix=_RECOVERY_PREFIX, dir=directory)
	modified = False
	retain = False
	try:
		for path in paths + ([index_path] if index_exists else []):
			shutil.copy2(path, os.path.join(backup, os.path.basename(path)))
		modified = True
		if index_exists:
			atomic_write(index_path, index_data)
		for path in paths:
			os.unlink(path)
		result = operation()
		if result is False:
			raise RuntimeError("Bouquet generation could not complete")
		return result
	except BaseException as error:
		if modified:
			failures = []
			try:
				for name in _iptosat_bouquets(directory) - names:
					os.unlink(os.path.join(directory, name))
			except OSError as rollback_error:
				failures.append(str(rollback_error))
			for path in paths + [index_path]:
				saved = os.path.join(backup, os.path.basename(path))
				try:
					if os.path.exists(saved):
						os.replace(saved, path)
					elif path == index_path and not index_exists and os.path.exists(path):
						os.unlink(path)
				except OSError as rollback_error:
					failures.append(str(rollback_error))
			if failures:
				retain = True
				raise RuntimeError("Bouquet rollback failed; retain recovery files in %s: %s" %
					(backup, "; ".join(failures))) from error
		raise
	finally:
		if not retain:
			shutil.rmtree(backup)
