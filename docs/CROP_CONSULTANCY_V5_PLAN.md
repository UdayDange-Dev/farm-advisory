# Crop Consultancy v5: inspection, gap analysis and implementation plan

Reference: `Agrismart_Crop_Consultancy_v5_Final.html` (client prototype, browser-only, localStorage + IndexedDB).
Target: `farm_advisory` app, module **Agrismart Crop Consultancy**, DocType **Crop Consultation**.
Status: **Phase 5 done 2026-12-24** (branch `feature/crop-consultancy-v5`, uncommitted). Awaiting approval for Phase 6.

## 1. Where the app lives

| Item | Value |
|---|---|
| Bench | `~/basal-dose-bench` (WSL), port 8002, redis 11002/13002 |
| Dev site | `basal-dose.local`: frappe 16.53.0, erpnext 16.52.1, `allow_tests` on |
| App | `apps/farm_advisory`, branch `uday/basal-dose-calculation-fix` @ `a55d549` (same as origin), clean tree |
| Data on the site | 0 Crop Consultation, 1 Spray Schedule, 6 Basal Dose Recommendation, 1 Customer |
| Other copies | `~/farm-advisory-bench` has an older `farm_advisory` (e2629b9) that is **not installed** on its site. I'll leave it alone. |
| Production | `farm_advisory` is not in the production app list (asfsl.sanvidhierp.in). Nothing here touches production. |

The bench is not running right now. It does not share ports or databases with the POS, drip or vsgil benches.

## 2. What exists today (commit a55d549)

**Crop Consultation** (naming `CCV-.YYYY.-`, not submittable) has 6 tabs:
Visit & Farmer · Farm & Crops · Water & Assets · Diagnosis · Satellite (Satyukt) · Advisory & Prescription.

It has 10 child tables: Block, Landholder, Water Source, Pump, Infrastructure, Problem, Photo, NDVI, Prescription, Follow Up.

The supporting code:

- `utils/consultation_calc.py` (800 lines) runs on the server for both `validate()` and the live form preview. It computes plant counts through `utils/measure.py` (exact acre = 4046.8564224 m²), plant age, area checks, the diagnosis knowledge base (causes and actions per problem type), the NDVI trend, the weather spray decision, the irrigation calculator and follow-up dates.
- `crop_consultation.js`:
  - Every figure comes from `api.preview_crop_consultation`.
  - GPS capture and the Satyukt JSON import are buttons on the form.
  - Labels switch to Marathi through the `report_language` field.
  - Print, PDF and WhatsApp share are buttons on the form.
- Outputs:
  - Print format "Crop Consultation Report" (Jinja `templates/print/crop_consultation.html`, EN / MR / both).
  - WhatsApp text (`utils/share.py`).
  - Report "Crop Consultation Register".
  - 4 number cards: total, this month, awaiting approval, high severity.
  - Workspace section "Crop Consultancy".
- Roles: Farm Advisory Manager (rwcd) and Farm Advisor (rwc). Approval is a Select `status` plus a free-text `agronomist`. Anyone who can write can set "Agronomist Approved".
- Tests: `tests/test_crop_consultation.py` has 17 tests (engine + integration), within an app-wide suite of about 90 tests.

The same app also has Spray Schedule (tank and pack calculator), Basal Dose Recommendation, the masters (Farm Crop/Variety, Spray Product, Spray Equipment, Farm Fertilizer, the location masters) and Farm Advisory Settings.

## 3. Gap analysis: v5 reference vs current

Legend: ✅ already done · 🟡 partly done or different · ❌ missing · ➖ in the app but not in v5 (kept)

### 3.1 Dashboard
| v5 | Current | Gap |
|---|---|---|
| KPIs: saved visits, crop blocks, diagnosis cases, sprays planned | Number cards: total, this month, awaiting approval, high severity | 🟡 Add "Crop blocks", "Diagnosis cases" and "Sprays planned" cards |
| Workflow banner OBSERVE → TEST → PRESCRIBE → SPRAY → FOLLOW-UP, quick actions, ICAR disclaimer | Generic workspace | ❌ Workspace header block with the flow, the "New farm visit" shortcut and the disclaimer |
| "Load demo data" | Not present | ❌ Dev and training only, never on a production site (a guarded server method) |

### 3.2 Farmer profile and GPS
| v5 | Current | Gap |
|---|---|---|
| First/middle/last, mobile, WhatsApp, email, state, district, taluka, village, PIN, consultant, visit date, address | All present. Customer is the farmer master. Location masters are bilingual | ✅ |
| GPS: lat/lng/accuracy/time + Google Maps link | Present | ✅ |
| Farm ID shown everywhere | Document name `CCV-YYYY-#####` | ✅ The name serves as the Farm ID |

### 3.3 Farm & crops
| v5 | Current | Gap |
|---|---|---|
| Farm area total = irrigated + non-irrigated, family area | Present, with a unit select and 7/12 and 8A areas | ✅ |
| Crop block: crop, variety, row × plant spacing, Feet/Meter, area, stage, bahar, irrigation method | Present | ✅ |
| **Plants per acre** shown | Only the plant count | ❌ Add a read-only `plants_per_acre` field |
| Total plants = plants/acre × acres | `area ÷ (row × plant)` rounded once (exact) | 🟡 **Rounding differs**, see decision D3 |
| Plant age: from planting date **or entered directly** (value + Years/Months/Days) | Planting date only | ❌ Add `age_mode`, `age_value` and `age_unit` |
| Landholders: name, relation, survey no., area, mobile; total vs family area check | Present | ✅ |
| Land documents: farm map, 7/12, 8A, soil and water test reports, other | Present (Attach) | 🟡 *Correction after P0:* v16 uploads are private by default, but the uploader can tick "public". Enforce private on save (P2) |

