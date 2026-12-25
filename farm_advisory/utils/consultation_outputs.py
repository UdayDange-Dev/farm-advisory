# Copyright (c) 2026, Uday Dange and contributors
# For license information, please see license.txt

"""Crop Consultancy v5 outputs: spray precautions, test findings, the farmer's Spray Schedules
and the photo sheet (v5 ``precLines`` and ``printPhotos``). Prints, WhatsApp and reports all read
these, so they always agree. Sprays themselves are planned in the Spray Schedule module."""

import base64

import frappe
from frappe.utils import cint, flt

from farm_advisory.utils import test_ranges
from farm_advisory.utils.i18n import tr
from farm_advisory.utils.numbers import fmt

# v5 PREC, in v5 order: (field, English, मराठी). Defaults (first four ticked) live in the DocType.
PRECAUTIONS = (
	("prec_ph", "Adjust spray-water pH to about 6.0 before adding products.",
	 "मिश्रणापूर्वी फवारणीच्या पाण्याचा pH सुमारे ६.० करा."),
	("prec_seq", "Follow the correct mixing sequence (as on the label; e.g. WALES: wettable powder/granules → agitate → liquids/SC → EC → surfactant last).",
	 "योग्य मिश्रण क्रम पाळा (लेबलनुसार; उदा. WALES: वेटेबल पावडर/ग्रॅन्युल → ढवळा → द्रव/SC → EC → स्प्रेडर शेवटी)."),
	("prec_water", "Use clean water (free from mud and suspended matter).",
	 "स्वच्छ पाणी वापरा (गढूळ पाणी नको)."),
	("prec_qty", "Mix only the required quantity and spray the same day, to avoid hydrolysis.",
	 "फक्त आवश्यक तेवढेच मिश्रण करा व त्याच दिवशी फवारा, जेणेकरून हायड्रोलिसिस टळेल."),
	("prec_ppe", "Wear protective clothing, gloves and a mask.",
	 "संरक्षक कपडे, हातमोजे व मास्क वापरा."),
	("prec_phi", "Observe the label pre-harvest interval.",
	 "लेबलनुसार काढणीपूर्व कालावधी पाळा."),
	("prec_wind", "Do not spray in strong wind, rain or hot sun.",
	 "जोराचा वारा, पाऊस किंवा कडक उन्हात फवारू नका."),
)  # fmt: skip
TIMING = {"Morning": "सकाळी", "Evening": "संध्याकाळी", "Mid-day": "दुपारी"}
PHOTO_TAGS = {
	"Whole plant": "संपूर्ण झाड", "Leaf": "पान", "Fruit": "फळ", "Stem": "खोड", "Root zone": "मूळ क्षेत्र",
	"Pest close-up": "किडीचा फोटो", "Soil": "माती", "Irrigation equipment": "सिंचन साहित्य",
	"Other": "इतर",
}  # fmt: skip
TONE_MARK = {"ok": "✓", "warn": "!", "bad": "‼"}
MAX_PRINT_PHOTOS = 24
FOOTER = ("A Smart Way of Farming", "स्मार्ट शेतीचा मार्ग")


def opt(value, mapping, lang):
	return tr(value, mapping.get(value), lang) if value else ""


def precautions(doc, lang):
	"""The ticked precautions, in v5 order."""
	return [tr(en, mr, lang) for field, en, mr in PRECAUTIONS if cint(doc.get(field))]


def test_findings(doc, lang, only_flagged=False):
	"""Entered soil / water values with their v5 rating; ``only_flagged`` keeps watch / action."""
	out = []
	for x in test_ranges.flags(doc):
		if only_flagged and x["tone"] == "ok":
			continue
		ref = x["ref"]
		out.append(
			{
				"group": tr(*x["glabel"], lang),
				"label": tr(*ref["l"], lang),
				"value": fmt(x["value"], 3),
				"unit": ref["u"],
				"result": tr(x["en"], x["mr"], lang),
				"normal": tr(*ref["r"], lang),
				"tone": x["tone"],
			}
		)
	return out


