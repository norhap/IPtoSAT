from enigma import iPlayableService, iServiceInformation, iFrontendInformation, eDVBDB, eTimer, eActionMap, gRGB, eConsoleAppContainer, eServiceReference, getBestPlayableServiceReference, getDesktop
from boxbranding import getBoxType  # MODEL import from getBoxType for all images OE
from requests import get
from process import ProcessList
from urllib.request import urlopen, Request
from urllib.parse import unquote, urlparse, urlsplit, urlunsplit
from twisted.web.client import getPage
from twisted.internet import reactor
from twisted.internet.threads import deferToThread
from datetime import datetime
from json import dump, loads
from glob import glob
from os import listdir, makedirs, remove, unlink, symlink, replace
from os.path import join, exists, getmtime, normpath, islink, splitext, basename, dirname
from configparser import ConfigParser
from io import BytesIO
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import sleep, localtime, mktime, time
from shutil import move, copy
from re import search, sub, match
from sys import stdout, maxsize
from RecordTimer import RecordTimerEntry
from ServiceReference import ServiceReference
from timer import TimerEntry
from Tools.Directories import SCOPE_CONFIG, SCOPE_PLUGINS, fileContains, fileExists, isPluginInstalled, resolveFilename
from Tools.StbHardware import getFPWasTimerWakeup
from Tools.Notifications import AddPopup
from Plugins.Plugin import PluginDescriptor
from Components.config import config, getConfigListEntry, ConfigClock, ConfigSelection, ConfigYesNo, ConfigText, ConfigSubsection, ConfigEnableDisable, ConfigSubDict
from Components.ActionMap import ActionMap
from Components.ServiceEventTracker import ServiceEventTracker
from Components.ConfigList import ConfigListScreen
from Components.MenuList import MenuList
from Components.Label import Label
from Components.SystemInfo import BoxInfo, SystemInfo
from Components.Sources.StaticText import StaticText
from Components.Console import Console
from Components.Harddisk import harddiskmanager
from Screens.Screen import Screen
from Screens.ChannelSelection import ChannelSelectionBase
from Screens.MessageBox import MessageBox
from Screens.ChoiceBox import ChoiceBox
from Screens.Standby import TryQuitMainloop
from Screens.Toast import Toast
from .epgchannels import ensureSportsEPGChannels, updateEPGChannelIds
from . import atresmedia, tdtchannels
from .vodposters import MARKED_CATEGORIES, POSTER_INDEX, image_url, marked_categories, read_json, save_json, service_key
from .categories import SELECTION_FILE, category_map, category_matchers, current_provider, entries, excluded_bouquets, fetch_catalog, match_category, read_selections, remove_excluded_entries, save_provider
import NavigationInstance

refSat = None
epg_candidate_channel = None
notresetchannels = False
clearCacheEPG = False
timerupdatecategories = None
bouquet_update = None
manual_m3u_job = None
tdtchannels_timer = None
atresmedia_timer = None

# HTTPS twisted client
try:
	from twisted.internet import ssl
	from twisted.internet._sslverify import ClientTLSOptions
	sslverify = True
except ImportError:
	sslverify = False

if sslverify:
	class SSLFactory(ssl.ClientContextFactory):
		def __init__(self, hostname=None, count=0):
			self.hostname = hostname
			self.count = count  # apply count attributes for builtins ClientTLSOptions

		def getContext(self):
			context = self._contextFactory(self.method)
			if self.hostname and self.count:
				ClientTLSOptions(self.hostname, self.count, context)
			return context
# END HTTPS twisted client


def playersList():
	if not fileExists('/var/lib/dpkg/status'):
		# Fixed DreamOS by. audi06_19 , gst-play-1.0
		return [("exteplayer3", "ExtEplayer3"), ("gstplayer", "GstPlayer"),]
	else:
		return [("gst-play-1.0", "OE-2.5 Player"), ("exteplayer3", "ExtEplayer3"),]


LANGUAGE_PATH = resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/languages")
lang = config.osd.language.value[:-3] if fileContains(LANGUAGE_PATH, "[" + config.osd.language.value[:-3] + "]") else "en"
language = ConfigParser()
language.read(LANGUAGE_PATH, encoding="utf8")
screenWidth = getDesktop(0).size().width()
MODEL = getBoxType()
PLAYLIST_PATH = resolveFilename(SCOPE_CONFIG, "iptosat.json")
CHANNELS_LISTS_PATH = resolveFilename(SCOPE_CONFIG, "iptosatchlist.json")
SUSCRIPTION_USER_DATA = resolveFilename(SCOPE_CONFIG, "suscriptiondata")
EPG_CHANNELS_XML = resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/iptosat.channels.xml")
EPG_SOURCES_XML = resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/iptosat.sources.xml")
EPG_CONFIG = resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/epgimport.conf")
FOLDER_EPGIMPORT = "/etc/epgimport/"
ENIGMA2_PATH = "/etc/enigma2"
EPG_IMPORT_CONFIG = ENIGMA2_PATH + "/epgimport.conf"
EPG_IMPORT_CONFIG_BACK = ENIGMA2_PATH + "/epgimport.conf.back"
REFERENCES_FILE = resolveFilename(SCOPE_CONFIG, "iptosatreferences")
CONFIG_PATH_CATEGORIES = resolveFilename(SCOPE_CONFIG, "iptosatcategories.json")
WILD_CARD_ALL_CATEGORIES = resolveFilename(SCOPE_CONFIG, "iptosatcatall")
WILD_CARD_CATYOURLIST = resolveFilename(SCOPE_CONFIG, "iptosatyourcatall")
ALL_CATEGORIES = resolveFilename(SCOPE_CONFIG, "iptosatcategoriesall.json")
CATEGORIES_TIMER_OK = "/home/root/logs/timercatiptosat.log"
TIMER_OK = ""
CATEGORIES_TIMER_ERROR = "/home/root/logs/timercatiptosat_error.log"
TIMER_ERROR = ""
USER_LIST_CATEGORIE_CHOSEN = ""
USER_EDIT_CATEGORIE = ""
CONFIG_PATH = resolveFilename(SCOPE_CONFIG, "iptosat.conf")
SOURCE_PATH = resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT")
VERSION_PATH = resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/version")
IPToSAT_EPG_PATH = resolveFilename(SCOPE_CONFIG, "userbouquet.iptosat_epg.tv")
FILE_IPToSAT_EPG = "userbouquet.iptosat_epg.tv"
BOUQUETS_TV = resolveFilename(SCOPE_CONFIG, "bouquets.tv")
BOUQUET_IPTV_NORHAP = resolveFilename(SCOPE_CONFIG, "userbouquet.iptosat_norhap.tv")
WILD_CARD_EPG_FILE = resolveFilename(SCOPE_CONFIG, "wildcardepg")
WILD_CARD_BOUQUETSTV = resolveFilename(SCOPE_CONFIG, "wildcardbouquetstv")
ENIGMA2_PATH_LISTS = resolveFilename(SCOPE_CONFIG)
FILES_TUXBOX = "/etc/tuxbox"
FOLDER_OSCAM = ""
SCRIPT_OSCAM = ""
FILES_TUXBOX_CONFIG = "/etc/tuxbox/config"
USR_SCRIPT = "/usr/script"
ETC_INITD = "/etc/init.d"
PICON_FLASH_PATH = "/usr/share/enigma2/picon"

if isPluginInstalled("EPGImport") and not exists(FOLDER_EPGIMPORT + "iptosat.channels.xml") and exists(FOLDER_EPGIMPORT + "rytec.sources.xml") and lang == "es":
	eConsoleAppContainer().execute('cp -f ' + EPG_CHANNELS_XML + " " + FOLDER_EPGIMPORT + ' ; cp -f ' + EPG_SOURCES_XML + " " + FOLDER_EPGIMPORT)

if exists(FILES_TUXBOX_CONFIG):
	for oscamfolder in [x for x in listdir(FILES_TUXBOX_CONFIG) if "oscam" in x]:
		FOLDER_OSCAM = FILES_TUXBOX_CONFIG + "/" + oscamfolder
		continue
if BoxInfo.getItem("distro") != "openspa":
	for oscamscript in [x for x in listdir(ETC_INITD) if "softcam.oscam" in x]:
		SCRIPT_OSCAM = ETC_INITD + "/" + oscamscript
		continue
elif exists(USR_SCRIPT):
	for oscamscript in [x for x in listdir(USR_SCRIPT) if "Oscam" in x]:
		SCRIPT_OSCAM = USR_SCRIPT + "/" + oscamscript
		continue

RESTART_OSCAM = str(SCRIPT_OSCAM) + " stop && " + str(SCRIPT_OSCAM) + " start"
OSCAM_PATH = FOLDER_OSCAM + "/"
OSCAM_SERVER = OSCAM_PATH + "oscam.server"
OSCAM_SERVICES = OSCAM_PATH + "oscam.services"
OSCAM_CARD = OSCAM_PATH + "oscam.services.card"
OSCAM_NO_CARD = OSCAM_PATH + "oscam.services.no.card"
OSCAM_SERVICES_IPTOSAT = resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/oscam.services.no.card")
OSCAM_SERVICES_CARD = resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/oscam.services.card")
TOKEN_ZEROTIER = "/var/lib/zerotier-one/authtoken.secret"
FOLDER_TOKEN_ZEROTIER = "/var/lib/zerotier-one"

config.plugins.IPToSAT = ConfigSubsection()
config.plugins.IPToSAT.enable = ConfigYesNo(default=True) if fileContains(PLAYLIST_PATH, '"sref": "') else ConfigYesNo(default=False)
config.plugins.IPToSAT.mainmenu = ConfigYesNo(default=False)
config.plugins.IPToSAT.showuserdata = ConfigYesNo(default=True)
config.plugins.IPToSAT.usercategories = ConfigYesNo(default=False)
config.plugins.IPToSAT.tdtchannels = ConfigYesNo(default=False)
config.plugins.IPToSAT.atresmedia = ConfigYesNo(default=False)
config.plugins.IPToSAT.deletecategories = ConfigYesNo(default=False)
config.plugins.IPToSAT.autotimerbouquets = ConfigYesNo(default=True)
config.plugins.IPToSAT.player = ConfigSelection(default="exteplayer3", choices=playersList())
config.plugins.IPToSAT.assign = ConfigSelection(choices=[("1", language.get(lang, "34"))], default="1")
config.plugins.IPToSAT.typecategories = ConfigSelection(choices=[("live", language.get(lang, "148")), ("vod", language.get(lang, "149")), ("series", language.get(lang, "150")), ("all", language.get(lang, "157")), ("none", language.get(lang, "158"))], default="live")
config.plugins.IPToSAT.playlist = ConfigSelection(choices=[("1", language.get(lang, "34"))], default="1")
config.plugins.IPToSAT.categories = ConfigSelection(choices=[("1", language.get(lang, "34"))], default="1")
config.plugins.IPToSAT.vodcategories = ConfigSelection(choices=[("1", language.get(lang, "34"))], default="1")
config.plugins.IPToSAT.installchannelslist = ConfigSelection(choices=[("1", language.get(lang, "34"))], default="1")
config.plugins.IPToSAT.domain = ConfigText(default="http://domain", fixed_size=False)
config.plugins.IPToSAT.serverport = ConfigText(default="80", fixed_size=False)
config.plugins.IPToSAT.username = ConfigText(default=language.get(lang, "113"), fixed_size=False)
config.plugins.IPToSAT.password = ConfigText(default=language.get(lang, "114"), fixed_size=False)
config.plugins.IPToSAT.networkidzerotier = ConfigText(default=language.get(lang, "188"), fixed_size=False)
config.plugins.IPToSAT.timebouquets = ConfigClock(default=64800)
config.plugins.IPToSAT.timebouquetsdeepstandby = ConfigYesNo(default=False)
config.plugins.IPToSAT.deepstandby = ConfigYesNo(default=False)
"""
Card timer, unused code.
if BoxInfo.getItem("distro") in ("norhap", "openspa"):
	config.plugins.IPToSAT.sequencetimers = ConfigYesNo(default=False)
	config.plugins.IPToSAT.timerscard = ConfigYesNo(default=False)
	config.plugins.IPToSAT.timecardon = ConfigSubDict()
	config.plugins.IPToSAT.timecardoff = ConfigSubDict()
	config.plugins.IPToSAT.cardday = ConfigSubDict()
	for day in range(0, 2):
		config.plugins.IPToSAT.cardday[day] = ConfigEnableDisable(default=False)
		config.plugins.IPToSAT.timecardon[day] = ConfigClock(default=((23 * 60) * 60))
		config.plugins.IPToSAT.timecardoff[day] = ConfigClock(default=((20 * 60 + 5) * 60))
	for day in range(1, 5):
		config.plugins.IPToSAT.cardday[day] = ConfigEnableDisable(default=False)
		config.plugins.IPToSAT.timecardon[day] = ConfigClock(default=((23 * 60) * 60))
		config.plugins.IPToSAT.timecardoff[day] = ConfigClock(default=((19 * 60 + 30) * 60))
	for day in range(5, 7):
		config.plugins.IPToSAT.cardday[day] = ConfigEnableDisable(default=False)
		config.plugins.IPToSAT.timecardon[day] = ConfigClock(default=((23 * 60) * 60))
		config.plugins.IPToSAT.timecardoff[day] = ConfigClock(default=((11 * 60) * 60))
END Card timer, unused code.
"""


def getChannelOnFallbackTuner():
	channelOnFallbackTuner = False
	try:
		service = NavigationInstance.instance.getCurrentService()
		ref = NavigationInstance.instance.getCurrentlyPlayingServiceReference().toString()
		if service:
			info = service and service.info()
			if info:
				FeInfo = service and service.frontendInfo()
				if FeInfo:
					SNR = FeInfo.getFrontendInfo(iFrontendInformation.signalQuality)
					AGC = FeInfo.getFrontendInfo(iFrontendInformation.signalPower)
					if not SNR and not AGC and "http" not in ref and config.usage.remote_fallback_enabled.value:
						channelOnFallbackTuner = True
	except Exception:
		return False
	return channelOnFallbackTuner


def getTokenZerotier():
	with open(TOKEN_ZEROTIER, "r") as token:
		return token.read()


def getDataZerotier(data):
	try:
		network = get("http://127.0.0.1:9993/" + data, headers={'X-ZT1-Auth': getTokenZerotier(), 'Content-Type': 'application/json'}).text
		return network
	except Exception:
		return None


def checkZerotierMember():
	try:
		zerotierdata = getDataZerotier("network")
		if not zerotierdata:
			return False
		zerotierdata = loads(zerotierdata)
		if not isinstance(zerotierdata, list):
			return False
		for data in zerotierdata:
			if not isinstance(data, dict):
				continue
			status = data.get("status")
			return True if str(status).upper() == "OK" else False
		return False
	except Exception:
		return False


def typeselectcategorie():
	if config.plugins.IPToSAT.typecategories.value == "live":
		USER_LIST_CATEGORIE_CHOSEN = language.get(lang, "133") + " " + '"' + language.get(lang, "148") + '"'
	elif config.plugins.IPToSAT.typecategories.value == "vod":
		USER_LIST_CATEGORIE_CHOSEN = language.get(lang, "133") + " " + '"' + language.get(lang, "149") + '"'
	elif config.plugins.IPToSAT.typecategories.value == "series":
		USER_LIST_CATEGORIE_CHOSEN = language.get(lang, "133") + " " + '"' + language.get(lang, "150") + '"'
	else:
		USER_LIST_CATEGORIE_CHOSEN = language.get(lang, "163") + " " + '"' + language.get(lang, "157") + '"'
	return USER_LIST_CATEGORIE_CHOSEN


def trace_error():
	import traceback
	try:
		traceback.print_exc(file=stdout)
		traceback.print_exc(file=open('/tmp/IPToSAT.log', 'a'))
	except Exception:
		pass


def log(data):
	now = datetime.now().strftime('%Y-%m-%d %H:%M')
	open('/tmp/IPToSAT.log', 'a').write(now + ' : ' + str(data) + '\r\n')


def logEPGChannelIdReport(report):
	for old_id, new_id in report["updated"]:
		log("EPGImport channel ID updated: %s -> %s; service reference preserved" % (old_id, new_id))
	for old_id, candidates in report["ambiguous"].items():
		log("EPGImport channel ID left unchanged (ambiguous): %s -> %s" % (old_id, ", ".join(candidates)))


def getversioninfo():
	currversion = '1.0'
	if exists(VERSION_PATH):
		try:
			with open(VERSION_PATH, 'r') as versionread:
				version = versionread.readlines()
				for line in version:
					if 'version' in line:
						currversion = line.split('=')[1].strip()
		except Exception:
			pass
	return (currversion)


VERSION = getversioninfo()


def parseColor(s):
	return gRGB(int(s[1:], 0x10))


def getPlaylist():
	if fileExists(PLAYLIST_PATH):
		with open(PLAYLIST_PATH, 'r') as f:
			try:
				return loads(f.read())
			except ValueError:
				trace_error()
	else:
		return None


def getCategories():
	if exists(SELECTION_FILE):
		entry = read_selections().get(current_provider(config.plugins.IPToSAT))
		if entry is None:
			raise ValueError("No category catalog for this subscription")
		kind = config.plugins.IPToSAT.typecategories.value
		return category_map(entry, kind) if kind != "none" else {}
	if fileExists(CONFIG_PATH_CATEGORIES):
		with open(CONFIG_PATH_CATEGORIES, 'r') as f:
			try:
				return loads(f.read())
			except ValueError:
				trace_error()
	else:
		return None


def categoriesAvailable():
	if config.plugins.IPToSAT.typecategories.value == "none":
		return False
	if exists(SELECTION_FILE):
		getCategories()
		return True
	return not fileContains(CONFIG_PATH_CATEGORIES, "null") and fileContains(CONFIG_PATH_CATEGORIES, ":")


def categoriesUpdateInProgress():
	return manual_m3u_job is not None or (timerupdatecategories is not None and timerupdatecategories.updating)


def getChannelsLists():
	if fileExists(CHANNELS_LISTS_PATH):
		with open(CHANNELS_LISTS_PATH, 'r') as f:
			try:
				return loads(f.read())
			except ValueError:
				trace_error()
	else:
		return None


def addBouquetsTVEntry(favorite_name):
	bouquets_tv_path = "/etc/enigma2/bouquets.tv"
	content_bouquets_tv = '#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "userbouquet.{}.tv" ORDER BY bouquet\n'.format(favorite_name)
	if not exists(bouquets_tv_path):
		with open(bouquets_tv_path, "w") as bouquets_tv_file:
			bouquets_tv_file.write(content_bouquets_tv)
			bouquets_tv_file.write("\n")
		return
	with open(bouquets_tv_path, "r") as bouquets_tv_file:
		lines = bouquets_tv_file.readlines()
	if lines and not lines[-1].strip():
		lines.pop()
	if content_bouquets_tv not in lines:
		with open(bouquets_tv_path, "w") as bouquets_tv_file:
			for line in lines:
				bouquets_tv_file.write(line)
				if not line.strip():
					break
			bouquets_tv_file.write(content_bouquets_tv.strip())
			bouquets_tv_file.write("\n")
			bouquets_tv_file.writelines(lines[len(lines) - (len(lines) - lines.index(line)) + 1:])


def removeAccents(text):
	accent_replacements = {
		'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u',
		'Á': 'A', 'É': 'E', 'Í': 'I', 'Ó': 'O', 'Ú': 'U',
		'ü': 'u', 'Ü': 'U', 'ñ': 'n', 'Ñ': 'N'
	}
	for original, replacement in accent_replacements.items():
		text = text.replace(original, replacement)
	return text


def cleanChannelName(channel_name):
	cleaned_name = removeAccents(channel_name.lower())
	return sub(r'\W+', '', cleaned_name)


TDT_EPG_REFERENCES = {
	"la1": "100", "la2": "101", "antena3": "102", "cuatro": "103",
	"telecinco": "104", "lasexta": "105", "laseptima": "106",
	"fdf": "107", "energy": "108", "dmax": "109", "divinity": "10A",
	"nova": "10B", "neox": "10C", "mega": "10D", "bemad": "10E",
	"a3series": "10F", "dkisstv": "110", "24horas": "111",
	"trece": "112", "ten": "113", "golplay": "114", "realmadridtv": "115",
	"7rm": "116", "7tvandalucia": "117", "tv3": "118", "esport3": "119",
	"ib3global": "11A", "super333": "11B", "324": "11C",
	"canalsur": "11D", "aragontv": "11E", "apunt": "11F",
	"telemadrid": "120", "galiciatv": "121", "galiciatv2": "122",
	"cmmtv": "123", "etb1": "124", "etb2": "125", "tvcanaria": "126",
	"ondacadiztv": "127", "extremaduratv": "128",
}

IPTV_EPG_REFERENCES = {
	"iberalia100caza": "129", "iberaliacaza": "129",
	"iberalia100pesca": "12A", "iberaliapesca": "12A",
	"onetorotv": "12B", "torole": "12C", "ubeat": "12D",
	"horsetv": "12E", "escapatv": "12F", "motoadv": "130",
	"betistv": "131", "squirrel2": "132", "vintv": "133",
	"disneych": "134", "disneychannel": "134", "clantve": "135",
	"boing": "136",
	"teledeporte": "13E", "squirrel": "13F",
	"mytimemovienetwork": "140", "redbulltv": "141",
	"surfchannel": "142", "rallytv": "143", "rallytvwrc": "143",
	"mpopup1": "144", "mpopup2": "145",
	"33": "146", "3catinfo": "147", "andaluciatelevision": "148",
	"andorratelevisio": "149", "apuntinternet": "14A",
	"beteve": "14C", "canal4tenerife": "14D", "canal7televalencia": "14E",
	"canalextremadurasat": "14F",
	"cyltvglobal": "151", "distritotv": "152", "eitbbasque": "153",
	"elche7tv": "154", "eltreceinternacional": "155", "estutele": "156",
	"etb1on": "157", "etb2on": "158", "etb3": "159", "etb4": "15A",
	"huelvatv": "15B", "ib3": "15C", "informaciontv": "15D",
	"la1canarias": "15E", "la1catalunya": "15F", "la2canarias": "160",
	"la2catalunya": "161", "la7": "162", "la7rioja": "163",
	"la8burgos": "164", "la8": "165", "laochomediterraneo": "166",
	"laotra": "167", "levantetv": "168", "mirametv": "169",
	"navarratelevision": "16A", "ondaalgecirastv": "16B",
	"pirineustv": "16C", "populartvregiondemurcia": "16D", "teleelx": "16E",
	"telemadridinternacional": "16F", "tpa": "170", "tv3cat": "171",
	"tvgeuropa": "172", "solmusica": "173", "canaldelasestrellaseuropa": "174",
	"myzen": "175", "myzentv": "175", "viajesysabores": "176",
	"vivircongatos": "177", "vivirconperros": "178",
}

SPORTS_EPG_REFERENCES = {
	"laliga": "179", "laligatv": "179", "mlaliga": "179", "mlaligatv": "179",
	"laliga2": "17A", "laligatv2": "17A", "mlaliga2": "17A", "mlaligatv2": "17A",
	"laliga3": "17B", "laligatv3": "17B", "mlaliga3": "17B", "mlaligatv3": "17B",
	"laliga4": "17C", "laligatv4": "17C", "mlaliga4": "17C", "mlaligatv4": "17C",
	"daznlaliga": "17D", "daznlaliga2": "17E",
	"ligahypermotion": "17F", "laligahypermotion": "17F", "laligatvhypermotion": "17F",
	"ligahypermotion2": "180", "laligahypermotion2": "180", "laligatvhypermotion2": "180",
	"ligahypermotion3": "181", "laligahypermotion3": "181", "laligatvhypermotion3": "181",
	"laligatvbar": "182", "laligatvbar2": "183", "laligatvbar3": "184",
	"laligatvbar4": "185", "laligatvbar5": "186",
	"primerafederacion": "187", "movistarprimerafederacion": "187", "mprimerafederacion": "187",
	"ligadecampeones": "188", "ligacampeones": "188", "lcampeones": "188",
	"mligadecampeones": "188", "mligacampeones": "188", "mlcampeones": "188",
	"ligadecampeones2": "189", "ligacampeones2": "189", "lcampeones2": "189", "lcampeon2": "189",
	"mligadecampeones2": "189", "mligacampeones2": "189", "mlcampeones2": "189", "mlcampeon2": "189",
	"ligadecampeones3": "18A", "ligacampeones3": "18A", "lcampeones3": "18A", "lcampeon3": "18A",
	"mligadecampeones3": "18A", "mligacampeones3": "18A", "mlcampeones3": "18A", "mlcampeon3": "18A",
	"ligadecampeones4": "18B", "ligacampeones4": "18B", "lcampeones4": "18B", "lcampeon4": "18B",
	"mligadecampeones4": "18B", "mligacampeones4": "18B", "mlcampeones4": "18B", "mlcampeon4": "18B",
	"ligadecampeoneshdr": "18C", "ligacampeoneshdr": "18C", "lcampeoneshdr": "18C",
	"mligadecampeoneshdr": "18C", "mligacampeoneshdr": "18C", "mlcampeoneshdr": "18C",
}


def cleanIptvDisplayName(channel_name):
	name = sub(r'(?i)^ES(?:\*+)?\s*(?:\||:)\s*', '', channel_name.strip())
	name = sub(r'(?i)\s*\(ES\)$', '', name)
	return sub(r'(?i)\s*(?:UHD|FHD|HD|SD)$', '', name)


def findSubscriptionChannels(channel_name, channels):
	target = cleanChannelName(cleanIptvDisplayName(channel_name))
	if not target:
		return []
	exact = []
	numbered = []
	for channel in channels:
		name = cleanChannelName(cleanIptvDisplayName(str(channel["name"])))
		entry = (str(channel["name"]), str(channel["stream_id"]))
		if name == target:
			exact.append(entry)
		elif len(target) >= 4 and not target[-1].isdigit() and sub(r'\d+$', '', name) == target:
			numbered.append(entry)
	return exact + numbered


def searchAllSubscriptionChannels(data, channel_name):
	channels = loads(data)
	if not isinstance(channels, list):
		raise ValueError("Invalid live streams response")
	return findSubscriptionChannels(channel_name, channels)


def isMovistarChannel(channel_name):
	return bool(match(r'(?i)^(?:M[+.]|MOVISTAR(?:\b|\+))', cleanIptvDisplayName(channel_name)))


def normalizeMovistarName(channel_name):
	name = cleanIptvDisplayName(channel_name)
	if match(r'(?i)^movistar\s*(?:\+|plus)$', name):
		return "movistarplus"
	name = sub(r'(?i)^movistar(?:\s*\+|\s+plus)?\s*', 'm', name)
	return cleanChannelName(name)


def buildMovistarReferenceIndex(satellite_reference):
	index = {}
	for name, reference in satellite_reference.items():
		if not name.startswith("m"):
			continue
		quality = "hd" if name.endswith("hd") else "sd" if name.endswith("sd") else "base"
		key = normalizeMovistarName(name[:-2] if quality != "base" else name)
		index.setdefault(key, {}).setdefault(quality, []).append(reference)
	return index


def findMovistarReference(channel_name, index):
	suffix = search(r'(?i)(UHD|FHD|HD|SD)\s*$', channel_name)
	quality = suffix.group(1).lower() if suffix else "base"
	choices = index.get(normalizeMovistarName(channel_name), {})
	preferences = ("hd", "base", "sd") if quality in ("hd", "fhd", "uhd") else ("sd", "base", "hd")
	for preference in preferences:
		candidates = choices.get(preference, [])
		if candidates:
			if len({candidate[0] for candidate in candidates}) == 1:
				return candidates[0]
			log("EPG satellite reference is ambiguous for %s (%s)" % (channel_name, preference))
			return None
	return None


def satelliteReferenceMatchesChannel(channel_name, reference):
	sat_name = ServiceReference(reference).getServiceName()
	if isMovistarChannel(channel_name):
		name = normalizeMovistarName(channel_name)
		sat_name = normalizeMovistarName(sat_name) if sat_name and isMovistarChannel(sat_name) else ""
	else:
		name = cleanChannelName(cleanIptvDisplayName(channel_name))
		sat_name = cleanChannelName(cleanIptvDisplayName(sat_name)) if sat_name else ""
	if sat_name and (sat_name == name or {sat_name, name} == {"scifi", "syfy"}):
		return True
	log("EPG satellite reference does not match %s: %s" % (channel_name, reference))
	return False


def getTdtEPGReference(channel_name):
	name = cleanIptvDisplayName(channel_name)
	tsid = TDT_EPG_REFERENCES.get(cleanChannelName(name))
	if tsid is not None:
		return "4097:0:1:7000:%s:FFFE:C00000:0:0:0:" % tsid
	return None


def getIptvEPGReference(channel_name):
	name = cleanIptvDisplayName(channel_name)
	key = normalizeMovistarName(name) if isMovistarChannel(name) else cleanChannelName(name)
	tsid = IPTV_EPG_REFERENCES.get(key)
	if tsid is not None:
		return "4097:0:1:7000:%s:FFFE:C00000:0:0:0:" % tsid
	return None


def getSportsEPGReference(channel_name):
	name = cleanIptvDisplayName(channel_name)
	name = sub(r'(?i)\s+(?:satelite|satélite|orange|fibra)$', '', name)
	key = normalizeMovistarName(name) if isMovistarChannel(name) else cleanChannelName(name)
	tsid = SPORTS_EPG_REFERENCES.get(key)
	if tsid is not None:
		return "4097:0:1:7000:%s:FFFE:C00000:0:0:0:" % tsid
	return None


def isSportsEPGFamily(channel_name):
	name = cleanIptvDisplayName(channel_name)
	key = normalizeMovistarName(name) if isMovistarChannel(name) else cleanChannelName(name)
	return key.startswith(("laliga", "ligahypermotion", "mlaliga", "daznlaliga", "primerafederacion", "mprimerafederacion",
		"ligadecampeones", "ligacampeones", "lcampeones", "lcampeon", "mligadecampeones", "mligacampeones", "mlcampeones", "mlcampeon"))


def isValidName(name):
	return bool(match(r'^[\w\s#]+$', name))


def loadSatelliteReference(file_path):
	with open(file_path, "r") as file:
		data = {}
		for line in file.readlines():
			try:
				parts = line.strip().split("-->")
				if len(parts) == 4:
					name, ref, display_name, order = parts
					order = int(order)
				elif len(parts) == 3:
					name, ref, display_name_or_order = parts
					try:
						order = int(display_name_or_order)
						display_name = None
					except ValueError:
						display_name = display_name_or_order
						order = None
				else:
					name, ref = parts
					display_name = None
					order = None
				if isValidName(name):
					data[cleanChannelName(name)] = (ref, display_name, order)
			except ValueError:
				pass
	return data


def findChannelWithKeyword(channel_name, satellite_reference):
	cleaned_channel_name = cleanChannelName(channel_name)
	matched_keyword = None
	max_length = 0
	for keyword, ref in satellite_reference.items():
		cleaned_keyword = cleanChannelName(keyword)
		if cleaned_keyword in cleaned_channel_name and len(cleaned_keyword) > max_length:
			matched_keyword = keyword
			max_length = len(cleaned_keyword)
	return matched_keyword


def orderChannels(channels_list):
	occupied_orders = []
	ordered_channels = []
	unordered_channels = []
	for channel in channels_list:
		if channel[0] is None:
			unordered_channels.append(channel)
		else:
			ordered_channels.append(channel)
			occupied_orders.append(channel[0])

	def getFreeOrder(occupied_orders):
		free_order = 1
		while True:
			if free_order not in occupied_orders:
				yield free_order
			free_order += 1

	free_order_gen = getFreeOrder(occupied_orders)
	for channel in unordered_channels:
		order = next(free_order_gen)
		ordered_channels.append((order, *channel[1:]))
	ordered_channels.sort(key=lambda x: x[0])
	return ordered_channels


