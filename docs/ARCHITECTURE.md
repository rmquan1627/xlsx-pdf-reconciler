# Architecture — Automatic administrative-address routing

```text
Streamlit app.py
  ├─ ExcelReader: list sheets, preview and confirm name/address columns
  ├─ AdminAddressResolverStore
  │    ├─ static 63-old → 34-current province/city map
  │    └─ download/cache public commune crosswalk once (local cache)
  ├─ Address Router (src/routing.py)
  │    ├─ normalize each old/current Excel address
  │    ├─ infer current region from explicit province, unique commune or legacy district
  │    ├─ only when province suffix is absent: infer from curated industrial/economic-zone clues
  │    ├─ identify current/legacy PDF filenames
  │    ├─ prefer explicit legacy-locality PDF, fallback current-region PDF
  │    └─ split groups by selected PDF set to prevent cross-routing
  └─ Routed Pipeline (src/routed_pipeline.py)
       ├─ process only selected PDFs (each file once)
       ├─ PDFReader (PyMuPDF + pdfplumber)
       │    └─ OCRService (Tesseract/PaddleOCR)
       │         └─ OSD per page, limited rotation fallback, optional flip
       ├─ Extractor (company name + address table records)
       ├─ Matcher (exact name + address normalized by same resolver)
       ├─ ResultClassifier
       └─ ExcelResultWriter
            ├─ add/update result columns on original selected sheet
            └─ create/update "Tổng hợp đối chiếu" sheet
```

## Administrative resolver

`src/admin_address.py` normalizes old/current province and commune names. The first layer is static, so province-level routing works offline. The second layer is a public CC BY 4.0 CSV downloaded once and cached under `data/admin_crosswalk/`; only the reference dataset is downloaded, never user XLSX/PDF files.

When a former commune maps one-to-one in the matching province/district context, the resolver rewrites it to the current commune. When it maps to multiple new communes, it returns an ambiguity state; it does not invent a destination. Same resolver instance is passed to both routing and matching.

## Routing contract

`build_address_route_groups()` groups rows by canonical region **and selected PDF set**, not just canonical region. This prevents an old-province row from being searched in a current-province PDF just because another row in the same new province uses that PDF. For each row, a PDF named with the explicitly written old locality is preferred; when absent, the new consolidated-region PDF is used.

PDF filenames containing multiple distinct regions are not auto-routed. Unresolved addresses remain `NO_PDF_ROUTE`, not `MISSING_IN_PDF`. `route_files_for_group()` can also resolve older route-key aliases for backwards-compatible tests/callers.

## Matching contract

For each routed group, `Matcher.reconcile()` receives only that group's Excel rows and PDF records, with compare fields:

- `company_name`: exact normalized name key.
- `address`: `AdminAddressResolver.compare_addresses()` handles province/commune crosswalk and distinguishes MATCH/MISMATCH/REVIEW.

Fuzzy candidates remain REVIEW suggestions. Duplicate company names are disambiguated only by an address comparison that resolves to `True`; province-only equality is not enough to confirm the establishment.

## Output contract

`ExcelResultWriter` writes to a copy of the uploaded workbook. It adds/refreshes company name, PDF address, normalized addresses, address status, PDF/page, OCR metadata, route region and routed PDF list. It creates an app-owned summary worksheet identified by an internal marker; a pre-existing user worksheet with the same visible title is not overwritten.

## Network and local processing

- The only network operation in this workflow is the one-time download of the public administrative crosswalk. A valid cache is used offline.
- User XLSX/PDF bytes are never sent over the network.
- OCR and reconciliation execute locally. No API/LLM/Decision 42/online company directory is used.


## Address resolver performance (v6)

The old/new commune crosswalk is indexed once when the resolver is constructed. At address-resolution time, contiguous n-grams from the normalized address are looked up in exact and compact-name dictionaries; the resolver no longer loops through all 10k+ aliases per Excel row. The index is an optimization only: destination uniqueness, district context and `pham_vi == toàn bộ` remain enforced by the same resolver rules.

## Windows installed runtime

- `runtime_launcher.py` is the PyInstaller entry point. It starts Streamlit in-process, binds to `127.0.0.1:8504`, opens the user's browser, and enforces a single running instance.
- Python and Python packages are frozen into the PyInstaller one-folder bundle. Tesseract and `vie`/`eng`/`osd` traineddata are bundled beside the executable under `tesseract/`.
- `src/runtime_paths.py` locates the frozen bundle and a writable per-user data directory. Administrative crosswalk cache/logs are kept outside the install folder so an installer upgrade does not erase them.
- Inno Setup uses a stable AppId and installs under `%LOCALAPPDATA%\\Programs\\XLSX-PDF Reconciler`. A new Setup version upgrades the existing app; user data remains in `%LOCALAPPDATA%\\XLSX-PDF Reconciler`.
- Build instructions and release workflow: `packaging/windows/README.md` and `.github/workflows/windows-release.yml`.


## Address inference fallback for missing province/city

`src/admin_address.py` checks old-district aliases from the public crosswalk. If the address still has no province/city and no conflicting explicit province token, `src/location_clues.py` checks a curated offline list of distinctive industrial parks/economic zones. Some generic site names require a second contextual token (district, commune or locality). The fallback returns canonical region plus an old-province hint when there is one, so routing can prefer the matching legacy-named PDF.

This fallback is never run to override a province/city already present in the address. It does not inspect the company name. Conflicting clues or clues without enough context remain unresolved/ambiguous. The alias list is a maintained seed list, not a complete national industrial-park registry; new high-confidence locations should be added with a source URL and regression test.


## Closed Beta 0.1.0 layered architecture

```text
Presentation (app.py + presentation/)
    -> Application (ReconciliationRequest + ReconciliationService)
        -> Domain Port (RoutedReconciliationPort)
            <- Infrastructure Adapter (LegacyRoutedReconciliationAdapter)
                -> src.routed_pipeline (compatibility core)
                    -> existing Excel/PDF/OCR/Extractor/Matcher/Classifier/Report modules
```

The first extraction deliberately uses an anti-corruption adapter around the v1.3 routed pipeline. This isolates the Streamlit presentation from the pipeline without changing matching, routing, OCR or report rules. `domain/ports/adapters.py` records the planned contracts for Excel/PDF/OCR/address/report adapters; only the routed-pipeline port is wired in this beta. See `docs/MODULE_MAP.md` for current/target trees and migration order.