### 3.4 Water & assets
| v5 | Current | Gap |
|---|---|---|
| Water sources (9 types) | Present, plus capacity and area served | ✅ |
| Pumps: HP, source, **discharge + unit LPS/LPM/LPH**, head, brand, year, solar, status | Discharge in LPM only | 🟡 Add `discharge` and `discharge_unit`. Keep `discharge_lpm` as a derived value |
| Drip: area, company, type, LPH, PC, pressure, fertigation, automation | Present | ✅ |
| **Filters: multi-select chips** (sand/screen/disc/hydrocyclone) | `filtration` free-text Data | 🟡 Four Check fields. Migrate the old text by patch |
| Infrastructure: 15 item types, brand, qty, condition, year, remarks | Present (the lists differ slightly) | 🟡 Align the option lists with v5 and keep the extra values |

### 3.5 Soil & water tests (largest gap)
| v5 | Current | Gap |
|---|---|---|
| Report details: lab, sample ID, sample date, soil depth | None | ❌ |
| **Soil lab test, 13 parameters** (pH, EC, OC, N, P, K, S, Zn, Fe, Mn, Cu, B, CaCO₃) rated against ICAR bands | Only satellite *estimates* (Low/Med/High selects) and a soil pH | ❌ New numeric lab fields. The satellite estimates stay separate |
| **Irrigation water test, 10 parameters** (pH, EC, TDS, SAR, RSC, HCO₃, Cl, B, hardness, Fe) rated against ICAR-CSSRI / FAO / drip bands | pH, EC, TDS, HCO₃, Cl, Na (no rating) | 🟡 Reuse the 5 matching fields. Add SAR, RSC, B, hardness and Fe. Keep Na |
| Third column: status chip + normal range + reference | None | ❌ A server-side rating engine (pure module), shown live in the form and in print |
| Interpretation: counts (normal / watch / action), flagged list, 7 rule-based advice lines | 2 water alerts + soil-estimate advice | ❌ Port `testAdvice()` |
| Test findings fed into the prescription and WhatsApp | None | ❌ |

### 3.6 Diagnosis & photos
| v5 | Current | Gap |
|---|---|---|
| Cases: type, stage, part, severity, %, since, date, symptoms + 🎤 voice | Present (plus block no.) | 🟡 Voice input: browser speech-to-text button on the symptoms field (optional, Chrome only) |
| Observation checklist, recent history | Present (history), checklist in the KB | ✅ Show the checklist as a help panel |
| **Photos and video**: live camera (photo + video up to 2 min, flip camera), phone camera, gallery, tag per item, download, delete | Photo table (Attach Image + part + caption), no video | 🟡 Extend the Photo table: `media_type`, `video`, `tag`, `case_no` (links the evidence to a diagnosis case), `include_in_print`, `captured_on`. Add a live-camera dialog that uploads to **private** Frappe Files (no IndexedDB) |
| **Photo print sheet** (2-up, ticked photos only) | None | ❌ New print format "Crop Consultation Photo Sheet" |
| Diagnosis evidence | Photos not linked to cases | ❌ `case_no` on media + an evidence count per case. Approval requires evidence (see D5) |

### 3.7 Prescription, approval and follow-up
| v5 | Current | Gap |
|---|---|---|
| Status Draft → Agronomist approved → Issued to farmer; approving agronomist; next visit | Select + free text; anyone can approve | 🟡 **Real approval**: new role **Farm Agronomist**, server methods Approve / Issue / Revert to Draft, and `approved_by` (User), `approved_on`, `issued_by` and `issued_on`. The prescription locks once approved. The approver is recorded in the timeline |
| Test findings card | None | ❌ (from 3.5) |
| **Spray precautions**: 7 checkboxes (4 on by default), printed and sent with the prescription | None | ❌ Seven Check fields with the same defaults. Bilingual text in code |
| Products: category, product (suggestion list), dose, unit, per, method, **timing Morning/Evening/Mid-day**, remarks | Present. Timing is free text | 🟡 Timing becomes a Select (patch maps the old values). Suggest products from Spray Product / Farm Fertilizer |
| Follow-up plan days 3/7/15/30 + log | Present | ✅ |
| Save with a list of incomplete items ("save anyway as draft") | `data_checks` panel (soft) | ✅ The same checks become **hard** at approval (D5) |
| WhatsApp: warns if still Draft | Shares without a warning | ❌ Confirm before sharing a Draft |
| Copy text | Not present | ❌ A "Copy text" button using the same server text as WhatsApp |

### 3.8 Next spray schedule
| v5 | Current | Gap |
|---|---|---|
| Rows: date, crop, product, dose, unit, water/acre, timing, purpose, status (Planned/Done/Skipped) | Separate **Spray Schedule** DocType (tank and pack cost calculator, its own farmer form) | ❌ New child table **Crop Consultation Spray Plan** inside the consultation. It is the v5 sheet and not a duplicate: Spray Schedule stays the detailed cost calculator |
| "Take products from prescription" | — | ❌ Button that copies prescription rows (date = next visit) |
| Printable sheet with ☐ column + ticked precautions; WhatsApp schedule | — | ❌ Print format "Crop Consultation Spray Sheet" + WhatsApp text |
| (no v5 equivalent) | — | ➕ Optional "Create detailed Spray Schedule" button that pre-fills the existing DocType (D4) |

