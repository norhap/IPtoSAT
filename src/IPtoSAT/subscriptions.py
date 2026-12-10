import hashlib
import json
import os
import shutil
import tempfile
from urllib.parse import urlsplit


EMPTY_PLAYLIST = b'{"playlist": []}\n'


def provider_id(path):
	values = read_config(path)
	host = values["Host"].rstrip("/")
	parsed = urlsplit(host if "://" in host else "http://" + host)
	if parsed.scheme not in ("http", "https") or not parsed.hostname:
		raise ValueError("Invalid subscription host")
	port = parsed.port or (443 if parsed.scheme == "https" else 80)
	identity = json.dumps([parsed.scheme.lower(), parsed.hostname.lower(), port, parsed.path, values["User"]], ensure_ascii=False)
	return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def bouquet_name(config_path, state_path):
	if not os.path.exists(state_path):
		return "iptosat_norhap"
	return "iptosat_norhap_" + provider_id(config_path)[:16]


def _state_changes(state_path, files, current_config, next_config, mode, usercategories, legacy=None, posters=None):
	current = provider_id(current_config)
	target = provider_id(next_config)
	if os.path.exists(state_path):
		with open(state_path, encoding="utf-8") as file:
			state = json.load(file)
		if not isinstance(state, dict):
			raise ValueError("Invalid subscription settings")
	else:
		state = {}
	for key, value in state.items():
		if (not isinstance(key, str) or len(key) != 64 or any(c not in "0123456789abcdef" for c in key)
				or not isinstance(value, dict) or value.get("mode") not in ("live", "vod", "series", "all", "none")
				or not isinstance(value.get("usercategories"), bool)
				or not isinstance(value.get("files"), list)
				or any(name not in files for name in value["files"])):
			raise ValueError("Invalid subscription settings")
	if current != target and current[:16] == target[:16]:
		raise ValueError("Subscription bouquet identifiers collide")
	if any((key != target and key[:16] == target[:16])
			or (key != current and key[:16] == current[:16]) for key in state):
		raise ValueError("Subscription bouquet identifiers collide")
	target_state = state.get(target)
	writes = {}
	deletes = set()
	names = []
	for name, path in files.items():
		stored = state_path + "." + current + "." + name
		if os.path.exists(path):
			writes[stored] = path
			names.append(name)
		else:
			deletes.add(stored)
		if current != target:
			saved = state_path + "." + target + "." + name
			if target_state and name in target_state["files"]:
				if not os.path.isfile(saved):
					raise ValueError("Saved subscription data is missing")
				writes[path] = saved
			elif name == "categories":
				fallback = legacy if not os.path.exists(state_path) and legacy and os.path.exists(legacy) else None
				writes[path] = fallback if target_state is None and fallback else b"null"
			else:
				deletes.add(path)
	state[current] = {"mode": mode, "usercategories": bool(usercategories), "files": names}
	writes[state_path] = json.dumps(state, ensure_ascii=False).encode("utf-8")
	if posters and not os.path.exists(state_path) and os.path.exists(posters):
		legacy_posters = posters + ".legacy"
		if os.path.exists(legacy_posters):
			raise ValueError("Legacy poster index already exists")
		writes[legacy_posters] = posters
	if current == target:
		return writes, deletes, (mode, bool(usercategories))
	if target_state:
		return writes, deletes, (target_state["mode"], target_state["usercategories"])
	return writes, deletes, (mode, False)


def read_config(path):
	values = {}
	with open(path, encoding="utf-8") as file:
		for line in file:
			if "=" in line and not line.lstrip().startswith(("#", ";")):
				key, value = line.split("=", 1)
				values[key.strip()] = value.strip()
	if any(not values.get(key) for key in ("Host", "User", "Pass")):
		raise ValueError("Invalid subscription configuration")
	return values


def validate_playlist(path):
	with open(path, encoding="utf-8") as file:
		data = json.load(file)
	if not isinstance(data, dict) or not isinstance(data.get("playlist"), list):
		raise ValueError("Invalid subscription playlist")


