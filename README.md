# Ganga Prasad Basyal — Academic Website

World-class static academic website and interactive AI teaching lab, designed for **GitHub Pages** and production at **gangabasyal.com**.

## Recommended GitHub repository
Create a public repository named:

`basyal4u.github.io`

Then upload the contents of this folder to the repository root and enable GitHub Pages from the `main` branch. The site will be available at `https://basyal4u.github.io/`.

## Custom domain (already live)
For maintenance, keep the existing production domain and DNS unchanged. Historical initial setup:
1. Add the domain in GitHub repository **Settings → Pages → Custom domain**.
2. Follow GitHub's DNS instructions at the registrar.
3. GitHub will create/use a `CNAME` file.
4. Enable **Enforce HTTPS** after DNS resolves.

Do not add a live `CNAME` file before purchasing/configuring the domain.

## Site structure
- Home
- About
- Research — current + future projects with join-research links
- Publications — 14-work dashboard, hover TL;DRs, APA bibliography, and BibTeX export
- Teaching — BADM-201 hub
- AI Lab — public practice simulations and a local sample readiness checker; official coursework is in Teaching Labs
- Advanced AI Lab Studio — ten future-course modules, including authorship calibration and LLM sampling
- Research & Publications — consolidated scholarly output, research projects, verified coverage and mentoring
- Professional — awards, membership, service, skills, industry
- Student Signal — business, IS, AI/ML/DL/LLM news refreshed from publisher feeds every 48 hours
- Contact — privacy-friendly mailto form
- Academic CV — printable web CV
- Content Studio — no-code form editor for `data/news.json`

## Easy content editing
### News (no HTML editing)
1. Open `/admin/` on the website.
2. Click **Load news.json** and select `data/news.json`.
3. Add/edit/delete items in the form.
4. Click **Export news.json**.
5. In GitHub, replace `data/news.json` with the exported file.

### Publications
Edit `data/publications.json`. Run `python scripts/refresh_research.py --render-only` to update the static fallback on the merged Research page. A scheduled GitHub Action checks Crossref, arXiv, DSU Beadle Scholar, AIS eLibrary, and the official DSU news categories weekly (using repository RSS as a fallback when search is unavailable). It keeps previous records when a source is inaccessible and requests a Pages build after updating. Name-only results are not treated as verified; machine-discovered scholarly records require affiliation/coauthor evidence (or exact full name from an official repository). Conference programs and press outside these sources require manual verification.

### Research projects
Edit `data/projects.json`. Research cards update automatically.

## Important verification notes
- The old CV had obsolete ABD language and a BHSU email. The website uses the completed 2025 PhD and DSU role.
- Google Scholar snapshot on the site: **279 citations, h-index 9, i10-index 8 (August 2026)**. Keep the date whenever metrics are updated.
- The two BHSU undergraduate research mentee records were not reliably discoverable during build. The merged Research page includes a clearly labeled verification-pending placeholder instead of inventing names or titles.
- Verify new publication records and current citation figures before publishing updates.

## Technical notes
- Pure HTML/CSS/JavaScript; no build step.
- Responsive and accessibility-aware.
- No API keys or backend required for the foundational AI labs.
- Contact form opens the visitor's email client; no visitor data is stored by the website.

## AI Lab v3 coursework system
The AI Lab includes six graded multi-variable experiments. Each has Learn, Experiment, Assignment, Rubric, and Example tabs; a browser-based experiment notebook; unique session/run IDs; CSV evidence export; a personalized checkpoint prompt; and a student-authorship policy designed around process evidence rather than automated AI-writing detectors. A browser-based readiness checker gives initial rubric feedback before D2L submission, with two checks per assignment and no more than one per day on the same device.

Instructor reference: `BADM201_AI_LAB_ASSIGNMENT_GUIDE.md`.

### My News & Media

The original Professional URL now hosts personal news, conference highlights, student research and recognition. Its prior service and career content is preserved at `professional-background.html`. The student industry-news brief remains at `news.html` (Student Signal). Curated photo-credit and article records live in `data/media-news.json`; `python scripts/render_media_news.py` merges them with verified university mentions and builds a readable static news feed. The weekly research workflow updates this page too. Only verified or expressly faculty-reported events are published, and the site links to source records rather than inventing images or presentations. Citation figures remain a manually verified, dated Google Scholar snapshot in `data/publications.json`, reused across the site. For third-party photos, link directly to original sources and seek permission before downloading/rehosting; missing photos fall back to editorial type covers.
