# Raw Data Directory (Local Only)

Original scraped and downloaded raw files are stored here untouched (append-only / timestamped) and are excluded from Git tracking via `.gitignore`.

## Reason
- Reproducibility: raw records are never overwritten by cleaning scripts.
- Terms of Service compliance: portals such as `nepalpropertybazaar.com` (§3.1) permit personal, non-commercial use of site content while prohibiting public redistribution or republication. Raw dumps therefore remain local and are never pushed to the public GitHub repository.