### 3.9 Records
| v5 | Current | Gap |
|---|---|---|
| Records list (open, delete), stored in **localStorage**, max 100 | DB list view + Register report | ✅ The database replaces localStorage (requirement 6) |
| Export JSON / CSV, import JSON | Frappe export from report and list | ✅ Built-in **Data Export / Data Import**, permission-checked. No custom JSON import |
| — | — | ❌ New reports: **Spray Plan Register** (planned/done/skipped by date), **Diagnosis Case Register** (cases + evidence count), **Soil & Water Test Findings** |

### 3.10 Language
| v5 | Current | Gap |
|---|---|---|
| Whole UI toggles EN ⇄ MR | Form labels switch with `report_language`. Print and WhatsApp handle EN/MR/both | 🟡 Extend the Marathi label map to every new field, test row, precaution and option. Add `mr` translation CSV entries for desk strings (buttons, messages) |

### 3.11 In the app but not in v5 (kept, D1)
Satyukt import, NDVI trend and chart, soil intelligence (satellite) estimates, the weather spray decision, the irrigation calculator, 7/12 and 8A areas, block no. on cases, Customer and Address linking, branch.

## 4. Design rules for the upgrade
1. **No duplicate DocTypes.** Extend Crop Consultation and its child tables. Only one new child table (Spray Plan) and one new role (Farm Agronomist).
2. **Additive schema.** Existing fieldnames keep their meaning. Fields only move between sections, and are never renamed or deleted. Patches migrate `filtration`, `timing` and `discharge_lpm`. The site has 0 consultations, but patches are still written for other sites.
3. **Server is the source of truth.** Ratings, plant counts, advice and checks run in Python (pure functions, unit-tested). The form shows the preview from the same code. Nothing is stored in localStorage or IndexedDB.
4. **Reference ranges** live in one Python module (`utils/test_ranges.py`) with the v5 bands and source tags (ICAR, ICAR-CSSRI, FAO, drip guideline). The ICAR disclaimer appears on the form and in print. They become editable later only if you ask (D6).
5. **Products and doses are never chosen by code**: only the agronomist enters them (as in v5).
6. **Attachments are private** (land documents, photos, video). The 80 MB video limit is enforced against the site's `max_file_size`.
7. **Permissions**:
   - Farm Advisor: create and edit Draft, add evidence, plan sprays, cannot approve.
   - Farm Agronomist: approve, issue, revert.
   - Farm Advisory Manager: all of the above.
   - Approved and issued records are read-only, except follow-ups and spray-plan status.
8. Frappe/ERPNext v16 APIs only (IntegrationTestCase/UnitTestCase, v16 workspace/sidebar JSON, desk route `/desk/...`).

## 5. Phases (each ends with tests + regression + your approval)

| Phase | Scope | Verification |
|---|---|---|
| **P0** (this) | Inspection, gap analysis, plan | — |
| **P1 Schema** | New fields (block age mode, plants/acre, pump unit, filter checks, test meta, 13 soil + 5 water lab fields, precautions, approval fields, media fields), Spray Plan child table, Farm Agronomist role and permissions, private attachments, patches; tabs reordered to match v5 | migrate on basal-dose.local; existing suite green; schema tests |
| **P2 Engine** | `test_ranges.py` (band rating, flags, advice), plants/acre, age direct entry, discharge conversion, follow-up, completeness checks, preview API extended | Pure unit tests per band edge (e.g. pH 8.0 normal, 8.01 high; EC 2.0 → moderate), v5 demo record gives v5's numbers |
| **P3 Workflow** | Approve / Issue / Revert methods, lock rules, evidence and completeness gate, Draft warning on share, copy prescription → spray plan, optional "Create Spray Schedule", timeline comments | Integration tests per role (advisor cannot approve, approved record locked, follow-up still editable) |
| **P4 Form UI** | v5 tab flow and section text, live test table with chips, interpretation panel, filter chips, live-camera dialog (photo/video → private File), voice input, Marathi labels for everything new, list indicators | Browser checks (headless Edge over CDP, real key typing) in EN and MR |
| **P5 Outputs** | Updated consultation report (tests + precautions + spray plan), Spray Sheet and Photo Sheet print formats, WhatsApp and copy text (prescription and schedule), 3 new reports, 3 number cards, workspace header | Print/PDF render tests, report tests, WhatsApp text tests |
| **P6 Final** | Full regression (Spray, Basal, Consultation), docs (CHANGELOG, user guide EN/MR), known issues | Full suite + browser run; your approval before any commit/push |

## 6. Decisions needed from you
- **D1** Keep Satyukt/NDVI, the irrigation calculator and the weather decision (not in v5)? *Recommended: keep, in a "Satellite & Tools" tab placed after Next Spray Schedule.*
- **D2** Work location: basal-dose-bench / basal-dose.local, new branch `feature/crop-consultancy-v5` off `uday/basal-dose-calculation-fix`. Allow `bench migrate`, test runs and `bench serve` on port 8002 on that dev site?
- **D3** Plant count: v5 rounds plants/acre first and then multiplies (4.5 × 2 m, 3 acres → 450 × 3 = **1350**). The current exact method rounds once (**1349**). *Recommended: keep the exact total and show plants/acre rounded for display only.*
- **D4** Spray plan: a child table inside the consultation (v5 sheet), plus an optional button that creates a detailed Spray Schedule. *Recommended: yes to both.*
- **D5** Approval gate: block approval unless the farmer name and mobile, at least one crop block, at least one diagnosis case with a photo or a test, and at least one product or note are present? Self-approval: may the agronomist who created the visit approve it? *Recommended: the gate is on; self-approval is allowed, but approved_by is recorded.*
- **D6** Reference ranges in code (v5 values, tested). *Recommended: in code now; editable master only if needed later.*
- **D7** Live camera video: max 2 min (as v5) and the site's upload limit. Keep video?