def buildBouquetsFromM3U(input_file):
	if not exists(input_file) or not exists(REFERENCES_FILE):
		return False
	epg_channels_path = FOLDER_EPGIMPORT + "iptosat.channels.xml"
	if exists(epg_channels_path) and ensureSportsEPGChannels(epg_channels_path, EPG_CHANNELS_XML):
		log("IPToSAT sports EPG channel map updated")
	categories = getCategories() or {}
	selection = None
	matchers = None
	kind = config.plugins.IPToSAT.typecategories.value
	if exists(SELECTION_FILE):
		selection = read_selections()[current_provider(config.plugins.IPToSAT)]
		matchers = category_matchers(selection, kind)
	_, _, vod_categories = marked_categories(config.plugins.IPToSAT)
	vod_posters = {}
	bouquets_categories = {categorie: [] for categorie in categories.keys()}
	satellite_reference = loadSatelliteReference(REFERENCES_FILE)
	movistar_reference_index = buildMovistarReferenceIndex(satellite_reference)
	favorite_name = splitext(basename(input_file))[0]
	output_file = join(ENIGMA2_PATH, "userbouquet." + favorite_name + ".tv")
	with open(output_file, "w") as enigma2_file:
		if exists("/etc/enigma2/settings"):
			with open("/etc/enigma2/settings", "r") as settingsload:
				language = "todos" if "config.osd." not in settingsload.read() else "all"
		else:
			language = "all"
		channels = []
		occupied_orders = []
		skip_channel = False
		with open(input_file, "rb") as m3u_file:
			channel_reference = None
			for raw_line in m3u_file:
				try:
					line = raw_line.decode('utf-8')
				except UnicodeDecodeError:
					continue
				if line.startswith("#EXTINF:"):
					channel_logo = ""
					if skip_channel:
						skip_channel = False
						continue
					channel_name = ""
					group_title = ""
					channel_name_match = search('tvg-name="(.*?)"', line)
					if channel_name_match:
						channel_name = channel_name_match.group(1)
					else:
						channel_id_match = search('tvg-id="(.*?)"', line)
						if channel_id_match:
							channel_name = channel_id_match.group(1)
						else:
							fallback_name = search(',(.*)', line)
							if fallback_name:
								channel_name = fallback_name.group(1)
							else:
								continue
					group_title_match = search(r"group-title\s*=\s*[\"'](.*?)[\"']", line)
					if group_title_match:
						group_title = group_title_match.group(1)
					logo_match = search(r"tvg-logo\s*=\s*[\"'](.*?)[\"']", line)
					if logo_match:
						channel_logo = image_url(logo_match.group(1))
					channel_reference = "4097:0:1:0:0:0:0:0:0:0:"
					order = None
					sports_epg_reference = getSportsEPGReference(channel_name)
					sports_epg_family = isSportsEPGFamily(channel_name)
					if "FHD" in channel_name:
						channel_name = channel_name.upper().replace("ES** | ", "").replace("ES: ", "").replace("FHD", "HD")
						if "HD" in channel_name and "US:" not in channel_name and "WEST" not in channel_name and "GR" not in channel_name and not isMovistarChannel(channel_name):
							matching_channel_name = findChannelWithKeyword(channel_name, satellite_reference)
							if matching_channel_name:
								sat_ref = satellite_reference.get(matching_channel_name.lower(), ("4097:0:1:0:0:0:0:0:0:0:", None, None))
								if not sports_epg_family or satelliteReferenceMatchesChannel(channel_name, sat_ref[0]):
									channel_reference, channel_display_name, order = sat_ref
								else:
									channel_display_name = None
								if sports_epg_family and channel_reference != "4097:0:1:0:0:0:0:0:0:0:":
									channel_reference = sub(r'^1:', '4097:', channel_reference)
								if channel_display_name:
									channel_name = channel_display_name
								if order is not None:
									occupied_orders.append(order)
							else:
								channel_reference = "4097:0:1:0:0:0:0:0:0:0:"
								order = None
						else:
							channel_reference = "4097:0:1:0:0:0:0:0:0:0:"
							order = None
					else:
						channel_reference = "4097:0:1:0:0:0:0:0:0:0:"
						order = None
					if channel_reference == "4097:0:1:0:0:0:0:0:0:0:" and isMovistarChannel(channel_name):
						sat_ref = findMovistarReference(channel_name, movistar_reference_index)
						if sat_ref and satelliteReferenceMatchesChannel(channel_name, sat_ref[0]):
							channel_reference, channel_display_name, order = sat_ref
							channel_reference = sub(r'^1:', '4097:', channel_reference)
							if channel_display_name:
								channel_name = channel_display_name
							if order is not None:
								occupied_orders.append(order)
				if line.startswith("http"):
					if channel_reference is not None:
						channel_url = line.strip()
						parsed_url = urlsplit(channel_url)
						enigma2_url = urlunsplit((parsed_url.scheme, parsed_url.netloc, parsed_url.path, parsed_url.query, parsed_url.fragment))
						if "4097" not in channel_reference and ("/ts" in enigma2_url or ".ts" in enigma2_url or "_-/ts" in enigma2_url):
							channel_reference = channel_reference.replace("1:0:1", "4097:0:1")
						enigma2_url = enigma2_url.replace(":", "%3a")
						if exists("/etc/epgimport/iptosat.channels.xml"):
							channel_name_upper = channel_name.upper()
							cleaned_epg_name = cleanChannelName(cleanIptvDisplayName(channel_name))
							if channel_reference == "4097:0:1:0:0:0:0:0:0:0:" and not isMovistarChannel(channel_name):
								iptv_name = cleanIptvDisplayName(channel_name)
								sat_ref = satellite_reference.get(cleanChannelName(iptv_name))
								if sat_ref and satelliteReferenceMatchesChannel(iptv_name, sat_ref[0]):
									channel_reference = sub(r'^1:', '4097:', sat_ref[0])
							if cleaned_epg_name == "amc":
								channel_reference = "4097:0:C9:23AB:44A:1:C00000:0:0:0:"
							if "HOLLYWOOD " in channel_name_upper:
								channel_reference = "4097:0:C9:23AC:44A:1:C00000:0:0:0:"
							if "DARK " in channel_name_upper:
								channel_reference = "4097:0:C0:23B3:44A:1:C00000:0:0:0:"
							if "SHOWTIME" in channel_name_upper:
								channel_reference = "4097:0:C:23B0:44A:1:C00000:0:0:0:"
							if "START+ CHANNEL" in channel_name_upper:
								channel_reference = "4097:0:C0:23B2:44A:1:C00000:0:0:0:"
							if "XTRM" in channel_name_upper:
								channel_reference = "4097:0:C0:23B1:44A:1:C00000:0:0:0:"
							if "COSMO" in channel_name_upper:
								channel_reference = "4097:0:C0:23B9:44A:1:C00000:0:0:0:"
							if "SOMOS" in channel_name_upper:
								channel_reference = "4097:0:C0:23BA:44A:1:C00000:0:0:0:"
							if "SUNDANCE " in channel_name_upper:
								channel_reference = "4097:0:C0:23BB:44A:1:C00000:0:0:0:"
							if "PARAMOUNT" in channel_name_upper:
								channel_reference = "4097:0:C0:23BF:44A:1:C00000:0:0:0:"
							if "AXN MOVIES" in channel_name_upper:
								channel_reference = "4097:0:C0:23C0:44A:1:C00000:0:0:0:"
							if cleaned_epg_name == "amcselekt":
								channel_reference = "4097:0:1:7000:41:001:C00000:0:0:0:"
							if cleaned_epg_name == "amcbreak":
								channel_reference = "4097:0:1:7000:42:002:C00000:0:0:0:"
							if cleaned_epg_name == "amccrime":
								channel_reference = "4097:0:1:7000:43:003:C00000:0:0:0:"
							if "AXN " in channel_name_upper and "AXN MOVIES" not in channel_name_upper:
								channel_reference = "4097:0:1:7477:3F0:1:C00000:0:0:0:"
							if "DECASA" in channel_name_upper:
								channel_reference = "4097:0:1:7000:47:007:C00000:0:0:0:"
							if "COCINA" in channel_name_upper:
								channel_reference = "4097:0:1:7000:48:008:C00000:0:0:0:"
							if "HISTORIA" in channel_name_upper:
								channel_reference = "4097:0:1:7000:49:009:C00000:0:0:0:"
							if "IBERALIA" in channel_name_upper:
								channel_reference = "4097:0:1:7000:50:010:C00000:0:0:0:"
							if "CAZA Y" in channel_name_upper:
								channel_reference = "4097:0:1:7000:51:011:C00000:0:0:0:"
							if "CAZAVISI" in channel_name_upper:
								channel_reference = "4097:0:1:7000:52:012:C00000:0:0:0:"
							if "ODISEA" in channel_name_upper:
								channel_reference = "4097:0:1:7000:53:013:C00000:0:0:0:"
							if "TORO" in channel_name_upper:
								channel_reference = "4097:0:1:7000:54:014:C00000:0:0:0:"
							if "DISCOVERY" in channel_name_upper:
								channel_reference = "4097:0:1:7000:55:015:C00000:0:0:0:"
							if "GEOGRAPH" in channel_name_upper and "WILD" not in channel_name_upper:
								channel_reference = "4097:0:1:7000:56:016:C00000:0:0:0:"
							if "WILD" in channel_name_upper:
								channel_reference = "4097:0:1:7000:57:017:C00000:0:0:0:"
							if "COMEDY CENTRAL" in channel_name_upper:
								channel_reference = "4097:0:1:7000:58:018:C00000:0:0:0:"
							if "RAKUTEN TV TOP" in channel_name_upper and "2" not in channel_name_upper:
								channel_reference = "4097:0:1:7000:59:019:C00000:0:0:0:"
							if "RAKUTEN TV FAMILY" in channel_name_upper:
								channel_reference = "4097:0:1:7000:60:020:C00000:0:0:0:"
							iptv_reference = getIptvEPGReference(channel_name)
							if iptv_reference is not None and (not isMovistarChannel(channel_name) or channel_reference == "4097:0:1:0:0:0:0:0:0:0:"):
								channel_reference = iptv_reference
							if sports_epg_reference is not None and channel_reference == "4097:0:1:0:0:0:0:0:0:0:":
								channel_reference = sports_epg_reference
							if channel_reference == "4097:0:1:0:0:0:0:0:0:0:":
								tdt_reference = getTdtEPGReference(channel_name)
								if tdt_reference is not None:
									channel_reference = tdt_reference
						stream = enigma2_url + ":" + channel_name.replace(enigma2_url + ":" + channel_name + enigma2_url + ":" + channel_name, enigma2_url + ":" + channel_name)
						stream_iptv = stream.replace(channel_name + enigma2_url + ":" + channel_name, channel_name)
						readprefix = group_title if group_title else ""
						added_to_favorites = False
						if matchers is not None:
							categorie = match_category(matchers, readprefix)
							if categorie in bouquets_categories:
								bouquets_categories[categorie].append((order, channel_reference, stream_iptv, channel_name))
								if categorie in vod_categories:
									vod_posters[service_key(channel_url)] = channel_logo
						else:
							for categorie, prefixes in (categories or {}).items():
								if added_to_favorites or not isinstance(prefixes, (list, tuple)):
									continue
								for prefix in prefixes:
									if readprefix.startswith(prefix):
										bouquets_categories[categorie].append((order, channel_reference, stream_iptv, channel_name))
										if categorie in vod_categories:
											vod_posters[service_key(channel_url)] = channel_logo
										added_to_favorites = True
										break
						channels.append((order, channel_reference, stream_iptv, channel_name))
					elif skip_channel:
						skip_channel = False
		ordered_channels = []
		unordered_channels = []
		for channel in channels:
			if channel[0] is None:
				unordered_channels.append(channel)
			else:
				ordered_channels.append(channel)
		if ordered_channels:
			max_order = max(ordered_channels, key=lambda x: x[0])[0]
		else:
			max_order = 0
		for i, channel in enumerate(unordered_channels, start=max_order + 1):
			ordered_channels.append((i, *channel[1:]))
		ordered_channels.sort(key=lambda x: x[0])
		enigma2_file.write(f"#NAME {favorite_name}   ({language}   {len(ordered_channels)})\n")
		for _, channel_reference, enigma2_url, channel_name in ordered_channels:
			enigma2_file.write("#SERVICE {}{}\n".format(channel_reference, enigma2_url))
			enigma2_file.write("#DESCRIPTION {}\n".format(channel_name))
	for categorie, favorites in bouquets_categories.items():
		categorie_favorite_name = f"{favorite_name}_{categorie}"
		if "☆" not in categorie_favorite_name:
			country_output_file = join(ENIGMA2_PATH, f"userbouquet.{categorie_favorite_name}.tv")
			with open(country_output_file, "w") as bouquet_enigma2_file:
				ordered_channels_by_categorie = orderChannels(favorites)
				channel_counter = len(ordered_channels_by_categorie)
				bouquet_enigma2_file.write(f"#NAME {categorie_favorite_name}   ({channel_counter})\n")
				for order, channel_reference, enigma2_url, channel_name in ordered_channels_by_categorie:
					bouquet_enigma2_file.write("#SERVICE {}{}\n".format(channel_reference, enigma2_url))
					bouquet_enigma2_file.write("#DESCRIPTION {}\n".format(channel_name))
			if channel_counter > 0:
				addBouquetsTVEntry(categorie_favorite_name)
				addBouquetsTVEntry(favorite_name)
	if vod_categories or exists(POSTER_INDEX):
		save_json(POSTER_INDEX, vod_posters)
	if selection is not None:
		remove_excluded_entries(BOUQUETS_TV, favorite_name, excluded_bouquets(selection, "all"))
	return True


def allowsMultipleRecordings():
	if not exists(SUSCRIPTION_USER_DATA):
		return False
	try:
		with open(SUSCRIPTION_USER_DATA, "r") as line:
			userdata = line.read()
		if not userdata:
			return False
		try:
			data = loads(userdata)
			if not isinstance(data, list):
				return False
			for item in data:
				max_connections = item.get("max_connections") if isinstance(item, dict) else None
				if max_connections is not None and int(max_connections) > 1:
					return True
			return False
		except ValueError:
			for userdata in userdata.splitlines():
				if '"max_connections":' not in userdata:
					continue
				max_connections = userdata.split('"max_connections": "')[1].split('", "allowed_output_formats"')[0]
				if int(max_connections) > 1:
					return True
			return False
	except Exception:
		return False


def isIPToSAT():
	try:
		if PLAYLIST_PATH and config.plugins.IPToSAT.enable.value:
			with open(PLAYLIST_PATH, "r") as fr:
				for refiptosat in fr.readlines():
					currentService = NavigationInstance.instance.getCurrentlyPlayingServiceReference()
					if currentService:
						if currentService.toString() in refiptosat:
							return True
				return False
	except Exception:
		pass


def getUserDataSuscription():
	try:
		if not exists(CONFIG_PATH):
			return
		with open(CONFIG_PATH, "r") as f:
			iptosatconfread = f.read()
		if not iptosatconfread:
			return
		values = {}
		for line in iptosatconfread.splitlines():
			line = line.strip()
			if not line or line.startswith("#") or line.startswith(";") or '=' not in line:
				continue
			key, value = line.split('=', 1)
			values[key.strip()] = value.strip()
		if not values:
			return
		host = values.get('Host', '')
		if not host:
			return
		if '://' in host:
			host = host.split('://', 1)[0] + '://' + host.split('://', 1)[1]
		else:
			host = 'http://' + host
		parsed_host = host.rsplit(':', 1)
		if len(parsed_host) == 2 and parsed_host[1].isdigit():
			port = parsed_host[1]
			host = parsed_host[0]
		else:
			port = config.plugins.IPToSAT.serverport.value if getattr(config.plugins.IPToSAT.serverport, 'value', None) else '80'
		if '://' not in host:
			host = 'http://' + host if 'https' not in host else 'https://' + host.replace('https://', '', 1)
		user = values.get('User', '')
		password = values.get('Pass', '')
		config.plugins.IPToSAT.domain.value = host
		config.plugins.IPToSAT.domain.save()
		config.plugins.IPToSAT.serverport.value = port if port != "port" else language.get(lang, "115")
		config.plugins.IPToSAT.serverport.save()
		if user:
			config.plugins.IPToSAT.username.value = user
			config.plugins.IPToSAT.username.save()
		if password:
			config.plugins.IPToSAT.password.value = password
			config.plugins.IPToSAT.password.save()
	except Exception as err:
		print("ERROR: %s" % str(err))


class IPToSATSetup(Screen, ConfigListScreen):
	skin = """
	<screen name="IPToSATSetup" position="30,90" size="1860,930" backgroundColor="#0023262f" title="IPToSATSetup settings">
		<eLabel backgroundColor="#0044a2ff" position="982,8" size="873,2"/>
		<eLabel backgroundColor="#0044a2ff" position="982,8" size="2,920"/>
		<eLabel backgroundColor="#0044a2ff" position="982,926" size="873,2"/>
		<eLabel backgroundColor="#0044a2ff" position="1855,8" size="2,920"/>
		<eLabel backgroundColor="#0044a2ff" position="11,872" size="1,52"/>
		<eLabel backgroundColor="#0044a2ff" position="11,924" size="169,1"/>
		<eLabel backgroundColor="#0044a2ff" position="11,871" size="169,1"/>
		<eLabel backgroundColor="#0044a2ff" position="179,872" size="1,52"/>
		<eLabel backgroundColor="#0044a2ff" position="188,872" size="1,52"/>
		<eLabel backgroundColor="#0044a2ff" position="188,924" size="168,1"/>
		<eLabel backgroundColor="#0044a2ff" position="188,871" size="168,1"/>
		<eLabel backgroundColor="#0044a2ff" position="355,872" size="1,52"/>
		<widget name="config" itemHeight="50" position="0,10" font="Regular;27" valueFont="Regular;22" size="980,860" backgroundColor="#0023262f" scrollbarMode="showOnDemand" scrollbarForegroundColor="#0044a2ff" scrollbarBorderColor="#0044a2ff" />
		<widget name="key_red" position="12,872" size="165,52" zPosition="2" backgroundColor="key_red" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text" />
		<widget name="key_green" position="189,872" size="165,52" zPosition="2" backgroundColor="key_green" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text" />
		<widget source="key_yellow" render="Label" objectTypes="key_yellow,StaticText" position="366,872" zPosition="2" size="165,52" backgroundColor="key_yellow" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
			<convert type="ConditionalShowHide"/>
		</widget>
		<widget source="key_blue" conditional="key_blue" render="Label" objectTypes="key_blue,StaticText" position="720,872" zPosition="2" size="190,52" backgroundColor="key_blue" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
			<convert type="ConditionalShowHide"/>
		</widget>
		<widget source="VKeyIcon" text="TEXT" render="Label" position="543,872" size="165,52" zPosition="2" backgroundColor="key_back" conditional="VKeyIcon" font="Regular;22" foregroundColor="key_text" horizontalAlignment="center" verticalAlignment="center">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="session.VideoPicture" render="Pig" position="985,10" size="870,500" zPosition="1" backgroundColor="#df0b1300"/>
		<widget name="HelpWindow" position="1010,855" size="0,0" alphaTest="blend" conditional="HelpWindow" transparent="1" zPosition="+1" />
		<widget name="description" font="Regular;26" position="985,520" size="860,280" foregroundColor="#00e5e619" transparent="1" verticalAlignment="top"/>
		<widget name="footnote" conditional="footnote" position="985,802" size="860,120" foregroundColor="#0086dc3d" font="Regular;25" transparent="1" zPosition="3" />
	</screen>"""

	def __init__(self, session):
		Screen.__init__(self, session)
		self.skinName = ["IPToSATSetup"] if screenWidth == 1920 else ["Setup"]
		self.setup_title = language.get(lang, "13")
		self.storage = False
		self.path = None
		self.onChangedEntry = []
		self.list = []
		ConfigListScreen.__init__(self, self.list, session=session, on_change=self.changedEntry)
		self["actions"] = ActionMap(["IPToSATActions"],
		{
			"back": self.keyCancel,
			"down": self.moveDown,
			"up": self.moveUp,
			"left": self.keyLeft,
			"right": self.keyRight,
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keySave,
			"yellow": self.joinZeroTier,
			"blue": self.IPToSATWithCardOrFull,
			"ok": self.ok,
		}, -2)
		self["description"] = Label("")
		self["key_red"] = Label(_("Cancel"))  # noqa: F821
		self["key_green"] = Label(_("Save"))  # noqa: F821
		self["key_yellow"] = StaticText("")  # noqa: F821
		self["key_blue"] = StaticText("")  # noqa: F821
		self["footnote"] = Label("")  # noqa: F821
		try:
			self.currentservice = self.session.nav.getCurrentlyPlayingServiceReference().toString()
		except Exception:
			self.currentservice = False
		self.timerupdatebouquets = tuple(config.plugins.IPToSAT.timebouquets.value)
		self.typecategories = config.plugins.IPToSAT.typecategories.value
		self.tdtchannels_enabled = config.plugins.IPToSAT.tdtchannels.value
		self.atresmedia_enabled = config.plugins.IPToSAT.atresmedia.value
		self.onLayoutFinish.append(self.layoutFinished)
		for partition in harddiskmanager.getMountedPartitions():
			self.path = normpath(partition.mountpoint)
			if self.path != "/" and "net" not in self.path and "autofs" not in self.path:
				if exists(str(self.path)) and listdir(self.path):
					self.storage = True
		if BoxInfo.getItem("distro") in ("norhap", "openspa") and exists(PLAYLIST_PATH):
			if not exists(ENIGMA2_PATH_LISTS + "iptosatjsonall") and not exists(ENIGMA2_PATH_LISTS + "iptosatjsoncard") and exists(str(OSCAM_SERVER)):
				copy(PLAYLIST_PATH, ENIGMA2_PATH_LISTS + "iptosatjsoncard")
				copy(OSCAM_SERVICES_CARD, OSCAM_PATH)
				copy(OSCAM_SERVICES_IPTOSAT, OSCAM_SERVICES)
			if exists(str(OSCAM_SERVER)):
				if exists(ENIGMA2_PATH_LISTS + "iptosatjsoncard") and exists(ENIGMA2_PATH_LISTS + "iptosatjsonall") and exists(str(OSCAM_NO_CARD)):
					self["key_blue"].setText(language.get(lang, "194"))  # noqa: F821
				elif exists(ENIGMA2_PATH_LISTS + "iptosatjsoncard"):
					self["key_blue"].setText(language.get(lang, "195"))  # noqa: F821
				elif exists(ENIGMA2_PATH_LISTS + "iptosatjsonall"):
					self["key_blue"].setText(language.get(lang, "194"))  # noqa: F821
		self.createSetup()

	def layoutFinished(self):
		self.setTitle(language.get(lang, "13"))

	def createSetup(self):
		if not fileContains(CONFIG_PATH, "pass"):
			self.list = [getConfigListEntry(language.get(lang, "14"),
				config.plugins.IPToSAT.enable, language.get(lang, "8"))]
		else:
			self.list = [getConfigListEntry(language.get(lang, "14"),
				config.plugins.IPToSAT.enable, language.get(lang, "141"))]
		self.list.append(getConfigListEntry(language.get(lang, "15"),
			config.plugins.IPToSAT.assign, language.get(lang, "35")))
		self.list.append(getConfigListEntry(language.get(lang, "16"),
			config.plugins.IPToSAT.playlist, language.get(lang, "100")))
		if config.plugins.IPToSAT.showuserdata.value:
			self.list.append(getConfigListEntry(language.get(lang, "111"),
				config.plugins.IPToSAT.domain, language.get(lang, "99")))
			self.list.append(getConfigListEntry(language.get(lang, "112"),
				config.plugins.IPToSAT.serverport, language.get(lang, "99")))
			self.list.append(getConfigListEntry(language.get(lang, "113"),
				config.plugins.IPToSAT.username, language.get(lang, "99")))
			self.list.append(getConfigListEntry(language.get(lang, "114"),
				config.plugins.IPToSAT.password, language.get(lang, "99")))
			if exists("/usr/sbin/zerotier-one"):
				if config.plugins.IPToSAT.networkidzerotier.default != config.plugins.IPToSAT.networkidzerotier.value:
					self.list.append(getConfigListEntry(language.get(lang, "186"),
						config.plugins.IPToSAT.networkidzerotier, language.get(lang, "191")))
				else:
					self.list.append(getConfigListEntry(language.get(lang, "186"),
						config.plugins.IPToSAT.networkidzerotier, language.get(lang, "187")))
		if not fileContains(CONFIG_PATH, "pass"):
			if config.plugins.IPToSAT.typecategories.value not in ("all", "none"):
				self.list.append(getConfigListEntry(language.get(lang, "151"),
					config.plugins.IPToSAT.typecategories, language.get(lang, "152")))
			if config.plugins.IPToSAT.typecategories.value == "all":
				self.list.append(getConfigListEntry(language.get(lang, "151"),
					config.plugins.IPToSAT.typecategories, language.get(lang, "159")))
			if config.plugins.IPToSAT.typecategories.value == "none":
				self.list.append(getConfigListEntry(language.get(lang, "160"),
					config.plugins.IPToSAT.typecategories, language.get(lang, "168")))
			else:
				self.list.append(getConfigListEntry(typeselectcategorie(),
					config.plugins.IPToSAT.categories, language.get(lang, "246")))
				if fileContains(CONFIG_PATH_CATEGORIES, ":") or exists(SELECTION_FILE):
					self.list.append(getConfigListEntry(language.get(lang, "241"),
						config.plugins.IPToSAT.vodcategories, language.get(lang, "242")))
				if fileContains(BOUQUETS_TV, "iptosat_norhap"):
					self.list.append(getConfigListEntry(language.get(lang, "127"),
						config.plugins.IPToSAT.deletecategories, language.get(lang, "122")))
				self.list.append(getConfigListEntry(language.get(lang, "144"),
					config.plugins.IPToSAT.autotimerbouquets, language.get(lang, "146")))
				if config.plugins.IPToSAT.autotimerbouquets.value:
					self.list.append(getConfigListEntry(language.get(lang, "145"),
						config.plugins.IPToSAT.timebouquets, language.get(lang, "130")))
					self.list.append(getConfigListEntry(language.get(lang, "124"),
						config.plugins.IPToSAT.timebouquetsdeepstandby, language.get(lang, "128")))
					if config.plugins.IPToSAT.timebouquetsdeepstandby.value:
						self.list.append(getConfigListEntry(language.get(lang, "234"),
							config.plugins.IPToSAT.deepstandby, language.get(lang, "126")))
		"""
		Card timer, unused code.
		if BoxInfo.getItem("distro") in ("norhap", "openspa") and exists(str(OSCAM_SERVER)):
			self.list.append(getConfigListEntry(language.get(lang, "209"),
				config.plugins.IPToSAT.timerscard))
			if config.plugins.IPToSAT.timerscard.value:
				if BoxInfo.getItem("distro") == "norhap":
					if SystemInfo["FbcTunerPowerAlwaysOn"]:
						self.list.append(getConfigListEntry(language.get(lang, "210"),
							config.plugins.IPToSAT.sequencetimers, language.get(lang, "211")))
				for day in range(7):
					self.list.append(getConfigListEntry([
						language.get(lang, "199"),
						language.get(lang, "200"),
						language.get(lang, "201"),
						language.get(lang, "202"),
						language.get(lang, "203"),
						language.get(lang, "204"),
						language.get(lang, "205")]
						[day],
						config.plugins.IPToSAT.cardday[day]))
					if config.plugins.IPToSAT.cardday[day].value:
						self.list.append(getConfigListEntry(language.get(lang, "197"),
							config.plugins.IPToSAT.timecardoff[day]))
						self.list.append(getConfigListEntry(language.get(lang, "198"),
							config.plugins.IPToSAT.timecardon[day]))
		END Card timer, unused code.
		"""
		if self.storage:
			self.list.append(getConfigListEntry(language.get(lang, "88"), config.plugins.IPToSAT.installchannelslist))
		self.list.append(getConfigListEntry(language.get(lang, "259"),
			config.plugins.IPToSAT.tdtchannels, language.get(lang, "260")))
		self.list.append(getConfigListEntry(language.get(lang, "265"),
			config.plugins.IPToSAT.atresmedia, language.get(lang, "266")))
		self.list.append(getConfigListEntry(language.get(lang, "17"),
			config.plugins.IPToSAT.player, language.get(lang, "38")))
		self.list.append(getConfigListEntry(language.get(lang, "98"),
			config.plugins.IPToSAT.mainmenu, language.get(lang, "38")))
		self.list.append(getConfigListEntry(language.get(lang, "116"), config.plugins.IPToSAT.showuserdata))
		self["config"].list = self.list
		self["config"].setList(self.list)
		self.saveConfig()
		if TimerEntry.StateEnded < int(time()) and BoxInfo.getItem("distro") == "norhap":
			self.session.nav.PowerTimer.cleanup()
		if RecordTimerEntry.StateEnded < int(time()):
			self.session.nav.RecordTimer.cleanup()
		if config.plugins.IPToSAT.autotimerbouquets.value:
			if exists(str(CATEGORIES_TIMER_OK)):
				with open(CATEGORIES_TIMER_OK, "r") as fr:
					TIMER_OK = fr.read()
					self["footnote"] = Label(language.get(lang, "167") + "\n" + TIMER_OK)
			elif exists(str(CATEGORIES_TIMER_ERROR)):
				with open(CATEGORIES_TIMER_ERROR, "r") as fr:
					TIMER_ERROR = fr.read()
					self["footnote"] = Label(language.get(lang, "147") + " " + TIMER_ERROR)
		if not self.session.nav.getRecordings():
			if exists(resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/lamedb")) and exists(resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/lamedb5")):
				eConsoleAppContainer().execute('init 4 && sleep 5 && mv -f ' + resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/lamedb") + ' ' + resolveFilename(SCOPE_CONFIG, "lamedb") + ' && mv -f ' + resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/lamedb5") + ' ' + resolveFilename(SCOPE_CONFIG, "lamedb5") + ' && init 3')

	def saveConfig(self):
		if fileExists(CONFIG_PATH):
			getUserDataSuscription()
		self.saveiptosatconf()

	def ok(self):
		current = self["config"].getCurrent()
		if current[1] == config.plugins.IPToSAT.assign:
			self.session.open(AssignService)
		elif current[1] == config.plugins.IPToSAT.playlist:
			self.session.open(EditPlaylist)
		elif current[1] == config.plugins.IPToSAT.categories:
			self.session.openWithCallback(self.categoriesEditorClosed, CategoryExclusions)
		elif current[1] == config.plugins.IPToSAT.vodcategories:
			self.selectVodCategories()
		elif current[1] == config.plugins.IPToSAT.installchannelslist:
			self.session.open(InstallChannelsLists)

	def selectVodCategories(self, selected=None):
		try:
			_, _, marked = marked_categories(config.plugins.IPToSAT)
			categories = getCategories() or {}
		except (OSError, ValueError, TypeError) as error:
			self.session.open(MessageBox, language.get(lang, "244") + "\n" + str(error), MessageBox.TYPE_ERROR)
			return
		choices = [("[x] " + name if name in marked else "[ ] " + name, name) for name in sorted(categories)]
		selection = next((index for index, choice in enumerate(choices) if choice[1] == selected), 0)
		self.session.openWithCallback(self.toggleVodCategory, ChoiceBox, title=language.get(lang, "243"), list=choices, selection=selection)

	def toggleVodCategory(self, result):
		if not result:
			return
		try:
			provider, providers, marked = marked_categories(config.plugins.IPToSAT)
			name = result[1]
			if name in marked:
				marked.remove(name)
			else:
				marked.add(name)
			providers[provider] = sorted(marked)
			save_json(MARKED_CATEGORIES, providers)
		except (OSError, ValueError, TypeError) as error:
			self.session.open(MessageBox, language.get(lang, "244") + "\n" + str(error), MessageBox.TYPE_ERROR)
			return
		self.selectVodCategories(name)

	def categoriesEditorClosed(self, ret=None):
		self.createSetup()

	def changedEntry(self):
		for x in self.onChangedEntry:
			x()
		if isinstance(self["config"].getCurrent()[1], (ConfigYesNo, ConfigSelection)):
			self.createSetup()

	def keySave(self):
		if self.typecategories != config.plugins.IPToSAT.typecategories.value and categoriesUpdateInProgress():
			self.session.open(MessageBox, language.get(lang, "250"), MessageBox.TYPE_INFO)
			return
		if config.plugins.IPToSAT.typecategories.value == "none":
			self.deleteBouquetsNorhap()
		if self.timerupdatebouquets != tuple(config.plugins.IPToSAT.timebouquets.value):
			if exists(str(CATEGORIES_TIMER_ERROR)):
				remove(CATEGORIES_TIMER_ERROR)
		if not config.plugins.IPToSAT.timebouquetsdeepstandby.value and config.plugins.IPToSAT.deepstandby.value:
			config.plugins.IPToSAT.deepstandby.value = False
		if exists(SELECTION_FILE):
			pass
		elif config.plugins.IPToSAT.typecategories.value not in ("all", "none"):
			if self.typecategories != config.plugins.IPToSAT.typecategories.value and config.plugins.IPToSAT.usercategories.value:
				config.plugins.IPToSAT.usercategories.value = False
				config.plugins.IPToSAT.usercategories.save()
		else:
			if self.typecategories != config.plugins.IPToSAT.typecategories.value:
				config.plugins.IPToSAT.typecategories.value = "all"
				config.plugins.IPToSAT.typecategories.save()
				if fileContains(WILD_CARD_CATYOURLIST, ":"):
					with open(WILD_CARD_CATYOURLIST, "r") as fr:
						with open(CONFIG_PATH_CATEGORIES, "w") as fw:
							fw.write("{" + '\n')
						with open(CONFIG_PATH_CATEGORIES, "a") as fw:
							for lines in fr.readlines():
								lines = lines.replace("]", "],").replace("],,", "],")
								fw.write(lines)
						with open(CONFIG_PATH_CATEGORIES, "r") as fwildcardread:
							with open(CONFIG_PATH_CATEGORIES, "a") as fwildcardwrite:
								readcategoriesjson = fwildcardread.readlines()
								if len(readcategoriesjson) > 1:
									for last in readcategoriesjson[-2]:
										last = last.replace(",", "")
										fwildcardwrite.write(last)
						with open(CONFIG_PATH_CATEGORIES, "a") as fw:
							fw.write("}")
				else:
					if fileContains(ALL_CATEGORIES, ":"):
						move(ALL_CATEGORIES, CONFIG_PATH_CATEGORIES)
		AssignService(self.session)
		self.saveiptosatconf()
		if timerupdatecategories is not None:
			timerupdatecategories.refreshScheduler(delay=False)
		tdt_changed = self.tdtchannels_enabled != config.plugins.IPToSAT.tdtchannels.value
		atres_changed = self.atresmedia_enabled != config.plugins.IPToSAT.atresmedia.value
		ConfigListScreen.keySave(self)
		if tdt_changed and tdtchannels_timer is not None:
			tdtchannels_timer.setEnabled(config.plugins.IPToSAT.tdtchannels.value)
		if atres_changed and atresmedia_timer is not None:
			atresmedia_timer.setEnabled(config.plugins.IPToSAT.atresmedia.value)

	def joinZeroTier(self):
		if config.plugins.IPToSAT.showuserdata.value:
			zerotierscript = ""
			zerotier_process = str(ProcessList().named('zerotier-one')).strip('[]')
			zerotier_auto = glob("/etc/rc2.d/S*zerotier")
			if exists("/usr/sbin/zerotier-one"):
				if exists("/etc/init.d/zerotier"):
					zerotierscript = "zerotier"
				elif exists("/etc/init.d/zerotier-one"):
					zerotierscript = "zerotier-one"
				if not exists(TOKEN_ZEROTIER):
					if not zerotier_process:
						eConsoleAppContainer().execute("/etc/init.d/" + f"{zerotierscript}" + " start")
					if not zerotier_auto:
						eConsoleAppContainer().execute("update-rc.d -f zerotier defaults")
					if config.plugins.IPToSAT.networkidzerotier.value != config.plugins.IPToSAT.networkidzerotier.default:
						eConsoleAppContainer().execute('sleep 15; zerotier-cli join 'f"{config.plugins.IPToSAT.networkidzerotier.value}")
						self.session.openWithCallback(self.close, MessageBox, language.get(lang, "190"), MessageBox.TYPE_INFO, simple=True, timeout=15)
					else:
						self.session.open(MessageBox, language.get(lang, "192"), MessageBox.TYPE_ERROR, simple=True)
				else:
					if checkZerotierMember():
						self.session.open(MessageBox, language.get(lang, "121"), MessageBox.TYPE_INFO, simple=True)
					elif config.plugins.IPToSAT.networkidzerotier.value != config.plugins.IPToSAT.networkidzerotier.default:
						if not zerotier_process:
							eConsoleAppContainer().execute("/etc/init.d/" + f"{zerotierscript}" + " start")
						if not zerotier_auto:
							eConsoleAppContainer().execute("update-rc.d -f zerotier defaults")
						eConsoleAppContainer().execute('sleep 15; zerotier-cli join 'f"{config.plugins.IPToSAT.networkidzerotier.value}")
						self.session.openWithCallback(self.close, MessageBox, language.get(lang, "190"), MessageBox.TYPE_INFO, simple=True, timeout=15)
			else:
				self.session.open(MessageBox, language.get(lang, "193"), MessageBox.TYPE_ERROR, simple=True)

	def IPToSATWithCardOrFull(self):
		if not self.session.nav.getRecordings():
			if BoxInfo.getItem("distro") in ("norhap", "openspa") and exists(str(OSCAM_SERVER)):
				if exists(str(PLAYLIST_PATH)) and exists(str(OSCAM_SERVICES)):
					if exists(str(ENIGMA2_PATH_LISTS + "iptosatjsonall")):
						if exists(str(OSCAM_NO_CARD)):
							self["footnote"].setText(language.get(lang, "212"))
							move(PLAYLIST_PATH, ENIGMA2_PATH_LISTS + "iptosatjsoncard")
							move(ENIGMA2_PATH_LISTS + "iptosatjsonall", PLAYLIST_PATH)
							move(OSCAM_SERVICES, OSCAM_CARD)
							move(OSCAM_NO_CARD, OSCAM_SERVICES)
							self["key_blue"].setText(language.get(lang, "195"))
							if self.currentservice:
								if "http" not in self.currentservice:
									self.session.nav.stopService()
									eConsoleAppContainer().execute(f'sleep 3 ; {RESTART_OSCAM} ; wget -Oq http://127.0.0.1/web/zap?sRef={self.currentservice} ; rm -f /home/root/q')
							return
						else:
							move(OSCAM_SERVICES, OSCAM_NO_CARD)
							move(OSCAM_CARD, OSCAM_SERVICES)
							if exists(str(OSCAM_NO_CARD)):
								move(PLAYLIST_PATH, ENIGMA2_PATH_LISTS + "iptosatjsoncard")
								move(ENIGMA2_PATH_LISTS + "iptosatjsonall", PLAYLIST_PATH)
								move(OSCAM_SERVICES, OSCAM_CARD)
								move(OSCAM_NO_CARD, OSCAM_SERVICES)
								self["key_blue"].setText(language.get(lang, "195"))
								eConsoleAppContainer().execute("sleep 1 && " + RESTART_OSCAM)
							return
					elif exists(str(ENIGMA2_PATH_LISTS + "iptosatjsoncard")):
						if exists(str(OSCAM_CARD)):
							self["footnote"].setText(language.get(lang, "213"))
							move(PLAYLIST_PATH, ENIGMA2_PATH_LISTS + "iptosatjsonall")
							move(ENIGMA2_PATH_LISTS + "iptosatjsoncard", PLAYLIST_PATH)
							move(OSCAM_SERVICES, OSCAM_NO_CARD)
							move(OSCAM_CARD, OSCAM_SERVICES)
							self["key_blue"].setText(language.get(lang, "194"))
							if self.currentservice:
								if "http" not in self.currentservice:
									self.session.nav.stopService()
									eConsoleAppContainer().execute(f'sleep 3 && {RESTART_OSCAM} ; wget -Oq http://127.0.0.1/web/zap?sRef={self.currentservice} ; rm -f /home/root/q')
							return
						else:
							move(OSCAM_SERVICES, OSCAM_CARD)
							move(OSCAM_NO_CARD, OSCAM_SERVICES)
							if exists(str(OSCAM_CARD)):
								move(PLAYLIST_PATH, ENIGMA2_PATH_LISTS + "iptosatjsonall")
								move(ENIGMA2_PATH_LISTS + "iptosatjsoncard", PLAYLIST_PATH)
								move(OSCAM_SERVICES, OSCAM_NO_CARD)
								move(OSCAM_CARD, OSCAM_SERVICES)
								self["key_blue"].setText(language.get(lang, "194"))
								eConsoleAppContainer().execute("sleep 1 && " + RESTART_OSCAM)
		else:
			if BoxInfo.getItem("distro") in ("norhap", "openspa"):
				self.session.open(MessageBox, language.get(lang, "208"), MessageBox.TYPE_INFO, simple=True)

	def keyCancel(self):
		ConfigListScreen.keyCancel(self)

	def moveUp(self):
		self["config"].moveUp()
		if BoxInfo.getItem("distro") not in ("norhap", "openspa"):
			self["description"].text = self.getCurrentDescription()

	def moveDown(self):
		self["config"].moveDown()
		if BoxInfo.getItem("distro") not in ("norhap", "openspa"):
			self["description"].text = self.getCurrentDescription()

	def keyLeft(self):
		if self.categoryTypeChangeBlocked():
			return
		ConfigListScreen.keyLeft(self)
		if BoxInfo.getItem("distro") not in ("norhap", "openspa"):
			self["description"].text = self.getCurrentDescription()

	def keyRight(self):
		if self.categoryTypeChangeBlocked():
			return
		ConfigListScreen.keyRight(self)
		if BoxInfo.getItem("distro") not in ("norhap", "openspa"):
			self["description"].text = self.getCurrentDescription()

	def categoryTypeChangeBlocked(self):
		current = self["config"].getCurrent()
		if current and current[1] is config.plugins.IPToSAT.typecategories and categoriesUpdateInProgress():
			self.session.open(MessageBox, language.get(lang, "250"), MessageBox.TYPE_INFO)
			return True
		return False

	def saveiptosatconf(self):
		"""
		Card timer, unused code.
		if BoxInfo.getItem("distro") in ("norhap", "openspa"):
			now = localtime(time())
			current_day = int(now.tm_wday)
			if config.plugins.IPToSAT.timerscard.value:
				if config.plugins.IPToSAT.timecardon[current_day].value:  # ignore timer ON for not current day
					self.timercardOn = TimerOnCard()  # card ON timer start
				if config.plugins.IPToSAT.timecardoff[current_day].value:  # ignore timer OFF for not current day
					self.timercardOff = TimerOffCard()  # card OFF timer start
		END Card timer, unused code.
		"""
		if exists(CONFIG_PATH):
			with open(CONFIG_PATH, 'w') as self.iptosatconfalternate:
				self.iptosatconfalternate.write("[IPToSAT]" + "\n" + 'Host=' + config.plugins.IPToSAT.domain.value + ":" + config.plugins.IPToSAT.serverport.value + "\n" + "User=" + config.plugins.IPToSAT.username.value + "\n" + "Pass=" + config.plugins.IPToSAT.password.value)
		else:
			with open(CONFIG_PATH, 'w') as self.iptosatconfalternate:
				self.iptosatconfalternate.write("[IPToSAT]" + "\n" + 'Host=http://domain:port' + "\n" + "User=user" + "\n" + "Pass=pass")
		if config.plugins.IPToSAT.showuserdata.value:
			self["key_yellow"] = StaticText(language.get(lang, "189") if exists("/usr/sbin/zerotier-one") else "")  # noqa: F821
			if exists(TOKEN_ZEROTIER):
				self["key_yellow"] = StaticText("" if checkZerotierMember() else language.get(lang, "189"))  # noqa: F821

	def deleteBouquetsNorhap(self):
		with open(CONFIG_PATH_CATEGORIES, 'w') as fw:
			fw.write("")
		with open(WILD_CARD_ALL_CATEGORIES, 'w') as fw:
			fw.write("")
		bouquets_iptosat_norhap = [x for x in listdir(ENIGMA2_PATH) if "iptosat_norhap" in x]
		if bouquets_iptosat_norhap:
			with open(BOUQUETS_TV, "r") as fr:
				bouquetread = fr.readlines()
			with open(BOUQUETS_TV, "w") as bouquetswrite:
				bouquetswrite.writelines(line for line in bouquetread if "iptosat_norhap" not in line)
			for bouquet in bouquets_iptosat_norhap:
				enigma2files = join(ENIGMA2_PATH, bouquet)
				if enigma2files:
					remove(enigma2files)
		eConsoleAppContainer().execute('sleep 3 ; wget -qO - http://127.0.0.1/web/servicelistreload?mode=2')