def _crop_label(crop, lang):
	if not crop:
		return ""
	return tr(crop, frappe.db.get_value("Farm Crop", crop, "crop_name_mr"), lang)


def spray_schedules(customer, consultation=None, user_list=True, limit=50):
	"""The farmer's Spray Schedules, newest first, with their spray dates.

	``user_list`` reads through ``frappe.get_list`` (the user's permissions); prints of a visit use
	``consultation`` to show only the schedules made from it.
	"""
	from frappe.utils import getdate, today

	if not customer:
		return []
	filters = {"customer": customer}
	if consultation:
		filters["crop_consultation"] = consultation
	get = frappe.get_list if user_list else frappe.get_all
	rows = get(
		"Spray Schedule",
		filters=filters,
		fields=[
			"name",
			"posting_date",
			"crop",
			"variety",
			"area",
			"area_unit",
			"crop_consultation",
			"grand_total",
		],
		order_by="posting_date desc, creation desc",
		limit_page_length=limit,
	)
	if not rows:
		return []
	dates = {}
	for sp in frappe.get_all(
		"Spray Schedule Spray",
		filters={"parenttype": "Spray Schedule", "parent": ["in", [r.name for r in rows]]},
		fields=["parent", "spray_date"],
		order_by="spray_no",
	):
		if sp.spray_date:
			dates.setdefault(sp.parent, []).append(getdate(sp.spray_date))
	now = getdate(today())
	for r in rows:
		ds = sorted(dates.get(r.name, []))
		r.sprays = len(ds)
		r.next_spray = next((x for x in ds if x >= now), None)
		r.last_spray = ds[-1] if ds else None
	return rows


def linked_spray_rows(doc, lang):
	"""Spray Schedules made from this visit, for its print and WhatsApp text."""
	from farm_advisory.utils.report import dmy

	return [
		{
			"name": r.name,
			"date": dmy(r.posting_date),
			"crop": _crop_label(r.crop, lang),
			"sprays": r.sprays,
			"next": dmy(r.next_spray),
		}
		for r in spray_schedules(doc.customer, consultation=doc.name, user_list=False)
	]


def _attached_file(doc, url):
	"""The File record of ``url`` attached to this consultation (never another record's file)."""
	if not url:
		return None
	name = frappe.db.get_value(
		"File",
		{"file_url": url, "attached_to_doctype": doc.doctype, "attached_to_name": doc.name},
		"name",
	)
	return frappe.get_doc("File", name) if name else None


def photo_sheet(doc, lang):
	"""Photos ticked "include in print", embedded as data URIs (private files need no login in PDF)."""
	from farm_advisory.utils.report import dmy

	out = []
	for p in doc.get("photos") or []:
		if (p.media_type or "Photo") != "Photo" or not cint(p.include_in_print) or not p.image:
			continue
		if len(out) >= MAX_PRINT_PHOTOS:
			break
		f = _attached_file(doc, p.image)
		if not f:
			continue
		try:
			content = f.get_content()
		except Exception:
			continue  # missing on disk: leave it out rather than fail the print
		if isinstance(content, str):
			content = content.encode()
		ext = (f.file_name or p.image).rsplit(".", 1)[-1].lower()
		mime = {"png": "image/png", "webp": "image/webp", "gif": "image/gif"}.get(ext, "image/jpeg")
		case = cint(p.case_no)
		out.append(
			{
				"src": f"data:{mime};base64,{base64.b64encode(content).decode()}",
				"tag": opt(p.plant_part, PHOTO_TAGS, lang) or tr("Photo", "फोटो", lang),
				"case": case,
				"caption": p.caption or "",
				"when": dmy(p.captured_on) if p.captured_on else "",
			}
		)
	return out