def toggle(active_conf, active_playlist, alternate_conf, alternate_playlist,
		list1_conf, list1_playlist, list2_conf, list2_playlist,
		categories=None, cleanup=(), state=None):
	list1 = os.path.exists(list1_conf)
	list2 = os.path.exists(list2_conf)
	staged = os.path.exists(alternate_conf)
	if sum((list1, list2, staged)) != 1:
		raise ValueError("Subscription files are missing or ambiguous")
	if (list1 or list2) and os.path.exists(alternate_playlist):
		raise ValueError("An unused alternate playlist already exists")
	if list1:
		incoming_conf, incoming_playlist = list1_conf, list1_playlist
		saved_conf, saved_playlist = list2_conf, list2_playlist
	elif list2:
		incoming_conf, incoming_playlist = list2_conf, list2_playlist
		saved_conf, saved_playlist = list1_conf, list1_playlist
	else:
		incoming_conf, incoming_playlist = alternate_conf, alternate_playlist
		saved_conf, saved_playlist = list1_conf, list1_playlist
		if os.path.exists(list2_playlist):
			raise ValueError("An unpaired subscription playlist already exists")
	if os.path.exists(saved_conf) or os.path.exists(saved_playlist):
		raise ValueError("The destination subscription already exists")
	read_config(active_conf)
	read_config(incoming_conf)
	if not os.path.exists(active_playlist):
		raise ValueError("The active subscription playlist is missing")
	if (list1 or list2) and not os.path.exists(incoming_playlist):
		raise ValueError("The saved subscription playlist is missing")
	validate_playlist(active_playlist)
	if os.path.exists(incoming_playlist):
		validate_playlist(incoming_playlist)
	writes = {
		saved_conf: active_conf,
		active_conf: incoming_conf,
		saved_playlist: active_playlist,
		active_playlist: incoming_playlist if os.path.exists(incoming_playlist) else EMPTY_PLAYLIST,
	}
	deletes = {incoming_conf, incoming_playlist}
	selected = None
	if state:
		state_path, files, mode, usercategories = state[:4]
		posters = state[4] if len(state) > 4 else None
		legacy = None
		if categories:
			_, saved, changed = categories
			if os.path.exists(changed) and os.path.exists(saved):
				raise ValueError("Category backups are ambiguous")
			legacy = changed if os.path.exists(changed) else saved
		state_writes, state_deletes, selected = _state_changes(
			state_path, files, active_conf, incoming_conf, mode, usercategories, legacy, posters)
		writes.update(state_writes)
		deletes.update(state_deletes)
		cleanup = tuple(path for path in cleanup if path not in files.values())
	elif categories:
		current, saved, changed = categories
		if os.path.exists(changed):
			if os.path.exists(saved):
				raise ValueError("Category backups are ambiguous")
			writes[current] = changed
			if os.path.exists(current):
				writes[saved] = current
			deletes.add(changed)
		elif os.path.exists(saved):
			writes[current] = saved
			writes[saved] = current if os.path.exists(current) else b"null"
		else:
			if os.path.exists(current):
				writes[saved] = current
			writes[current] = b"null"
	apply_changes(writes, deletes | set(cleanup))
	return selected


def replace_active(active_conf, active_playlist, incoming_conf, incoming_playlist,
		categories=None, cleanup=(), state=None):
	read_config(active_conf)
	read_config(incoming_conf)
	if os.path.exists(incoming_playlist):
		validate_playlist(incoming_playlist)
	writes = {
		active_conf: incoming_conf,
		active_playlist: incoming_playlist if os.path.exists(incoming_playlist) else EMPTY_PLAYLIST,
	}
	selected = None
	deletes = {incoming_conf, incoming_playlist} | set(cleanup)
	if state:
		state_path, files, mode, usercategories = state[:4]
		posters = state[4] if len(state) > 4 else None
		state_writes, state_deletes, selected = _state_changes(
			state_path, files, active_conf, incoming_conf, mode, usercategories, posters=posters)
		writes.update(state_writes)
		deletes = {path for path in deletes if path not in files.values()} | state_deletes
	elif categories:
		writes[categories] = b"null"
	apply_changes(writes, deletes)
	return selected


def _temporary_copy(path, source, kind):
	prefix = ".iptosat-swap-" + kind + "-" + os.path.basename(path) + "-"
	fd, temporary = tempfile.mkstemp(prefix=prefix, dir=os.path.dirname(path))
	try:
		with os.fdopen(fd, "wb") as target:
			if isinstance(source, bytes):
				target.write(source)
			else:
				with open(source, "rb") as original:
					shutil.copyfileobj(original, target)
		if not isinstance(source, bytes):
			shutil.copymode(source, temporary)
		return temporary
	except BaseException:
		os.unlink(temporary)
		raise


def apply_changes(writes, deletes=()):
	"""Apply copies/removals together, restoring originals if a filesystem operation fails."""
	paths = set(writes) | set(deletes)
	backups = {}
	prepared = {}
	changed = []
	retain_backups = False
	try:
		for folder in {os.path.dirname(path) for path in paths}:
			if any(name.startswith(".iptosat-swap-") for name in os.listdir(folder)):
				raise RuntimeError("Subscription recovery files already exist in " + folder)
		for path in paths:
			if os.path.islink(path):
				raise ValueError("Subscription files cannot be symbolic links")
			backups[path] = _temporary_copy(path, path, "backup") if os.path.exists(path) else None
		for path, source in writes.items():
			prepared[path] = _temporary_copy(path, source, "prepared")
		for path, temporary in list(prepared.items()):
			os.replace(temporary, path)
			del prepared[path]
			changed.append(path)
		for path in set(deletes) - set(writes):
			if os.path.exists(path):
				os.unlink(path)
				changed.append(path)
	except (OSError, ValueError):
		failures = []
		for path in reversed(changed):
			backup = backups[path]
			try:
				if backup:
					os.replace(backup, path)
					backups[path] = None
				elif os.path.exists(path):
					os.unlink(path)
			except OSError:
				failures.append(backup or path)
		if failures:
			retain_backups = True
			raise RuntimeError("Rollback failed; retain recovery files: " + ", ".join(failures))
		raise
	finally:
		temporary_files = list(prepared.values())
		if not retain_backups:
			temporary_files += [path for path in backups.values() if path]
		for temporary in temporary_files:
			if os.path.exists(temporary):
				os.unlink(temporary)