## 7. Decisions adopted (2026-12-24)
The user answered "Go ahead", which approved D2. D1 and D3–D7 follow the recommendations in §6:
- D1: keep Satyukt/NDVI, irrigation calculator, weather decision (tab "Satellite & Tools", last).
- D3: exact plant total. Plants per acre is shown rounded, for display only.
- D4: spray-plan child table plus an optional "Create detailed Spray Schedule".
- D5: approval gate on. Self-approval is allowed and recorded.
- D6: ranges kept in code.
- D7: video kept, up to 2 min and within the site upload limit.

## 8. Phase log
### P1 Schema (done 2026-12-24)
- Crop Consultation now has 8 tabs in v5 order. New fields:
  - test report details, 13 soil lab values, 5 more water values, result panels and counters
  - 4 filter checks
  - 7 precautions (4 on by default)
  - approval fields: approved_by/on and issued_by/on
  - spray plan table and counter, crop block counter, observation checklist panel
- Child tables:
  - Block: age mode/value/unit, plants per acre
  - Pump: discharge + LPS/LPM/LPH unit (`discharge_lpm` is now calculated)
  - Photo: photo/video, video file, case no., print tick, captured on; image no longer mandatory; tag list adds "Irrigation equipment"
  - Problem: evidence count, diagnosis conclusion
  - Prescription: timing is a Select (Morning/Evening/Mid-day)
- New child DocType **Crop Consultation Spray Plan**.
- New role **Farm Agronomist**: read/write/create (no delete) on Crop Consultation and Spray Schedule, read on the linked masters and Settings, read-only Customer/Branch/Address, and the workspace and register report.
- Patch `v1_2.crop_consultancy_v5` (idempotent): pumps LPM → discharge+unit, filtration text → checks (text kept), unknown timing → remarks, v5 precaution defaults on pre-v5 records, counters, role setup. Bug found by its test and fixed: case-insensitive collation hid "evening".
- Verification: migrate OK, all columns present, record counts unchanged (0/1/6/1). Tests: baseline 85 → 96, all pass (11 new in `tests/test_consultancy_v5.py`).
- Still to do in P2: plants/acre calculation, age direct entry, test ratings, private-file enforcement, photo/video row validation.

### P2 Engine (done 2026-12-24)
- New `utils/test_ranges.py`: v5 SOILREF/WATERREF (23 parameters, EN/MR labels, units, sources, normal-range text), `rate` (= v5 `evalRef`, value < upper), `flags`, `counts`, `advice` (= v5 `testAdvice`, same order), escaped table and summary HTML with the ICAR disclaimer.
- **Parity with the client reference:** the v5 HTML's own JS was run in Node and compared with the Python port. 23 tables, 783 band-edge and random ratings, and 401 whole records (incl. v5 demo data): 0 mismatches. Scripts: scratchpad `parity/v5_cases.mjs` + `check_parity.py`.
- "Not tested" = blank/0. RSC may be negative: Phase 1's non-negative flag removed and migrated.
- Engine:
  - plants per acre (`round(4046.856 m² ÷ row×plant)`) with the exact block total (D3: 3 ac at 4.5×2 m → 450/acre, 1349 plants)
  - plant age entered directly ("5 Years")
  - test counters and evidence count per case
  - pump LPM
  - panels for the soil/water tables, interpretation, Prescription findings and observation checklist
- **Behaviour change:** the old "Water quality alerts" card (EC ≥ 2, HCO₃ ≥ 300 ppm) is replaced by the v5 "Soil & water test findings" card (ICAR/FAO bands). One existing test assertion was updated.
- Validation:
  - each photo/video row has exactly its own file, of a matching type, and a valid case no.
  - only `/private/files/` are accepted for documents, photos and videos (public files and links are refused, not moved, because Frappe shares one File per content)
  - lab pH 0–14, OC/CaCO₃ 0–100%, age ≥ 0
  - "done on" is kept only for done sprays
- Tests: 96 → 108, all pass. Record counts unchanged.
- Not yet: approval workflow and gate (P3); the v5 screens (input table with chips, camera, Marathi labels for the new fields) and browser checks (P4).

### P3 Workflow (done 2026-12-24)
- New `utils/consultation_workflow.py`. Draft → Agronomist Approved → Issued to Farmer, set **only** through the document actions `approve_prescription`, `issue_prescription` and `revert_to_draft(reason)`.
  - `status` and `agronomist` are read-only.
  - A typed or imported status is refused. Approval fields sent in a request are ignored.
- Approvers: Farm Agronomist, Farm Advisory Manager, System Manager. A Farm Advisor gets a PermissionError.
- Self-approval is allowed. `approved_by/on` and `issued_by/on` are recorded, the approver's name fills "Approving Agronomist", and a timeline comment is added for each action. Revert needs a reason, which is kept in the comment.
- Approval gate (D5), with the missing items listed:
  - farmer first/last name and mobile
  - a crop block with a crop
  - evidence: a case with a linked photo/video, or soil/water test values
  - a product or an agronomic note