class TimerUpdateCategories:
	def __init__(self, session):
		self.session = session
		self.categoriestimerStart = eTimer()
		self.categoriestimerStart.callback.append(self.prepareTimer)
		self.categoriestimer = eTimer()
		self.categoriestimer.callback.append(self.iptosatDownloadTimer)
		self.shutdownTimer = eTimer()
		self.shutdownTimer.callback.append(self.deepStandbyAfterUpdateCategories)
		self.updating = False
		self.wakeupStandby = None
		self.automaticWakeupTime = None
		self.shutdownEligible = False
		self.shutdownDeadline = 0
		self.startupRecovery = True
		self.scheduledtime = -1
		self.refreshScheduler()
		wake, _, _, _ = self.getCategoriesWakeup()
		if (config.plugins.IPToSAT.autotimerbouquets.value
				and config.plugins.IPToSAT.deepstandby.value and wake > 0
				and (localtime(wake).tm_hour, localtime(wake).tm_min) == tuple(config.plugins.IPToSAT.timebouquets.value)
				and self.isCategoriesTimerWakeup(wake, int(time()))):
			self.automaticWakeupTime = wake
			eActionMap.getInstance().bindAction("", -maxsize - 1, self.cancelAutomaticShutdownOnKey)

	def stopWakeupTracking(self):
		if self.automaticWakeupTime is not None:
			eActionMap.getInstance().unbindAction("", self.cancelAutomaticShutdownOnKey)
			self.automaticWakeupTime = None
		self.shutdownEligible = False

	def cancelAutomaticShutdownOnKey(self, key, flag):
		if flag:
			log("Automatic shutdown cancelled: user activity detected")
			self.stopWakeupTracking()
		return 0

	def trackUpdateWakeup(self, wake, now, standby):
		self.shutdownEligible = (
			self.automaticWakeupTime is not None
			and abs(self.automaticWakeupTime - wake) < 60
			and self.isCategoriesTimerWakeup(wake, now)
		)
		self.wakeupStandby = standby

	def getTimeDownloadCategories(self):
		downloadcategoriesclock = config.plugins.IPToSAT.timebouquets.value
		now = localtime(time())
		return int(mktime((now.tm_year, now.tm_mon, now.tm_mday, downloadcategoriesclock[0], downloadcategoriesclock[1], 0, -1, -1, -1)))

	def nextDownloadTime(self):
		if not config.plugins.IPToSAT.autotimerbouquets.value:
			return -1
		downloadtime = self.getTimeDownloadCategories()
		now = int(time())
		if downloadtime > 0:
			if downloadtime <= now:
				today = localtime(now)
				clock = config.plugins.IPToSAT.timebouquets.value
				downloadtime = int(mktime((today.tm_year, today.tm_mon, today.tm_mday + 1, clock[0], clock[1], 0, -1, -1, -1)))
			return downloadtime
		return -1

	def prepareTimer(self):
		self.categoriestimerStart.stop()
		self.categoriestimer.stop()
		downloadtime = self.nextDownloadTime()
		self.scheduledtime = downloadtime
		if self.startupRecovery:
			self.startupRecovery = False
			now = int(time())
			scheduled, _, _, _ = self.getCategoriesWakeup()
			wakeup_clock = localtime(scheduled) if scheduled > 0 else None
			if (config.plugins.IPToSAT.autotimerbouquets.value
					and wakeup_clock and (wakeup_clock.tm_hour, wakeup_clock.tm_min) == tuple(config.plugins.IPToSAT.timebouquets.value)
					and 0 <= now - scheduled < 600 and self.isCategoriesTimerWakeup(scheduled, now)):
				downloadtime = now
				self.scheduledtime = scheduled
		if downloadtime > 0:
			self.categoriestimer.startLongTimer(max(0, downloadtime - int(time())))
		return downloadtime

	def getCategoriesWakeup(self):
		nav = self.session.nav
		if hasattr(nav, "timertime") and hasattr(nav, "wakeuptyp") and hasattr(nav, "wasTimerWakeup"):
			return nav.timertime, nav.wakeuptyp == 3, nav.wasTimerWakeup(), getattr(nav, "wakeuptime", -1)
		wakeup_type = getattr(config.misc, "prev_wakeup_time_type", None)
		wakeup_time = getattr(config.misc, "prev_wakeup_time", None)
		wake = wakeup_time.value if wakeup_time else -1
		return wake, bool(wakeup_type and wakeup_type.value == 2), getFPWasTimerWakeup(), wake - 540

	def isCategoriesTimerWakeup(self, scheduled, now):
		wake, plugin_wakeup, was_timer_wakeup, hardware_wakeup = self.getCategoriesWakeup()
		return bool(config.plugins.IPToSAT.timebouquetsdeepstandby.value
			and was_timer_wakeup and plugin_wakeup and wake > 0 and hardware_wakeup > 0
			and abs(wake - scheduled) < 60
			and hardware_wakeup - 60 <= now < wake + 600)

	def iptosatDownloadTimer(self):
		global bouquet_update
		wake = self.scheduledtime
		self.prepareTimer()
		if not config.plugins.IPToSAT.autotimerbouquets.value:
			self.stopWakeupTracking()
			return
		if self.updating or manual_m3u_job is not None:
			log("Scheduled bouquet update skipped: another update is in progress")
			self.stopWakeupTracking()
			return
		from Screens import Standby
		now = int(time())
		self.trackUpdateWakeup(wake, now, Standby.inStandby)
		self.updating = True
		bouquet_update = getmtime(str(BOUQUET_IPTV_NORHAP)) if exists(str(BOUQUET_IPTV_NORHAP)) else None
		self.Console = Console()
		self.m3ufile = join(ENIGMA2_PATH, "iptosat_norhap.m3u")
		m3u = ""
		hostport = config.plugins.IPToSAT.domain.value + ":" + config.plugins.IPToSAT.serverport.value
		# try:
		# 	urlm3u = str(hostport) + '/get.php?username=' + str(config.plugins.IPToSAT.username.value) + '&password=' + str(config.plugins.IPToSAT.password.value) + '&type=m3u_plus&output=ts'
		# 	m3u = get(urlm3u, allow_redirects=True)
		# except Exception:
		# 	try:
		# 		urlm3u = str(hostport) + '/get.php?username=' + str(config.plugins.IPToSAT.username.value) + '&password=' + str(config.plugins.IPToSAT.password.value) + '&type=m3u_plus&output=m3u8'
		# 		m3u = get(urlm3u, allow_redirects=True)
		url = str(hostport) + '/get.php?username=' + str(config.plugins.IPToSAT.username.value) + '&password=' + str(config.plugins.IPToSAT.password.value) + '&type=m3u_plus&output=ts'
		user_agent = 'Mozilla/5.0 (Windows; U; Windows NT 5.1; en-US; rv:1.9.0.7) Gecko/2009021910 Firefox/3.0.7'
		headers = {'User-Agent': user_agent}
		request = Request(url, None, headers)
		deferToThread(self._downloadM3U, request).addCallbacks(
			self._processDownloadedM3U,
			self._downloadM3UFailed,
			callbackArgs=(wake, now),
			errbackArgs=(wake, now))

	def _downloadM3U(self, request):
		with urlopen(request) as response:
			return response.read()

	def _downloadM3UFailed(self, failure, wake, now):
		self.updating = False
		self.stopWakeupTracking()
		with open(CATEGORIES_TIMER_ERROR, "w") as fw:
			fw.write(str(failure.value))
		log("Scheduled M3U download failed: " + failure.getErrorMessage())
		return None

	def _processDownloadedM3U(self, m3u, wake, now):
		if wake - now >= 60 or not config.plugins.IPToSAT.autotimerbouquets.value:
			self.updating = False
			self.stopWakeupTracking()
			return
		if exists(str(CATEGORIES_TIMER_ERROR)):
			remove(CATEGORIES_TIMER_ERROR)
		if exists(str(CATEGORIES_TIMER_OK)):
			remove(CATEGORIES_TIMER_OK)
		try:
			storagefile = self.getM3UStorageFile()
			if categoriesAvailable() and m3u:
				deferToThread(
					self._prepareDownloadedM3U,
					m3u,
					config.plugins.IPToSAT.deletecategories.value,
					storagefile).addCallbacks(
						self._downloadPrepared,
						self._downloadPreparationFailed)
			elif m3u:
				with open(CATEGORIES_TIMER_ERROR, "w") as fw:
					fw.write(language.get(lang, "156"))
				self.updating = False
				self.stopWakeupTracking()
			else:
				with open(CATEGORIES_TIMER_ERROR, "w") as fw:
					fw.write("The M3U download was empty")
				self.updating = False
				self.stopWakeupTracking()
		except Exception as err:
			with open(CATEGORIES_TIMER_ERROR, "w") as fw:
				fw.write(str(err))
			self.updating = False
			self.stopWakeupTracking()
			log("Scheduled bouquet update failed: " + str(err))

	def getM3UStorageFile(self):
		storagefile = None
		for partition in harddiskmanager.getMountedPartitions():
			if exists("/media/usb/") and listdir("/media/usb"):
				path = "/media/usb/"
			elif exists("/media/hdd/") and listdir("/media/hdd"):
				path = "/media/hdd/"
			else:
				path = normpath(partition.mountpoint)
			if path != "/" and "net" not in path and "autofs" not in path and exists(path) and listdir(path):
				folder = join(path, f"IPToSAT/{MODEL}/M3U")
				makedirs(folder, exist_ok=True)
				storagefile = join(folder, "iptosat_norhap.m3u")
		return storagefile

	def _prepareDownloadedM3U(self, m3u, deletecategories, storagefile):
		if not categoriesAvailable():
			raise ValueError("No categories available")
		if deletecategories:
			bouquets_iptosat_norhap = [x for x in listdir(ENIGMA2_PATH) if "iptosat_norhap" in x]
			if bouquets_iptosat_norhap:
				with open(BOUQUETS_TV, "r") as fr:
					bouquetread = fr.readlines()
				with open(BOUQUETS_TV, "w") as bouquetswrite:
					bouquetswrite.writelines(line for line in bouquetread if "iptosat_norhap" not in line)
				for bouquet in bouquets_iptosat_norhap:
					remove(join(ENIGMA2_PATH, bouquet))
		with open(str(self.m3ufile), "wb") as m3ufile:
			m3ufile.write(m3u)
		with open(str(self.m3ufile), "r") as m3uread:
			charactertoreplace = m3uread.readlines()
		with open(str(self.m3ufile), "w") as m3uw:
			for line in charactertoreplace:
				if '[' in line and ']' in line and '|' in line:
					line = line.replace('[', '').replace(']', '|')
				if '|  ' in line:
					line = line.replace('|  ', '| ')
				m3uw.write(line)
		if storagefile:
			copy(self.m3ufile, storagefile)
		return True

	def _downloadPrepared(self, result):
		if exists(str(BOUQUET_IPTV_NORHAP) + ".del"):
			move(str(BOUQUET_IPTV_NORHAP) + ".del", str(BOUQUET_IPTV_NORHAP))
		deferToThread(buildBouquetsFromM3U, str(self.m3ufile)).addCallbacks(
			self._bouquetsBuilt,
			self._bouquetBuildFailed,
			callbackArgs=(result,))
		return result

	def _bouquetsBuilt(self, build_result, preparation_result):
		if not build_result:
			with open(CATEGORIES_TIMER_ERROR, "w") as fw:
				fw.write("Bouquet generation could not complete")
			self.updating = False
			self.stopWakeupTracking()
			return preparation_result
		self.Console.ePopen(
			['wget', 'wget', '-qO', '-', 'http://127.0.0.1/web/servicelistreload?mode=2'],
			self._bouquetReloaded)
		return preparation_result

	def _bouquetReloaded(self, result, retVal, extra_args):
		if retVal:
			self.updating = False
			self.stopWakeupTracking()
			message = "Bouquet reload failed (exit status %s)" % retVal
			with open(CATEGORIES_TIMER_ERROR, "w") as fw:
				fw.write(message)
			log(message)
			return
		try:
			remove(self.m3ufile)
		except OSError as err:
			log("Could not remove downloaded M3U: " + str(err))
		eConsoleAppContainer().execute('echo 1 > /proc/sys/vm/drop_caches ; echo 2 > /proc/sys/vm/drop_caches ; echo 3 > /proc/sys/vm/drop_caches')
		if isPluginInstalled("EPGImport") and exists(FOLDER_EPGIMPORT + "iptosat.channels.xml") and exists(EPG_CHANNELS_XML):
			self.Console.ePopen(['sleep 0'], self.runEPGIMPORT)
		else:
			self.finishUpdate()

	def _bouquetBuildFailed(self, failure):
		self.updating = False
		self.stopWakeupTracking()
		with open(CATEGORIES_TIMER_ERROR, "w") as fw:
			fw.write(str(failure.value))
		log("Scheduled bouquet generation failed: " + failure.getErrorMessage())
		return None

	def _downloadPreparationFailed(self, failure):
		self.updating = False
		self.stopWakeupTracking()
		with open(CATEGORIES_TIMER_ERROR, "w") as fw:
			fw.write(str(failure.value))
		log("Scheduled M3U preparation failed: " + failure.getErrorMessage())
		return None

	def userbouquetCategoriesUpdate(self):
		self.Console = Console()
		self.Console.ePopen(['sleep 115'], self.userbouquetCategoriesUpdated)

	def userbouquetCategoriesUpdated(self, result=None, retVal=None, extra_args=None):
		global bouquet_update  # noqa: F824
		self.updating = False
		bouquet_updated = getmtime(str(BOUQUET_IPTV_NORHAP)) if exists(str(BOUQUET_IPTV_NORHAP)) else None
		if bouquet_updated is not None:
			hours = f" {datetime.fromtimestamp(bouquet_updated).hour}:" if datetime.fromtimestamp(bouquet_updated).hour >= 10 else f" 0{datetime.fromtimestamp(bouquet_updated).hour}:"
			minutes = f"{datetime.fromtimestamp(bouquet_updated).minute}" if datetime.fromtimestamp(bouquet_updated).minute >= 10 else f"0{datetime.fromtimestamp(bouquet_updated).minute}"
			if bouquet_update and (int(bouquet_update) != int(bouquet_updated)):
				with open(CATEGORIES_TIMER_OK, "w") as fw:
					now = datetime.now().strftime("%A %-d %B") + " " + language.get(lang, "170") + hours + minutes
					fw.write(now)
			elif not bouquet_update and exists(str(BOUQUET_IPTV_NORHAP)):
				with open(CATEGORIES_TIMER_OK, "w") as fw:
					now = datetime.now().strftime("%A %-d %B") + " " + language.get(lang, "170") + hours + minutes
					fw.write(now)

	def runEPGIMPORT(self, result=None, retVal=None, extra_args=None):
		deferToThread(updateEPGChannelIds, FOLDER_EPGIMPORT + "iptosat.channels.xml").addCallbacks(
			self.epgChannelIdsUpdated,
			self.epgChannelIdsUpdateFailed).addErrback(self.epgImportFailed)

	def epgChannelIdsUpdated(self, report):
		logEPGChannelIdReport(report)
		self.startEPGIMPORT()

	def epgChannelIdsUpdateFailed(self, failure):
		log("EPGImport channel ID check failed: " + failure.getErrorMessage())
		self.startEPGIMPORT()

	def epgImportFailed(self, failure):
		global clearCacheEPG
		self.updating = False
		self.stopWakeupTracking()
		message = "Scheduled EPG import failed: " + failure.getErrorMessage()
		log(message)
		if clearCacheEPG:
			config.plugins.epgimport.clear_oldepg.value = True
			config.plugins.epgimport.clear_oldepg.save()
			clearCacheEPG = False
		if exists(EPG_IMPORT_CONFIG_BACK):
			if islink(EPG_IMPORT_CONFIG):
				unlink(EPG_IMPORT_CONFIG)
			if not exists(EPG_IMPORT_CONFIG):
				move(EPG_IMPORT_CONFIG_BACK, EPG_IMPORT_CONFIG)
			else:
				log("EPGImport configuration backup retained: destination already exists")
		with open(CATEGORIES_TIMER_ERROR, "w") as fw:
			fw.write(message)
		return None

	def startEPGIMPORT(self):
		global clearCacheEPG  # noqa: F824
		if config.plugins.epgimport.clear_oldepg.value:
			clearCacheEPG = True
			config.plugins.epgimport.clear_oldepg.value = False
			config.plugins.epgimport.clear_oldepg.save()
		if exists(EPG_IMPORT_CONFIG) and not exists(EPG_IMPORT_CONFIG_BACK):
			move(EPG_IMPORT_CONFIG, EPG_IMPORT_CONFIG_BACK)
		if not islink(EPG_IMPORT_CONFIG) and exists(EPG_CONFIG) and exists(EPG_IMPORT_CONFIG_BACK):
			symlink(EPG_CONFIG, EPG_IMPORT_CONFIG)
		if islink(EPG_IMPORT_CONFIG):
			from Plugins.Extensions.EPGImport.plugin import autoStartTimer  # noqa: E402
			autoStartTimer.runImport()
			self.Console = Console()
			self.Console.ePopen(['sleep 2'], self.finishedEPGIMPORT)
		else:
			self.finishUpdate()

	def finishedEPGIMPORT(self, result=None, retVal=None, extra_args=None):
		global clearCacheEPG  # noqa: F824
		if clearCacheEPG is True:
			config.plugins.epgimport.clear_oldepg.value = True
			config.plugins.epgimport.clear_oldepg.save()
			clearCacheEPG = False
		if exists(EPG_IMPORT_CONFIG_BACK):
			unlink(EPG_IMPORT_CONFIG)
			move(EPG_IMPORT_CONFIG_BACK, EPG_IMPORT_CONFIG)
		self.finishUpdate()

	def finishUpdate(self):
		if config.plugins.IPToSAT.deepstandby.value and self.shutdownEligible:
			self.shutdownDeadline = time() + 7200
			self.shutdownTimer.startLongTimer(120)
		else:
			self.stopWakeupTracking()
			self.userbouquetCategoriesUpdate()

	def deepStandbyAfterUpdateCategories(self, result=None, retVal=None, extra_args=None):
		from Screens import Standby
		if (not config.plugins.IPToSAT.autotimerbouquets.value
				or not config.plugins.IPToSAT.timebouquetsdeepstandby.value
				or not config.plugins.IPToSAT.deepstandby.value
				or not self.shutdownEligible or Standby.inStandby is not self.wakeupStandby):
			log("Automatic shutdown cancelled: standby or timer settings changed")
			self.stopWakeupTracking()
			self.userbouquetCategoriesUpdate()
			return
		service = self.session.nav.getCurrentService()
		timeshift = service and service.timeshift()
		if timeshift and timeshift.isTimeshiftActive():
			log("Automatic shutdown cancelled: timeshift is active")
			self.stopWakeupTracking()
			self.userbouquetCategoriesUpdate()
			return
		get_reasons = getattr(Standby, "getReasons", None)
		if get_reasons is not None:
			pending_activity = get_reasons(self.session)
		else:
			from Components.Task import job_manager
			from Components.Sources.StreamService import StreamServiceList
			from Screens.InfoBar import InfoBar
			from enigma import eStreamServer
			nav = self.session.nav
			next_recording = nav.RecordTimer.getNextRecordingTime()
			clients = eStreamServer.getInstance().getConnectedClients()
			info_bar = InfoBar.instance
			pending_activity = (nav.getRecordings() or job_manager.getPendingJobs()
				or (next_recording > 0 and next_recording - time() < 360)
				or (info_bar and (info_bar.ptsGetTimeshiftStatus() or info_bar.save_current_timeshift))
				or [client for client in clients if client[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1")]
				or StreamServiceList)
		if pending_activity:
			log("Automatic shutdown cancelled: receiver has pending activity")
			self.stopWakeupTracking()
			self.userbouquetCategoriesUpdate()
			return
		nav = self.session.nav
		now = time()
		next_zap = nav.RecordTimer.getNextZapTime()
		power_timer = getattr(nav, "PowerTimer", None) or getattr(nav, "Scheduler", None)
		if power_timer and (not hasattr(power_timer, "isProcessing") or power_timer.isProcessing()):
			log("Automatic shutdown cancelled: power timer activity cannot be ruled out")
			self.stopWakeupTracking()
			self.userbouquetCategoriesUpdate()
			return
		next_power = power_timer.getNextPowerManagerTime() if power_timer else -1
		if any(0 <= scheduled - now < 360 for scheduled in (next_zap, next_power) if scheduled > 0):
			log("Automatic shutdown cancelled: another timer is due")
			self.stopWakeupTracking()
			self.userbouquetCategoriesUpdate()
			return
		if isPluginInstalled("EPGImport"):
			try:
				from Plugins.Extensions.EPGImport import plugin as epgimport_plugin
			except ImportError as err:
				log("Automatic shutdown cancelled: cannot check EPG import: " + str(err))
				self.stopWakeupTracking()
				self.userbouquetCategoriesUpdate()
				return
			importer = getattr(epgimport_plugin, "epgimport", None)
			if importer is None or not hasattr(importer, "isImportRunning"):
				log("Automatic shutdown cancelled: EPG import cannot be checked")
				self.stopWakeupTracking()
				self.userbouquetCategoriesUpdate()
				return
			if importer.isImportRunning():
				if now < self.shutdownDeadline:
					log("Automatic shutdown waiting for EPG import to finish")
					self.shutdownTimer.startLongTimer(30)
				else:
					log("Automatic shutdown cancelled: EPG import did not finish in time")
					self.stopWakeupTracking()
					self.userbouquetCategoriesUpdate()
				return
		self.stopWakeupTracking()
		self.updating = False
		global bouquet_update  # noqa: F824
		bouquet_updated = getmtime(str(BOUQUET_IPTV_NORHAP)) if exists(str(BOUQUET_IPTV_NORHAP)) else None
		if bouquet_updated is not None:
			hours = f" {datetime.fromtimestamp(bouquet_updated).hour}:" if datetime.fromtimestamp(bouquet_updated).hour >= 10 else f" 0{datetime.fromtimestamp(bouquet_updated).hour}:"
			minutes = f"{datetime.fromtimestamp(bouquet_updated).minute}" if datetime.fromtimestamp(bouquet_updated).minute >= 10 else f"0{datetime.fromtimestamp(bouquet_updated).minute}"
			if bouquet_update and (int(bouquet_update) != int(bouquet_updated)):
				with open(CATEGORIES_TIMER_OK, "w") as fw:
					now = datetime.now().strftime("%A %-d %B") + " " + language.get(lang, "170") + hours + minutes
					fw.write(now)
			elif not bouquet_update and exists(str(BOUQUET_IPTV_NORHAP)):
				with open(CATEGORIES_TIMER_OK, "w") as fw:
					now = datetime.now().strftime("%A %-d %B") + " " + language.get(lang, "170") + hours + minutes
					fw.write(now)
		self.session.open(TryQuitMainloop, 1)

	def refreshScheduler(self, delay=True):
		self.categoriestimerStart.stop()
		self.categoriestimer.stop()
		if self.shutdownTimer.isActive():
			self.userbouquetCategoriesUpdate()
		self.stopWakeupTracking()
		self.shutdownTimer.stop()
		if config.plugins.IPToSAT.autotimerbouquets.value:
			if delay:
				self.categoriestimerStart.start(15000, True)
			else:
				self.prepareTimer()


class TimerOffCard:
	def __init__(self):
		self.cardofftimer = eTimer()
		self.cardofftimerStart = eTimer()
		self.cardofftimer.callback.append(self.iptosatCardOffTimer)
		self.cardpolltimer = eTimer()
		self.cardpolltimer.timeout.get().append(self.cardPollTimer)
		self.refreshTimerCard()

	def cardPollTimer(self):
		self.cardpolltimer.stop()
		self.scheduledtime = self.prepareTimer()

	def getTimeOffCard(self):
		now = localtime(time())
		current_day = int(now.tm_wday)
		return int(mktime((now.tm_year, now.tm_mon, now.tm_mday, config.plugins.IPToSAT.timecardoff[current_day].value[0], config.plugins.IPToSAT.timecardoff[current_day].value[1], 0, now.tm_wday, now.tm_yday, now.tm_isdst)))

	def prepareTimer(self):
		self.cardofftimerStart.stop()
		cardofftime = self.getTimeOffCard()
		now = int(time())
		if cardofftime > 0:
			if cardofftime < now:
				cardofftime += 24 * 3600
				while (int(cardofftime) - 30) < now:
					cardofftime += 24 * 3600
			nextime = cardofftime - now
			self.cardofftimer.startLongTimer(nextime)
		else:
			cardofftime = -1
		return cardofftime

	def sequencetimers(self, currentservice):
		eConsoleAppContainer().execute("sleep 625 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 628 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 900 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 903 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 1530 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 1533 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 1800 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 1803 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 2430 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 2433 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 2700 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 2703 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 3330 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 3333 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 3600 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 3603 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 4230 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 4233 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 4500 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 4503 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 5130 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 5133 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 5400 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 5403 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 6030 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 6033 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 6300 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 6303 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 6930 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 6933 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 7200 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 7203 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 7830 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 7833 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 8100 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 8103 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 8730 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 8733 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 9000 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 9003 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 9630 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsonall ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsoncard " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_NO_CARD + " ; mv " + OSCAM_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 9633 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		eConsoleAppContainer().execute("sleep 9900 ; mv " + PLAYLIST_PATH + " " + ENIGMA2_PATH_LISTS + "iptosatjsoncard ; mv " + ENIGMA2_PATH_LISTS + "iptosatjsonall " + PLAYLIST_PATH + " ; mv " + OSCAM_SERVICES + " " + OSCAM_CARD + " ; mv " + OSCAM_NO_CARD + " " + OSCAM_SERVICES + f' && /etc/init.d/softcam.oscam restart && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={config.servicelist.startupservice.value}')
		eConsoleAppContainer().execute(f'sleep 9903 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
		config.plugins.IPToSAT.sequencetimers.value = False
		config.plugins.IPToSAT.sequencetimers.save()
		now = localtime(time())
		current_day = int(now.tm_wday)
		config.plugins.IPToSAT.timecardoff[current_day] = ConfigClock(default=((19 * 60 + 30) * 60))
		config.plugins.IPToSAT.timecardoff[current_day].value = config.plugins.IPToSAT.timecardoff[current_day].default
		config.plugins.IPToSAT.timecardoff[current_day].save()
		config.plugins.IPToSAT.timecardon[current_day] = ConfigClock(default=((23 * 60) * 60))
		config.plugins.IPToSAT.timecardon[current_day].value = config.plugins.IPToSAT.timecardon[current_day].default
		config.plugins.IPToSAT.timecardon[current_day].save()

	def iptosatCardOffTimer(self):
		import Screens.Standby  # noqa: E402
		self.cardofftimer.stop()
		now = int(time())
		cardoff = self.getTimeOffCard()
		if not Screens.Standby.inStandby:
			try:
				currentservice = NavigationInstance.instance.getCurrentlyPlayingServiceReference().toString()
			except Exception:
				return
		if cardoff - now < 60 and not NavigationInstance.instance.getRecordings() and config.plugins.IPToSAT.timerscard.value:
			if exists(str(PLAYLIST_PATH)) and exists(str(OSCAM_SERVICES)):
				if exists(str(ENIGMA2_PATH_LISTS + "iptosatjsonall")):
					if exists(str(OSCAM_NO_CARD)):
						move(PLAYLIST_PATH, ENIGMA2_PATH_LISTS + "iptosatjsoncard")
						move(ENIGMA2_PATH_LISTS + "iptosatjsonall", PLAYLIST_PATH)
						move(OSCAM_SERVICES, OSCAM_CARD)
						move(OSCAM_NO_CARD, OSCAM_SERVICES)
						if not Screens.Standby.inStandby:
							if currentservice:
								if "http" not in currentservice:
									NavigationInstance.instance.stopService()
									eConsoleAppContainer().execute(f'sleep 3 && {RESTART_OSCAM} && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
								if BoxInfo.getItem("distro") == "norhap":
									if config.plugins.IPToSAT.sequencetimers.value and SystemInfo["FbcTunerPowerAlwaysOn"]:
										self.sequencetimers(currentservice)
						else:
							eConsoleAppContainer().execute(RESTART_OSCAM)
					elif exists(str(OSCAM_CARD)):
						move(OSCAM_SERVICES, OSCAM_NO_CARD)
						move(OSCAM_CARD, OSCAM_SERVICES)
						if exists(str(OSCAM_NO_CARD)):
							move(PLAYLIST_PATH, ENIGMA2_PATH_LISTS + "iptosatjsoncard")
							move(ENIGMA2_PATH_LISTS + "iptosatjsonall", PLAYLIST_PATH)
							move(OSCAM_SERVICES, OSCAM_CARD)
							move(OSCAM_NO_CARD, OSCAM_SERVICES)
							eConsoleAppContainer().execute("sleep 1 && " + RESTART_OSCAM)
				else:
					if exists(str(OSCAM_NO_CARD)):
						move(OSCAM_SERVICES, OSCAM_CARD)
						move(OSCAM_NO_CARD, OSCAM_SERVICES)
						eConsoleAppContainer().execute("sleep 3 && " + RESTART_OSCAM)

	def refreshTimerCard(self):
		current_day = int(localtime().tm_wday)
		now = int(time())
		if config.plugins.IPToSAT.timecardoff[current_day].value:
			self.cardofftimerStart.callback.append(self.prepareTimer)
			self.cardofftimerStart.start(15000, True)  # Delay for localtime to display real time e.g. Start from the rear button or from the power supply.


class TimerOnCard:
	def __init__(self):
		self.cardontimer = eTimer()
		self.cardontimerStart = eTimer()
		self.cardontimer.callback.append(self.iptosatCardOnTimer)
		self.cardpolltimer = eTimer()
		self.cardpolltimer.timeout.get().append(self.cardPollTimer)
		self.refreshTimerCard()

	def cardPollTimer(self):
		self.cardpolltimer.stop()
		self.scheduledtime = self.prepareTimer()

	def getTimeOnCard(self):
		now = localtime(time())
		current_day = int(now.tm_wday)
		return int(mktime((now.tm_year, now.tm_mon, now.tm_mday, config.plugins.IPToSAT.timecardon[current_day].value[0], config.plugins.IPToSAT.timecardon[current_day].value[1], 0, now.tm_wday, now.tm_yday, now.tm_isdst)))

	def prepareTimer(self):
		self.cardontimer.stop()
		self.cardontimerStart.stop()
		cardontime = self.getTimeOnCard()
		now = int(time())
		if cardontime > 0:
			if cardontime < now:
				cardontime += 24 * 3600
				while (int(cardontime) - 30) < now:
					cardontime += 24 * 3600
			nextime = cardontime - now
			self.cardontimer.startLongTimer(nextime)
		else:
			cardontime = -1
		return cardontime

	def iptosatCardOnTimer(self):
		import Screens.Standby  # noqa: E402
		self.cardontimer.stop()
		now = int(time())
		cardon = self.getTimeOnCard()
		if cardon - now < 60 and not NavigationInstance.instance.getRecordings() and config.plugins.IPToSAT.timerscard.value:
			if exists(str(ENIGMA2_PATH_LISTS + "iptosatjsoncard")) and exists(str(OSCAM_CARD)):
				move(PLAYLIST_PATH, ENIGMA2_PATH_LISTS + "iptosatjsonall")
				move(ENIGMA2_PATH_LISTS + "iptosatjsoncard", PLAYLIST_PATH)
				move(OSCAM_SERVICES, OSCAM_NO_CARD)
				move(OSCAM_CARD, OSCAM_SERVICES)
				if not Screens.Standby.inStandby:
					try:
						currentservice = NavigationInstance.instance.getCurrentlyPlayingServiceReference().toString()
					except Exception:
						return
					if currentservice:
						if "http" not in currentservice:
							NavigationInstance.instance.stopService()
							eConsoleAppContainer().execute(f'sleep 1 && {RESTART_OSCAM} && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
			elif not exists(str(ENIGMA2_PATH_LISTS + "iptosatjsoncard")) and exists(str(OSCAM_CARD)):
				move(OSCAM_SERVICES, OSCAM_NO_CARD)
				move(OSCAM_CARD, OSCAM_SERVICES)
				eConsoleAppContainer().execute("sleep 1 && " + RESTART_OSCAM)
			elif exists(str(ENIGMA2_PATH_LISTS + "iptosatjsoncard")) and exists(str(OSCAM_NO_CARD)):
				move(PLAYLIST_PATH, ENIGMA2_PATH_LISTS + "iptosatjsonall")
				move(ENIGMA2_PATH_LISTS + "iptosatjsoncard", PLAYLIST_PATH)
				eConsoleAppContainer().execute("sleep 1 && " + RESTART_OSCAM)

	def refreshTimerCard(self):
		current_day = int(localtime().tm_wday)
		now = int(time())
		if config.plugins.IPToSAT.timecardon[current_day].value:
			self.cardontimerStart.callback.append(self.prepareTimer)
			self.cardontimerStart.start(15000, True)  # Delay for localtime to display real time e.g. Start from the rear button or from the power supply.


class IPToSAT(Screen):
	def __init__(self, session):
		global notresetchannels
		Screen.__init__(self, session)
		self.session = session
		self.__event_tracker = ServiceEventTracker(screen=self, eventmap={
			iPlayableService.evStart: self.__evStart,
			iPlayableService.evTunedIn: self.__evStart,
			iPlayableService.evEnd: self.__evEnd,
			iPlayableService.evStopped: self.__evEnd,
		})
		self.Timer = eTimer()
		if notresetchannels is False:
			try:
				self.Timer.callback.append(self.get_channel)
			except Exception:
				self.Timer_conn = self.Timer.timeout.connect(self.get_channel)
		else:
			notresetchannels = False
		"""
		Card timer, unused code.
		if BoxInfo.getItem("distro") in ("norhap", "openspa"):
			if config.plugins.IPToSAT.cardday[day].value and config.plugins.IPToSAT.timerscard.value:
				self.timercardOff = TimerOffCard()  # card timer initializer off from reboot
				self.timercardOn = TimerOnCard()  # card timer initializer on from reboot
		END Card timer, unused code.
		"""
		self.container = eConsoleAppContainer()
		try:
			self.container.appClosed.append(self.__playerClosed)
		except AttributeError:
			self.playerClosedConn = self.container.appClosed.connect(self.__playerClosed)
		self.playerStopRequested = False
		self.ip_sat = False
		self.fccRestartRequired = False
		self.pendingPlayback = None
		self.playerExitTimer = eTimer()
		self.playerExitTimer.callback.append(self.__playerExitTimeout)
		self.resumePlaybackTimer = eTimer()
		self.resumePlaybackTimer.callback.append(self.__resumePlayback)
		self.pendingInstantRecording = None
		self.instantRecording = None
		self.instantRecordingRefs = set()
		self.instantRecordingHost = None
		self.instantRecordingTimer = eTimer()
		self.instantRecordingTimer.callback.append(self.__startInstantRecording)
		self.blockedPlayback = None
		self.blockedPlaybackTimer = eTimer()
		self.blockedPlaybackTimer.callback.append(self.__clearBlockedPlayback)
		self.session.ipToSAT = self
		self.session.nav.ipToSAT = self
		if hasattr(self.session.nav, "playServiceExtensions") and hasattr(self.session.nav, "originalPlayingServiceReference"):
			self.session.nav.playServiceExtensions.insert(0, self.__deferPlayback)
			self.onClose.append(self.__removePlaybackExtension)
		else:
			print("[IPToSAT] IPTV handover unavailable: Navigation extension support missing")

	def __removePlaybackExtension(self):
		self.pendingPlayback = None
		self.playerExitTimer.stop()
		self.resumePlaybackTimer.stop()
		self.instantRecordingTimer.stop()
		self.pendingInstantRecording = None
		self.blockedPlaybackTimer.stop()
		self.blockedPlayback = None
		if getattr(self.session, "ipToSAT", None) is self:
			del self.session.ipToSAT
		if getattr(self.session.nav, "ipToSAT", None) is self:
			del self.session.nav.ipToSAT
		self.session.nav.playServiceExtensions.remove(self.__deferPlayback)

	def __instantRecordingBusy(self):
		if self.instantRecording is not None and (self.instantRecording.state >= self.instantRecording.StateEnded
				or (self.instantRecording.cancelled and getattr(self.instantRecording, "record_service", None) is None)):
			self.instantRecording = None
			self.instantRecordingRefs.clear()
			self.instantRecordingHost = None
		return self.pendingInstantRecording is not None or self.instantRecording is not None

	def __instantRecordingError(self, reason, message="274"):
		print(f"[IPToSAT] instant recording: {reason}")
		self.session.open(MessageBox, language.get(lang, message), type=MessageBox.TYPE_ERROR)

	@staticmethod
	def __recordingDetails(ref):
		if not config.plugins.IPToSAT.enable.value:
			return None
		ref = ref.ref if isinstance(ref, ServiceReference) else ref
		if ref is None:
			raise ValueError("missing recording service reference")
		if ref.flags & eServiceReference.isGroup:
			ref = getBestPlayableServiceReference(ref, eServiceReference()) or ref
		playlist = getPlaylist()
		if playlist is None and fileExists(PLAYLIST_PATH):
			raise ValueError("unreadable playlist")
		if playlist is not None and not isinstance(playlist, dict):
			raise ValueError("invalid playlist")
		channels = playlist.get("playlist") if playlist is not None else []
		if not isinstance(channels, list) or not all(isinstance(channel, dict) for channel in channels):
			raise ValueError("invalid playlist")
		channel = next((channel for channel in channels if channel.get("sref") == ref.toString()), None)
		url = channel.get("url") if channel is not None else ref.getPath()
		if channel is None and not url.lower().startswith(("http://", "https://")):
			return None
		if not isinstance(url, str):
			raise ValueError("missing recording URL")
		parsed = urlsplit(url)
		if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.port == 0:
			raise ValueError("invalid recording URL")
		if channel is None:
			domain = config.plugins.IPToSAT.domain.value
			host = urlsplit(domain if "://" in domain else "http://" + domain).hostname
			username = config.plugins.IPToSAT.username.value
			if parsed.hostname != host and not (username and username in unquote(parsed.path).split("/")):
				return None
			recordRef = ref
		else:
			recordRef = eServiceReference(eServiceReference.idServiceMP3, 0, url)
			for index in range(8):
				recordRef.setUnsignedData(index, ref.getUnsignedData(index))
			recordRef.setName(ServiceReference(ref).getServiceName())
		refs = {channel["sref"] for channel in channels if isinstance(channel.get("sref"), str)}
		return recordRef, refs, parsed.hostname.lower()

	@classmethod
	def resolveRecordingReference(cls, ref):
		details = cls.__recordingDetails(ref)
		return details[0] if details is not None else ref

	def __nativeRecorderAvailable(self):
		return not (isPluginInstalled("ServiceHisilicon")
			or (isPluginInstalled("ServiceApp") and config.plugins.serviceapp.servicemp3.replace.value))

	def recordingWarning(self, ref, active=False):
		try:
			handled = self.__recordingDetails(ref) is not None
		except (OSError, ValueError):
			print("[IPToSAT] cannot resolve service for recording warning")
			return language.get(lang, "274")
		if handled and not allowsMultipleRecordings():
			return language.get(lang, "280" if active else "279")
		return None

	def validateRecordingTimer(self, ref, external=False):
		try:
			details = self.__recordingDetails(ref)
		except (OSError, ValueError):
			self.__instantRecordingError("cannot resolve timer service")
			return False
		if details is None:
			return True
		if not self.__nativeRecorderAvailable():
			self.__instantRecordingError("native ServiceMP3 backend required", "277")
			return False
		if external and details[0].toString() != ServiceReference(ref).toString():
			self.__instantRecordingError("linked DVB timers must be recorded locally", "282")
			return False
		return True

	def __otherSubscriptionRecording(self, entry=None):
		self.__instantRecordingBusy()
		if self.instantRecording is not None and self.instantRecording is not entry:
			return self.instantRecording
		for other in self.session.nav.RecordTimer.timer_list:
			if other is not entry and not other.justplay and getattr(other, "record_service", None) is not None:
				if self.__recordingDetails(other.service_ref) is not None:
					return other
		return None

	def prepareRecording(self, entry):
		try:
			details = self.__recordingDetails(entry.service_ref)
		except (OSError, ValueError):
			return self.__rejectScheduledRecording(entry, "cannot resolve recording URL")
		if details is None:
			return "ready"
		if not self.__nativeRecorderAvailable():
			return self.__rejectScheduledRecording(entry, "native ServiceMP3 backend required", "277")
		recordRef, refs, host = details
		if not allowsMultipleRecordings():
			if self.pendingInstantRecording is not None:
				return self.__rejectScheduledRecording(entry, "subscription connection already reserved", "281")
			try:
				other = self.__otherSubscriptionRecording(entry)
			except (OSError, ValueError):
				return self.__rejectScheduledRecording(entry, "cannot identify existing recording")
			if other is not None:
				if other.end <= entry.begin and time() < entry.begin:
					return "waiting"
				return self.__rejectScheduledRecording(entry, "subscription is already recording", "281")
			if self.instantRecording is not entry:
				self.instantRecording = entry
				self.instantRecordingRefs = refs
				self.instantRecordingHost = host
				self.instantRecordingDeadline = time() + 10
				current = self.session.nav.getCurrentlyPlayingServiceReference()
				try:
					stopPlayback = self.container.running() or (current is not None and self.__recordingDetails(current) is not None)
				except (OSError, ValueError):
					return self.__rejectScheduledRecording(entry, "cannot identify current playback")
				if stopPlayback:
					self.session.nav.stopService()
					self.__stopPlayer()
			if self.container.running():
				if time() >= self.instantRecordingDeadline:
					return self.__rejectScheduledRecording(entry, "player exit timed out", "269")
				return "waiting"
			entry.iptosatRecordingProtected = True
		entry.iptosatRecordingRef = recordRef
		return "ready"

	def __rejectScheduledRecording(self, entry, reason, message="274"):
		entry.log(1, "IPToSAT: " + reason)
		AddPopup(language.get(lang, message), type=MessageBox.TYPE_ERROR, timeout=10)
		self.finishRecording(entry)
		return "failed"

	def finishRecording(self, entry):
		if self.instantRecording is entry:
			self.instantRecording = None
			self.instantRecordingRefs.clear()
			self.instantRecordingHost = None
		for attribute in ("iptosatRecordingRef", "iptosatRecordingProtected"):
			if hasattr(entry, attribute):
				delattr(entry, attribute)

	def recordInstant(self, ref, startRecording):
		try:
			occupied = not allowsMultipleRecordings() and self.__otherSubscriptionRecording() is not None
		except (OSError, ValueError):
			self.__instantRecordingError("cannot identify existing recording")
			return
		if self.__instantRecordingBusy() or occupied:
			self.__instantRecordingError("another recording or handover is active")
			return
		if not hasattr(self.session.nav, "playServiceExtensions") or self.__deferPlayback not in self.session.nav.playServiceExtensions:
			self.__instantRecordingError("Navigation extension support missing")
			return
		if not self.__nativeRecorderAvailable():
			self.__instantRecordingError("native ServiceMP3 backend required", "277")
			return
		logical = self.session.nav.getCurrentlyPlayingServiceOrGroup()
		current = self.session.nav.getCurrentlyPlayingServiceReference()
		if not config.plugins.IPToSAT.enable.value or logical is None or current is None or ServiceReference(ref).toString() != logical.toString():
			self.__instantRecordingError("selected service is not the playing service")
			return
		try:
			details = self.__recordingDetails(current)
		except (OSError, ValueError):
			self.__instantRecordingError("cannot resolve playing service")
			return
		if details is None:
			self.__instantRecordingError("playing service is not linked")
			return
		recordRef, refs, host = details
		request = (logical.toString(), recordRef, startRecording)
		self.pendingInstantRecording = request
		self.instantRecordingRefs = refs
		self.instantRecordingHost = host
		self.session.openWithCallback(lambda answer: self.__prepareInstantRecording(request, answer),
			MessageBox, language.get(lang, "273"), type=MessageBox.TYPE_YESNO, default=False)

	def __prepareInstantRecording(self, request, answer):
		if self.pendingInstantRecording is not request:
			return
		if not answer:
			self.pendingInstantRecording = None
			return
		current = self.session.nav.getCurrentlyPlayingServiceOrGroup()
		try:
			occupied = not allowsMultipleRecordings() and self.__otherSubscriptionRecording() is not None
		except (OSError, ValueError):
			self.pendingInstantRecording = None
			self.__instantRecordingError("cannot identify existing recording")
			return
		if current is None or current.toString() != request[0] or occupied:
			self.pendingInstantRecording = None
			self.__instantRecordingError("service or recording changed during confirmation", "276")
			return
		self.Timer.stop()
		self.pendingPlayback = None
		self.playerExitTimer.stop()
		self.resumePlaybackTimer.stop()
		self.session.nav.stopService()
		self.__stopPlayer()
		self.instantRecordingDeadline = time() + 10
		self.instantRecordingTimer.start(100, True)

	def __startInstantRecording(self):
		request = self.pendingInstantRecording
		if request is None:
			return
		if self.container.running():
			if time() < self.instantRecordingDeadline:
				self.instantRecordingTimer.start(100, True)
				return
			self.pendingInstantRecording = None
			self.__instantRecordingError("player exit timed out; recording cancelled", "269")
			return
		try:
			occupied = not allowsMultipleRecordings() and self.__otherSubscriptionRecording() is not None
		except (OSError, ValueError):
			self.pendingInstantRecording = None
			self.__instantRecordingError("cannot identify existing recording")
			return
		if occupied:
			self.pendingInstantRecording = None
			self.__instantRecordingError("another recording started during handover")
			return
		_logical, recordRef, startRecording = request
		self.pendingInstantRecording = None
		self.instantRecording = startRecording(recordRef)
		if self.instantRecording is None:
			self.__instantRecordingError("recording was not accepted")
		elif allowsMultipleRecordings():
			self.instantRecording = None

	def __deferPlayback(self, navigation, ref, event, infoBar):
		self.blockedPlayback = None
		self.blockedPlaybackTimer.stop()
		if self.pendingInstantRecording is not None:
			self.pendingInstantRecording = None
			self.instantRecordingTimer.stop()
			self.__instantRecordingError("channel changed during handover", "276")
		if self.__instantRecordingBusy():
			try:
				sameHost = (urlsplit(ref.getPath()).hostname == self.instantRecordingHost
					or self.__recordingDetails(ref) is not None)
			except (OSError, ValueError):
				print("[IPToSAT] invalid playback URL while instant recording is active")
				sameHost = True
			if ref.toString() in self.instantRecordingRefs or sameHost:
				Toast.instance.showToast(language.get(lang, "275"), Toast.TYPE_INFO, 10)
				self.blockedPlayback = (navigation.originalPlayingServiceReference, navigation.getCurrentlyPlayingServiceReference())
				self.blockedPlaybackTimer.start(0, True)
				return ref, True
		self.pendingPlayback = None
		self.playerExitTimer.stop()
		self.resumePlaybackTimer.stop()
		if self.container.running() and (ref.type == 4097 or ref.getPath().startswith("/")):
			self.pendingPlayback = (navigation.originalPlayingServiceReference, navigation.currentlyPlayingServiceReference)
			self.playerExitTimer.start(10000, True)
			self.__stopPlayer()
			print("[IPToSAT] waiting for player exit before starting native playback")
			return ref, True
		return ref

	def __pendingPlaybackIsCurrent(self, pendingPlayback=None):
		if pendingPlayback is None:
			pendingPlayback = self.pendingPlayback
		if pendingPlayback is None:
			return False
		logical, service = pendingPlayback
		navigation = self.session.nav
		return (navigation.originalPlayingServiceReference == logical
			and navigation.getCurrentlyPlayingServiceReference() == service
			and navigation.getCurrentService() is None)

	def __clearBlockedPlayback(self):
		if self.blockedPlayback is not None and self.__pendingPlaybackIsCurrent(self.blockedPlayback):
			# Navigation finishes updating its logical service after the extension returns.
			self.session.nav.stopService()
		self.blockedPlayback = None

	def __resumePlayback(self):
		if not self.__pendingPlaybackIsCurrent():
			self.pendingPlayback = None
			return
		logical, _service = self.pendingPlayback
		self.pendingPlayback = None
		print("[IPToSAT] player exited; resuming native playback")
		self.session.nav.playService(logical, checkParentalControl=False, forceRestart=True)

	def __playerExitTimeout(self):
		if self.__pendingPlaybackIsCurrent():
			print("[IPToSAT] player did not exit; native playback start cancelled")
			self.pendingPlayback = None
			self.session.nav.stopService()
			Toast.instance.showToast(language.get(lang, "269"), Toast.TYPE_ERROR, 10)
		else:
			self.pendingPlayback = None

	def __playerClosed(self, exitCode):
		if self.playerStopRequested:
			print(f"[IPToSAT] player stopped with exit code {exitCode}")
		self.playerStopRequested = False
		if self.pendingPlayback is not None:
			self.playerExitTimer.stop()
			self.resumePlaybackTimer.start(0, True)

	def __stopPlayer(self):
		player = config.plugins.IPToSAT.player.value
		running = self.container.running()
		if running and self.playerStopRequested:
			return
		if running:
			self.playerStopRequested = True
		if player == "exteplayer3":
			self.container.write("q\n", 2)
		else:
			self.container.sendCtrlC()

	def current_channel(self, channel, lastservice):
		playlist = getPlaylist()
		player = config.plugins.IPToSAT.player.value
		if channel and playlist and not self.ip_sat:
			for ch in playlist['playlist']:
				if ch['sref'] == str(ServiceReference(lastservice)):
					self.session.nav.stopService()
					result = self.container.execute(f"{player} {ch['url']}")
					if result:
						print(f"[IPToSAT] player start failed: {result}")
					self.session.nav.playService(lastservice)
					self.ip_sat = True
					break
		if not self.session.nav.getRecordings():
			self.recording = False
			self.recordingASingleConnection = False
		else:
			if allowsMultipleRecordings() is False:
				self.recordingASingleConnection = True
		if isIPToSAT() and self.session.nav.getRecordings():
			if not self.recordingASingleConnection and isPluginInstalled("FastChannelChange") and config.plugins.IPToSAT.typecategories.value in ("all", "live"):
				self.__resetDataBase()
				self.__InfoallowsMultipleRecordingsFBC()

	def get_channel(self):
		if self.__instantRecordingBusy():
			return
		try:
			if not getChannelOnFallbackTuner():
				if isPluginInstalled("FastChannelChange"):
					if config.plugins.fccsetup.activate.value:
						config.plugins.fccsetup.activate.value = False
						config.plugins.fccsetup.activate.save()
						self.fccRestartRequired = True
						self.deactivateFCC()
						return
					if self.fccRestartRequired or BoxInfo.getItem("FCCactive", False):
						if self.ip_sat:
							self.__stopPlayer()
							self.ip_sat = False
						print("[IPToSAT] playback blocked until FCC is disabled and Enigma2 is restarted")
						return
				if self.session.nav.getCurrentlyPlayingServiceReference():
					if "http" in self.session.nav.getCurrentlyPlayingServiceReference().toString() and self.session.nav.getRecordings():
						recording_same_subscription = config.plugins.IPToSAT.username.value in self.session.nav.getCurrentlyPlayingServiceReference().toString() or config.plugins.IPToSAT.domain.value.replace("http://", "").replace("https://", "") in self.session.nav.getCurrentlyPlayingServiceReference().toString()
						if self.recordingASingleConnection and allowsMultipleRecordings() is False:
							self.recording = True
						if allowsMultipleRecordings() is True and isPluginInstalled("FastChannelChange") and not self.recording:
							self.recording = True
							self.__InfoallowsMultipleRecordingsFBC()
						if self.ip_sat:
							self.__stopPlayer()
							self.ip_sat = False
						if allowsMultipleRecordings() is False and not self.recordingASingleConnection:
							if recording_same_subscription and config.plugins.IPToSAT.typecategories.value in ("all", "live"):
								self.__recordingInfo()
								self.recordingASingleConnection = True
								self.__resetDataBase()
						else:
							if allowsMultipleRecordings() is False and config.plugins.IPToSAT.typecategories.value in ("all", "live"):
								self.__resetDataBase()
				service = self.session.nav.getCurrentService()
				if service:
					info = service and service.info()
					if info:
						FeInfo = service and service.frontendInfo()
						if FeInfo:
							SNR = FeInfo.getFrontendInfo(iFrontendInformation.signalQuality) / 655
							isCrypted = info and info.getInfo(iServiceInformation.sIsCrypted)
							if isCrypted or isIPToSAT():
								if SNR > 10 and self.session.nav.getCurrentlyPlayingServiceReference():
									lastservice = self.session.nav.getCurrentlyPlayingServiceReference()
									channel_name = ServiceReference(lastservice).getServiceName()
									self.current_channel(channel_name, lastservice)
							else:
								if self.ip_sat:
									self.__stopPlayer()
									self.ip_sat = False
		except Exception as error:
			print(f"[IPToSAT] get_channel failed: {type(error).__name__}")

	def __evStart(self):
		initializetime = 1000
		if not self.Timer.isActive() or not isIPToSAT():
			self.Timer.start(initializetime)

	def __recordingInfo(self):
		self.__stopPlayer()
		self.Timer.stop()
		if not isPluginInstalled("FastChannelChange"):
			Toast.instance.showToast(language.get(lang, "214"), Toast.TYPE_INFO, 20)
		else:
			Toast.instance.showToast(language.get(lang, "218"), Toast.TYPE_INFO, 20)

	def __InfoallowsMultipleRecordingsFBC(self):
		self.__stopPlayer()
		self.Timer.stop()
		Toast.instance.showToast(language.get(lang, "215"), Toast.TYPE_INFO, 20)

	def __resetDataBase(self):
		if exists(resolveFilename(SCOPE_CONFIG, "lamedb")) and not exists(resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/lamedb")):
			copy(resolveFilename(SCOPE_CONFIG, "lamedb"), resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/lamedb"))
		if exists(resolveFilename(SCOPE_CONFIG, "lamedb5")) and not exists(resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/lamedb5")):
			copy(resolveFilename(SCOPE_CONFIG, "lamedb5"), resolveFilename(SCOPE_PLUGINS, "Extensions/IPToSAT/lamedb5"))

	def deactivateFCC(self):
		self.__stopPlayer()
		self.ip_sat = False
		self.Timer.stop()

		def restartDisableFCC(answer=False):
			if answer:
				self.session.open(TryQuitMainloop, 3)

		if not self.session.nav.getRecordings():
			if BoxInfo.getItem("distro") == "norhap":
				from Screens.Standby import checkTimeshiftRunning  # noqa: E402
				if not checkTimeshiftRunning():
					self.session.openWithCallback(restartDisableFCC, MessageBox, language.get(lang, "219"), type=MessageBox.TYPE_YESNO, simple=True)
			else:
				from Screens.InfoBar import InfoBar  # noqa: E402
				inTimeshift = InfoBar and InfoBar.instance and InfoBar.ptsGetTimeshiftStatus(InfoBar.instance)
				if not inTimeshift:
					self.session.openWithCallback(restartDisableFCC, MessageBox, language.get(lang, "219"), type=MessageBox.TYPE_YESNO, simple=True)
		else:
			Toast.instance.showToast(language.get(lang, "120"), Toast.TYPE_INFO, 15)

	def __evEnd(self):
		self.ip_sat = False
		self.Timer.stop()
		player_ative = str(ProcessList().named(f"{config.plugins.IPToSAT.player.value}")).strip("[]")
		if player_ative:
			self.__stopPlayer()


class ManualM3UUpdate:
	def __init__(self, screen, request):
		self.screen = screen
		self.request = request
		self.m3ufile = join(ENIGMA2_PATH, "iptosat_norhap.m3u")
		self.m3ustoragefile = screen.m3ustoragefile if screen.storage else None
		self.deletecategories = config.plugins.IPToSAT.deletecategories.value
		self.bouquet_update = bouquet_update
		self.console = Console()
		self.container = None

	def start(self):
		deferToThread(
			self._downloadAndPrepare,
			self.request,
			self.m3ufile,
			self.m3ustoragefile,
			self.deletecategories).addCallback(self._downloadReady).addErrback(self._downloadFailed)

	def _downloadAndPrepare(self, request, m3ufile, m3ustoragefile, deletecategories):
		with urlopen(request) as response:
			m3u = response.read()
		if not m3u:
			raise ValueError("The M3U download was empty")
		if not categoriesAvailable():
			raise ValueError("No categories available")
		if deletecategories:
			bouquets = [name for name in listdir(ENIGMA2_PATH) if "iptosat_norhap" in name]
			if bouquets:
				with open(BOUQUETS_TV, "r") as bouquetread:
					lines = bouquetread.readlines()
				with open(BOUQUETS_TV, "w") as bouquetwrite:
					bouquetwrite.writelines(line for line in lines if "iptosat_norhap" not in line)
				for bouquet in bouquets:
					remove(join(ENIGMA2_PATH, bouquet))
		with open(m3ufile, "wb") as m3uwrite:
			m3uwrite.write(m3u)
		with open(m3ufile, "r") as m3uread:
			lines = m3uread.readlines()
		with open(m3ufile, "w") as m3uwrite:
			for line in lines:
				if '[' in line and ']' in line and '|' in line:
					line = line.replace('[', '').replace(']', '|')
				if '|  ' in line:
					line = line.replace('|  ', '| ')
				m3uwrite.write(line)
		if m3ustoragefile:
			copy(m3ufile, m3ustoragefile)
		return True

	def _downloadReady(self, result):
		return deferToThread(buildBouquetsFromM3U, str(self.m3ufile)).addCallback(
			self._bouquetsBuilt, result)

	def _bouquetsBuilt(self, build_result, download_result):
		if not build_result:
			raise RuntimeError("Bouquet generation could not complete")
		eConsoleAppContainer().execute(
			'wget -qO - http://127.0.0.1/web/servicelistreload?mode=2 ; rm -f ' + str(self.m3ufile) +
			' ; echo 1 > /proc/sys/vm/drop_caches ; echo 2 > /proc/sys/vm/drop_caches ; echo 3 > /proc/sys/vm/drop_caches')
		if build_result and isPluginInstalled("EPGImport") and exists(FOLDER_EPGIMPORT + "iptosat.channels.xml") and exists(EPG_CHANNELS_XML):
			self.console.ePopen(['sleep 0'], self._runEPGIMPORT)
		else:
			self._scheduleBouquetCheck()
		return download_result

	def _downloadFailed(self, failure):
		error = str(failure.value)
		try:
			with open(CATEGORIES_TIMER_ERROR, "w") as errorfile:
				errorfile.write(error)
			screen = self.screen
			if screen is not None and not screen._screen_closed:
				if failure.check(TimeoutError):
					screen.session.open(MessageBox, language.get(lang, "221"), MessageBox.TYPE_ERROR, default=False)
				else:
					screen.assignWidgetScript("#00ff2525", "ERROR: " + error + "\n" + language.get(lang, "6"))
			else:
				log(error)
		except Exception as err:
			log(err)
		finally:
			self._finish()
		return None

	def _runEPGIMPORT(self, result=None, retVal=None, extra_args=None):
		deferToThread(updateEPGChannelIds, FOLDER_EPGIMPORT + "iptosat.channels.xml").addCallbacks(
			self._epgChannelIdsUpdated,
			self._epgChannelIdsUpdateFailed)

	def _epgChannelIdsUpdated(self, report):
		logEPGChannelIdReport(report)
		self._startEPGIMPORT()

	def _epgChannelIdsUpdateFailed(self, failure):
		log("EPGImport channel ID check failed: " + failure.getErrorMessage())
		self._startEPGIMPORT()

	def _startEPGIMPORT(self):
		global clearCacheEPG
		try:
			if config.plugins.epgimport.clear_oldepg.value:
				clearCacheEPG = True
				config.plugins.epgimport.clear_oldepg.value = False
				config.plugins.epgimport.clear_oldepg.save()
			if exists(EPG_IMPORT_CONFIG) and not exists(EPG_IMPORT_CONFIG_BACK):
				move(EPG_IMPORT_CONFIG, EPG_IMPORT_CONFIG_BACK)
			if not islink(EPG_IMPORT_CONFIG) and exists(EPG_CONFIG) and exists(EPG_IMPORT_CONFIG_BACK):
				symlink(EPG_CONFIG, EPG_IMPORT_CONFIG)
			if islink(EPG_IMPORT_CONFIG):
				from Plugins.Extensions.EPGImport.plugin import autoStartTimer  # noqa: E402
				autoStartTimer.runImport()
				self.console.ePopen(['sleep 2'], self._finishedEPGIMPORT)
			else:
				self._scheduleBouquetCheck()
		except Exception as err:
			log(err)
			self._restoreEPGImportConfig()
			self._scheduleBouquetCheck()

	def _finishedEPGIMPORT(self, result=None, retVal=None, extra_args=None):
		self._restoreEPGImportConfig()
		self._scheduleBouquetCheck()

	def _restoreEPGImportConfig(self):
		global clearCacheEPG
		if clearCacheEPG is True:
			config.plugins.epgimport.clear_oldepg.value = True
			config.plugins.epgimport.clear_oldepg.save()
			clearCacheEPG = False
		if exists(EPG_IMPORT_CONFIG_BACK):
			if islink(EPG_IMPORT_CONFIG):
				unlink(EPG_IMPORT_CONFIG)
			move(EPG_IMPORT_CONFIG_BACK, EPG_IMPORT_CONFIG)

	def _scheduleBouquetCheck(self):
		self.console.ePopen(['sleep 115'], self._bouquetCheckFinished)

	def _bouquetCheckFinished(self, result=None, retVal=None, extra_args=None):
		try:
			self._writeBouquetUpdateStatus()
		except Exception as err:
			log(err)
		self._finish()

	def _bouquetBuildFinished(self, result):
		try:
			self._writeBouquetUpdateStatus()
		except Exception as err:
			log(err)

	def _writeBouquetUpdateStatus(self):
		bouquet_updated = getmtime(str(BOUQUET_IPTV_NORHAP)) if exists(str(BOUQUET_IPTV_NORHAP)) else None
		if bouquet_updated is not None and (
				(self.bouquet_update and int(self.bouquet_update) != int(bouquet_updated)) or
				(not self.bouquet_update and exists(str(BOUQUET_IPTV_NORHAP)))):
			hours = datetime.fromtimestamp(bouquet_updated).strftime("%H:%M")
			with open(CATEGORIES_TIMER_OK, "w") as statusfile:
				statusfile.write(
					datetime.now().strftime("%A %-d %B") + " " +
					language.get(lang, "170") + " " + hours)

	def _finish(self):
		global manual_m3u_job
		self.screen = None
		if manual_m3u_job is self:
			manual_m3u_job = None


class AssignService(ChannelSelectionBase):
	if screenWidth == 1920:
		skin = """
		<screen name="IPToSAT Service Assign" position="10,40" size="1900,1020" backgroundColor="#0023262f" title="IPToSAT Service Assign">
			<eLabel backgroundColor="#0044a2ff" position="0,0" size="1915,2"/>
			<eLabel backgroundColor="#0044a2ff" position="0,2" size="2,1000"/>
			<eLabel backgroundColor="#0044a2ff" position="0,1000" size="1915,2"/>
			<eLabel backgroundColor="#0044a2ff" position="1899,0" size="2,1000" zPosition="10"/>
			<eLabel backgroundColor="#0044a2ff" position="1274,2" size="1,400"/>
			<eLabel backgroundColor="#0044a2ff" position="1274,393" size="642,1" zPosition="10"/>
			<widget source="session.VideoPicture" render="Pig" position="1275,5" size="635,400" zPosition="1" backgroundColor="#df0b1300"/>
			<widget name="titleChannelsList" position="3,05" size="665,35" horizontalAlignment="center" verticalAlignment="center" foregroundColor="yellow" backgroundColor="#0023262f" zPosition="2" font="Regular;25" />
			<widget name="titleSuscriptionList" position="670,05" size="500,35" horizontalAlignment="center" verticalAlignment="center" foregroundColor="yellow" backgroundColor="#0023262f" zPosition="2" font="Regular;25" />
			<widget source="global.CurrentTime" render="Label" position="1175,07" size="95,30" font="Regular;24" foregroundColor="#e5e619" backgroundColor="#0023262f" transparent="1" zPosition="10">
				<convert type="ClockToText">Default</convert>
			</widget>
			<widget name="list" position="23,42" size="613,310" backgroundColor="#0023262f" scrollbarMode="showOnDemand" scrollbarForegroundColor="#0044a2ff" scrollbarBorderColor="#0044a2ff" />
			<widget name="letternumber" conditional="letternumber" position="0,42" size="0,0" font="Regular;25" foregroundColor="#0000fafa" backgroundColor="#0023262f" transparent="1" zPosition="1"/>
			<widget name="list2" position="658,42" size="612,304" backgroundColor="#0023262f" scrollbarMode="showOnDemand" scrollbarForegroundColor="#0044a2ff" scrollbarBorderColor="#0044a2ff" />
			<widget name="please" position="680,42" size="590,35" font="Regular;24" backgroundColor="#0023262f" zPosition="12" />
			<widget name="status" position="33,394" size="870,355" font="Regular;24" backgroundColor="#0023262f" zPosition="10" />
			<widget name="description" position="925,394" size="990,565" font="Regular;24" backgroundColor="#0023262f" zPosition="6" />
			<widget name="assign" position="33,394" size="870,140" font="Regular;24" backgroundColor="#0023262f" zPosition="6" />
			<widget name="codestatus" position="33,500" size="870,249" font="Regular;24" backgroundColor="#0023262f" zPosition="10" />
			<widget name="helpbouquetepg" position="33,355" size="870,550" font="Regular;24" backgroundColor="#0023262f" zPosition="6" />
			<widget name="managerlistchannels" position="33,650" size="870,235" font="Regular;24" backgroundColor="#0023262f" zPosition="10" />
			<widget name="help" position="925,394" size="990,565" font="Regular;24" backgroundColor="#0023262f" zPosition="3" />
			<widget name="play" position="925,394" size="990,565" font="Regular;24" backgroundColor="#0023262f" zPosition="3" />
			<widget source="key_green" render="Label" objectTypes="key_green,StaticText" position="12,940" zPosition="2" size="165,57" backgroundColor="key_green" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text" />
			<widget source="key_blue" render="Label" objectTypes="key_blue,StaticText" position="189,940" zPosition="2" size="165,57" backgroundColor="key_blue" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text" />
			<widget source="key_red" conditional="key_red" render="Label" objectTypes="key_red,StaticText" position="365,940" zPosition="2" size="165,57" backgroundColor="key_red" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_yellow" conditional="key_yellow" render="Label" objectTypes="key_yellow,StaticText" position="541,940" zPosition="2" size="165,57" backgroundColor="key_yellow" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_epg" render="Label" conditional="key_epg" position="717,962" zPosition="4" size="165,35" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_help" render="Label" conditional="key_help" position="893,962" zPosition="4" size="165,35" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_play" render="Label" conditional="key_play" position="1069,962" zPosition="4" size="165,35" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_volumeup" render="Label" conditional="key_volumeup" position="1245,962" zPosition="4" size="165,35" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_volumedown" render="Label" conditional="key_volumedown" position="1421,962" zPosition="4" size="165,35" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_stop" render="Label" conditional="key_stop" position="1597,962" zPosition="4" size="165,35" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_0" render="Label" conditional="key_0" position="1772,962" zPosition="12" size="60,35" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_tv" conditional="key_tv" render="Label" position="12,903" size="165,35" zPosition="12" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_audio" render="Label" conditional="key_audio" position="189,903" zPosition="12" size="165,35" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_rec" render="Label" conditional="key_rec" position="365,903" zPosition="12" size="165,35" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget name="HelpWindow" position="0,0" size="0,0" alphaTest="blend" conditional="HelpWindow" transparent="1" zPosition="+1" />
		</screen>"""
	else:
		skin = """
		<screen name="IPToSAT Service Assign" position="40,65" size="1200,625" title="IPToSAT Service Assign">
			<widget name="titleChannelsList" position="33,05" size="550,35" horizontalAlignment="center" verticalAlignment="center" foregroundColor="yellow" zPosition="2" font="Regular;25" />
			<widget name="titleSuscriptionList" position="600,05" size="550,35" horizontalAlignment="center" verticalAlignment="center" foregroundColor="yellow" zPosition="2" font="Regular;25" />
			<widget source="global.CurrentTime" render="Label" position="1125,07" size="75,25" font="Regular;21" foregroundColor="#e5e619" backgroundColor="#0023262f" transparent="1" zPosition="10">
				<convert type="ClockToText">Default</convert>
			</widget>
			<widget name="list" position="33,42" size="550,198" scrollbarMode="showOnDemand" />
			<widget name="letternumber" conditional="letternumber" position="0,42" size="0,0" font="Regular;18" foregroundColor="#0000fafa" transparent="1" zPosition="1"/>
			<widget name="list2" position="600,42" size="550,200" scrollbarMode="showOnDemand" />
			<widget name="please" position="600,42" size="540,35" font="Regular;18" zPosition="12" />
			<widget name="status" position="33,245" size="540,225" font="Regular;18" zPosition="11" />
			<widget name="description" position="600,245" size="595,350" font="Regular;18" zPosition="6" />
			<widget name="assign" position="33,245" size="540,100" font="Regular;18" zPosition="6" />
			<widget name="codestatus" position="33,330" size="540,150" font="Regular;18" zPosition="10" />
			<widget name="helpbouquetepg" position="33,245" size="540,318" font="Regular;17" zPosition="6" />
			<widget name="managerlistchannels" position="33,410" size="540,140" font="Regular;17" zPosition="10" />
			<widget name="help" position="600,245" size="595,322" font="Regular;17" zPosition="3" />
			<widget name="play" position="600,245" size="595,320" font="Regular;18" zPosition="3" />
			<widget source="key_green" render="Label" objectTypes="key_green,StaticText" position="12,588" zPosition="2" size="110,35" backgroundColor="key_green" font="Regular;16" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text" />
			<widget source="key_blue" render="Label" objectTypes="key_blue,StaticText" position="127,588" zPosition="2" size="110,35" backgroundColor="key_blue" font="Regular;16" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text" />
			<widget source="key_red" conditional="key_red" render="Label" objectTypes="key_red,StaticText" position="242,588" zPosition="2" size="110,35" backgroundColor="key_red" font="Regular;16" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_yellow" conditional="key_yellow" render="Label" objectTypes="key_yellow,StaticText" position="357,588" zPosition="2" size="110,35" backgroundColor="key_yellow" font="Regular;16" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_epg" render="Label" conditional="key_epg" position="472,598" zPosition="4" size="110,25" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_help" render="Label" conditional="key_help" position="587,598" zPosition="4" size="110,25" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_play" render="Label" conditional="key_play" position="702,598" zPosition="4" size="110,25" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_volumeup" render="Label" conditional="key_volumeup" position="817,598" zPosition="4" size="110,25" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_volumedown" render="Label" conditional="key_volumedown" position="932,598" zPosition="4" size="110,25" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_stop" render="Label" conditional="key_stop" position="1047,598" zPosition="4" size="110,25" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_1" render="Label" conditional="key_1" position="1162,598" zPosition="12" size="35,25" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_tv" conditional="key_tv" render="Label" position="12,560" size="110,25" zPosition="12" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_audio" render="Label" conditional="key_audio" position="127,560" zPosition="12" size="110,25" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget source="key_rec" render="Label" conditional="key_rec" position="242,560" zPosition="12" size="110,25" backgroundColor="key_back" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
				<convert type="ConditionalShowHide"/>
			</widget>
			<widget name="HelpWindow" position="0,0" size="0,0" alphaTest="blend" conditional="HelpWindow" transparent="1" zPosition="+1" />
		</screen>"""

	def __init__(self, session, *args):
		self.session = session
		ChannelSelectionBase.__init__(self, session)
		self._screen_closed = False
		self._api_request_id = 0
		self.onClose.append(self._markScreenClosed)
		self.bouquet_mark_edit = 0
		self.secondSuscription = False
		self.storage = False
		self.Console = Console()
		self.backupChannelsListStorage = False
		self.backupdirectory = None
		self.alternatefolder = None
		self.changefolder = None
		self.m3ufolder = None
		self.m3ufile = join(ENIGMA2_PATH, "iptosat_norhap.m3u")
		self.m3ustoragefile = None
		self.path = None
		self.piconfolder = None
		self["titleChannelsList"] = Label(language.get(lang, "11"))
		self["titleSuscriptionList"] = Label()
		self["status"] = Label()
		self["please"] = Label()
		self["description"] = Label()
		self["assign"] = Label()
		self["codestatus"] = Label()
		self["managerlistchannels"] = Label()
		self["helpbouquetepg"] = Label()
		self["help"] = Label()
		self["play"] = Label()
		self["key_volumeup"] = StaticText("")
		self["key_volumedown"] = StaticText("")
		self["key_stop"] = StaticText("")
		self["key_green"] = StaticText(language.get(lang, "36"))
		self["key_blue"] = StaticText(language.get(lang, "37"))
		self["key_yellow"] = StaticText("")
		self["key_red"] = StaticText("")
		self["key_epg"] = StaticText("EPG")
		self["key_help"] = StaticText("HELP")
		self["key_play"] = StaticText("PLAY")
		self["key_tv"] = StaticText("")
		self["key_rec"] = StaticText("")
		self["key_audio"] = StaticText("")
		self["key_1"] = StaticText("")

		self["ChannelSelectBaseActions"] = ActionMap(["IPToSATAsignActions"],
		{
			"cancel": self.exit,
			"back": self.exit,
			"ok": self.channelSelected,
			"2": self.channelSelectedForce,
			"left": self.left,
			"right": self.right,
			"down": self.moveDown,
			"up": self.moveUp,
			"green": self.showSatellites,
			"epg": self.setEPGChannel,
			"yellow": self.createBouquetIPTV,
			"blue": self.showFavourites,
			"nextBouquet": self.chUP,
			"prevBouquet": self.chDOWN,
			"help": self.showHelpEPG,
			"play": self.showHelpChangeList,
			"volumeUp": self.toggleSecondList,
			"volumeDown": self.setChangeList,
			"stop": self.purge,
			"showTv": self.backupChannelsList,
			"audio": self.deleteChannelsList,
			"rec": self.installChannelsList,
			"red": self.installBouquetIPToSATEPG,
			"1": self.searchBouquetIPTV,
			"0": self.getRefSat,
		}, -2)
		self.errortimer = eTimer()
		if not fileContains(CONFIG_PATH, "pass") and not fileContains(CONFIG_PATH, "domain"):
			self["key_yellow"].setText(language.get(lang, "185" if exists(BOUQUET_IPTV_NORHAP) else "32"))
		if self.backupChannelsListStorage:
			self["key_rec"].setText("REC")
		try:
			self.errortimer.callback.append(self.errorMessage)
		except Exception:
			self.errortimer_conn = self.errortimer.timeout.connect(self.errorMessage)
		self.in_bouquets = False
		self.in_channels = False
		self.url = None
		self.channels = []
		self.categories = []
		self['list2'] = MenuList([])
		self.selectedList = self["list"]
		self.checkStorageDevice()
		self.getUserData()
		self.onLayoutFinish.append(self.setModeTv)
		self.onShown.append(self.onWindowShow)

	def _markScreenClosed(self):
		self._screen_closed = True
		if manual_m3u_job is not None and manual_m3u_job.screen is self:
			manual_m3u_job.screen = None

	def checkStorageDevice(self):
		try:
			if not exists(CONFIG_PATH):
				with open(CONFIG_PATH, 'w') as fw:
					fw.write("[IPToSAT]" + "\n" + 'Host=http://domain:port' + "\n" + "User=user" + "\n" + "Pass=pass")
			for partition in harddiskmanager.getMountedPartitions():
				if exists("/media/usb/") and listdir("/media/usb"):
					self.path = "/media/usb/"
				elif exists("/media/hdd/") and listdir("/media/hdd"):
					self.path = "/media/hdd/"
				else:
					self.path = normpath(partition.mountpoint)
				if self.path != "/" and "net" not in self.path and "autofs" not in self.path:
					if exists(str(self.path)) and listdir(self.path):
						self.storage = True
						backupfolder = ("BackupChannelsListNorhap" if BoxInfo.getItem("distro") == "norhap" else "BackupChannelsListSPA" if BoxInfo.getItem("distro") == "openspa" else "BackupChannelsList")
						self.backupdirectory = join(self.path, f"IPToSAT/{MODEL}/{backupfolder}")
						self.alternatefolder = join(self.path, f"IPToSAT/{MODEL}/AlternateList")
						self.changefolder = join(self.path, f"IPToSAT/{MODEL}/ChangeSuscriptionList")
						self.m3ufolder = join(self.path, f"IPToSAT/{MODEL}/M3U")
						self.m3ustoragefile = join(self.m3ufolder, "iptosat_norhap.m3u")
						self.piconfolder = join(self.path, f"IPToSAT/{MODEL}/{language.get(lang, "229")}")
						self.iptosatconfalternate = join(self.alternatefolder, "iptosat.conf")
						self.iptosatconfchange = join(self.changefolder, "iptosat.conf")
						self.iptosatjsonalternate = join(self.alternatefolder, "iptosat.json")
						self.iptosatjsonchange = join(self.changefolder, "iptosat.json")
						self.fileconf = join(ENIGMA2_PATH, "iptosat.conf")
						self.filejson = join(ENIGMA2_PATH, "iptosat.json")
						self.iptosatlist1conf = join(self.alternatefolder, "iptosat_LIST1.conf")
						self.iptosatlist2conf = join(self.alternatefolder, "iptosat_LIST2.conf")
						self.iptosatlist1json = join(self.alternatefolder, "iptosat_LIST1.json")
						self.iptosatlist2json = join(self.alternatefolder, "iptosat_LIST2.json")
						self.categoriesall = join(self.alternatefolder, "iptosatcategories.json")
						self.categoriesallwildcard = join(self.alternatefolder, "categoriesalljson")
						self.categoriesallwildcardchanged = join(self.alternatefolder, "categoriesalljsonchanged")
						if not fileContains(CONFIG_PATH, "pass"):
							self["key_tv"].setText("TV")
							self["description"].setText(language.get(lang, "60"))
						elif fileContains(CONFIG_PATH, "pass"):
							self["key_tv"].setText("TV")
							self["description"].setText(language.get(lang, "78"))
						backupfiles = ""
						bouquetiptosatepg = ""
						if not exists(str(self.m3ufolder)):
							eConsoleAppContainer().execute('mkdir -p ' + str(self.m3ufolder))
						if not exists(str(self.piconfolder)):
							eConsoleAppContainer().execute('mkdir -p ' + str(self.piconfolder))
						if exists(str(self.backupdirectory)):
							for files in [x for x in listdir(self.backupdirectory) if x.endswith(".tv")]:
								backupfiles = join(self.backupdirectory, files)
								bouquetiptosatepg = join(self.backupdirectory, FILE_IPToSAT_EPG)
								if backupfiles:
									self["key_audio"].setText("AUDIO")
									self.backupChannelsListStorage = True
								if exists(str(bouquetiptosatepg)):
									self["key_red"].setText(language.get(lang, "18"))
					if not self.storage:
						self["description"] = Label(language.get(lang, "0"))
		except Exception as err:
			print("ERROR: %s" % str(err))

	def showHelpChangeList(self):
		if self.storage:
			self["play"].setText(language.get(lang, "58"))
		else:
			self["play"].setText(language.get(lang, "61"))
			self["key_volumeup"] = StaticText("")
			self["key_volumedown"] = StaticText("")
			self["key_stop"] = StaticText("")
		self['managerlistchannels'].hide()
		self["key_1"].setText("")
		self["description"].hide()
		self["help"].hide()
		self["helpbouquetepg"].hide()
		self["play"].show()
		self["key_volumeup"].setText(language.get(lang, "39"))
		self["key_volumedown"].setText(language.get(lang, "47"))
		self["key_stop"].setText(language.get(lang, "51"))

	def showHelpEPG(self):
		epghelp = language.get(lang, "9")
		#  helpbouquetepg = language.get(lang, "74")
		self["description"].hide()
		#  self["key_1"].setText("0")
		self["play"].hide()
		self["help"].setText(epghelp)
		self["help"].show()
		self["help"].setText(epghelp)
		self["helpbouquetepg"].show()
		#  self["helpbouquetepg"].setText(helpbouquetepg)
		self["assign"].hide()
		self["codestatus"].hide()
		self["status"].hide()

	def onWindowShow(self):
		self.onShown.remove(self.onWindowShow)
		try:
			self.disablelist2()
		except Exception:
			pass

	def setModeTv(self):
		self.setTvMode()
		self.showFavourites()
		self.buildTitleString()

	def buildTitleString(self):
		titleStr = self.getTitle().replace('IPToSAT - ', '')
		pos = titleStr.find(']')
		if pos == -1:
			pos = titleStr.find(')')
		if pos != -1:
			titleStr = titleStr[:pos + 1]
			Len = len(self.servicePath)
			if Len > 0:
				base_ref = self.servicePath[0]
				if Len > 1:
					end_ref = self.servicePath[Len - 1]
				else:
					end_ref = None
				nameStr = self.getServiceName(base_ref)
				titleStr += ' - ' + nameStr
				if end_ref is not None:
					if Len > 2:
						titleStr += '/../'
					else:
						titleStr += '/'
					nameStr = self.getServiceName(end_ref)
					titleStr += nameStr
				self.setTitle('IPToSAT - ' + titleStr)

	def chUP(self):
		if self.selectedList == self["list"]:
			self.servicelist.instance.moveSelection(self.servicelist.instance.pageDown)

	def chDOWN(self):
		if self.selectedList == self["list"]:
			self.servicelist.instance.moveSelection(self.servicelist.instance.pageUp)

	def enablelist1(self):
		instance = self["list"].instance
		instance.setSelectionEnable(1)

	def enablelist2(self):
		instance = self["list2"].instance
		instance.setSelectionEnable(1)

	def disablelist1(self):
		instance = self["list"].instance
		instance.setSelectionEnable(0)

	def disablelist2(self):
		instance = self["list2"].instance
		instance.setSelectionEnable(0)

	def left(self):
		if self.selectedList == self["list2"]:
			self.selectedList = self["list"]
			self.enablelist1()
			self.disablelist2()
		self.resetWidget()
		self["play"].hide()
		self["help"].hide()
		self["key_volumeup"].setText("")
		self["key_volumedown"].setText("")
		self["key_1"].setText("")
		self["key_stop"].setText("")
		self["helpbouquetepg"].hide()
		self['managerlistchannels'].hide()
		if not fileContains(CONFIG_PATH, "pass"):
			self["description"].show()
			self["codestatus"].show()
		else:
			self["status"].show()

	def right(self):
		if self.selectedList.getCurrent():
			self.selectedList = self["list2"]
			self.enablelist2()
		self.resetWidget()

	def moveDown(self):
		global refSat, epg_candidate_channel  # noqa: F824
		if self.selectedList.getCurrent():
			instance = self.selectedList.instance
			instance.moveSelection(instance.moveDown)
			if (self.getCurrentSelection().flags & 7) == 7:
				text = ""
				self.assignWidgetScript("#e5e619", text)
			else:
				if refSat and epg_candidate_channel:
					if "http" in self.getCurrentSelection().toString() and epg_candidate_channel in ServiceReference(self.getCurrentSelection().toString()).getServiceName().upper().replace("+ ", "+"):
						text = language.get(lang, "232")
						self.assignWidgetScript("#e5e619", text)
					else:
						text = ""
						self.assignWidgetScript("#e5e619", text)

	def moveUp(self):
		global refSat, epg_candidate_channel  # noqa: F824
		if self.selectedList.getCurrent():
			instance = self.selectedList.instance
			instance.moveSelection(instance.moveUp)
			if (self.getCurrentSelection().flags & 7) == 7:
				text = ""
				self.assignWidgetScript("#e5e619", text)
			else:
				if refSat and epg_candidate_channel:
					if "http" in self.getCurrentSelection().toString() and epg_candidate_channel in ServiceReference(self.getCurrentSelection().toString()).getServiceName().upper().replace("+ ", "+"):
						text = language.get(lang, "232")
						self.assignWidgetScript("#e5e619", text)
					else:
						text = ""
						self.assignWidgetScript("#e5e619", text)

	def getUserData(self):
		listsuscription = join(str(self.alternatefolder), "iptosat_LIST1.conf")
		if exists(str(listsuscription)):
			self.secondSuscription = True
		self["titleSuscriptionList"].setText(language.get(lang, "12")) if not self.secondSuscription else self["titleSuscriptionList"].setText(language.get(lang, "44"))
		if not fileContains(CONFIG_PATH, "pass") and self.storage:
			self["status"].hide()
			self["description"].setText(language.get(lang, "60"))
		if fileContains(CONFIG_PATH, "pass") and not self.storage:
			self["status"].show()
			self["status"].setText(language.get(lang, "72"))
			self["description"].hide()
			self["codestatus"].hide()
		if fileExists(CONFIG_PATH):
			try:
				if config.plugins.IPToSAT.domain.value != config.plugins.IPToSAT.domain.default:
					with open(CONFIG_PATH, "r") as fr:
						xtream = fr.read()
						self.host = xtream.split()[1].split('Host=')[1]
						self.user = xtream.split()[2].split('User=')[1]
						self.password = xtream.split()[3].split('Pass=')[1]
						self.url = '{}/player_api.php?username={}&password={}'.format(self.host, self.user, self.password)
						self.getCategories(self.url)
						self.getUserSuscription(self.url)
				else:
					self.error(error=True)
			except Exception:
				trace_error()
				self.errortimer.start(200, True)
		else:
			log('%s, No such file or directory' % CONFIG_PATH)
			self.close(True)

	def errorMessage(self):
		self.session.openWithCallback(self.exit, MessageBox, language.get(lang, "19"), MessageBox.TYPE_ERROR, timeout=10)

	def getCategories(self, url):
		if config.plugins.IPToSAT.typecategories.value not in ("all", "none"):
			url += f'&action=get_{config.plugins.IPToSAT.typecategories.value}_categories'
		else:
			url += '&action=get_live_categories'
		self.callAPI(url, self.getData)

	def getUserSuscription(self, url):
		self.suscription(url, self.getSuscriptionData)

	def channelSelected(self):
		text = language.get(lang, "223") + " " + self.piconfolder + "/" + "\n" + language.get(lang, "230") if exists(str(self.piconfolder)) else language.get(lang, "223")
		self.assignWidgetScript("#e5e619", text)
		if config.plugins.IPToSAT.typecategories.value in ("vod", "series"):
			self['managerlistchannels'].show()
			self.assignWidgetScript("#00ff2525", config.plugins.IPToSAT.typecategories.value.upper() + "  " + language.get(lang, "154"))
		else:
			self["codestatus"].hide()
			if self.selectedList == self["list"]:
				ref = self.getCurrentSelection()
				if (ref.flags & 7) == 7:
					self.enterPath(ref)
					self.in_bouquets = True
			elif self.selectedList == self["list2"]:
				if self.url and not self.in_channels and len(self.categories) > 0:
					index = self['list2'].getSelectionIndex()
					cat_id = self.categories[index][1]
					url = self.url
					url += '&action=get_live_streams&category_id=' + cat_id
					self.callAPI(url, self.getChannels)
				elif self.in_channels and len(self.channels) > 0:
					index = self['list2'].getSelectionIndex()
					xtream_channel = self.channels[index][0]
					stream_id = self.channels[index][1]
					sref = self.getSref()
					channel_name = ServiceReference(sref).getServiceName()
					self.addChannel(channel_name, stream_id, sref, xtream_channel)

	def channelSelectedForce(self):
		if config.plugins.IPToSAT.typecategories.value in ("vod", "series"):
			self['managerlistchannels'].show()
			self.assignWidgetScript("#00ff2525", config.plugins.IPToSAT.typecategories.value.upper() + "  " + language.get(lang, "154"))
		else:
			self["codestatus"].hide()
			if self.selectedList == self["list"]:
				ref = self.getCurrentSelection()
				if (ref.flags & 7) == 7:
					self.enterPath(ref)
					self.in_bouquets = True
			elif self.selectedList == self["list2"]:
				if self.url and not self.in_channels and len(self.categories) > 0:
					index = self['list2'].getSelectionIndex()
					cat_id = self.categories[index][1]
					url = self.url
					url += '&action=get_live_streams&category_id=' + cat_id
					self.callAPI(url, self.getChannelsForce)
				elif self.in_channels and len(self.channels) > 0:
					index = self['list2'].getSelectionIndex()
					xtream_channel = self.channels[index][0]
					stream_id = self.channels[index][1]
					sref = self.getSref()
					channel_name = ServiceReference(sref).getServiceName()
					self.addChannel(channel_name, stream_id, sref, xtream_channel)

	def addChannel(self, channel_name, stream_id, sref, xtream_channel):
		if exists(ENIGMA2_PATH_LISTS + "iptosatjsonall"):
			self['managerlistchannels'].show()
			self.assignWidgetScript("#e5e619", language.get(lang, "196"))
		playlist = getPlaylist()
		if playlist:
			if sref.startswith('1') and 'http' not in sref:
				urldomain = config.plugins.IPToSAT.domain.value if "https" not in config.plugins.IPToSAT.domain.value else config.plugins.IPToSAT.domain.value + ":" + config.plugins.IPToSAT.serverport.value
				url = urldomain + '/' + config.plugins.IPToSAT.username.value + '/' + config.plugins.IPToSAT.password.value + '/' + stream_id
				if not fileContains(PLAYLIST_PATH, sref) and "FROM BOUQUET" not in sref:
					from unicodedata import normalize
					playlist['playlist'].append({'sref': sref, 'channel': normalize('NFKD', channel_name).encode('ascii', 'ignore').decode(), 'url': url})
					with open(PLAYLIST_PATH, 'w') as f:
						dump(playlist, f, indent=4)
					if fileContains(PLAYLIST_PATH, sref):
						text = (channel_name + " " + language.get(lang, "21") + " " + xtream_channel)
						self.assignWidget("#86dc3d", text)
				else:
					if "FROM BOUQUET" in sref:
						text = (channel_name + " " + language.get(lang, "142"))
						self.assignWidget("#00ff2525", text)
					else:
						reference = sref[7:11] if ":" not in sref[7:11] else sref[6:10]
						text = (channel_name + " " + language.get(lang, "20") + "  " + reference)
						self.assignWidget("#00ff2525", text)
			else:
				text = (language.get(lang, "23"))
				self.assignWidget("#00ff2525", text)
		else:
			text = (language.get(lang, "22"))
			self.assignWidget("#00ff2525", text)

	def restarGUI(self, answer):
		if answer:
			self.session.open(TryQuitMainloop, 3)
		else:
			self.channelSelected()

	def doinstallBouquetIPToSATEPG(self, answer):
		if answer:
			try:
				IPToSAT_EPG = join(self.backupdirectory, FILE_IPToSAT_EPG)
				if not fileContains(BOUQUETS_TV, "iptosat_epg"):
					with open(WILD_CARD_BOUQUETSTV, "a") as newbouquetstvwrite:
						newbouquetstvwrite.write('#NAME User - Bouquets (TV)' + "\n" + '#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET' + " " + '"' + FILE_IPToSAT_EPG + '"' + " " 'ORDER BY bouquet' + '\n')
						with open(BOUQUETS_TV, "r") as bouquetstvread:
							bouquetstvread = bouquetstvread.readlines()
							for linesbouquet in bouquetstvread:
								if "#NAME User - Bouquets (TV)" not in linesbouquet:
									newbouquetstvwrite.write(linesbouquet)
					move(WILD_CARD_BOUQUETSTV, BOUQUETS_TV)
					copy(IPToSAT_EPG, ENIGMA2_PATH)
					eDVBDB.getInstance().reloadBouquets()
					eDVBDB.getInstance().reloadServicelist()
					self.session.open(MessageBox, "Bouquet" + " " + FILE_IPToSAT_EPG.replace("userbouquet.", "").replace(".tv", "").upper() + " " + language.get(lang, "80"), MessageBox.TYPE_INFO, simple=True, timeout=5)
				else:
					self.session.open(MessageBox, FILE_IPToSAT_EPG.replace("userbouquet.", "").replace(".tv", "").upper() + " " + language.get(lang, "82"), MessageBox.TYPE_INFO)
			except Exception as err:
				self.session.open(MessageBox, "ERROR: %s" % str(err), MessageBox.TYPE_ERROR, default=False, timeout=10)

	def installBouquetIPToSATEPG(self):
		if self.storage:
			try:
				IPToSAT_EPG = ""
				for file in [x for x in listdir(self.backupdirectory) if FILE_IPToSAT_EPG in x]:
					IPToSAT_EPG = join(self.backupdirectory, file)
				if IPToSAT_EPG:
					self.session.openWithCallback(self.doinstallBouquetIPToSATEPG, MessageBox, language.get(lang, "79") + "\n\n" + FILE_IPToSAT_EPG.replace("userbouquet.", "").replace(".tv", "").upper(), MessageBox.TYPE_YESNO)
				else:
					self.session.open(MessageBox, language.get(lang, "81") + " " + FILE_IPToSAT_EPG.replace("userbouquet.", "").replace(".tv", "").upper() + "\n\n" + self.backupdirectory + "/", MessageBox.TYPE_ERROR, timeout=10)
			except Exception as err:
				print("ERROR: %s" % str(err))

	def doinstallChannelsList(self, answer):
		try:
			backupfilesenigma = ""
			enigma2files = ""
			tuxboxfiles = ""
			backupfilestuxbox = ""
			cmdinstall = ""
			camfolder = ""
			foldercam = ""
			camdscriptspa = ""
			script = ""
			softcams_package = ""
			cams = False
			if answer:
				self.session.open(MessageBox, language.get(lang, "69"), MessageBox.TYPE_INFO, simple=True)
				for filesenigma2 in [x for x in listdir(self.backupdirectory) if "alternatives." in x or x.startswith("whitelist") or "lamedb" in x or "iptosat.conf" in x or "iptosat.json" in x or "iptosatjsonall" in x or "iptosatjsoncard" in x or "iptosatcategories.json" in x or "iptosatreferences" in x or "iptosatyourcatall" in x or x.endswith(".radio") or x.endswith(".tv") or "blacklist" in x or x.startswith("wpa_supplicant")]:
					backupfilesenigma = join(self.backupdirectory, filesenigma2)
					if backupfilesenigma:
						for fileschannelslist in [x for x in listdir(ENIGMA2_PATH) if "alternatives." in x or x.startswith("whitelist") or "lamedb" in x or x.startswith("iptosat.conf") or x.startswith("iptosat.json") or "iptosatjsonall" in x or "iptosatjsoncard" in x or x.startswith("iptosatcategories.json") or x.startswith("iptosatreferences") or "iptosatyourcatall" in x or ".radio" in x or ".tv" in x or "blacklist" in x or "automounts.xml" in x or "epgimport.conf" in x]:
							enigma2files = join(ENIGMA2_PATH, fileschannelslist)
							if enigma2files:
								remove(enigma2files)
				for cam in [x for x in listdir(self.backupdirectory) if "oscam" in x or "ncam" in x or "wicardd" in x or "CCcam" in x or "zerotier-one" in x]:
					camfolder = join(self.backupdirectory, cam)  # noqa: F841
					rmcamfolder = 'sleep 5 ; rm -rf ' + FILES_TUXBOX + '/config/*cam*'
					if "cam" in cam or "cardd" in cam:
						if exists(str(self.backupdirectory) + '/oscam'):
							softcams_package = 'opkg update ; opkg install enigma2-plugin-softcams-oscam ; '
						else:
							softcams_package = f'opkg update ; opkg install enigma2-plugin-softcams-{cam} ; '
						cams = True
						if not exists(str(self.backupdirectory) + '/zerotier-one'):
							cmdinstall = softcams_package + rmcamfolder if not exists("/usr/bin/oscam") and BoxInfo.getItem("distro") != "openspa" else 'sleep 5 ; opkg update ; opkg install enigma2-plugin-extensions-epgimport'
						else:
							cmdinstall = softcams_package + 'opkg install zerotier ; ' + rmcamfolder if not exists("/usr/bin/oscam") and BoxInfo.getItem("distro") != "openspa" else 'sleep 5 ; opkg update ; opkg install enigma2-plugin-extensions-epgimport'
					if cam == "zerotier-one" and cams is False:
						cmdinstall = 'opkg update ; opkg install zerotier ; sleep 5' if exists(str(self.backupdirectory) + '/zerotier-one') and BoxInfo.getItem("distro") != "openspa" else 'sleep 5 ; opkg update'
				for filestuxbox in [x for x in listdir(self.backupdirectory) if ".xml" in x]:
					backupfilestuxbox = join(self.backupdirectory, filestuxbox)
					if backupfilestuxbox:
						for fileschannelslist in [x for x in listdir(FILES_TUXBOX) if ".xml" in x and "timezone.xml" not in x]:
							tuxboxfiles = join(FILES_TUXBOX, fileschannelslist)
							if tuxboxfiles:
								remove(tuxboxfiles)
				for foldercams in [x for x in listdir(self.backupdirectory) if "cam" in x]:
					foldercam = foldercams
				for camd in [x for x in listdir(self.backupdirectory) if "Camd" in x]:
					camdscriptspa = camd
				if exists(str(self.backupdirectory) + "/script"):
					for scriptsh in [x for x in listdir(self.backupdirectory + "/script") if "cam.sh" in x and foldercam[1:8] in x]:
						script = scriptsh
				initscriptsh = "sh " + USR_SCRIPT + '/' + script + ' start'
				createfoldercam = ' ; mkdir -p ' + FILES_TUXBOX + '/config/' + foldercam + ' ; ' if foldercam else ' ; '
				command = 'init 6' if exists(str(self.backupdirectory) + '/zerotier-one') else initscriptsh + ' ; init 3' if BoxInfo.getItem("distro") == "openspa" else 'init 3 ; mount -a' if BoxInfo.getItem("socfamily") != "hisi3798mv200" else 'init 3'
				dumpcommand = f'{command}' if BoxInfo.getItem("distro") != "openspa" else 'cp -a ' + self.backupdirectory + '/' + camdscriptspa + ' /etc/ ; cp -f ' + self.backupdirectory + '/.ActiveCamd /etc/ ; ' + f'{command}'
				cambackupfolder = '*cam*'
				dumped = (' ; mv -f ' + ENIGMA2_PATH_LISTS + cambackupfolder + ' ' + FILES_TUXBOX + '/config/ ; mv -f ' + ENIGMA2_PATH_LISTS + 'binary-spa/*cam* /usr/bin/ ; rm -rf ' + ENIGMA2_PATH_LISTS + cambackupfolder + ' ' + ENIGMA2_PATH_LISTS + 'binary-spa ; chmod 755 /usr/bin/*cam* ; chmod -R 644 ' + FILES_TUXBOX + '/config/ ;' f'{dumpcommand}' if not exists(str(self.backupdirectory) + '/zerotier-one') else ' ; rm -rf ' + FOLDER_TOKEN_ZEROTIER + '/*.d ; cp -rf ' + ENIGMA2_PATH_LISTS + 'zerotier-one/* ' + FOLDER_TOKEN_ZEROTIER + '/ ; /etc/init.d/zerotier start ; rm -rf ' + ENIGMA2_PATH_LISTS + 'zerotier-one ; mv -f ' + ENIGMA2_PATH_LISTS + cambackupfolder + ' ' + FILES_TUXBOX + '/config/ ; mv -f ' + ENIGMA2_PATH_LISTS + 'binary-spa/*cam* /usr/bin/ ; rm -rf ' + ENIGMA2_PATH_LISTS + 'binary-spa ; chmod 755 /usr/bin/*cam* ; chmod -R 644 ' + FOLDER_TOKEN_ZEROTIER + ' ; chmod -R 644 ' + FILES_TUXBOX + '/config/ ;' f'{dumpcommand}')
				scriptfolder = ' ; rm -rf ' + USR_SCRIPT + ' ; mv -f ' + ENIGMA2_PATH_LISTS + 'script /usr/' if exists('/usr/script') else ' ; mv -f ' + ENIGMA2_PATH_LISTS + 'script ' + USR_SCRIPT
				eConsoleAppContainer().execute('init 4 ; sleep 2 ; ' + cmdinstall + createfoldercam + 'cp -a ' + self.backupdirectory + '/* ' + ENIGMA2_PATH_LISTS + '; rm -f ' + ENIGMA2_PATH_LISTS + '*Camd* ; chmod 644 ' + ENIGMA2_PATH_LISTS + '*' + scriptfolder + ' ; chmod -R 755 ' + USR_SCRIPT + ' ; mv -f ' + ENIGMA2_PATH_LISTS + 'interfaces /etc/network/ ; mv -f ' + ENIGMA2_PATH_LISTS + 'shadow /etc/ ; chmod 400 /etc/shadow ; mv -f ' + ENIGMA2_PATH_LISTS + 'inadyn.conf /etc/ ; chmod 644 /etc/inadyn.conf ; mv -f ' + ENIGMA2_PATH_LISTS + '*wpa_supplicant.wlan* /etc/ ; chmod 600 /etc/*wpa_supplicant* ; mv -f ' + ENIGMA2_PATH_LISTS + 'auto.network /etc/ ; chmod 644 /etc/auto.network ; mv -f ' + ENIGMA2_PATH_LISTS + 'fstab /etc/ ; chmod 644 /etc/fstab ; mv -f ' + ENIGMA2_PATH_LISTS + 'CCcam.cfg /etc/ ; chmod 644 /etc/CCcam.cfg ; mv ' + ENIGMA2_PATH_LISTS + 'cables.xml ' + FILES_TUXBOX + '/ ; mv ' + ENIGMA2_PATH_LISTS + 'atsc.xml ' + FILES_TUXBOX + '/ ; mv ' + ENIGMA2_PATH_LISTS + 'terrestrial.xml ' + FILES_TUXBOX + '/ ; mv ' + ENIGMA2_PATH_LISTS + 'satellites.xml ' + FILES_TUXBOX + '/' + f'{dumped}')
		except Exception as err:
			self.session.open(MessageBox, "ERROR: %s" % str(err), MessageBox.TYPE_ERROR, default=False, timeout=10)

	def installChannelsList(self):
		if self.storage:
			try:
				backupfiles = ""
				for files in [x for x in listdir(self.backupdirectory) if "alternatives." in x or x.startswith("whitelist") or "lamedb" in x or "iptosat.conf" in x or "iptosat.json" in x or "iptosatjsonall" in x or "iptosatjsoncard" in x or "iptosatcategories.json" in x or "iptosatreferences" in x or "iptosatyourcatall" in x or x.endswith(".radio") or x.endswith(".tv") or "blacklist" in x or "settings" in x or ".xml" in x]:
					backupfiles = join(self.backupdirectory, files)
					if backupfiles and not self.session.nav.getRecordings():
						self.session.openWithCallback(self.doinstallChannelsList, MessageBox, language.get(lang, "71"), MessageBox.TYPE_YESNO)
						break
					elif self.session.nav.getRecordings():
						self.session.open(MessageBox, language.get(lang, "208"), MessageBox.TYPE_INFO, simple=True)
						break
					else:
						self.session.open(MessageBox, language.get(lang, "70"), MessageBox.TYPE_ERROR, default=False, timeout=10)
						break
			except Exception as err:
				print("ERROR: %s" % str(err))

	def doDeleteChannelsList(self, answer):
		try:
			backupfiles = ""
			if answer:
				for files in [x for x in listdir(self.backupdirectory) if "alternatives." in x or x.startswith("whitelist") or "lamedb" in x or ".xml" in x or "iptosat.conf" in x or "iptosat.json" in x or "iptosatjsonall" in x or "iptosatjsoncard" in x or "iptosatcategories.json" in x or "iptosatreferences" in x or "iptosatyourcatall" in x or x.endswith(".radio") or x.endswith(".tv") or "blacklist" in x or "settings" in x or "fstab" in x or "auto.network" in x or "epgimport.conf" in x or "interfaces" in x or "CCcam.cfg" in x or x.startswith("wpa_supplicant.wlan") or "shadow" in x or "inadyn.conf" in x and "inadyn.conf-opkg" not in x or "Camd" in x]:
					backupfiles = join(self.backupdirectory, files)
					remove(backupfiles)
					eConsoleAppContainer().execute('rm -rf ' + self.backupdirectory + '/*oscam*' + " " + self.backupdirectory + '/*ncam*' + " " + self.backupdirectory + '/*wicardd*' + " " + self.backupdirectory + '/*script*' + " " + self.backupdirectory + '/*zerotier-one*' + " " + self.backupdirectory + '/*binary-spa*')
					self['managerlistchannels'].show()
					self.assignWidgetScript("#86dc3d", language.get(lang, "68"))
					if fileContains(CONFIG_PATH, "pass"):
						self["status"].show()
					self["key_rec"].setText("")
					self["key_audio"].setText("")
					self["key_red"].setText("")
		except Exception as err:
			print("ERROR: %s" % str(err))

	def deleteChannelsList(self):
		if self.storage:
			try:
				backupfiles = ""
				for files in [x for x in listdir(self.backupdirectory) if x.endswith(".radio") or x.endswith(".tv")]:
					backupfiles = join(self.backupdirectory, files)
					if backupfiles:
						self.session.openWithCallback(self.doDeleteChannelsList, MessageBox, language.get(lang, "67"), MessageBox.TYPE_YESNO)
						break
			except Exception as err:
				print("ERROR: %s" % str(err))

	def dobackupChannelsList(self, answer):
		try:
			camfolderspath = FILES_TUXBOX + '/config'
			if answer:
				self['managerlistchannels'].hide()
				if BoxInfo.getItem("distro") == "openspa":
					eConsoleAppContainer().execute('mkdir -p ' + self.backupdirectory + '/binary-spa ; cp -f /usr/bin/*cam*' + ' ' + self.backupdirectory + '/binary-spa/')
				for files in [x for x in listdir(self.backupdirectory) if "alternatives." in x or x.startswith("whitelist") or "lamedb" in x or "iptosat.conf" in x or "iptosat.json" in x or "iptosatjsonall" in x or "iptosatjsoncard" in x or "iptosatcategories.json" in x or "iptosatreferences" in x or "iptosatyourcatall" in x or x.endswith(".radio") or x.endswith(".tv") or "blacklist" in x or "settings" in x or ".xml" in x or "fstab" in x or "auto.network" in x or "epgimport.conf" in x or "CCcam.cfg" in x]:
					backupfiles = join(self.backupdirectory, files)
					if exists(str(backupfiles)):
						remove(backupfiles)
						eConsoleAppContainer().execute('rm -rf ' + self.backupdirectory + '/*oscam*' + " " + self.backupdirectory + '/*ncam*' + " " + self.backupdirectory + '/*wicardd*')
				for fileschannelslist in [x for x in listdir(ENIGMA2_PATH) if "alternatives." in x or x.startswith("whitelist") or "lamedb" in x or x.endswith("iptosat.conf") or x.endswith("iptosat.json") or "iptosatjsonall" in x or "iptosatjsoncard" in x or x.endswith("iptosatcategories.json") or x.endswith("iptosatreferences") or "iptosatyourcatall" in x or x.endswith(".radio") or x.endswith(".tv") or "blacklist" in x or "settings" in x or "automounts.xml" in x or "epgimport.conf" in x]:
					enigma2files = join(ENIGMA2_PATH, fileschannelslist)
					if exists(str(enigma2files)):
						copy(enigma2files, self.backupdirectory)
						self['managerlistchannels'].show()
						self.assignWidgetScript("#86dc3d", language.get(lang, "66"))
				for files_etc in [x for x in listdir("/etc") if "fstab" in x or "auto.network" in x or x.startswith("wpa_supplicant.wlan") or "CCcam.cfg" in x or "shadow" in x or "inadyn.conf" in x and "inadyn.conf-opkg" not in x or "Camd" in x]:
					etc_files = join("/etc", files_etc)
					if exists(str(etc_files)):
						copy(etc_files, self.backupdirectory)
				for camfolders in [x for x in listdir(camfolderspath) if "oscam" in x or "ncam" in x or "wicardd" in x]:
					camfolder = join(camfolderspath, camfolders)
					if exists(str(camfolder)):
						eConsoleAppContainer().execute('cp -rf ' + camfolderspath + "/" + camfolders + ' ' + self.backupdirectory + '/')
				for scripts in [x for x in listdir("/usr") if "script" in x]:
					scriptsfolder = join("/usr", scripts)
					if exists(str(scriptsfolder)):
						eConsoleAppContainer().execute('cp -rf ' + scriptsfolder + ' ' + self.backupdirectory + '/')
				for files_interfaces in [x for x in listdir("/etc/network") if "interfaces" in x]:
					interfaces = join("/etc/network", files_interfaces)
					for file in [x for x in listdir("/sys/class/net") if x.startswith("wlan")]:
						wlan = join(file)
						if exists(f"/etc/wpa_supplicant.{wlan}.conf"):
							copy(interfaces, self.backupdirectory)
				for fileschannelslist in [x for x in listdir(FILES_TUXBOX) if ".xml" in x and "timezone.xml" not in x]:
					tuxboxfiles = join(FILES_TUXBOX, fileschannelslist)
					if exists(str(tuxboxfiles)):
						copy(tuxboxfiles, self.backupdirectory)
					if fileContains(CONFIG_PATH, "pass"):
						self["status"].show()
				if exists(FOLDER_TOKEN_ZEROTIER):
					for zerotierone in [x for x in listdir(FOLDER_TOKEN_ZEROTIER) if ".public" in x or ".secret" in x or ".prom" in x or "planet" in x or ".pid" in x or ".te" in x or ".port" in x or ".d" in x]:
						zerotierfiles = join(str(FOLDER_TOKEN_ZEROTIER), zerotierone)
						if exists(str(zerotierfiles)):
							eConsoleAppContainer().execute('cp -rf ' + zerotierfiles + ' ' + self.backupdirectory + '/zerotier-one/') if exists(str(self.backupdirectory) + '/zerotier-one') else eConsoleAppContainer().execute('mkdir -p ' + self.backupdirectory + '/zerotier-one ; cp -rf ' + zerotierfiles + ' ' + self.backupdirectory + '/zerotier-one/')
				self["key_rec"].setText("REC")
				self["key_audio"].setText("AUDIO")
				bouquetiptosatepg = join(self.backupdirectory, FILE_IPToSAT_EPG)
				if exists(str(bouquetiptosatepg)):
					self["key_red"].setText(language.get(lang, "18"))
			else:
				self.showFavourites()
		except Exception as err:
			print("ERROR: %s" % str(err))

	def backupChannelsList(self):
		if self.storage:
			try:
				backupfiles = ""
				if not exists(str(self.backupdirectory)):
					makedirs(self.backupdirectory)
				for backupfiles in [x for x in listdir(self.backupdirectory) if "alternatives." in x or x.startswith("whitelist") or ".xml" in x or "lamedb" in x or x.endswith("iptosat.conf") or x.endswith("iptosat.json") or "iptosatjsonall" in x or "iptosatjsoncard" in x or x.endswith("iptosatcategories.json") or x.endswith("iptosatreferences") or "iptosatyourcatall" in x or x.endswith(".radio") or x.endswith(".tv") or "blacklist" in x or "settings" in x]:
					backupfiles = join(self.backupdirectory, backupfiles)
				if backupfiles:
					self.session.openWithCallback(self.dobackupChannelsList, MessageBox, language.get(lang, "63") + " " + self.backupdirectory + "/" + "\n\n" + language.get(lang, "64"), MessageBox.TYPE_YESNO)
				else:
					self.session.openWithCallback(self.dobackupChannelsList, MessageBox, language.get(lang, "65"), MessageBox.TYPE_YESNO)
			except Exception as err:
				print("ERROR: %s" % str(err))

	def createBouquetIPTV(self):
		self.docreateBouquetIPTV()

	def docreateBouquetIPTV(self):
		global manual_m3u_job, bouquet_update
		if hasattr(self, "getSref"):
			sref = str(self.getSref())
			channel_name = str(ServiceReference(sref).getServiceName())
		if exists(CONFIG_PATH) and not fileContains(CONFIG_PATH, "pass"):
			try:
				if categoriesAvailable():
					if manual_m3u_job is not None or (timerupdatecategories is not None and timerupdatecategories.updating):
						log("Bouquet update already in progress")
						return
					bouquet_update = getmtime(str(BOUQUET_IPTV_NORHAP)) if exists(str(BOUQUET_IPTV_NORHAP)) else None
					if exists(str(CATEGORIES_TIMER_ERROR)):
						remove(CATEGORIES_TIMER_ERROR)
					if exists(str(CATEGORIES_TIMER_OK)):
						remove(CATEGORIES_TIMER_OK)
					with open(REFERENCES_FILE, "a") as updatefile:
						if search(r'[áÁéÉíÍóÓúÚñÑM+m+.]', channel_name):
							channel_name = channel_name.replace(" ", "").replace("Á", "A").replace("É", "E").replace("Í", "I").replace("Ó", "O").replace("Ú", "U").replace("M+", "M").replace("MOVISTAR+", "M").replace("MOVISTAR", "M").replace("+", "").replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u").replace("Ñ", "N").replace("movistar+", "m").replace("m+", "m").replace("movistar", "m").replace(".", "").encode('ascii', 'ignore').decode()
						if "iptosat" not in channel_name and not fileContains(REFERENCES_FILE, str(channel_name).lower() + "-->1") and not fileContains(REFERENCES_FILE, str(sref)) and "ORDER BY bouquet" not in str(sref):
							if fileContains(REFERENCES_FILE, ":"):
								updatefile.write("\n" + str(channel_name).lower() + "-->" + str(sref) + "-->1")
							else:
								updatefile.write(str(channel_name).lower() + "-->" + str(sref) + "-->1")
					hostport = config.plugins.IPToSAT.domain.value + ":" + config.plugins.IPToSAT.serverport.value
					url = str(hostport) + '/get.php?username=' + str(config.plugins.IPToSAT.username.value) + '&password=' + str(config.plugins.IPToSAT.password.value) + '&type=m3u_plus&output=ts'
					user_agent = 'Mozilla/5.0 (Windows; U; Windows NT 5.1; en-US; rv:1.9.0.7) Gecko/2009021910 Firefox/3.0.7'
					headers = {'User-Agent': user_agent}
					request = Request(url, None, headers)
					job = ManualM3UUpdate(self, request)
					manual_m3u_job = job
					try:
						job.start()
					except Exception:
						manual_m3u_job = None
						raise
					try:
						self["helpbouquetepg"].hide()
						self["managerlistchannels"].show()
						self.assignWidgetScript(
							"#e5e619",
							language.get(lang, "5") if config.plugins.IPToSAT.typecategories.value in ("all", "live") else language.get(lang, "220"))
					except Exception as err:
						log(err)
				else:
					self.assignWidgetScript("#00ff2525", language.get(lang, "156"))
			except Exception as err:
				self.session.open(MessageBox, "ERROR: %s" % str(err), MessageBox.TYPE_ERROR, default=False)
		else:
			self.session.open(MessageBox, language.get(lang, "33"), MessageBox.TYPE_ERROR, default=False)

	def setEPGChannel(self):
		bouquetname = BOUQUET_IPTV_NORHAP
		if not exists(str(bouquetname)):
			self.createBouquetIPTV()
			return
		self['managerlistchannels'].show()
		sref = str(self.getSref())
		channel_name = str(ServiceReference(sref).getServiceName())
		iptvchannel = channel_name.replace("Á", "A").replace("É", "E").replace("Í", "I").replace("Ó", "O").replace("Ú", "U").replace("Ñ", "N").encode('ascii', 'ignore').decode()
		if sref.startswith("1:"):
			refiptv = sref.split("1:")[1]
		elif sref.startswith("4097:"):
			refiptv = sref.replace("4097:", "")
		if fileContains(IPToSAT_EPG_PATH, 'SERVICE 4097:' + refiptv) and fileContains(IPToSAT_EPG_PATH, '#DESCRIPTION ' + iptvchannel) and fileContains(IPToSAT_EPG_PATH, 'NAME IPToSAT_EPG'):
			return self.session.open(MessageBox, language.get(lang, "24") + channel_name + "\n\n" + language.get(lang, "75") + FILE_IPToSAT_EPG.replace("userbouquet.", "").replace(".tv", "").upper(), MessageBox.TYPE_INFO, simple=True)
		if self.selectedList == self["list"]:
			self.addEPGChannel(channel_name, sref, bouquetname)

	def searchBouquetIPTV(self):
		iptv_channels = False
		self['managerlistchannels'].hide()
		sref = str(self.getSref())
		channel_name = str(ServiceReference(sref).getServiceName())
		for filelist in [x for x in listdir(ENIGMA2_PATH) if x.endswith(".tv") or x.endswith(".radio")]:
			bouquetiptv = join(filelist)
			if fileContains(ENIGMA2_PATH_LISTS + bouquetiptv, channel_name) and fileContains(ENIGMA2_PATH_LISTS + bouquetiptv, "http"):
				self['managerlistchannels'].show()
				text = (ENIGMA2_PATH_LISTS + bouquetiptv)
				self.assignWidgetScript("#86dc3d", text)
				iptv_channels = True
				break
		if not iptv_channels:
			self['managerlistchannels'].show()
			text = (language.get(lang, "86"))
			self.assignWidgetScript("#00ff2525", text)
		self.showFavourites()

	def getRefSat(self):  # Key "0".
		if (self.getCurrentSelection().flags & 7) == 7:  # this is bouquet selection no channel!!
			self.session.open(MessageBox, language.get(lang, "233"), MessageBox.TYPE_ERROR, simple=True, timeout=5)
		global refSat, epg_candidate_channel  # noqa: F824
		refSat = self.getCurrentSelection().toString()
		channel_name = str(ServiceReference(refSat).getServiceName())
		epg_candidate_channel = channel_name.upper().replace("+ ", "+").replace("Á", "A").replace("É", "E").replace("Í", "I").replace("Ó", "O").replace("Ú", "U").replace("Ñ", "N")
		newpng = ""
		picon_update = False
		pngdevice = False
		pngflash = False
		try:
			if exists(str(self.piconfolder)):  # Rename and create picon.
				for pngpicon in [x for x in listdir(self.piconfolder) if x.endswith(".png")]:
					renamepng = pngpicon.replace(pngpicon, refSat.replace(":", "_")) + ".png"
					newpng = renamepng.replace("_.png", ".png")
					if channel_name in newpng:
						newpng = newpng.split(channel_name)[0].replace("__", ".png")
					move(self.piconfolder + "/" + str(pngpicon), self.piconfolder + "/" + str(newpng))
					break
				if newpng:
					for partition in harddiskmanager.getMountedPartitions():
						path = normpath(partition.mountpoint)
						if path != "/" and "net" not in path and "autofs" not in path:
							if path and not exists(join(str(path), 'picon')) and not glob(PICON_FLASH_PATH + '/*.png*') and not glob('/picon/*.png*'):
								makedirs(join(str(path), 'picon'))
						if exists(join(str(path), 'picon')):
							pathdevice = join(str(path), 'picon')
							if path == "/":
								if glob('/picon/*.png*'):
									copy(str(self.piconfolder) + "/" + str(newpng), str(pathdevice) + "/" + str(newpng))
							else:
								copy(str(self.piconfolder) + "/" + str(newpng), str(pathdevice) + "/" + str(newpng))
							if exists(join(str(pathdevice), str(newpng))):
								picon_update = True
								pngdevice = True
						if glob(PICON_FLASH_PATH + '/*.png*'):
							copy(str(self.piconfolder) + "/" + str(newpng), str(PICON_FLASH_PATH) + "/" + str(newpng))
							if exists(join(str(PICON_FLASH_PATH), str(newpng))):
								picon_update = True
								pngflash = True
					if exists(str(self.piconfolder) + "/" + str(newpng)):
						remove(str(self.piconfolder) + "/" + str(newpng))
			characterascii = [channel_name]
			for data in [refSat]:
				if "::" in data:
					refSat = data.split("::")[0] + ":"
					break
			if picon_update is False:
				text = language.get(lang, "224")
				self.assignWidgetScript("#86dc3d", text)
			else:
				if pngflash or pngdevice:
					text = language.get(lang, "231")
					self.assignWidgetScript("#86dc3d", text)
			# write file iptosatreferences updated.
			for character in characterascii:
				if search(r'[áÁéÉíÍóÓúÚñÑM+m+.]', channel_name):
					channel_name = character.replace(" ", "").replace("Á", "A").replace("É", "E").replace("Í", "I").replace("Ó", "O").replace("Ú", "U").replace("M+", "M").replace("MOVISTAR+", "M").replace("MOVISTAR", "M").replace("+", "").replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u").replace("Ñ", "N").replace("movistar+", "m").replace("m+", "m").replace("movistar", "m").replace(".", "").encode('ascii', 'ignore').decode()
			if fileContains(REFERENCES_FILE, ":"):
				if refSat is None and "4097" not in str(refSat):
					with open(REFERENCES_FILE, "r") as file:  # clear old services references from direct EPG key
						filereference = file.readlines()
						with open(REFERENCES_FILE, "w") as finalfile:
							for line in filereference:
								if str(channel_name).lower() + "-->" in line and str(refSat) not in line:
									olderef = line.split(str(channel_name).lower() + "-->")[1].split("-->1")[0]
									line = line.replace(olderef, str(refSat))
								if str(channel_name).lower() + "-->" not in line and str(refSat) in line:
									oldchannel_name = line.split("-->1:")[0]
									line = line.replace(oldchannel_name, str(channel_name).lower())
								finalfile.write(line)
					if not fileContains(REFERENCES_FILE, str(channel_name).lower() + "-->") and not fileContains(REFERENCES_FILE, str(refSat)):
						with open(REFERENCES_FILE, "a") as updatefile:
							if "http" not in str(refSat):
								updatefile.write("\n" + str(channel_name).lower() + "-->" + str(refSat) + "-->1")
							else:
								updatefile.write("\n" + str(channel_name).lower() + "-->" + str(refSat).split("http")[0].replace("4097:", "1:") + "-->1")
			else:
				with open(REFERENCES_FILE, "w") as updatefile:
					updatefile.write(str(channel_name).lower() + "-->" + str(refSat) + "-->1")
			if refSat and "4097" not in refSat:
				if fileContains(REFERENCES_FILE, ":"):
					reference_from_refSat = ""
					with open(REFERENCES_FILE, "r") as file:  # clear old services references
						filereference = file.readlines()
						with open(REFERENCES_FILE, "w") as finalfile:
							for line in filereference:
								if ":" in line:
									if str(channel_name).lower() + "-->" in line and str(refSat) not in line:
										olderef = line.split(str(channel_name).lower() + "-->")[1].split("-->1")[0]
										line = line.replace(olderef, str(refSat))
									if str(channel_name).lower() + "-->" not in line and str(refSat) in line:
										oldchannel_name = line.split("-->")[0]
										line = line.replace(oldchannel_name, str(channel_name).lower())
									if "#SERVICE" in line and "http" in line:
										refiptv = line.split("#SERVICE ")[1].split("http")[0] + "-->1"
										line = str(channel_name).lower() + "-->" + refiptv.replace("\n", "")
										reference_from_refSat = line
									if "http" in line:
										line = line.split("http")[0] + "-->1".replace("\n", "")
										reference_from_refSat = line
									if "4097" not in line:
										finalfile.write(line)
					with open(REFERENCES_FILE, "r") as file:  # Add IPTV reference.
						filereference = file.readlines()
						if reference_from_refSat and reference_from_refSat not in file.readlines():
							with open(REFERENCES_FILE, "a") as finalfile:
								finalfile.write("\n" + reference_from_refSat.replace("4097:", "1:"))
					if not fileContains(REFERENCES_FILE, str(channel_name).lower() + "-->") and not fileContains(REFERENCES_FILE, str(refSat)):
						with open(REFERENCES_FILE, "a") as updatefile:
							if "http" not in str(refSat):
								updatefile.write("\n" + str(channel_name).lower() + "-->" + str(refSat) + "-->1")
							else:
								updatefile.write("\n" + str(channel_name).lower() + "-->" + str(refSat).split("http")[0].replace("4097:", "1:") + "-->1")
				else:
					with open(REFERENCES_FILE, "w") as updatefile:
						updatefile.write(str(channel_name).lower() + "-->" + str(refSat) + "-->1")
		except Exception as err:
			print("ERROR: %s" % str(err))
		# END write file iptosatreferences updated.

	def addEPGChannel(self, channel_name, sref, bouquetname):
		global refSat  # noqa: F824
		ref = self.getCurrentSelection()
		epg_channel_name = channel_name
		if (ref.flags & 7) == 7:  # this is bouquet selection no channel!!
			self.session.open(MessageBox, language.get(lang, "84"), MessageBox.TYPE_ERROR, simple=True, timeout=5)
		else:
			try:
				characterascii = [epg_channel_name]
				satreferencename = ""
				bouquetnamemsgbox = ""
				stream_iptv = ""
				bouquetiptosatepg = ""
				for character in characterascii:
					if not fileContains(bouquetname, ".ts") and not fileContains(bouquetname, ".m3u"):
						if search(r'[ÁÉÍÓÚÑ]', character):
							epg_channel_name = epg_channel_name.replace("Á", "A").replace("É", "E").replace("Í", "I").replace("Ó", "O").replace("Ú", "U").replace("Ñ", "N").encode('ascii', 'ignore').decode()
							break
					break
					if exists(IPToSAT_EPG_PATH) and fileContains(IPToSAT_EPG_PATH, epg_channel_name) and not fileContains(IPToSAT_EPG_PATH, sref) or search(r'[ÁÉÍÓÚÑ]', character) and not fileContains(IPToSAT_EPG_PATH, sref):  # remove old channel with sref old
						with open(IPToSAT_EPG_PATH, "r") as iptosat_epg_read:
							bouquetiptosatepg = iptosat_epg_read.readlines()
						with open(IPToSAT_EPG_PATH, "w") as iptosat_epg_write:
							for channel in bouquetiptosatepg:
								if epg_channel_name in channel and "http" in channel and "%3a " not in channel:  # replace reference old -> condition two points + channel_name
									changereference = channel.split("http")[1]
									channel = "#SERVICE " + sref + "http" + changereference
								if " FHD" not in epg_channel_name:
									if epg_channel_name not in channel and "%3a " not in channel or epg_channel_name + " " + "HD" not in channel and "%3a " not in channel or "#DESCRIPTION " + epg_channel_name not in channel and "#SERVICE" in channel and "HD" not in channel:
										iptosat_epg_write.write(channel)
								else:
									if epg_channel_name not in channel and "%3a " not in channel or epg_channel_name + " " + "HD" not in channel and "%3a " not in channel or "#DESCRIPTION " + epg_channel_name not in channel and "#SERVICE" in channel:
										iptosat_epg_write.write(channel)
						if fileContains(IPToSAT_EPG_PATH, sref):
							self.session.open(MessageBox, language.get(lang, "76") + " " + epg_channel_name, MessageBox.TYPE_INFO, simple=True)
				for filelist in [x for x in listdir(ENIGMA2_PATH) if x.endswith(".tv") and "iptosat_norhap.tv" not in x or x.endswith(".radio")]:
					bouquetiptv = join(filelist)
					if fileContains(ENIGMA2_PATH_LISTS + bouquetiptv, ":" + epg_channel_name):
						with open(ENIGMA2_PATH_LISTS + bouquetiptv, "r") as fr:
							lines = fr.readlines()
							with open(WILD_CARD_EPG_FILE, "w") as fw:
								for line in lines:
									fw.write(line)
						if not fileContains(IPToSAT_EPG_PATH, ":" + epg_channel_name) and not fileContains(bouquetiptv, ":" + " " + epg_channel_name):
							with open(ENIGMA2_PATH_LISTS + bouquetiptv, "r") as file:
								for line in file:
									line = line.strip()
									if "#NAME" in line:
										bouquetnamemsgbox = line.replace("#NAME ", "")
										namebouquet = line
									if ":" + epg_channel_name in line and "http" in line:
										sat_reference_name = line.replace("::", ":").replace("0:" + epg_channel_name, "0").replace("C00000:0:0:0:00000:0:0:0", "C00000:0:0:0").replace("#DESCRIPT" + sref, "").replace("C00000:0:0:0:0000:0:0:0:0000:0:0:0:0000:0:0:0", "C00000:0:0:0").replace(":0000:0:0:0", "")
										if refSat is not None:
											reference = sat_reference_name.split("http")[0].split("SERVICE ")[1]
											satreferencename = sat_reference_name.replace(reference, refSat).replace("#SERVICE 1:", "#SERVICE 4097:")
											sref = satreferencename
										else:
											satreferencename = sat_reference_name
						if "http" in str(satreferencename):
							with open(ENIGMA2_PATH_LISTS + bouquetiptv, "w") as fw:
								with open(WILD_CARD_EPG_FILE, "r") as fr:
									lineNAME = fr.readlines()
									for line in lineNAME:
										fw.write(line)
							if not fileContains(IPToSAT_EPG_PATH, sref):
								with open(ENIGMA2_PATH_LISTS + bouquetiptv, "w") as fw:
									fw.write(namebouquet + "\n" + satreferencename + "\n" + "#DESCRIPTION " + epg_channel_name + "\n")
								with open(IPToSAT_EPG_PATH, "a") as fw:
									if not fileContains(IPToSAT_EPG_PATH, '#NAME IPToSAT_EPG'):
										if not fileContains(IPToSAT_EPG_PATH, satreferencename):
											fw.write('#NAME IPToSAT_EPG' + "\n" + satreferencename + "\n" + "#DESCRIPTION " + epg_channel_name + "\n")
									else:
										if not fileContains(IPToSAT_EPG_PATH, satreferencename):
											fw.write(satreferencename + "\n" + "#DESCRIPTION " + epg_channel_name + "\n")
							with open(WILD_CARD_EPG_FILE, "r") as fr:
								with open(ENIGMA2_PATH_LISTS + bouquetiptv, "w") as fw:
									read_bouquetiptv = fr.readlines()
									for line in read_bouquetiptv:
										if epg_channel_name in line and "http" in line:
											fw.write(satreferencename + "\n".replace("\n", "").replace("\n", ""))  # init reference + description channel name
										if ":" + epg_channel_name not in line:
											fw.write(line)
							with open(ENIGMA2_PATH_LISTS + bouquetiptv, "r") as fr:  # new block reference + description channel name
								read_bouquetiptv = fr.readlines()
								with open(ENIGMA2_PATH_LISTS + bouquetiptv, "w") as fw:
									for line in read_bouquetiptv:
										if ":" + epg_channel_name in line:
											fw.write(line.replace(epg_channel_name + "#DESCRIPTION ", "") + "#DESCRIPTION " + epg_channel_name + "\n")
										if ":" + epg_channel_name not in line:
											fw.write(line)  # End TODO refererence + description channel name
							if not fileContains(BOUQUETS_TV, "iptosat_epg"):
								with open(WILD_CARD_BOUQUETSTV, "a") as newbouquetstvwrite:
									newbouquetstvwrite.write('#NAME User - Bouquets (TV)' + "\n" + '#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET' + " " + '"' + FILE_IPToSAT_EPG + '"' + " " 'ORDER BY bouquet' + '\n')
									with open(BOUQUETS_TV, "r") as bouquetstvread:
										bouquetstvread = bouquetstvread.readlines()
										for linesbouquet in bouquetstvread:
											if "#NAME" not in linesbouquet:
												newbouquetstvwrite.write(linesbouquet)
								move(WILD_CARD_BOUQUETSTV, BOUQUETS_TV)
							eDVBDB.getInstance().reloadBouquets()
							eDVBDB.getInstance().reloadServicelist()
						if fileContains(IPToSAT_EPG_PATH, epg_channel_name) and fileContains(ENIGMA2_PATH_LISTS + bouquetiptv, epg_channel_name) and not fileContains(ENIGMA2_PATH_LISTS + bouquetiptv, epg_channel_name + "#SERVICE") and fileContains(IPToSAT_EPG_PATH, sref):
							self.session.open(MessageBox, language.get(lang, "24") + epg_channel_name + "\n\n" + language.get(lang, "75") + FILE_IPToSAT_EPG.replace("userbouquet.", "").replace(".tv", "").upper() + "\n\n" + bouquetnamemsgbox, MessageBox.TYPE_INFO, simple=True)
							break
				if exists(WILD_CARD_EPG_FILE):
					self.Console.ePopen("rm -f " + WILD_CARD_EPG_FILE)
				for filelist in [x for x in listdir(ENIGMA2_PATH) if x.endswith(".tv") and "iptosat_norhap.tv" not in x or x.endswith(".radio")]:
					bouquets_categories = join(filelist)
					with open(ENIGMA2_PATH_LISTS + bouquets_categories, "r") as file:
						lines = file.readlines()
						for line in lines:
							for character in characterascii:
								if sref in line and "http" in line and ":" + epg_channel_name not in line:
									replacement = line.replace(".ts", ".ts" + ":" + epg_channel_name).replace(".m3u8", ".m3u8" + ":" + epg_channel_name).replace(".m3u", ".m3u" + ":" + epg_channel_name)  # add condition -> two points + channel_name for change old reference
									if ":" + epg_channel_name + ":" in replacement:  # remove one :channel_name (two channels name in bouquets_categories)
										if ".ts" in replacement:
											if search(r'[Á]', character):
												line = replacement.split(".ts:" + epg_channel_name)[0] + ".ts:" + epg_channel_name.replace("A", "Á") + "\n"
											if search(r'[É]', character):
												line = replacement.split(".ts:" + epg_channel_name)[0] + ".ts:" + epg_channel_name.replace("E", "É") + "\n"
											if search(r'[Í]', character):
												line = replacement.split(".ts:" + epg_channel_name)[0] + ".ts:" + epg_channel_name.replace("I", "Í") + "\n"
											if search(r'[Ó]', character):
												line = replacement.split(".ts:" + epg_channel_name)[0] + ".ts:" + epg_channel_name.replace("O", "Ó") + "\n"
											if search(r'[Ú]', character):
												line = replacement.split(".ts:" + epg_channel_name)[0] + ".ts:" + epg_channel_name.replace("U", "Ú") + "\n"
											if not search(r'[ÁÉÍÓÚ]', character):
												line = replacement.split(".ts:" + epg_channel_name)[0] + ".ts:" + epg_channel_name + "\n"
										elif ".m3u8" in replacement:
											if search(r'[Á]', character):
												line = replacement.split(".m3u8:" + epg_channel_name)[0] + ".m3u8:" + epg_channel_name.replace("A", "Á") + "\n"
											if search(r'[É]', character):
												line = replacement.split(".m3u8:" + epg_channel_name)[0] + ".m3u8:" + epg_channel_name.replace("E", "É") + "\n"
											if search(r'[Í]', character):
												line = replacement.split(".m3u8:" + epg_channel_name)[0] + ".m3u8:" + epg_channel_name.replace("I", "Í") + "\n"
											if search(r'[Ó]', character):
												line = replacement.split(".m3u8:" + epg_channel_name)[0] + ".m3u8:" + epg_channel_name.replace("O", "Ó") + "\n"
											if search(r'[Ú]', character):
												line = replacement.split(".m3u8:" + epg_channel_name)[0] + ".m3u8:" + epg_channel_name.replace("U", "Ú") + "\n"
											if not search(r'[ÁÉÍÓÚ]', character):
												line = replacement.split(".m3u8:" + epg_channel_name)[0] + ".m3u8:" + epg_channel_name + "\n"
										else:
											if search(r'[Á]', character):
												line = replacement.split(".m3u:" + epg_channel_name)[0] + ".m3u:" + epg_channel_name.replace("A", "Á") + "\n"
											if search(r'[É]', character):
												line = replacement.split(".m3u:" + epg_channel_name)[0] + ".m3u:" + epg_channel_name.replace("E", "É") + "\n"
											if search(r'[Í]', character):
												line = replacement.split(".m3u:" + epg_channel_name)[0] + ".m3u:" + epg_channel_name.replace("I", "Í") + "\n"
											if search(r'[Ó]', character):
												line = replacement.split(".m3u:" + epg_channel_name)[0] + ".m3u:" + epg_channel_name.replace("O", "Ó") + "\n"
											if search(r'[Ú]', character):
												line = replacement.split(".m3u:" + epg_channel_name)[0] + ".m3u:" + epg_channel_name.replace("U", "Ú") + "\n"
											if not search(r'[ÁÉÍÓÚ]', character):
												line = replacement.split(".m3u:" + epg_channel_name)[0] + ".m3u:" + epg_channel_name + "\n"
									else:
										line = replacement
								if sref in line and "http" in line:
									stream_iptv = line
				if stream_iptv and not fileContains(IPToSAT_EPG_PATH, epg_channel_name) and not fileContains(IPToSAT_EPG_PATH, sref):  # add stream IPTV with EPG to IPToSAT_EPG
					if not fileContains(IPToSAT_EPG_PATH, '#NAME IPToSAT_EPG'):
						with open(IPToSAT_EPG_PATH, "w") as fw:
							fw.write('#NAME IPToSAT_EPG' + "\n")
					else:
						for character in characterascii:
							with open(IPToSAT_EPG_PATH, "a") as fw:
								if search(r'[Á]', character):
									fw.write(stream_iptv + "#DESCRIPTION " + epg_channel_name.replace("A", "Á") + "\n")
								if search(r'[É]', character):
									fw.write(stream_iptv + "#DESCRIPTION " + epg_channel_name.replace("E", "É") + "\n")
								if search(r'[Í]', character):
									fw.write(stream_iptv + "#DESCRIPTION " + epg_channel_name.replace("I", "Í") + "\n")
								if search(r'[Ó]', character):
									fw.write(stream_iptv + "#DESCRIPTION " + epg_channel_name.replace("O", "Ó") + "\n")
								if search(r'[Ú]', character):
									fw.write(stream_iptv + "#DESCRIPTION " + epg_channel_name.replace("U", "Ú") + "\n")
								if not search(r'[ÁÉÍÓÚ]', character):
									fw.write(stream_iptv + "#DESCRIPTION " + epg_channel_name + "\n")
					if not fileContains(BOUQUETS_TV, "iptosat_epg"):
						with open(WILD_CARD_BOUQUETSTV, "a") as newbouquetstvwrite:
							newbouquetstvwrite.write('#NAME User - Bouquets (TV)' + "\n" + '#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET' + " " + '"' + FILE_IPToSAT_EPG + '"' + " " 'ORDER BY bouquet' + '\n')
							with open(BOUQUETS_TV, "r") as bouquetstvread:
								bouquetstvread = bouquetstvread.readlines()
								for linesbouquet in bouquetstvread:
									if "#NAME" not in linesbouquet:
										newbouquetstvwrite.write(linesbouquet)
								move(WILD_CARD_BOUQUETSTV, BOUQUETS_TV)
					eDVBDB.getInstance().reloadBouquets()
					eDVBDB.getInstance().reloadServicelist()
			except Exception as err:
				print("ERROR: %s" % str(err))
			self.resultEditionBouquets(epg_channel_name, sref, bouquetname)

	def resultEditionBouquets(self, epg_channel_name, sref, bouquetname):
		try:
			if not fileContains(IPToSAT_EPG_PATH, "#SERVICE") and not fileContains(IPToSAT_EPG_PATH, "#NAME IPToSAT_EPG"):
				if fileContains(bouquetname, ".ts") or fileContains(bouquetname, ".m3u"):
					self.addEPGChannel(epg_channel_name, sref)
			if fileContains(IPToSAT_EPG_PATH, epg_channel_name) and fileContains(IPToSAT_EPG_PATH, sref) or fileContains(IPToSAT_EPG_PATH, sref):
				self.session.open(MessageBox, language.get(lang, "24") + epg_channel_name + "\n\n" + language.get(lang, "94") + "\n\n" + FILE_IPToSAT_EPG.replace("userbouquet.", "").replace(".tv", "").upper(), MessageBox.TYPE_INFO, simple=True)
			if exists(BOUQUET_IPTV_NORHAP) and not fileContains(CONFIG_PATH, "pass") and fileContains(IPToSAT_EPG_PATH, "#SERVICE"):
				if not fileContains(IPToSAT_EPG_PATH, epg_channel_name) and not fileContains(IPToSAT_EPG_PATH, sref) and bouquetname:
					self['managerlistchannels'].show()
					text = language.get(lang, "153" if "%3a//" in self.getCurrentSelection().toString() else "83")
					self.assignWidgetScript("#00ff2525", text)
				elif not fileContains(IPToSAT_EPG_PATH, epg_channel_name) and not fileContains(IPToSAT_EPG_PATH, sref):
					self['managerlistchannels'].show()
					text = language.get(lang, "153" if "%3a//" in self.getCurrentSelection().toString() else "83")
					self.assignWidgetScript("#00ff2525", text)
			else:
				if not fileContains(IPToSAT_EPG_PATH, ":" + epg_channel_name) and fileContains(IPToSAT_EPG_PATH, "#SERVICE"):
					if fileContains(bouquetname, ".ts") or fileContains(bouquetname, ".m3u"):
						self.session.open(MessageBox, language.get(lang, "85") + language.get(lang, "129") + "\n\n" + ":" + epg_channel_name, MessageBox.TYPE_ERROR)
				else:
					if not fileContains(bouquetname, ".ts") and not fileContains(bouquetname, ".m3u"):
						if not fileContains(IPToSAT_EPG_PATH, '#NAME IPToSAT_EPG'):
							with open(IPToSAT_EPG_PATH, "w") as fw:
								fw.write('#NAME IPToSAT_EPG' + "\n")
						self['managerlistchannels'].show()
						text = language.get(lang, "132")
						self.assignWidgetScript("#00ff2525", text)
					else:
						self.session.open(MessageBox, language.get(lang, "131"), MessageBox.TYPE_ERROR, simple=True)
			if epg_channel_name == ".":  # it is not a valid channel
				self.session.open(MessageBox, language.get(lang, "125"), MessageBox.TYPE_ERROR)
		except Exception as err:
			print("ERROR: %s" % str(err))

	def purge(self):
		if self.storage:
			if exists(str(self.iptosatconfalternate)) or exists(str(self.iptosatconfchange)) or exists(str(self.iptosatjsonalternate)) or exists(str(self.iptosatjsonchange)):
				self.session.openWithCallback(self.purgeDeviceFiles, MessageBox, language.get(lang, "57"), MessageBox.TYPE_YESNO, default=False)
			else:
				self.session.open(MessageBox, language.get(lang, "43"), MessageBox.TYPE_INFO)

	def purgeDeviceFiles(self, answer):
		if answer:
			try:
				if exists(str(self.iptosatconfalternate)):
					remove(self.iptosatconfalternate)
				if exists(str(self.iptosatconfchange)):
					remove(self.iptosatconfchange)
				if exists(str(self.iptosatjsonalternate)):
					remove(self.iptosatjsonalternate)
				if exists(str(self.iptosatjsonchange)):
					remove(self.iptosatjsonchange)
				if not exists(str(self.iptosatconfalternate)) or not exists(str(self.iptosatconfchange)) or not exists(str(self.iptosatjsonalternate)) or not exists(str(self.iptosatjsonchange)):
					self.session.open(MessageBox, language.get(lang, "52"), MessageBox.TYPE_INFO)
			except Exception as err:
				print("ERROR: %s" % str(err))

	def toggleSecondList(self):
		if self.storage:
			self["helpbouquetepg"].hide()
			try:
				currentservice = self.session.nav.getCurrentlyPlayingServiceReference().toString()
				if not exists(str(self.alternatefolder)):
					makedirs(self.alternatefolder)
				if BoxInfo.getItem("distro") in ("norhap", "openspa"):
					if not exists(str(ENIGMA2_PATH_LISTS + "iptosatjsoncard")) and exists(str(OSCAM_SERVER)) and exists(str(ENIGMA2_PATH_LISTS + "iptosatjsonall")):
						self.session.open(MessageBox, language.get(lang, "55"), MessageBox.TYPE_INFO, simple=True)
						return
					else:
						if not exists(str(self.iptosatconfalternate)) and not exists(str(self.iptosatlist1conf)) and not exists(str(self.iptosatlist2conf)):
							self.session.open(MessageBox, language.get(lang, "40") + "\n\n" + self.alternatefolder + "/" + "\n\n" + language.get(lang, "206"), MessageBox.TYPE_INFO)
							return
						elif self.session.nav.getRecordings():
							self.session.open(MessageBox, language.get(lang, "208"), MessageBox.TYPE_INFO, simple=True)
							return
						if "http" not in currentservice and config.servicelist.startupservice.value:
							self.session.nav.stopService()
				else:
					if not exists(str(self.iptosatconfalternate)) and not exists(str(self.iptosatlist1conf)) and not exists(str(self.iptosatlist2conf)):
						self.session.open(MessageBox, language.get(lang, "40") + "\n\n" + self.alternatefolder + "/" + "\n\n" + language.get(lang, "206"), MessageBox.TYPE_INFO)
						return
					elif self.session.nav.getRecordings():
						self.session.open(MessageBox, language.get(lang, "208"), MessageBox.TYPE_INFO, simple=True)
						return
					if "http" not in currentservice and config.servicelist.startupservice.value:
						self.session.nav.stopService()
				if config.plugins.IPToSAT.usercategories.value:
					config.plugins.IPToSAT.usercategories.value = False
					config.plugins.IPToSAT.usercategories.save()
				if config.plugins.IPToSAT.typecategories.value == "all" and not exists(SELECTION_FILE):
					if exists(str(ALL_CATEGORIES)):
						remove(ALL_CATEGORIES)
					if exists(str(WILD_CARD_ALL_CATEGORIES)):
						remove(WILD_CARD_ALL_CATEGORIES)
					if exists(str(WILD_CARD_CATYOURLIST)):
						remove(WILD_CARD_CATYOURLIST)
					if exists(str(CONFIG_PATH_CATEGORIES)) and not exists(str(self.categoriesallwildcard)) and not exists(str(self.categoriesallwildcardchanged)):
						move(CONFIG_PATH_CATEGORIES, self.categoriesallwildcard)
						with open(CONFIG_PATH_CATEGORIES, 'w') as f:
							f.write("null")
					elif exists(str(CONFIG_PATH_CATEGORIES)) and not exists(str(self.categoriesallwildcardchanged)):
						move(CONFIG_PATH_CATEGORIES, self.categoriesall)
						move(self.categoriesallwildcard, CONFIG_PATH_CATEGORIES)
					if exists(str(CONFIG_PATH_CATEGORIES)) and exists(str(self.categoriesall)) and not exists(str(self.categoriesallwildcardchanged)):
						move(self.categoriesall, self.categoriesallwildcard)
					if exists(str(self.categoriesallwildcardchanged)):
						move(self.categoriesallwildcardchanged, CONFIG_PATH_CATEGORIES)
				if exists(str(self.iptosatconfalternate)):
					if exists(str(self.iptosatlist2conf)) or exists(str(self.iptosatlist1conf)):
						remove(self.iptosatconfalternate)
				if exists(str(self.iptosatjsonalternate)):
					if exists(str(self.iptosatlist2json)) or exists(str(self.iptosatlist1json)):
						remove(self.iptosatjsonalternate)
				if not exists(str(self.iptosatconfalternate)) and not exists(str(self.iptosatlist1conf)) and not exists(str(self.iptosatlist2conf)):
					self.session.open(MessageBox, language.get(lang, "40") + "\n\n" + self.alternatefolder + "/" + "\n\n" + language.get(lang, "206"), MessageBox.TYPE_INFO)
					return
				if not exists(str(self.iptosatjsonalternate)) and not exists(str(self.iptosatlist1conf)) and not exists(str(self.iptosatlist2conf)):
					with open(str(self.iptosatjsonalternate), 'w') as fw:
						fw.write("{" + "\n" + '	"playlist": []' + "\n" + "}")
				if exists(CONFIG_PATH) and exists(str(self.iptosatconfalternate)):
					move(CONFIG_PATH, self.iptosatlist1conf)
					move(self.iptosatconfalternate, self.fileconf)
					self.secondSuscription = True
				elif exists(CONFIG_PATH) and exists(str(self.iptosatlist2conf)):
					move(CONFIG_PATH, self.iptosatlist1conf)
					move(self.iptosatlist2conf, self.fileconf)
					self.secondSuscription = True
				elif exists(CONFIG_PATH) and exists(str(self.iptosatlist1conf)):
					move(CONFIG_PATH, self.iptosatlist2conf)
					move(self.iptosatlist1conf, self.fileconf)
					self.secondSuscription = False
				if exists(PLAYLIST_PATH) and exists(str(self.iptosatjsonalternate)):
					move(PLAYLIST_PATH, self.iptosatlist1json)
					move(self.iptosatjsonalternate, self.filejson)
					self.secondSuscription = True
				elif exists(PLAYLIST_PATH) and exists(str(self.iptosatlist2json)):
					move(PLAYLIST_PATH, self.iptosatlist1json)
					move(self.iptosatlist2json, self.filejson)
					self.secondSuscription = True
				elif exists(PLAYLIST_PATH) and exists(str(self.iptosatlist1json)):
					move(PLAYLIST_PATH, self.iptosatlist2json)
					move(self.iptosatlist1json, self.filejson)
					self.secondSuscription = False
				else:
					if exists(str(self.iptosatjsonalternate)):  # user enters the iptosat.json file
						if exists(str(self.iptosatlist1conf)):
							move(self.iptosatjsonalternate, self.iptosatlist1json)
						if exists(str(self.iptosatlist2conf)):
							move(self.iptosatjsonalternate, self.iptosatlist2json)
						self.secondSuscription = False
				self.getUserData()
				if BoxInfo.getItem("distro") in ("norhap", "openspa"):
					if "http" not in currentservice and not self.session.nav.getRecordings():
						if not exists(str(OSCAM_SERVER)) or exists(str(ENIGMA2_PATH_LISTS + "iptosatjsoncard")):
							eConsoleAppContainer().execute(f'sleep 6 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
				else:
					if "http" not in currentservice and not self.session.nav.getRecordings():
						eConsoleAppContainer().execute(f'sleep 6 && wget -O /dev/null -q http://127.0.0.1/web/zap?sRef={currentservice}')
				if fileExists(CONFIG_PATH):
					getUserDataSuscription()
				self["codestatus"].hide()
			except Exception as err:
				print("ERROR: %s" % str(err))

	def doChangeList(self, answer):
		try:
			if answer:
				if exists(str(self.iptosatconfchange)):
					move(self.iptosatconfchange, self.iptosatlist1conf)
				if exists(str(self.iptosatjsonchange)):
					move(self.iptosatjsonchange, self.iptosatlist1json)
					if config.plugins.IPToSAT.typecategories.value == "all" and not exists(SELECTION_FILE):
						if exists(str(ALL_CATEGORIES)):
							remove(ALL_CATEGORIES)
						if exists(str(WILD_CARD_ALL_CATEGORIES)):
							remove(WILD_CARD_ALL_CATEGORIES)
						if exists(str(WILD_CARD_CATYOURLIST)):
							remove(WILD_CARD_CATYOURLIST)
					else:
						if config.plugins.IPToSAT.usercategories.value:
							config.plugins.IPToSAT.usercategories.value = False
							config.plugins.IPToSAT.usercategories.save()
			else:
				self.session.open(MessageBox, language.get(lang, "46") + "\n\n" + language.get(lang, "42"), MessageBox.TYPE_INFO)
		except Exception as err:
			print("ERROR: %s" % str(err))
		self.toggleSecondList()

	def doChangeList2(self, answer):
		try:
			if answer:
				move(self.iptosatconfchange, self.iptosatlist2conf)
				move(self.iptosatjsonchange, self.iptosatlist2json)
				if config.plugins.IPToSAT.typecategories.value == "all" and not exists(SELECTION_FILE):
					if exists(str(ALL_CATEGORIES)):
						remove(ALL_CATEGORIES)
					if exists(str(WILD_CARD_ALL_CATEGORIES)):
						remove(WILD_CARD_ALL_CATEGORIES)
					if exists(str(WILD_CARD_CATYOURLIST)):
						remove(WILD_CARD_CATYOURLIST)
				else:
					if config.plugins.IPToSAT.usercategories.value:
						config.plugins.IPToSAT.usercategories.value = False
						config.plugins.IPToSAT.usercategories.save()
			else:
				self.session.open(MessageBox, language.get(lang, "46") + "\n\n" + language.get(lang, "42"), MessageBox.TYPE_INFO)
		except Exception as err:
			print("ERROR: %s" % str(err))
		self.toggleSecondList()

	def setChangeList(self):
		if self.storage:
			try:
				if not exists(str(self.changefolder)):
					makedirs(self.changefolder)
				if not exists(str(self.alternatefolder)):
					makedirs(self.alternatefolder)
				if not exists(str(self.iptosatjsonchange)) and not exists(str(self.iptosatlist1json)) and not exists(str(self.iptosatlist2json)):
					with open(str(self.iptosatjsonchange), 'w') as fw:
						fw.write("{" + "\n" + '	"playlist": []' + "\n" + "}")
				if exists(str(self.iptosatconfchange)) and exists(str(self.iptosatjsonchange)) and not exists(str(self.iptosatlist1conf)) and not exists(str(self.iptosatlist2conf)) and not exists(str(self.iptosatconfalternate)) and not exists(str(self.iptosatjsonalternate)):
					move(self.fileconf, self.iptosatlist1conf)
					move(self.iptosatconfchange, self.fileconf)
					move(self.filejson, self.iptosatlist1json)
					move(self.iptosatjsonchange, self.filejson)
					if config.plugins.IPToSAT.typecategories.value == "all" and not exists(SELECTION_FILE):
						move(CONFIG_PATH_CATEGORIES, self.categoriesallwildcardchanged)
						if exists(str(ALL_CATEGORIES)):
							remove(ALL_CATEGORIES)
						if exists(str(WILD_CARD_ALL_CATEGORIES)):
							remove(WILD_CARD_ALL_CATEGORIES)
					else:
						if config.plugins.IPToSAT.usercategories.value:
							config.plugins.IPToSAT.usercategories.value = False
							config.plugins.IPToSAT.usercategories.save()
					self.getUserData()
					if fileExists(CONFIG_PATH):
						getUserDataSuscription()
					self.session.openWithCallback(self.doChangeList, MessageBox, language.get(lang, "73") + config.plugins.IPToSAT.domain.value + "\n\n" + language.get(lang, "59") + self.alternatefolder + "/", MessageBox.TYPE_INFO)
				if not exists(str(self.iptosatjsonchange)) and not exists(str(self.iptosatconfchange)) and not exists(str(self.iptosatlist1conf)) and not exists(str(self.iptosatlist2conf)) and not exists(str(self.iptosatconfalternate)):
					self.session.open(MessageBox, language.get(lang, "49") + self.changefolder + "/\n\n" + language.get(lang, "50"), MessageBox.TYPE_INFO)
				if exists(str(self.iptosatconfalternate)) and exists(str(self.iptosatconfchange)):
					if exists(str(self.iptosatlist1conf)):
						remove(self.iptosatconfalternate)
					if exists(str(self.iptosatlist2conf)):
						remove(self.iptosatconfalternate)
				if exists(str(self.iptosatjsonalternate)) and exists(str(self.iptosatjsonchange)):
					if exists(str(self.iptosatlist1json)):
						remove(self.iptosatjsonalternate)
					if exists(str(self.iptosatlist2json)):
						remove(self.iptosatjsonalternate)
					if exists(str(self.iptosatconfalternate)):
						self.session.open(MessageBox, language.get(lang, "53") + "\n\n" + self.iptosatconfalternate + "\n\n" + language.get(lang, "54") + "\n\n" + self.iptosatconfchange + "\n\n" + language.get(lang, "41"), MessageBox.TYPE_INFO)
				if exists(str(self.iptosatconfalternate)) and not exists(str(self.iptosatconfchange)):
					self.session.open(MessageBox, language.get(lang, "49") + self.changefolder + "/", MessageBox.TYPE_INFO)
				if exists(str(self.iptosatlist1conf)) and exists(str(self.iptosatconfchange)):
					self.session.openWithCallback(self.doChangeList, MessageBox, language.get(lang, "48") + config.plugins.IPToSAT.domain.value + "\n\n" + language.get(lang, "45"), MessageBox.TYPE_YESNO, default=False)
				if not exists(str(self.iptosatconfchange)):
					self.session.open(MessageBox, language.get(lang, "40") + "\n\n" + self.changefolder + "/\n\n" + language.get(lang, "56"), MessageBox.TYPE_INFO)
				if exists(str(self.iptosatlist2conf)) and exists(str(self.iptosatconfchange)):
					self.session.openWithCallback(self.doChangeList2, MessageBox, language.get(lang, "48") + config.plugins.IPToSAT.domain.value + "\n\n" + language.get(lang, "45"), MessageBox.TYPE_YESNO, default=False)
				self.getUserData()
				self["codestatus"].hide()
			except Exception as err:
				print("ERROR: %s" % str(err))

	def exists(self, sref, playlist):
		try:
			refs = [ref['sref'] for ref in playlist['playlist']]
			return False if sref not in refs else True
		except KeyError:
			pass

	def assignWidget(self, color, text):
		self['assign'].setText(text)
		try:
			self['assign'].instance.setForegroundColor(parseColor(color))
			self['status'].hide()
		except Exception:
			pass

	def assignWidgetScript(self, color, text):
		self['managerlistchannels'].setText(text)
		try:
			self['managerlistchannels'].instance.setForegroundColor(parseColor(color))
		except Exception:
			pass

	def resetWidget(self):
		self['assign'].setText('')

	def getSref(self):
		ref = self.getCurrentSelection()
		return ref.toString()

	def getAPIPage(self, url, timeout=None):
		parsed = urlparse(url)
		options = {"timeout": timeout} if timeout is not None else {}
		if parsed.scheme == "https" and sslverify:
			return getPage(str.encode(url), SSLFactory(parsed.hostname), **options)
		return getPage(str.encode(url), **options)

	def callAPI(self, url, callback):
		self._api_request_id += 1
		request_id = self._api_request_id
		self['list2'].hide()
		self["please"].show()
		if self.storage:
			self["please"].setText(language.get(lang, "31"))
		request = self.getAPIPage(url)
		request.addCallback(lambda data: callback(data) if not self._screen_closed and self._api_request_id == request_id else None)
		request.addErrback(lambda failure: self.error(failure) if not self._screen_closed and self._api_request_id == request_id else None)

	def suscription(self, url, callback):
		parsed = urlparse(url)
		if parsed.scheme == "https" and sslverify:
			sslfactory = SSLFactory(parsed.hostname)
			getPage(str.encode(url), sslfactory).addCallback(callback)
		else:
			getPage(str.encode(url)).addCallback(callback)

	def error(self, error=False):
		try:
			if error:
				log(error)
				self['list2'].hide()
				self["status"].show()
				if fileContains(CONFIG_PATH, "pass"):
					if self.storage:
						self["status"].setText(language.get(lang, "3"))
						self["please"].hide()
						self["codestatus"].hide()
					else:
						self["description"].hide()
						self["status"].setText(language.get(lang, "72"))
						self["codestatus"].hide()
				else:
					self.assignWidgetScript("#00ff2525", language.get(lang, "4"))
		except Exception as err:
			print("ERROR: %s" % str(err))

	def getData(self, data):
		list = []
		self['list2'].show()
		self["please"].hide()
		self['list2'].l.setList(list)
		self.in_channels = False
		js = loads(data)
		bouquets_categories = []
		self.categories = list
		self.bouquets = bouquets_categories
		if js != []:
			for cat in js:
				list.append((str(cat['category_name']),
					str(cat['category_id'])))
				bouquets_categories.append((str(cat['category_name'].replace(':', '').replace('.', '').replace('|', '').replace('   ', ' ').replace('  ', ' ').replace(u'\u00f1', '').replace(u'\u00c7', '').replace(u'\u00c2', '').replace(u'\u00da', '').replace(u'\u00cd', '').replace(u'\u00c9', '').replace(u'\u00d3', '').replace(u'\u2b50', '').replace('/', '').replace(u'\u2022', '').replace(u'\u26a1', '').replace(u'\u26bd', '').replace(u'\u00d1', 'N').replace(u'\u00cb', 'E')), str(cat['category_name'])))
		if not exists(SELECTION_FILE) and config.plugins.IPToSAT.typecategories.value != "all" and not config.plugins.IPToSAT.usercategories.value:
			iptosatcategoriesjson = ""
			with open(CONFIG_PATH_CATEGORIES, "w") as catclean:
				catclean.write("null")
			with open(CONFIG_PATH_CATEGORIES, "w") as categories:
				dump(self.bouquets, categories)
			with open(CONFIG_PATH_CATEGORIES, "r") as m3ujsonread:
				iptosatcategoriesjson = m3ujsonread.read()
				with open(CONFIG_PATH_CATEGORIES, "w") as m3ujsonwrite:
					m3ujsonwrite.write("{" + "\n" + '		' + iptosatcategoriesjson.replace('FOR ADULT', 'For Adult').replace('[[', '').replace('["', '"').replace('", "', '":').replace('":', '": ["').replace('"]]', '"]').replace('], "', '],' + "\n" + '        "') + "\n" + "}")

	def getSuscriptionData(self, data):
		try:
			status = ""
			exp_date = ""
			expires = ""
			max_connections = ""
			active_cons = ""
			suscription = loads(data)
			with open(SUSCRIPTION_USER_DATA, "w") as datawrite:
				dump(suscription, datawrite)
			with open(SUSCRIPTION_USER_DATA, "r") as line:
				for userdata in line:
					userdata = userdata.strip()
					status = userdata.split('"status": "')[1].split('", "exp_date"')[0] if not fileContains(SUSCRIPTION_USER_DATA, "Active") else language.get(lang, "110")
					exp_date = userdata.split('"exp_date": "')[1].split('", "is_trial')[0] if not fileContains(SUSCRIPTION_USER_DATA, '"exp_date": null') else "null"
					expires = str(datetime.fromtimestamp(int(exp_date)).strftime("%d-%m-%Y")) if "null" not in exp_date else ""
					max_connections = userdata.split('"max_connections": "')[1].split('", "allowed_output_formats"')[0]
					if '"active_cons": "' in userdata:  # not all lists have the same syntax
						active_cons = userdata.split('"active_cons": "')[1].split('", "created_at"')[0]
					else:
						active_cons = userdata.split('"active_cons": ')[1].split(', "created_at"')[0]
			self['managerlistchannels'].show()
			if "null" not in exp_date:
				if int(time()) < int(exp_date) and "Banned" not in status:
					recording = language.get(lang, "119")
					if int(max_connections) == 1:
						self.assignWidgetScript("#86dc3d", language.get(lang, "105") + " " + expires + "\n" + language.get(lang, "106") + " " + status + "\n" + language.get(lang, "118") + " " + active_cons + "\n" + language.get(lang, "107") + " " + max_connections + "\n" + recording + " " + max_connections)
					else:
						if int(max_connections) == 2:
							self.assignWidgetScript("#86dc3d", language.get(lang, "105") + " " + expires + "\n" + language.get(lang, "106") + " " + status + "\n" + language.get(lang, "118") + " " + active_cons + "\n" + language.get(lang, "107") + " " + max_connections + "\n" + recording + " " + max_connections)
						else:
							self.assignWidgetScript("#86dc3d", language.get(lang, "105") + " " + expires + "\n" + language.get(lang, "106") + " " + status + "\n" + language.get(lang, "118") + " " + active_cons + "\n" + language.get(lang, "107") + " " + max_connections + "\n" + recording + " " + max_connections)
				elif int(time()) < int(exp_date):
					self.assignWidgetScript("#00ff2525", language.get(lang, "105") + " " + expires + "\n" + language.get(lang, "106") + " " + language.get(lang, "117") + "\n" + language.get(lang, "107") + " " + max_connections)
				else:
					self.assignWidgetScript("#00ff2525", language.get(lang, "108") + " " + expires + "\n" + language.get(lang, "106") + " " + status + "\n" + language.get(lang, "107") + " " + max_connections)
			else:
				if "Banned" not in status:
					if int(max_connections) == 1:
						self.assignWidgetScript("#86dc3d", language.get(lang, "109") + " " + expires + "\n" + language.get(lang, "106") + " " + status + "\n" + language.get(lang, "118") + " " + active_cons + "\n" + language.get(lang, "107") + " " + max_connections + "\n" + language.get(lang, "119") + " " + max_connections)
					else:
						if int(max_connections) == 2:
							self.assignWidgetScript("#86dc3d", language.get(lang, "109") + " " + expires + "\n" + language.get(lang, "106") + " " + status + "\n" + language.get(lang, "118") + " " + active_cons + "\n" + language.get(lang, "107") + " " + max_connections + "\n" + language.get(lang, "120") + " " + max_connections)
						else:
							self.assignWidgetScript("#86dc3d", language.get(lang, "109") + " " + expires + "\n" + language.get(lang, "106") + " " + status + "\n" + language.get(lang, "118") + " " + active_cons + "\n" + language.get(lang, "107") + " " + max_connections + "\n" + language.get(lang, "121") + " " + max_connections)
				else:
					self.assignWidgetScript("#00ff2525", language.get(lang, "105") + " " + expires + "\n" + language.get(lang, "106") + " " + language.get(lang, "117") + "\n" + language.get(lang, "107") + " " + max_connections)
		except Exception as err:
			print("ERROR: %s" % str(err))
		if exists(SELECTION_FILE):
			return
		try:
			if config.plugins.IPToSAT.typecategories.value == "live":
				with open(CONFIG_PATH_CATEGORIES, "r") as fr:
					with open(WILD_CARD_ALL_CATEGORIES, "a") as fw:
						for lines in fr.readlines():
							if not fileContains(WILD_CARD_ALL_CATEGORIES, lines):
								if "{" not in lines and "}" not in lines and "null" not in lines:
									fw.write(lines)
			if config.plugins.IPToSAT.typecategories.value == "vod":
				with open(CONFIG_PATH_CATEGORIES, "r") as fr:
					with open(WILD_CARD_ALL_CATEGORIES, "a") as fw:
						for lines in fr.readlines():
							if not fileContains(WILD_CARD_ALL_CATEGORIES, lines):
								if "{" not in lines and "}" not in lines and "null" not in lines:
									fw.write(lines)
			if config.plugins.IPToSAT.typecategories.value == "series":
				with open(CONFIG_PATH_CATEGORIES, "r") as fr:
					with open(WILD_CARD_ALL_CATEGORIES, "a") as fw:
						for lines in fr.readlines():
							if not fileContains(WILD_CARD_ALL_CATEGORIES, lines):
								if "{" not in lines and "}" not in lines and "null" not in lines:
									fw.write(lines)
			with open(WILD_CARD_ALL_CATEGORIES, "r") as fr:
				with open(ALL_CATEGORIES, "w") as fw:
					fw.write("{" + '\n')
				with open(ALL_CATEGORIES, "a") as fw:
					for lines in fr.readlines():
						lines = lines.replace("]", "],").replace("],,", "],")
						fw.write(lines)
				with open(ALL_CATEGORIES, "r") as fwildcardread:
					with open(ALL_CATEGORIES, "a") as fwildcardwrite:
						for last in fwildcardread.readlines()[-2]:
							last = last.replace(",", "")
							fwildcardwrite.write(last)
				with open(ALL_CATEGORIES, "a") as fw:
					fw.write("}")
		except Exception:
			pass

	def getChannels(self, data):
		sref = str(self.getSref())
		channel_satellite = str(ServiceReference(sref).getServiceName())
		js = loads(data)
		list = findSubscriptionChannels(channel_satellite, js)
		if list:
			self.showSubscriptionChannels(list)
			return

		request_id = self._api_request_id
		selected_list = self.selectedList
		self["please"].setText(language.get(lang, "270"))

		def isCurrent():
			return not self._screen_closed and self._api_request_id == request_id

		def selectionChanged():
			ref = self.getCurrentSelection()
			return self.selectedList is not selected_list or ref is None or ref.toString() != sref

		def showCategory():
			self.showSubscriptionChannels([(str(ch['name']), str(ch['stream_id'])) for ch in js], focus=False)

		def finished(matches):
			if not isCurrent():
				return
			if selectionChanged():
				showCategory()
			elif matches:
				self.showSubscriptionChannels(matches)
				self.assignWidgetScript("#e5e619", language.get(lang, "271"))
				self["managerlistchannels"].show()
			else:
				self.showCategoryMatches(channel_satellite, js)

		def failed(failure):
			if not isCurrent():
				return
			log("Global channel search failed: %s" % type(failure.value).__name__)
			if selectionChanged():
				showCategory()
			else:
				self.showCategoryMatches(channel_satellite, js)
				self.session.open(MessageBox, language.get(lang, "272"), MessageBox.TYPE_ERROR)

		def fetched(data):
			if not isCurrent():
				return
			if selectionChanged():
				showCategory()
				return
			deferred = deferToThread(searchAllSubscriptionChannels, data, channel_satellite)
			deferred.addCallbacks(finished, failed)

		request = self.getAPIPage(self.url + '&action=get_live_streams', timeout=30)
		request.addCallbacks(fetched, failed)

	def showCategoryMatches(self, channel_satellite, js):
		search_name = channel_satellite[2:6]
		list = []
		if js:
			for match in js:
				if str(channel_satellite[0:6]) in str(match['name'][0:12]):
					list.append((str(match['name']), str(match['stream_id'])))
			if list == []:
				for match in js:
					if str(search_name) in str(match.get('epg_channel_id', '')):
						list.append((str(match['name']), str(match['stream_id'])))
			if list == []:
				for match in js:
					if str(channel_satellite[2:5].lower()) in str(match['name']):
						list.append((str(match['name']), str(match['stream_id'])))
			if list == []:
				for match in js:
					if str(channel_satellite[1:4]) in str(match['name']):
						list.append((str(match['name']), str(match['stream_id'])))
			if list == []:
				for match in js:
					list.append((str(match['name']), str(match['stream_id'])))
		self.showSubscriptionChannels(list)

	def showSubscriptionChannels(self, list, focus=True):
		self["status"].hide()
		self['list2'].show()
		self["please"].hide()
		self['list2'].l.setList(list)
		self["list2"].moveToIndex(0)
		self.channels = list
		self.in_channels = True
		if focus:
			self.left()
			sleep(0.2)
			self.right()

	def getChannelsForce(self, data):
		list = []
		js = loads(data)
		if js != []:
			for ch in js:
				list.append((str(ch['name']), str(ch['stream_id'])))
		self["status"].hide()
		self['list2'].show()
		self["please"].hide()
		self['list2'].l.setList(list)
		self["list2"].moveToIndex(0)
		self.channels = list
		self.in_channels = True
		self.left()
		sleep(0.2)
		self.right()

	def exit(self, ret=None):
		global refSat
		if ret:
			self.close(True)
		if self.selectedList == self['list'] and self.in_bouquets:
			self.showFavourites()
			self.in_bouquets = False
		elif self.selectedList == self["list2"] and self.in_channels and not fileContains(CONFIG_PATH, "pass"):
			self.getCategories(self.url)
		else:
			self.close(True)
			refSat = None


class EditPlaylist(Screen):
	skin = """
	<screen name="PlaylistEditPlaylistIPToSAT" position="center,center" size="1400,650" title="IPToSAT - Edit">
		<widget name="list" itemHeight="40" position="18,22" size="1364,520" font="Regular;24" scrollbarMode="showOnDemand" scrollbarForegroundColor="#0044a2ff" scrollbarBorderColor="#0044a2ff" />
		<widget source="key_red" render="Label" objectTypes="key_red,StaticText" position="7,583" zPosition="2" size="165,52" backgroundColor="key_red" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
			<convert type="ConditionalShowHide"/>
		</widget>
		<widget source="key_green" render="Label" objectTypes="key_red,StaticText" position="183,583" zPosition="2" size="165,52" backgroundColor="key_green" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
			<convert type="ConditionalShowHide"/>
		</widget>
		<widget source="key_yellow" render="Label" objectTypes="key_red,StaticText" position="359,583" zPosition="2" size="165,52" backgroundColor="key_yellow" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
			<convert type="ConditionalShowHide"/>
		</widget>
		<widget name="status" position="534,562" size="830,89" font="Regular;20" horizontalAlignment="left" verticalAlignment="center" zPosition="3"/>
		<widget name="HelpWindow" position="0,0" size="0,0" alphaTest="blend" conditional="HelpWindow" transparent="1" zPosition="+1" />
	</screen>"""

	def __init__(self, session, *args):
		self.session = session
		Screen.__init__(self, session)
		self.skinName = ["EditPlaylistIPToSAT"]
		self.setTitle(language.get(lang, "16"))
		self['list'] = MenuList([])
		self["key_red"] = StaticText("")
		self["key_green"] = StaticText("")
		self["key_yellow"] = StaticText("")
		self["status"] = Label()
		self["iptosatactions"] = ActionMap(["IPToSATActions"],
		{
			"back": self.close,
			"cancel": self.exit,
			"red": self.keyRed,
			"green": self.keyGreen,
			"yellow": self.keyYellow,
			"ok": self.keyGreen,
			"left": self.goLeft,
			"right": self.goRight,
			"down": self.moveDown,
			"up": self.moveUp,
			"pageUp": self.pageUp,
			"pageDown": self.pageDown,
		}, -2)
		self.channels = []
		self.playlist = getPlaylist()
		self.iniMenu()
		self.clearPlayList()

	def clearPlayList(self):
		try:
			index = self['list'].getSelectionIndex()
			playlist = self.playlist['playlist']
			if self.playlist and range(len(self.channels)):
				for index, name in enumerate(playlist):
					if "sref" not in name or "channel" not in name or "url" not in name:
						del playlist[index]
						print(index)
						with open(PLAYLIST_PATH, 'w') as f:
							dump(self.playlist, f, indent=4)
					self.iniMenu()
		except Exception:
			if exists(PLAYLIST_PATH):
				with open(PLAYLIST_PATH, 'w') as fw:
					fw.write("{" + "\n" + '	"playlist": []' + "\n" + "}")
				self["status"].setText(language.get(lang, "96"))
			else:
				with open(PLAYLIST_PATH, 'w') as fw:
					fw.write("{" + "\n" + '	"playlist": []' + "\n" + "}")
				self["status"].setText(language.get(lang, "97"))

	def iniMenu(self):
		if self.playlist:
			list = []
			try:
				for channel in self.playlist['playlist']:
					reference = channel['sref'][7:11] if ":" not in channel['sref'][7:11] else channel['sref'][6:10]
					list.append(str(channel['channel'] + "   " + reference))
			except Exception:
				pass
			if len(list) > 0:
				self['list'].l.setList(list)
				self.channels = sorted(list)
				self["status"].hide()
				self["key_red"].setText(language.get(lang, "137"))
				self["key_green"].setText(language.get(lang, "28"))
				self["key_yellow"].setText(language.get(lang, "27"))
				self["status"].show()
				self["status"].setText(language.get(lang, "95"))
			else:
				self["status"].setText(language.get(lang, "29"))
				self["status"].show()
				self['list'].hide()
				self["key_red"].setText(language.get(lang, "137"))
				self["key_green"].setText("")
				self["key_yellow"].setText("")
		else:
			self["status"].setText(language.get(lang, "30"))
			self["status"].show()
			self['list'].hide()

	def keyGreen(self):
		index = self['list'].getCurrent()
		message = language.get(lang, "104")
		if index and not fileContains(PLAYLIST_PATH, '": []'):
			self.session.openWithCallback(self.deleteChannel, MessageBox, message + str(index), MessageBox.TYPE_YESNO, default=False)

	def deleteChannel(self, answer):
		if answer:
			index = self['list'].getSelectionIndex()
			playlist = self.playlist['playlist']
			try:
				if self.playlist and range(len(self.channels)):
					del playlist[index]
					with open(PLAYLIST_PATH, 'w') as f:
						dump(self.playlist, f, indent=4)
				self.iniMenu()
			except Exception as err:
				print("ERROR: %s" % str(err))

	def deleteChannelsList(self, answer):
		if answer:
			self.playlist['playlist'] = []
			with open(PLAYLIST_PATH, 'w') as f:
				dump(self.playlist, f, indent=4)
			self.iniMenu()
		else:
			self.iniMenu()

	def keyYellow(self):
		message = language.get(lang, "7")
		if self.playlist and len(self.channels) > 0 and not fileContains(PLAYLIST_PATH, '": []'):
			self.session.openWithCallback(self.deleteChannelsList, MessageBox, message, MessageBox.TYPE_YESNO, default=False)

	def keyRed(self, ret=None):
		self.close(True)

	def exit(self, ret=None):
		self.close(True)

	def goRight(self):
		self["list"].pageDown()

	def goLeft(self):
		self["list"].pageUp()

	def moveUp(self):
		self["list"].up()

	def moveDown(self):
		self["list"].down()

	def pageUp(self):
		self["list"].self["list"].instance.pageUp

	def pageDown(self):
		self["list"].self["list"].instance.pageDown


class CategoryExclusions(Screen):
	if screenWidth == 1920:
		skin = """
	<screen name="IPToSATCategoryExclusions" position="center,center" size="1400,850" title="IPToSAT">
		<widget name="list" itemHeight="41" position="18,14" size="1364,690" font="Regular;27" scrollbarMode="showOnDemand" />
		<widget name="status" position="18,715" size="1364,65" font="Regular;24" />
		<widget source="key_red" render="Label" position="18,790" size="180,45" font="Regular;22" horizontalAlignment="center" backgroundColor="key_red" />
		<widget source="key_green" render="Label" position="210,790" size="180,45" font="Regular;22" horizontalAlignment="center" backgroundColor="key_green" />
		<widget source="key_blue" render="Label" position="402,790" size="180,45" font="Regular;22" horizontalAlignment="center" backgroundColor="key_blue" />
	</screen>"""
	else:
		skin = """
	<screen name="IPToSATCategoryExclusions" position="center,center" size="1000,620" title="IPToSAT">
		<widget name="list" itemHeight="30" position="12,10" size="976,495" font="Regular;20" scrollbarMode="showOnDemand" />
		<widget name="status" position="12,512" size="976,52" font="Regular;18" />
		<widget source="key_red" render="Label" position="12,570" size="130,36" font="Regular;18" horizontalAlignment="center" backgroundColor="key_red" />
		<widget source="key_green" render="Label" position="150,570" size="130,36" font="Regular;18" horizontalAlignment="center" backgroundColor="key_green" />
		<widget source="key_blue" render="Label" position="288,570" size="130,36" font="Regular;18" horizontalAlignment="center" backgroundColor="key_blue" />
	</screen>"""

	def __init__(self, session):
		Screen.__init__(self, session)
		self["list"] = MenuList([])
		self["status"] = Label(language.get(lang, "247"))
		self["key_red"] = StaticText(_("Close"))
		self["key_green"] = StaticText(language.get(lang, "251"))
		self["key_blue"] = StaticText(language.get(lang, "252"))
		self["actions"] = ActionMap(["IPToSATActions"], {
			"back": self.exit,
			"cancel": self.exit,
			"red": self.exit,
			"green": self.backup,
			"blue": self.restore,
			"ok": self.toggle,
			"up": self["list"].up,
			"down": self["list"].down,
			"left": self["list"].pageUp,
			"right": self["list"].pageDown,
		}, -2)
		self.provider = current_provider(config.plugins.IPToSAT)
		self.kind = config.plugins.IPToSAT.typecategories.value
		self.entry = None
		self.closed = False
		self.catalogActive = [True]
		self.catalogStarted = False
		self.onShown.append(self.loadCatalog)
		active = self.catalogActive
		self.onClose.append(lambda: active.__setitem__(0, False))

	def exit(self, *args):
		self.closed = True
		self.catalogActive[0] = False
		self.close()

	def updating(self):
		return categoriesUpdateInProgress()

	def loadCatalog(self):
		if self.catalogStarted:
			return
		self.catalogStarted = True
		self.setTitle(typeselectcategorie())
		if self.updating():
			self.session.openWithCallback(self.exit, MessageBox, language.get(lang, "250"), MessageBox.TYPE_INFO)
			return
		settings = config.plugins.IPToSAT
		active = self.catalogActive
		deferToThread(fetch_catalog, settings.domain.value, settings.serverport.value, settings.username.value, settings.password.value).addCallbacks(
			lambda catalog: self.catalogLoaded(catalog) if active[0] else None,
			lambda failure: self.catalogFailed(failure) if active[0] else None)

	def catalogLoaded(self, catalog):
		if self.closed:
			return
		try:
			if self.updating() or self.provider != current_provider(config.plugins.IPToSAT):
				raise ValueError(language.get(lang, "250"))
			current = read_selections().get(self.provider, {})
			excluded = current.get("excluded", [])
			save_provider(self.provider, catalog, excluded)
			self.entry = {"catalog": catalog, "excluded": excluded}
			self.refreshList()
		except (OSError, ValueError, TypeError) as error:
			self.showError(language.get(lang, "249") + "\n" + str(error))

	def catalogFailed(self, failure):
		if not self.closed:
			log("Category catalog download failed: " + failure.type.__name__)
			self.showError(language.get(lang, "248"))
		return None

	def showError(self, message):
		self["status"].setText(message)
		self.session.open(MessageBox, message, MessageBox.TYPE_ERROR)

	def refreshList(self):
		self.rows = sorted(entries(self.entry, self.kind), key=lambda row: (row[0], row[1].casefold()))
		excluded = set(self.entry["excluded"])
		self["list"].setList([("[x] " if name in excluded else "[ ] ") + ("[%s] " % kind.upper() if self.kind == "all" else "") + name for kind, name in self.rows])
		self["status"].setText(language.get(lang, "245"))

	def toggle(self):
		if self.entry is None or self.updating() or not self.rows:
			if self.updating():
				self.showError(language.get(lang, "250"))
			return
		index = self["list"].getSelectedIndex()
		if index < 0 or index >= len(self.rows):
			return
		name = self.rows[index][1]
		excluded = set(self.entry["excluded"])
		if name in excluded:
			excluded.remove(name)
		else:
			excluded.add(name)
		try:
			save_provider(self.provider, self.entry["catalog"], excluded)
			self.entry["excluded"] = sorted(excluded)
			self.refreshList()
			self["list"].moveToIndex(index)
		except (OSError, ValueError, TypeError) as error:
			self.showError(language.get(lang, "249") + "\n" + str(error))

	def backupPaths(self):
		paths = []
		for partition in harddiskmanager.getMountedPartitions():
			path = normpath(partition.mountpoint)
			if path != "/" and "net" not in path and "autofs" not in path and exists(path):
				paths.append(path)
		if not paths:
			raise OSError(language.get(lang, "253"))
		paths.sort(key=lambda path: (path != "/media/usb", path != "/media/hdd", path))
		return [join(path, "IPToSAT", MODEL, "CategoryBackups", self.provider + ".json") for path in paths]

	def backup(self):
		if self.entry is not None:
			self.session.openWithCallback(self.doBackup, MessageBox, language.get(lang, "254"), MessageBox.TYPE_YESNO, default=False)

	def doBackup(self, answer):
		if not answer or self.closed:
			return
		try:
			path = self.backupPaths()[0]
			makedirs(dirname(path), exist_ok=True)
			save_json(path, {"provider": self.provider, "excluded": self.entry["excluded"]})
			self.session.open(MessageBox, language.get(lang, "255") + "\n" + path, MessageBox.TYPE_INFO)
		except (OSError, ValueError, TypeError) as error:
			self.showError(language.get(lang, "249") + "\n" + str(error))

	def restore(self):
		if self.entry is not None:
			self.session.openWithCallback(self.doRestore, MessageBox, language.get(lang, "256"), MessageBox.TYPE_YESNO, default=False)

	def doRestore(self, answer):
		if not answer or self.closed:
			return
		if self.updating():
			self.showError(language.get(lang, "250"))
			return
		try:
			paths = self.backupPaths()
			path = next((path for path in paths if exists(path)), paths[0])
			backup = read_json(path, None)
			if not isinstance(backup, dict) or backup.get("provider") != self.provider or not isinstance(backup.get("excluded"), list) or not all(isinstance(name, str) for name in backup["excluded"]):
				raise ValueError(language.get(lang, "257"))
			save_provider(self.provider, self.entry["catalog"], backup["excluded"])
			self.entry["excluded"] = backup["excluded"]
			self.refreshList()
			self.session.open(MessageBox, language.get(lang, "258"), MessageBox.TYPE_INFO)
		except (OSError, ValueError, TypeError) as error:
			self.showError(language.get(lang, "249") + "\n" + str(error))


class InstallChannelsLists(Screen):
	skin = """
	<screen name="InstallChannelsListsIPToSAT" position="center,center" size="1400,706" title="IPToSAT - Install Channels Lists">
		<widget name="list" itemHeight="40" position="18,22" size="1364,515" font="Regular;25" scrollbarMode="showOnDemand"/>
		<widget source="xmlfiles" render="Label" conditional="xmlfiles" position="7,555" zPosition="12" size="165,55" backgroundColor="key_back" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text"/>
		<widget source="key_red" render="Label" objectTypes="key_red,StaticText" position="7,618" zPosition="2" size="165,52" backgroundColor="key_red" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
			<convert type="ConditionalShowHide"/>
		</widget>
		<widget source="key_green" render="Label" objectTypes="key_green,StaticText" position="183,618" zPosition="2" size="165,52" backgroundColor="key_green" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
			<convert type="ConditionalShowHide"/>
		</widget>
		<widget source="key_yellow" render="Label" objectTypes="key_yellow,StaticText" position="359,618" zPosition="2" size="165,52" backgroundColor="key_yellow" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
			<convert type="ConditionalShowHide"/>
		</widget>
		<widget source="key_blue" render="Label" objectTypes="key_blue,StaticText" position="535,618" zPosition="2" size="165,52" backgroundColor="key_blue" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" foregroundColor="key_text">
			<convert type="ConditionalShowHide"/>
		</widget>
		<widget name="status" position="712,540" size="684,170" font="Regular;20" horizontalAlignment="left" verticalAlignment="center" zPosition="3"/>
		<widget name="HelpWindow" position="0,0" size="0,0" alphaTest="blend" conditional="HelpWindow" transparent="1" zPosition="+1" />
	</screen>"""

	def __init__(self, session, *args):
		self.session = session
		Screen.__init__(self, session)
		self._listScreenClosed = False
		self._updatingLists = False
		self.onClose.append(self._markListScreenClosed)
		self.storage = False
		self.folderlistchannels = None
		self.zip_jungle = None
		self.zip_sorys_vuplusmania = None
		self.path = None
		self.backupdirectory = None
		self.backupChannelList = None
		self.tuxboxxml = 'https://github.com/OpenPLi/tuxbox-xml/archive/refs/heads/master.zip'  # TUXBOX FILES UPDATE REPOSITORY OPenPLi
		self.skinName = ["InstallChannelsListsIPToSAT"]
		self.setTitle(language.get(lang, "88"))
		self['list'] = MenuList([])
		self["key_red"] = StaticText("")
		self["key_green"] = StaticText("")
		self["key_yellow"] = StaticText("")
		self["xmlfiles"] = StaticText(language.get(lang, "216"))
		self["key_blue"] = StaticText(language.get(lang, "102"))
		self["status"] = Label()
		self["iptosatactions"] = ActionMap(["IPToSATActions"],
		{
			"back": self.close,
			"cancel": self.exit,
			"red": self.keyRed,
			"green": self.keyGreen,
			"ok": self.keyGreen,
			"yellow": self.getListsRepositories,
			"blue": self.getSourceUpdated,
			"menu": self.getinstallXMLUpdated,
			"left": self.goLeft,
			"right": self.goRight,
			"down": self.moveDown,
			"up": self.moveUp,
			"pageUp": self.pageUp,
			"pageDown": self.pageDown,
			"0": self.restoreBackupChannelsList,
			"1": self.restoreSettingsIPTOSAT
		}, -2)
		self["listprogressactions"] = ActionMap(["IPToSATActions"],
		{
			"left": self.goLeft,
			"right": self.goRight,
			"down": self.moveDown,
			"up": self.moveUp,
			"pageUp": self.pageUp,
			"pageDown": self.pageDown
		}, -2)
		self["listprogressactions"].setEnabled(False)
		self.listChannels = getChannelsLists()
		self.chekScenarioToInstall()

	def chekScenarioToInstall(self):
		for partition in harddiskmanager.getMountedPartitions():
			if exists("/media/usb/") and listdir("/media/usb"):
				self.path = "/media/usb/"
			elif exists("/media/hdd/") and listdir("/media/hdd"):
				self.path = "/media/hdd/"
			else:
				self.path = normpath(partition.mountpoint)
			if self.path != "/" and "net" not in self.path and "autofs" not in self.path:
				self.storage = True
				self.folderlistchannels = join(self.path, f"IPToSAT/{MODEL}/ChannelsLists")
				self.zip_jungle = join(self.folderlistchannels, "jungle.zip")
				self.zip_sorys_vuplusmania = join(self.folderlistchannels, "sorys_vuplusmania.zip")
				self.zip_tuxbox_xml = join(self.folderlistchannels, "tuxbox-xml-master.zip")
				backupfolder = ("BackupChannelsListNorhap" if BoxInfo.getItem("distro") == "norhap" else "BackupChannelsListSPA" if BoxInfo.getItem("distro") == "openspa" else "BackupChannelsList")
				self.backupdirectory = join(self.path, f"IPToSAT/{MODEL}/{backupfolder}")
				if not exists(str(self.folderlistchannels)):
					makedirs(self.folderlistchannels)
				workdirectory = self.folderlistchannels + '/*'
				for dirfiles in glob(workdirectory, recursive=True):
					if exists(str(dirfiles)):
						eConsoleAppContainer().execute('rm -rf ' + dirfiles)
				if exists(str(self.backupdirectory)):
					for fileschannelslist in [x for x in listdir(self.backupdirectory) if "alternatives." in x or x.startswith("whitelist") or "lamedb" in x or x.endswith(".radio") or x.endswith(".tv") or "blacklist" in x]:
						self.backupChannelList = join(self.backupdirectory, fileschannelslist)
		self.iniMenu()

	def iniMenu(self):
		if not exists(CHANNELS_LISTS_PATH):
			with open(CHANNELS_LISTS_PATH, 'w') as fw:
				fw.write("{" + "\n" + '	"channelslists": []' + "\n" + "}")
				if exists(CHANNELS_LISTS_PATH):
					self["key_yellow"].setText(language.get(lang, "92"))
					self["key_red"].setText(language.get(lang, "89"))
					self["status"].setText(language.get(lang, "184" if not self.backupChannelList else "226"))
		if self.listChannels:
			list = []
			for listtype in self.listChannels['channelslists']:
				try:
					list.append(str(listtype['listtype']))
				except KeyError:
					pass
			if len(list) > 0:
				self['list'].l.setList(list)
				self["status"].setText(language.get(lang, "92"))
				self["key_red"].setText(language.get(lang, "89"))
				self["key_green"].setText(language.get(lang, "90"))
				self["key_yellow"].setText(language.get(lang, "92"))
				self["status"].setText(language.get(lang, "2" if not self.backupChannelList else "226"))
			else:
				self["key_red"].setText(language.get(lang, "89"))
				self["key_yellow"].setText(language.get(lang, "92"))
				self["status"].setText(language.get(lang, "184" if not self.backupChannelList else "226"))

	def keyGreen(self):
		channelslists = self["list"].getCurrent()
		if channelslists and self.storage:
			if self.session.nav.getRecordings():
				self.session.open(MessageBox, language.get(lang, "208"), MessageBox.TYPE_INFO, simple=True)
				return
			else:
				self.session.openWithCallback(self.doInstallChannelsList, MessageBox, language.get(lang, "91") + " " + channelslists, MessageBox.TYPE_YESNO)

	def keyRed(self):
		self.close(True)

	def exit(self, ret=None):
		self.close(True)

	def doindexListsRepositories(self, answer):
		if not answer or self._updatingLists:
			return
		self._updatingLists = True
		self["iptosatactions"].setEnabled(False)
		self["listprogressactions"].setEnabled(True)
		self._setListProgress("236")
		deferToThread(self._indexListsRepositories).addCallbacks(self._listsIndexed, self._listsIndexFailed)

	def _markListScreenClosed(self):
		self._listScreenClosed = True

	def _setListProgress(self, step):
		if not getattr(self, "_listScreenClosed", True) and self._updatingLists:
			self["status"].setText(language.get(lang, step))

	def _indexListsRepositories(self):
		from zipfile import ZipFile

		def download(url):
			response = get(url, timeout=10)
			try:
				response.raise_for_status()
				return response.content
			finally:
				response.close()

		jungle = download('https://github.com/jungla-team/Canales-enigma2/archive/refs/heads/main.zip')
		reactor.callFromThread(self._setListProgress, "237")
		norhap = download('https://github.com/norhap/channelslists/archive/refs/heads/main.zip')
		reactor.callFromThread(self._setListProgress, "238")
		indexlistssources = {"channelslists": []}
		with TemporaryDirectory(prefix="iptosat-lists-", dir=self.folderlistchannels) as folder:
			with ZipFile(BytesIO(jungle)) as archive:
				archive.extractall(folder)
			indexdate = ""
			for file in glob(join(folder, '**', '*actualizacion*'), recursive=True):
				with open(file, 'r') as fr:
					for indexdate in fr:
						indexdate = indexdate.replace("[", "")
			for entry in glob(join(folder, '*', '*Jungle-*')):
				name = str([basename(entry), indexdate])[1:-1].replace('\'', '').replace(',', '   ')
				indexlistssources['channelslists'].append({'listtype': name})

			with ZipFile(BytesIO(norhap)) as archive:
				archive.extractall(folder)
			indexdatecomunitarias = ""
			for file in glob(join(folder, '*', '*Sorys-*', '*actualizacion*')):
				with open(file, 'r') as fr:
					if "comunitarias" not in file:
						for indexdate in fr:
							indexdate = indexdate.replace("[", "")
					else:
						for indexdatecomunitarias in fr:
							indexdatecomunitarias = indexdatecomunitarias.replace("[", "")
			for entry in glob(join(folder, '*', '*Sorys-*')):
				date = indexdatecomunitarias if "Comunitarias" in entry else indexdate
				name = str([basename(entry), date])[1:-1].replace('\'', '').replace(',', '   ')
				indexlistssources['channelslists'].append({'listtype': name})
			for file in glob(join(folder, '*', '*Vuplusmania-*', '*actualizacion*')):
				with open(file, 'r') as fr:
					for indexdate in fr:
						indexdate = indexdate.replace("[", "")
			for entry in glob(join(folder, '*', '*Vuplusmania-*')):
				name = str([basename(entry), indexdate])[1:-1].replace('\'', '').replace(',', '   ')
				indexlistssources['channelslists'].append({'listtype': name})

		reactor.callFromThread(self._setListProgress, "239")
		tempname = None
		try:
			with NamedTemporaryFile(mode='w', encoding='utf-8', dir=dirname(CHANNELS_LISTS_PATH), prefix='.iptosat-lists-', delete=False) as file:
				tempname = file.name
				dump(indexlistssources, file, indent=4)
			replace(tempname, CHANNELS_LISTS_PATH)
			tempname = None
		finally:
			if tempname is not None:
				unlink(tempname)
		return indexlistssources

	def _listsIndexed(self, lists):
		if getattr(self, "_listScreenClosed", True):
			return
		self._updatingLists = False
		self["listprogressactions"].setEnabled(False)
		self["iptosatactions"].setEnabled(True)
		self.listChannels = lists
		if not lists['channelslists']:
			self['list'].l.setList([])
			self["key_green"].setText("")
		self.iniMenu()

	def _listsIndexFailed(self, failure):
		print("[IPToSAT] Channel list update failed: %s" % failure.getErrorMessage())
		if not getattr(self, "_listScreenClosed", True):
			self._updatingLists = False
			self["listprogressactions"].setEnabled(False)
			self["iptosatactions"].setEnabled(True)
			self.iniMenu()
			self.session.open(MessageBox, language.get(lang, "240") + "\n" + failure.getErrorMessage(), MessageBox.TYPE_ERROR, timeout=10)

	def getinstallXMLUpdated(self):
		def restarGUI(answer):
			if answer:
				self.session.open(TryQuitMainloop, 3)

		def doinstallXMLRepositorie(answer):
			if answer:
				self.satList = []
				self.satellites = {}
				self.transponders = {}
				from zipfile import ZipFile
				try:
					tuxboxrepository = get(self.tuxboxxml, timeout=10)
					with open(str(self.zip_tuxbox_xml), "wb") as xml:
						xml.write(tuxboxrepository.content)
					if exists(str(self.zip_tuxbox_xml)):
						with ZipFile(self.zip_tuxbox_xml, 'r') as zipfile:
							zipfile.extractall(self.folderlistchannels)
					eConsoleAppContainer().execute('cp -a ' + self.folderlistchannels + '/tuxbox-xml-master/xml/*.xml ' + FILES_TUXBOX + '/')
					sleep(1)
					readsatellitesxml = eDVBDB.getInstance().readSatellites(self.satList, self.satellites, self.transponders)
					if readsatellitesxml:
						self.session.openWithCallback(restarGUI, MessageBox, language.get(lang, "222"), MessageBox.TYPE_YESNO)
				except Exception as err:
					print("ERROR: %s" % str(err))

		if self.storage:
			self.session.openWithCallback(doinstallXMLRepositorie, MessageBox, language.get(lang, "217"), MessageBox.TYPE_YESNO)

	def restoreBackupChannelsList(self):
		def dorestoreBackupChannelsList(answer):
			try:
				fileschannelslist = ""
				tuxboxfiles = ""
				backupfilestuxbox = ""
				if answer:
					self.session.open(MessageBox, language.get(lang, "227"), MessageBox.TYPE_INFO, simple=True)
					if self.backupChannelList:
						for enigma2files in [x for x in listdir(ENIGMA2_PATH) if "alternatives." in x or x.startswith("whitelist") or "lamedb" in x or ".radio" in x or ".tv" in x or "blacklist" in x]:
							fileschannelslist = join(ENIGMA2_PATH, enigma2files)
							if fileschannelslist:
								remove(fileschannelslist)
					for filestuxbox in [x for x in listdir(self.backupdirectory) if ".xml" in x]:
						backupfilestuxbox = filestuxbox
						if backupfilestuxbox:
							for filestuxboxlist in [x for x in listdir(FILES_TUXBOX) if ".xml" in x and "timezone.xml" not in x]:
								tuxboxfiles = join(FILES_TUXBOX, filestuxboxlist)
								if tuxboxfiles:
									remove(tuxboxfiles)
					eConsoleAppContainer().execute('sleep 5 && init 4 && sleep 2 ; cp -a ' + str(self.backupdirectory) + '/*.xml ' + FILES_TUXBOX + '/ ; cp -a ' + str(self.backupdirectory) + '/*.tv ' + ENIGMA2_PATH_LISTS + ' ; cp -a ' + str(self.backupdirectory) + '/*.radio ' + ENIGMA2_PATH_LISTS + ' ; cp -a ' + str(self.backupdirectory) + '/*whitelist* ' + ENIGMA2_PATH_LISTS + ' ; cp -a ' + str(self.backupdirectory) + '/*alternatives. ' + ENIGMA2_PATH_LISTS + ' ; cp -a ' + str(self.backupdirectory) + '/blacklist ' + ENIGMA2_PATH_LISTS + ' ; cp -a ' + str(self.backupdirectory) + '/lamedb ' + ENIGMA2_PATH_LISTS + ' ; init 3')
			except Exception as err:
				self.session.open(MessageBox, "ERROR: %s" % str(err), MessageBox.TYPE_ERROR, default=False, timeout=10)
		if self.storage and self.backupChannelList:
			self.session.openWithCallback(dorestoreBackupChannelsList, MessageBox, language.get(lang, "225"), MessageBox.TYPE_YESNO)

	def restoreSettingsIPTOSAT(self):
		def dorestoreSettingsIPTOSAT(answer):
			try:
				filesalliptosat = ""
				if answer:
					self.session.open(MessageBox, language.get(lang, "207"), MessageBox.TYPE_INFO, simple=True)
					if self.backupChannelList:
						for filesiptosat in [x for x in listdir(ENIGMA2_PATH) if x.startswith("iptosat")]:
							if not config.plugins.IPToSAT.enable.value:
								config.plugins.IPToSAT.enable.value = True
								config.plugins.IPToSAT.enable.save()
							filesalliptosat = join(ENIGMA2_PATH, filesiptosat)
							if filesalliptosat:
								remove(filesalliptosat)
					eConsoleAppContainer().execute('cp -a ' + str(self.backupdirectory) + '/*iptosat* '  + ENIGMA2_PATH_LISTS + ' ; /sbin/init 4 ; sleep 5 ; /sbin/init 3')
			except Exception as err:
				self.session.open(MessageBox, "ERROR: %s" % str(err), MessageBox.TYPE_ERROR, default=False, timeout=10)
		if self.storage and self.backupChannelList:
			self.session.openWithCallback(dorestoreSettingsIPTOSAT, MessageBox, language.get(lang, "235"), MessageBox.TYPE_YESNO)

	def getListsRepositories(self):
		if self.storage:
			self.session.openWithCallback(self.doindexListsRepositories, MessageBox, language.get(lang, "87"), MessageBox.TYPE_YESNO)

	def getSourceUpdated(self):
		if self.storage:
			if self.session.nav.getRecordings():
				self.session.open(MessageBox, language.get(lang, "208"), MessageBox.TYPE_INFO, simple=True)
				return
			else:
				self.session.openWithCallback(self.dogetSourceUpdated, MessageBox, language.get(lang, "101"), MessageBox.TYPE_YESNO)

	def dogetSourceUpdated(self, answer):
		try:
			urlnorhap = 'https://github.com/norhap/IPtoSAT/archive/refs/heads/main.zip'
			norhaprepository = get(urlnorhap, timeout=10)
			if answer:
				self.session.open(MessageBox, language.get(lang, "103"), MessageBox.TYPE_INFO, simple=True)
				with open(str(self.folderlistchannels) + "/" + "IPtoSAT-main.zip", "wb") as source:
					source.write(norhaprepository.content)
				checkfilesinstall = ' && cp -f ' + self.folderlistchannels + '/IPtoSAT-main/src/etc/enigma2/iptosatreferences ' + ENIGMA2_PATH + '/ && cp -f ' + self.folderlistchannels + '/IPtoSAT-main/src/IPtoSAT/* ' + SOURCE_PATH if not exists(FOLDER_EPGIMPORT + "iptosat.channels.xml") else ' && cp -f ' + self.folderlistchannels + '/IPtoSAT-main/src/etc/enigma2/iptosatreferences ' + ENIGMA2_PATH + '/ && cp -f ' + self.folderlistchannels + '/IPtoSAT-main/src/IPtoSAT/* ' + SOURCE_PATH + ' && cp -f ' + self.folderlistchannels + '/IPtoSAT-main/src/IPtoSAT/iptosat.channels.xml ' + FOLDER_EPGIMPORT + 'iptosat.channels.xml && cp -f ' + self.folderlistchannels + '/IPtoSAT-main/src/IPtoSAT/iptosat.sources.xml ' + FOLDER_EPGIMPORT + 'iptosat.sources.xml'
				eConsoleAppContainer().execute('cd ' + self.folderlistchannels + ' && unzip IPtoSAT-main.zip && rm -f ' + EPG_CONFIG + " " + EPG_SOURCES_XML + " " + EPG_CHANNELS_XML + " " + SOURCE_PATH + "keymap.xml" + " " + SOURCE_PATH + "icon.png" + " " + LANGUAGE_PATH + " " + VERSION_PATH + f'{checkfilesinstall}' + ' && /sbin/init 4 && sleep 5 && /sbin/init 3 && sleep 35 && rm -rf ' + self.folderlistchannels + "/* " + SOURCE_PATH + '*.py')
		except Exception as err:
			self.session.open(MessageBox, "ERROR: %s" % str(err), MessageBox.TYPE_ERROR, default=False, timeout=10)

	def doInstallChannelsList(self, answer):
		from zipfile import ZipFile
		channelslists = self["list"].getCurrent()
		if answer:
			dirpath = ""
			try:
				urljungle = 'https://github.com/jungla-team/Canales-enigma2/archive/refs/heads/main.zip'
				urlnorhap = 'https://github.com/norhap/channelslists/archive/refs/heads/main.zip'
				junglerepository = get(urljungle, timeout=10)
				norhaprepository = get(urlnorhap, timeout=10)
				tuxboxrepository = get(self.tuxboxxml, timeout=10)
				with open(str(self.zip_tuxbox_xml), "wb") as xml:
					xml.write(tuxboxrepository.content)
				if exists(str(self.zip_tuxbox_xml)):
					with ZipFile(self.zip_tuxbox_xml, 'r') as zipfile:
						zipfile.extractall(self.folderlistchannels)
				with open(CHANNELS_LISTS_PATH, 'w') as fw:
					fw.write("{" + "\n" + '	"channelslists": []' + "\n" + "}")
				if "Jungle-" in channelslists:
					dirpath = self.folderlistchannels + '/**/' + channelslists.split()[0] + '/etc/enigma2'
					with open(str(self.zip_jungle), "wb") as jungle:
						jungle.write(junglerepository.content)
					with ZipFile(self.zip_jungle, 'r') as zipfile:
						zipfile.extractall(self.folderlistchannels)
				if "Sorys-" in channelslists or "Vuplusmania-" in channelslists:
					dirpath = self.folderlistchannels + '/**/' + channelslists.split()[0]
					with open(str(self.zip_sorys_vuplusmania), "wb") as norhap:
						norhap.write(norhaprepository.content)
					with ZipFile(self.zip_sorys_vuplusmania, 'r') as zipfile:
						zipfile.extractall(self.folderlistchannels)
				for dirnewlist in glob(dirpath, recursive=True):
					for files in [x for x in listdir(dirnewlist) if x.endswith(".tv")]:
						newfiles = join(dirnewlist, files)
						if exists(str(newfiles)):
							self.session.open(MessageBox, language.get(lang, "77") + "   " + str(channelslists), MessageBox.TYPE_INFO, simple=True)
							for installedlist in [x for x in listdir(ENIGMA2_PATH) if "alternatives." in x or x.startswith("whitelist") or "lamedb" in x or "satellites.xml" in x or "atsc.xml" in x or "terrestrial.xml" in x or ".radio" in x or ".tv" in x or "blacklist" in x]:
								installedfiles = join(ENIGMA2_PATH, installedlist)
								if installedfiles:
									remove(installedfiles)
							if exists(self.folderlistchannels + '/tuxbox-xml-master'):
								eConsoleAppContainer().execute('sleep 2 ; init 4 ; sleep 2 ; mv -f ' + dirnewlist + '/*.xml' + " " + FILES_TUXBOX + '/ ; cp -f ' + dirnewlist + '/*' + " " + ENIGMA2_PATH_LISTS + ' ; cp -f ' + self.folderlistchannels + '/tuxbox-xml-master/xml/*.xml ' + FILES_TUXBOX + '/ ; rm -f ' + ENIGMA2_PATH_LISTS + 'actualizacion ; init 3')
							else:
								eConsoleAppContainer().execute('sleep 2 ; init 4 ; sleep 2 ; mv -f ' + dirnewlist + '/*.xml' + " " + FILES_TUXBOX + '/ ; cp -f ' + dirnewlist + '/*' + " " + ENIGMA2_PATH_LISTS + ' ; rm -f ' + ENIGMA2_PATH_LISTS + 'actualizacion ; init 3')
						else:
							return self.session.open(MessageBox, language.get(lang, "228") + "   " + str(channelslists) + "\n" + language.get(lang, "221"), MessageBox.TYPE_ERROR, simple=True)
				workdirectory = self.folderlistchannels + '/*'
				for dirfiles in glob(workdirectory, recursive=True):
					if exists(str(dirfiles)):
						eConsoleAppContainer().execute('sleep 15 && rm -rf ' + dirfiles)
			except Exception as err:
				self.session.open(MessageBox, "ERROR: %s" % str(err), MessageBox.TYPE_ERROR, default=False, timeout=10)

	def goRight(self):
		self["list"].pageDown()

	def goLeft(self):
		self["list"].pageUp()

	def moveUp(self):
		self["list"].up()

	def moveDown(self):
		self["list"].down()

	def pageUp(self):
		self["list"].pageUp()

	def pageDown(self):
		self["list"].pageDown()


def killActivePlayer():  # kill player IPToSAT to restart Enigma2.
	exteplayer3 = str(ProcessList().named("exteplayer3")).strip("[]")
	gstplayer = str(ProcessList().named("gstplayer")).strip("[]")
	Console().ePopen(f'kill -9 {exteplayer3}') if exteplayer3 else Console().ePopen(f'kill -9 {gstplayer}') if gstplayer else ""


def startMainMenu(menuid, **kwargs):
	if menuid != "mainmenu":
		return []
	return [("IPToSAT", iptosatSetup, "iptosat_menu", 1)]


class TDTChannelsUpdate:
	def __init__(self):
		self.enabled = config.plugins.IPToSAT.tdtchannels.value
		self.pending = None
		self.downloading = False
		self.scanning = False
		self.occupied = None
		self.notify = False
		self.retry_epg = False
		self.timer = eTimer()
		self.timer.callback.append(self.run)
		self.timer.startLongTimer(15)

	def setEnabled(self, enabled):
		self.enabled = enabled
		self.notify = enabled
		if not enabled:
			self.pending = None
			self.occupied = None
			self.retry_epg = False
		self.timer.startLongTimer(0)

	def epgState(self):
		if not isPluginInstalled("EPGImport"):
			return False, False
		from Plugins.Extensions.EPGImport import plugin as epg_plugin
		importer = getattr(epg_plugin, "epgimport", None)
		if importer is None or not hasattr(importer, "isImportRunning"):
			raise RuntimeError("Cannot check EPGImport activity")
		return True, importer.isImportRunning()

	def invalidateChannels(self):
		if isPluginInstalled("EPGImport"):
			from Plugins.Extensions.EPGImport import EPGConfig
			EPGConfig.channelCache.pop(join(FOLDER_EPGIMPORT, tdtchannels.CHANNELS), None)
			EPGConfig.channelCache.pop(tdtchannels.CHANNELS, None)

	def run(self):
		if self.downloading or self.scanning:
			return
		try:
			if (not self.enabled and not any(exists(path) for path in (
					join(ENIGMA2_PATH, tdtchannels.BOUQUET),
					join(FOLDER_EPGIMPORT, tdtchannels.CHANNELS),
					join(FOLDER_EPGIMPORT, tdtchannels.SOURCES),
					join(FOLDER_EPGIMPORT, tdtchannels.EPG_DATA)))
					and not fileContains(BOUQUETS_TV, tdtchannels.BOUQUET)):
				return
			epg_available, epg_busy = self.epgState()
			if categoriesUpdateInProgress() or epg_busy:
				self.occupied = None
				self.timer.startLongTimer(30)
				return
			if not self.enabled:
				if tdtchannels.uninstall(ENIGMA2_PATH, FOLDER_EPGIMPORT):
					self.invalidateChannels()
					eDVBDB.getInstance().reloadBouquets()
				return
			if self.pending is not None:
				if self.occupied is None:
					self.scanning = True
					deferToThread(tdtchannels.occupied_keys, ENIGMA2_PATH, FOLDER_EPGIMPORT).addCallbacks(
						self.referencesScanned, self.referencesFailed)
					return
				entries, epg_data, epg_error = self.pending
				epg_ready = tdtchannels.install(entries, ENIGMA2_PATH, FOLDER_EPGIMPORT, epg_available, epg_data,
					occupied=self.occupied)
				self.pending = None
				self.occupied = None
				self.invalidateChannels()
				eDVBDB.getInstance().reloadBouquets()
				log("TDTChannels bouquet updated")
				if self.notify:
					if not epg_available or epg_ready:
						Toast.instance.showToast(language.get(lang, "261" if epg_available else "262"), Toast.TYPE_INFO, 15)
						self.notify = False
				self.retry_epg = bool(epg_error or (epg_available and not epg_ready))
				if self.retry_epg:
					self.failed(language.get(lang, "264") + " " + (epg_error or ""))
				else:
					self.timer.startLongTimer(86400)
				return
			bouquet = join(ENIGMA2_PATH, tdtchannels.BOUQUET)
			source = join(FOLDER_EPGIMPORT, tdtchannels.SOURCES)
			channels = join(FOLDER_EPGIMPORT, tdtchannels.CHANNELS)
			epg_data = join(FOLDER_EPGIMPORT, tdtchannels.EPG_DATA)
			if (not self.notify and not self.retry_epg and exists(bouquet) and time() - getmtime(bouquet) < 86400
					and (not epg_available or (exists(source) and exists(channels) and exists(epg_data)
						and time() - getmtime(epg_data) < 86400))):
				remaining = 86400 - (time() - getmtime(bouquet))
				if epg_available:
					remaining = min(remaining, 86400 - (time() - getmtime(epg_data)))
				self.timer.startLongTimer(max(60, min(86400, int(remaining))))
				return
			self.downloading = True
			deferToThread(self.download, epg_available).addCallbacks(self.downloaded, self.downloadFailed)
		except (OSError, ValueError, ImportError, RuntimeError) as error:
			self.scanning = False
			self.occupied = None
			self.failed(str(error))

	def referencesScanned(self, result):
		self.scanning = False
		if self.enabled and self.pending is not None:
			self.occupied = result
		self.timer.startLongTimer(0)

	def referencesFailed(self, failure):
		self.scanning = False
		self.occupied = None
		if self.enabled:
			self.failed(failure.getErrorMessage())
		else:
			self.timer.startLongTimer(0)
		return None

	def download(self, epg_available):
		entries = tdtchannels.parse_playlist(tdtchannels.download_playlist())
		if epg_available:
			try:
				return entries, tdtchannels.download_epg(), None
			except (OSError, ValueError, EOFError, tdtchannels.ElementTree.ParseError) as error:
				return entries, None, str(error)
		return entries, None, None

	def downloaded(self, result):
		self.downloading = False
		if self.enabled:
			self.pending = result
		self.timer.startLongTimer(0)

	def downloadFailed(self, failure):
		self.downloading = False
		if self.enabled:
			self.failed(failure.getErrorMessage())
		else:
			self.timer.startLongTimer(0)
		return None

	def failed(self, error):
		log("TDTChannels update failed: " + error)
		Toast.instance.showToast(language.get(lang, "263") + "\n" + error, Toast.TYPE_ERROR, 15)
		self.timer.startLongTimer(900)


class AtresmediaUpdate:
	def __init__(self):
		self.enabled = config.plugins.IPToSAT.atresmedia.value
		self.pending = None
		self.downloading = False
		self.notify = False
		self.timer = eTimer()
		self.timer.callback.append(self.run)
		self.timer.startLongTimer(15)

	def setEnabled(self, enabled):
		self.enabled = enabled
		self.notify = enabled
		if not enabled:
			self.pending = None
		self.timer.startLongTimer(0)

	def prepareEPG(self):
		if not isPluginInstalled("EPGImport"):
			return True
		from Plugins.Extensions.EPGImport import plugin as epg_plugin, EPGConfig
		importer = getattr(epg_plugin, "epgimport", None)
		if importer is None or not hasattr(importer, "isImportRunning"):
			raise RuntimeError("Cannot check EPGImport activity")
		if importer.isImportRunning():
			return False
		if atresmedia.ensure_epg(FOLDER_EPGIMPORT):
			EPGConfig.channelCache.pop(join(FOLDER_EPGIMPORT, "iptosat.channels.xml"), None)
			EPGConfig.channelCache.pop("iptosat.channels.xml", None)
			log("Atresmedia EPGShare source and channel map prepared")
		return True

	def run(self):
		if self.downloading:
			return
		try:
			if categoriesUpdateInProgress():
				self.timer.startLongTimer(30)
				return
			if not self.enabled:
				if atresmedia.uninstall(ENIGMA2_PATH):
					eDVBDB.getInstance().reloadBouquets()
					log("Atresmedia bouquet removed")
				return
			if not self.prepareEPG():
				self.timer.startLongTimer(30)
				return
			if self.pending is not None:
				entries = self.pending
				self.pending = None
				expires = atresmedia.install(entries, ENIGMA2_PATH)
				eDVBDB.getInstance().reloadBouquets()
				log("Atresmedia official bouquet updated")
				if self.notify:
					Toast.instance.showToast(language.get(lang, "267"), Toast.TYPE_INFO, 15)
					self.notify = False
				self.timer.startLongTimer(max(1, min(atresmedia.REFRESH_INTERVAL,
					int(expires - time() - atresmedia.EXPIRY_MARGIN))))
				return
			self.downloading = True
			deferToThread(atresmedia.download_channels).addCallbacks(self.downloaded, self.downloadFailed)
		except (OSError, ValueError, ImportError, RuntimeError) as error:
			self.downloading = False
			self.failed(str(error))

	def downloaded(self, result):
		self.downloading = False
		if self.enabled:
			self.pending = result
		self.timer.startLongTimer(0)

	def downloadFailed(self, failure):
		self.downloading = False
		if self.enabled:
			self.failed(failure.getErrorMessage())
		else:
			self.timer.startLongTimer(0)
		return None

	def failed(self, error):
		log("Atresmedia update failed: " + error)
		Toast.instance.showToast(language.get(lang, "268") + "\n" + error, Toast.TYPE_ERROR, 15)
		self.timer.startLongTimer(900)


def autostart(reason, session=None, **kwargs):
	global timerupdatecategories, tdtchannels_timer, atresmedia_timer
	if reason == 0:
		if timerupdatecategories is None:
			timerupdatecategories = TimerUpdateCategories(session)
		if tdtchannels_timer is None:
			tdtchannels_timer = TDTChannelsUpdate()
		if atresmedia_timer is None:
			atresmedia_timer = AtresmediaUpdate()
		if config.plugins.IPToSAT.enable.value:
			killActivePlayer()
			if fileExists('/usr/bin/{}'.format(config.plugins.IPToSAT.player.value)):
				IPToSAT(session)
			else:
				log("Cannot start IPToSAT, {} not found".format(config.plugins.IPToSAT.player.value))


def iptosatSetup(session, **kwargs):
	session.open(IPToSATSetup)


def wakeupForTimerUpdateCategories():
	"""Start updating categories bouquets from Deep Standby Mode"""
	if (timerupdatecategories is not None and config.plugins.IPToSAT.autotimerbouquets.value
			and config.plugins.IPToSAT.timebouquetsdeepstandby.value):
		return timerupdatecategories.nextDownloadTime()
	return -1


def Plugins(**kwargs):
	Descriptors = []
	Descriptors.append(PluginDescriptor(where=[PluginDescriptor.WHERE_SESSIONSTART], fnc=autostart, wakeupfnc=wakeupForTimerUpdateCategories))
	Descriptors.append(PluginDescriptor(name="IPToSAT", description=language.get(lang, "Synchronize and view satellite channels through IPTV. Setup" + " " + "{}".format(VERSION) + " " + "by norhap"), icon="icon.png", where=PluginDescriptor.WHERE_PLUGINMENU, fnc=iptosatSetup))
	if config.plugins.IPToSAT.mainmenu.value:
		Descriptors.append(PluginDescriptor(where=[PluginDescriptor.WHERE_MENU], fnc=startMainMenu))
	return Descriptors
