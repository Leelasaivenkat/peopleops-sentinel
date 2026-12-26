# Validation notes

First full run: 27 of 28 passed. The mixed XLSX/CSV import failed when a write-only generated XLSX omitted the worksheet dimension metadata—OpenPyXL reports the missing dimension as None. Fixed by handling absent dimensions, limiting streaming row/column lengths and padding only trailing blank cells. The regression test remains in the suite.

A native browser executable was not available in the build environment (Playwright's Chromium path was absent). The SVG preview is computed from the real synthetic fixture, not a screenshot. FastAPI TestClient exercises the API and served UI files; JavaScript syntax passed. The separate real localhost HTTP smoke passed (index, CSS, JS, two demo identities, 122→121, exported ZIP). Final suite: 28/28 passed. A full end-to-end GUI interaction and screenshots still need verification in a browser that can access the locally running server.