- Lock: an approved or issued record refuses any change except follow-ups, next visit and spray-plan status/done-on/remarks. The check runs on submitted values, before the recalculation; to edit anything else, Revert to Draft first.
- Spray plan:
  - "Take Products from Prescription" works on Drafts only. It never copies a row twice (`source_prescription`). Date = next visit, crop = first block, dose/unit/timing copied, remarks become the purpose.
  - "Create Detailed Spray Schedule" opens an unsaved Spray Schedule pre-filled with the farmer, branch, language and one chosen block. Doses are not copied: Spray Schedule doses are per litre. New read-only link field `Spray Schedule.crop_consultation`.
- Form: Approve / Issue / Revert buttons (approvers only), gap list before approving, a lock banner with read-only fields on screen, and a Draft confirmation before WhatsApp share.
- **Behaviour change:** anyone with write access could set the status before; now only approvers can, through the actions. Two old tests were moved onto the actions.
- Tests: 108 → 116, all pass. Counts unchanged, no leftover users or comments.
- Not yet browser-checked: the new buttons, the lock UI and the confirmation are covered in P4's browser run.

### Phase 4: form screens (done 2026-12-24)

- **Soil & Water Tests tab**: the v5 entry table (parameter, value, unit, normal range, source, result chip), built from `test_ranges.reference()` through `api.get_test_reference`. Chips come from `test_ranges.results()` in the same preview call that recalculates the form, so the form never rates a value itself. The native test fields stay in the DocType (reports and prints use them) and are hidden on screen. Inputs are disabled on approved records.
- **Diagnosis menu**: "Photos & Video (camera)" opens a live camera (photo capture resized to 1600 px; video up to 2 minutes with a bitrate sized to the site's upload limit; flip; gallery upload; tag and case pickers). Every file is uploaded with `is_private=1` and needs a saved record. Hidden once a record is approved. "Speak Symptoms" uses the browser's speech recognition (mr-IN / en-IN) and appends to the case observation.
- **Marathi**: labels for every new field, option group and child table. Shared `farm_advisory.apply_labels` now also redraws tab titles: Frappe draws a tab title once, so the Marathi tab labels the app already defined were never shown before.
- **Done-on date**: a spray marked Done without a date gets today's date (server side). v5 has no done date; the field is an addition.
- **Deliberate differences from v5**: the filter type stays as checkboxes (v5 chips), and Select option values stay in English on the form (Marathi in print and WhatsApp), so reports and filters keep working.
- **Tests**: 119 app tests OK (34 unit + 85 integration), including `TestV5FormData` and a done-on assertion. Browser flow `flow_v5.mjs` (headless Edge, fake camera, real key events, three demo users): 34/34 checks, no JavaScript errors. It covers advisor entry, plant and LPM calculations, test chips and counts (7/5/5 as v5), camera photo and video as private files, evidence count, spray plan from prescription, Draft WhatsApp confirm, Marathi switch, agronomist approve, lock, spray status after approval, issue, revert, manager access, detailed Spray Schedule, and the old Spray Schedule, Basal Dose and workspace pages.
- **Demo data (approved)**: users fa.demo.advisor / fa.demo.agronomist / fa.demo.manager @example.com; consultations CCV-2026-00001..00007 from the browser runs (00001, 00002 and 00004 are partial, from runs that stopped early), with 14 private files. The customer, Spray Schedule and Basal Dose records are unchanged.

### Phase 5: prints, sharing, reports, dashboard (done 2026-12-24)

- **One source for every output**: new `utils/consultation_outputs.py` (v5 `PREC` text, `precLines`, test findings, `schedTable`, `schedText`, photo sheet). Prints, WhatsApp, copy text and reports all read it.
- **Crop Consultation Report** (existing print format): adds the soil and water test table with coloured ratings, lab and sample line, the ICAR note, plants per acre, ticked spray precautions, the spray plan, and approved by/on, issued by/on and Farm ID.
- **New print formats**: *Crop Consultation Spray Sheet* (v5 "Next spray schedule" sheet: earliest first, undated last, ☐/☑ column, precautions, Draft mark) and *Crop Consultation Photo Sheet* (only photos ticked "Include in print"). Photos are embedded as data URIs, only from File records attached to this consultation (a URL pointing at another record's private file is never embedded), capped at 24.
- **WhatsApp / copy**: prescription text gains Farm ID, spacing / plants per acre / total, plant age, flagged test findings (watch and action only, as v5) and precautions. New schedule text (`variant="schedule"`, v5 `schedText`). Form buttons: Report → Copy Text and Print Photo Sheet; Spray Plan → Print Spray Sheet, WhatsApp Spray Sheet and Copy Schedule Text. A Draft asks before any WhatsApp share.
- **Reports** (Script Reports; visits are read through `frappe.get_list`, so permissions apply): *Spray Plan Register*, *Diagnosis Case Register* (with evidence count and an "only without evidence" filter), *Soil and Water Test Findings* (one row per entered value, rated Normal / Watch / Action). The name says "and" because "&" breaks report routes.
- **Dashboard**: Number Cards *Crop Blocks*, *Diagnosis Cases* and *Sprays Planned* (sums of the visit counters). The workspace gains the v5 flow banner, the ICAR / agronomist note, a "New Farm Visit" shortcut, the three reports and the Crop Consultancy card.
- **Demo data**: "Load Demo Data" on a new, unsaved form fills v5's sample visit, using site masters only where they exist. It writes nothing; the user picks the customer and saves, or discards it. It needs create permission.
- **Test hygiene**: the v5 test module patches Frappe's attach hook. Its made-up file paths had been leaving "Error Attaching File" rows in Error Log (10 rows from P2–P5 test runs, still in the log).
- **Tests**: 133 app tests OK (34 unit + 99 integration), adding TestV5Outputs, TestV5Reports and TestV5DashboardAndDemo. Browser: `flow_p5.mjs` 18/18, and the Phase 4 `flow_v5.mjs` again 34/34, no JavaScript errors.
- **Known, not caused here**: PDF download and the WhatsApp PDF fail on this bench (wkhtmltopdf not installed; the "chrome" generator falls back to it). The share falls back to text only, as designed. In the headless run the "Share on WhatsApp" dialog stayed open after the WhatsApp link opened (shared code from before this upgrade).
- **Demo data now on the site**: consultations CCV-2026-00001..00011 (browser runs).

### Change after Phase 5: sprays are planned only in the Spray Schedule module (2026-12-24, approved by the user)

- **Why**: the app already has a Spray Schedule module (tank and water calculation, costs, print, WhatsApp, register). Two places to plan sprays would drift apart. This replaces decision D3.
- **Consultation**: the built-in spray plan table, its counter and sheet are removed from the form. The tab is now **Spray Schedule**: a **Schedule Spray** button (form toolbar and tab) opens a new, unsaved Spray Schedule filled in with the customer and farmer details, the chosen crop block and the link back to the visit. The tab lists the farmer's Spray Schedules (by customer, newest first, with spray count and next spray date); the ones made from this visit are marked "This visit". "All schedules of this farmer" opens the Spray Schedule list filtered by customer. Scheduling stays open on approved records.
- **Prescribed products**: each one found in the Spray Product master (active) is carried into spray 1, dated on the next visit. Its dose is carried only when it is per litre of water (Spray Schedule doses are per litre); otherwise the master's default unit is used and the dose is left for the user. Products not in the master are named in a message for the user to pick.
- **Outputs**: the consultation print lists the Spray Schedules made from the visit. The WhatsApp / copy text adds a line per schedule. Retired: the Spray Sheet print format, the schedule WhatsApp text, the Spray Plan Register, the Sprays Planned card, "Take Products from Prescription" and the spray-plan lock rule. The patch `v1_2.spray_planning_in_spray_schedule` deletes the retired standard records. New card: **Spray Schedules from Visits** (Spray Schedules that have a consultation link).
- **Data**: the Crop Consultation Spray Plan DocType and its 9 demo rows stay in the database. Removing them is a later clean-up, if wanted.
- **Tests**: 130 app tests OK (34 unit + 96 integration). The four spray-plan tests were removed; added `test_schedule_spray_carries_products_found_in_the_master` and `test_spray_schedules_of_the_farmer_are_listed`. Browser: `flow_p5.mjs` 18/18 and `flow_v5.mjs` 35/35, no JavaScript errors.

### Change: English is the default language (2026-12-24)
- Default `report_language` is now **English** on Crop Consultation and Spray Schedule, and `default_report_language` on Farm Advisory Settings (JSON defaults + `setup/install.py` seed).
- A blank language now falls back to English (`utils/i18n.lang_key`, `farm_advisory.lang_key` in JS) instead of "English + Marathi".
- On basal-dose.local the Farm Advisory Settings value was set to English (new forms copy it). Existing records keep the language they were saved with; other sites keep their own setting until changed in Farm Advisory Settings.
- English + Marathi and Marathi stay selectable per record.
- Tests: new `TestDefaultLanguage`; two older Spray Schedule tests that check bilingual text now set "English + Marathi" explicitly. 131 tests OK (34 + 97). Browser: flow_v5 35/35 (A6 expects the English-only chip), flow_p5 18/18.

### Change: choosing a customer fills all farmer details (2026-12-24)
- `utils/farmer.get_farmer_details(customer, doctype, name)` now fills, in order: the Customer's own fields, then mobile/email from its primary Contact and its Address, then any detail still blank (village, taluka, district, PIN, landmark, mobile, WhatsApp, email) from the farmer's most recently changed Crop Consultation / Spray Schedule / Basal Dose that the user may read. The record being edited is left out. It returns `_filled_from`, shown as an alert.
- `public/js/farm_advisory.js`: on a fresh form, details typed before choosing the customer stay unless the farmer has a value. When the form switches from one farmer to another, every farmer field is replaced and the ones the new farmer lacks are cleared (State keeps its value). Applies to Crop Consultation, Spray Schedule and Basal Dose.
- No Customer records are written.
- Tests: `TestFarmerDetailsFetch` (3). Suite 134 OK (34 + 100). Browser: flow_fetch.mjs 7/7, flow_v5 35/35, flow_p5 18/18.

### Change: financial-year numbering series (2026-12-24)
- Crop Consultation `CCV-.FYS.-`, Spray Schedule `SPS-.FYS.-`, Basal Dose `BDR-.FYS.-`: `.FYS.` is the April–March financial year of the record's own date (visit_date / posting_date), e.g. CCV-26-27-00001; the count restarts each 1 April.
- `utils/naming.py` (`fy_short`, `financial_year`), hook `naming_series_variables = {"FYS": ...}`. ERPNext's `.FY.` was not used: it needs Fiscal Year records and a company.
- Patch `v1_2.financial_year_series` moves Document Naming Settings Property Setters that still hold the old `XXX-.YYYY.-` value; any other series a site chose is kept. Existing records keep their names.
- Tests: `TestFinancialYearUnits`, `TestFinancialYearSeries` (patch test restores the site settings).

### Change: Basal Dose Crop & Plot tab like Spray Schedule (2026-12-24)
- The Crop Details and Plot Details tabs are one **Crop & Plot** tab. Each crop is a block of real form fields in Spray Schedule's layout: Crop Details (Crop, Variety, Date of Plantation, Crop Age, Plot / Field Name) and Area, Spacing & Plants (Area, Area Unit, Area (acre), length × width option, Spacing Unit, Row / Plant Spacing, No. of Plants, manual tick).
- Several crops per recommendation still work (Add Crop, Load Template, Remove Crop per block). Typing a plant count switches to manual, as on Spray Schedule. Fields update in place after the server recalculates, so typing keeps its focus.
- `plot_details_tab` removed; `plot_details_section` / `plot_details_html` kept in the schema, hidden. The fertilizer cards and their Edit Crop / Edit Plot dialogs are unchanged.
- Known, older behaviour: opening a record saved before the basal-dose calculation fix recalculates it (e.g. 193 → 194 plants) and marks the form unsaved.
- Tests: `test_crop_and_plot_share_one_tab`. Suite 139 OK (35 + 104). Browser: flow_bd.mjs 14/14, flow_v5 35/35, flow_p5 18/18, flow_fetch 7/7.

### Change: fertilizer rate per acre / guntha / hectare (2026-12-24)
- New rate units on Basal Dose fertilizer rows and on crop fertilizer templates: `kg / acre`, `kg / guntha`, `kg / hectare` (besides `gm / plant`, `kg / plant`).
- `utils/basal_calc.row_calc`: a per-area rate is multiplied by the crop's own area in that unit (from `area_sq_m`), not by the plant count; the row's `rate_gm` (and the crop's dose per plant) becomes the per-plant equivalent, 0 when the crop has no plants. Bags, cost and the purchase list work as before.
- WhatsApp and CSV show the unit as entered (`kg/acre`); the print already showed the row's unit. The Add/Edit Fertilizer dialog explains the two kinds of unit.
- Tests: `test_row_per_area_units`, `test_rate_per_acre_guntha_hectare`. Suite 141 OK (36 + 105). Browser: flow_bd.mjs 18/18 (50 kg / acre on 2.5 acres → 125 kg).

### Change: per-area fertilizer shows the plot it used (2026-12-24)
- A per-area rate takes the crop's exact plot from the Crop & Plot tab: the area as typed, or from length × width when that is ticked. A change there updates the quantity on the next recalculation or save.
- New read-only `qty_basis` ("Calculated As") on Basal Dose Fertilizer, set by `basal_calc.qty_basis`: `100 kg/acre × 2 acre (Well side)` for per-area rows, `50 gm × 194 plants` for per-plant rows. Shown under the quantity on the crop card and the print; WhatsApp uses it for per-area rows; returned by the live preview.
- Saving refuses a per-area fertilizer on a crop with no plot area ("Plot Area Needed"), as its quantity would be 0.
- Tests: `test_area_rate_uses_the_crop_plot`, `test_area_rate_needs_a_plot_area`. Suite 143 OK (36 + 107). Browser: flow_bd.mjs 20/20.

### Fix: fertilizer table width (2026-12-24)
- The "calculated as" line under the quantity now wraps (it was set not to wrap and widened the table).
- At medium form widths the crop fertilizer table uses tighter cells and stacks Edit / Delete, so it fits without a sideways scrollbar down to a 1024 px window (it overflowed by 78 px there before today, without the new line).
- Browser: flow_bd.mjs 22/22 (measured at 1400 / 1280 / 1100 / 1024 px).

### Change: clearer Add / Edit Fertilizer pop-up (2026-12-24)
- "Rate" is now "Dose" in the pop-up, the crop card and the print. The unit comes first ("Give the dose": per plant / per acre / guntha / hectare) and the Dose label follows it, e.g. "Dose – kg per acre", with "The amount of this fertilizer to apply – not its price."
- A live line shows the crop's plot (area, plants, plot name) and what the dose comes to while typing, e.g. "100 kg per acre × 2.5 acre = 250 kg → 10 bags of 25 kg × ₹2,600 = ₹26,000". It warns when a per-area dose has no plot area. It is a guide only: the saved quantity, bags and cost come from the server.
- "Pack (kg)" and "Cost / Bag" read "Bag Size (kg)" and "Price per Bag", under "Bag size and price".
- Browser: flow_bd.mjs 24/24.

### Change: Basal Dose print header, farmer block and signatures (2026-12-24)
- Header: company name with the branch full address, phone and email under it; a box top right with the number (series) and the recommendation date; the title below as a band.
- Farmer Details: Farmer Name, Mobile No., Address, Recommended By (WhatsApp and email no longer printed here).
- Footer: Farmer Signature and Recommended By – Signature lines with the names under them.
- New Basal Dose fields: Branch (default from Farm Advisory Settings; the print falls back to it for older records) and Recommended By (User, default the creator) with Recommended By (Name). Older records print their creator.
- Tests: test_print_header_farmer_and_signatures. Suite 144 OK (36 + 108).

### 2026-12-24 — Spray Schedule print in the Basal Dose design
- New fields on Spray Schedule: `recommended_by` (Link User, default current user) and `recommended_by_name`; filled by `FarmerMixin.set_print_defaults()`.
- `templates/print/spray_schedule.html` rewritten in the Basal Dose print style (`.fa-sp`):
  - header: number/date box, company address, phone, email, branch
  - title band
  - Farmer Details and Crop & plot cards
  - one card per spray (fixed column widths, so bilingual headings fit)
  - a Spray cost summary table with a GRAND TOTAL row
  - 5 summary tiles: Sprays, Water per spray, Tanks per spray, Products, Grand total
  - pack-value note, farmer and recommended-by signatures, disclaimer
- `fa_spray_context` adds the labels summary/spray/products/sprays_count/water_per_spray/tanks_per_spray and `kpi` (water, tanks, products).
- Checks: suite 145 OK; flow_v5 35/35 (one earlier run failed C2b on pop-up timing, passed on re-run); screenshots sp_print_top/bottom.png.

### 2026-12-24 — Planned (future) plantation in the consultation
- Crop block Crop Stage gains a first option "Planned (not yet planted)" (Marathi: नियोजित (लागवड बाकी)); the Planting Date description says to enter the planned date.
- A planting date after the visit date sets a blank stage to Planned automatically. Plant age shows "Not planted yet – planting in N days (on dd-mm-yyyy)"; with no date it shows "Not planted yet". A Planned block always takes its age from the planting date. Planned plants are still counted from area and spacing.
- Saving a Planned block whose planting date is on or before the visit date is refused ("Planting Date Not in the Future").
- The shared age helper (also used by Spray Schedule and Basal Dose) now says "Not planted yet – planting in N days" for a future date, instead of "Date is in the future".
- The live preview now also writes crop_stage and age_mode for blocks.
- Checks: suite 147 OK (2 new tests); flow_planned.mjs 7/7 (typed dates, refused save, nothing saved).

### 2026-12-24 — Consultation crop blocks as fields (like Spray Schedule / Basal Dose)
- New HTML field `crop_blocks_html` in the section now called "Crop & Plot Details"; the `crop_blocks` table is hidden (data model unchanged).
- crop_consultation.js `cc_render_blocks` / `cc_update_blocks`: one block per crop block, laid out in two parts:
  - Crop Details: crop, variety, stage, age by, date / age, plant age, bahar, irrigation
  - Area, Spacing & Plants: area, unit, acres, spacing, plants per acre, plant count, manual
- Fields are labelled in Marathi when the record's language asks for it. Edits go through frappe.model.set_value, so the existing row handlers and the preview still run.
- Add Crop Block / Remove Block buttons (remove asks for confirmation); everything is read-only when the record is locked.
- Frappe's Alt-key fieldname hint is hidden inside these blocks and the Basal Dose blocks (the cb_/bd_ names are not real fields).
- Fix in shared `farm_advisory.apply_preview`: a hidden table has no grid rows, which crashed the preview before it copied values.
- Checks: suite 147 OK; flow_planned 7/7, flow_v5 36/36, flow_bd 24/24, flow_p5 18/18.

### 2026-12-24 — Farmer category (client rule)
- The v5 HTML has no farmer category. The rule comes from the client's Agrismart-Drip-Design-FINAL.html: Small up to 100 R (1 ha), Marginal 101–200 R, Large above 200 R (1 R = 100 m²). The user chose this rule over the government one (marginal < 1 ha, small 1–2 ha), knowing the order is reversed.
- Crop Consultation (Farm & Crops):
  - `land_r` (Total Area (R), read-only)
  - `farmer_category` (Small / Marginal / Large), worked out from total area in any unit
  - `farmer_category_manual`: set when the user picks a category by hand; untick to recalculate
- Spray Schedule / Basal Dose: `farmer_category` after Mobile, filled from the farmer's latest consultation (customer fetch and on save) and editable.
- Shown in the Farmer Details of all three prints and in all three WhatsApp texts. The Crop Consultation Register has a new column and filter.
- Marathi: अल्प भूधारक / अत्यल्प भूधारक / बहुभूधारक.
- Patch `v1_2.farmer_category` fills land_r and the category on saved consultations without changing their modified dates (on this site: 31 records, all Large at 10 acres).
- Checks: suite 152 OK (5 new tests); flow_category.mjs 5/5.
- Farmer Category field note (rule text) removed from the form at the user's request; the rule stays documented in utils/farmer.py.
- 2026-12-24: Basal Dose fertilizer rows: Edit / Delete text buttons replaced by pencil and red bin icons (Edit / Delete kept as tooltip and screen-reader label); they sit side by side at every width. flow_bd 25/25 (new B23).
- 2026-12-24 user decision: messages go through the Frappe WhatsApp app, so our own Report → WhatsApp button (wa.me + PDF share) is removed from all three forms, with farm_advisory.share_whatsapp and cc_share. Report → Copy Text gives the ready message (now on Spray Schedule and Basal Dose too); on a Draft consultation it asks first. README updated.
- 2026-12-25: new app logo (magnifier over a leaf, supplied by the user) replaces the old icon as public/images/farm_advisory_logo.png (new name so browsers cannot show a cached old icon): background made transparent, trimmed, 256 × 256 px, 69 KB. Used by app_logo_url (desk sidebar) and the apps screen. The old icon is in git history.
