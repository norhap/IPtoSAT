import os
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
