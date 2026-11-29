# UI Fixes — Journal Issue Builder 0.3.0

Written for the developer and for Claude Code. Put this file in the repository root or in `docs/`, next to `IMPROVEMENTS.md`.

## 0. How to use this file

1. Read `README.md`, `BLUEPRINT.md`, `IMPROVEMENTS.md` and this file.
2. These findings come from **10 screenshots** of version 0.3.0 on Ubuntu (screen 1366 × 768). The source code was **not** read, so the "likely cause" lines are guesses. Check the code first, then fix.
3. Work through the items in order, one at a time. After each: run the tests, take a new screenshot of the screen at 1366 × 768, commit, and tell the owner what to look at.
4. Every error or empty state shown to the user must say what happened and what to do next.
5. Keep all measurements and text in one place where possible (a shared style module), not scattered through screens.

**Screens reviewed:** Journal, Issue, Article details dialog, Inside cover dialog, Review, Layout (top part), Cover and print (top part), Export, Offprints, Book Publishing (Book details). **Not yet seen:** the lower parts of Journal, Layout and Cover and print; Book Publishing > Chapters and Front and back matter; the Print settings.

---

## 1. Priority 1 — screens that are unreadable or unusable

### UI-01 — Export tab: the Outputs checkboxes are squashed and overlap

**Seen:** the "Outputs" group is only a few lines high. The checkbox texts are squeezed on top of each other and cut in half, so they cannot be read. They include: electronic issue, PDF/A copy (requires Ghostscript and an sRGB profile), electronic article PDFs, include covers, keep blank pages, print interior, print cover, PROOF watermark.

**Likely cause:** the group has a fixed or too-small height, or the checkboxes sit in a layout that is allowed to shrink below the text height.

**Fix:**
- Give the group a normal vertical layout with spacing, and let it grow to fit its content (no fixed height).
- Put each option on its own row. Put the long explanations in a smaller grey line under the option, not in the checkbox text.
- Group them: *Electronic*, *Print*, *Proofs*.
- Disable an option and say why when a requirement is missing (for example: "PDF/A needs Ghostscript — not found").
- Make the Checks table and the Results box share the remaining space.

**Done when:** every option is fully readable at 1366 × 768 and at 125 percent display scaling, and nothing overlaps.

### UI-02 — Book Publishing tab: the Book details form is crushed into thin lines

**Seen:** under "Book details", about 18 labelled fields (title, subtitle, publisher, address, place of publication, ISBN print and digital, edition, language, subject, series, series number, price, copyright holder, copyright statement, publication year, copyright year, trim size) are squeezed into a strip about 170 px high. Labels and boxes are cut off and unusable. This happens even though no book is selected.

**Likely cause:** the form is inside a fixed-height area and its rows are shrunk to fit instead of the area scrolling.

**Fix:**
- Put the whole form (and the contributors table) inside a scroll area whose content widget keeps its natural height (`widgetResizable` and a proper minimum size, **VERIFY** in the code).
- Use a two-column form on wide windows if that reduces scrolling.
- **Empty state:** when no book is open, hide or disable the form and show a clear message in the middle: "No book yet. Choose a book library or create a new book." with a large **New book…** button. Disable **Build book PDF** until a book is open.
- Add one line explaining "book library" (the folder that holds your books).

**Done when:** every field has a normal height, the page scrolls, and the tab looks sensible with no book open.

### UI-03 — Combo boxes and spin boxes look broken everywhere

**Seen on every screen:** drop-down boxes have a thick dark edge on the right and bottom. Number boxes (Volume, Issue, Year, point sizes) show their up and down arrows as tiny dashes that are hard to tell apart.

**Likely cause:** a custom style sheet restyles the box frame but not the arrow buttons.

**Fix:**
- Either style the drop-down and spin box parts completely (arrows, borders, hover and disabled states), or use one consistent base style for the whole app (for example the Fusion style) and keep the custom colours minimal.
- Make the arrows large enough to click with a touchpad.
- Keep one shared style file so every dialog looks the same.

**Done when:** all combos and spin boxes on all tabs and dialogs look identical and are easy to use.

---

## 2. Priority 2 — wrong or misleading data

### UI-04 — Author names

**Seen:**
- The author is shown as **"Dr. . Shinoj PV"** (a stray extra full stop).
- On another article the author list shows "Dr. Shinoj PV **and Assistant Professor of English**": a job title was read as a second author.
- The Offprints tab shows **"No author"** for the article "The Ethics of Artificial Humanity", although the Issue tab shows an author for it. Check whether the two screens read the same data or one is stale.
- The author name field contains the honorific ("Dr.").

**Fix:**
- In the analyzer, strip honorifics and designations (Dr., Prof., Mr., Ms., Assistant Professor, Associate Professor, Research Scholar, and so on) from the name and store the designation separately. Add tests for names like "Dr. Shinoj PV", "Prof. A. B. Kumar", "Dr Jane Doe, Assistant Professor of English".
- Do not treat a line that contains a designation or institution word as an author.
- Add a **family name (for citations and file names)** field, filled automatically when it is safe and editable. Many Indian names have no surname or put initials last (for example "Shinoj PV"), so "Surname" cannot always be guessed.
- Use one function to build the display name everywhere (Issue list, details, Offprints, how-to-cite, file names).
- Add tests that the Issue tab and Offprints tab show identical author text.

**Done when:** all three screens show "Shinoj PV" (without "Dr." or a stray full stop) and no designation appears as an author.

### UI-05 — Article details dialog

**Seen:**
- The **Title** field shows only part of a long title ("Artificial Humanity: Machine Consciousness…"), while the Issue list shows "The Ethics of Artificial Humanity: …". The start is probably scrolled out of view in a one-line box. The **Keywords** field is cut off at the left in the same way.
- The author table has **Add author**, **Remove selected** and **Move up**, but no **Move down**.
- Dates are typed as text with a "YYYY-MM-DD" hint.
- The abstract box is small, and the fields are cramped.

**Fix:**
- Use wrapping, multi-line boxes (2–3 lines) for Title, Short title and Keywords.
- Add **Move down**. Allow drag to reorder rows.
- Use date pickers (with the ability to leave a date empty) or validate the format with a clear message.
- Make the dialog resizable, remember its size, and make the abstract box larger.
- Show an "ORCID is valid / invalid" mark next to the ORCID cell (the check digit logic already exists).

### UI-06 — Issue tab article list

**Seen:**
- Long titles are cut off with "…", so articles cannot be told apart.
- The Pages column shows page ranges even after the articles were moved. After a reorder the ranges are **out of date** (for example the first article shows 19–28 although it was moved), and the note says they update only after an export.
- The Authors column is cut off ("Dr. . Shinoj PV and Assistant …").

**Fix:**
- Show the full title in a tooltip, let the title column wrap onto two lines, and let the column widths be resized and remembered.
- When the order, an article or a layout setting changes, mark the page ranges as **outdated** (grey text, "(old)" or a small warning icon) and offer a **Recalculate pages** action. If a quick page count is possible without a full export, do it.
- Show a small count line: "3 articles, about N pages".

### UI-07 — Review tab

**Seen:**
- When a paragraph row is tall (the abstract, body text), its label drop-down stretches to the full height of the row.
- The column called **Sure** is unclear.
- The **preview pane** on the right is only a thin strip, so the preview cannot be seen.
- Long paragraphs are cut off with "…" and cannot be read.
- **Apply labels to details** is unclear.

**Fix:**
- Keep the label drop-down at a normal height and align it to the top of the row.
- Rename **Sure** to **Confidence** (and keep the colour bands).
- Make the preview a proper resizable panel (a splitter with a sensible default width) or open it in a separate window. Show the original page next to the labels.
- Show the full paragraph in a tooltip, or expand a row on click.
- Rename the button to something like **Update article details from labels**.
- Show how many rows are orange (need checking) and a **Next uncertain row** button.
- Add keyboard shortcuts for common labels.

---

## 3. Priority 3 — layout and workflow

### UI-08 — Cover and print tab

**Seen:**
- The front and back cover previews are small, and the caption "Dot pattern" is drawn over the dots, so it is hard to read.
- Controls for **both** ways of making a cover (create in software, choose an image) are shown at the same time ("Choose front cover…", "Use generated", pattern, colour). This is confusing.
- The pattern box ("Dots") and colour button have no labels.
- A large empty area is on the right.

**Fix:**
- Show only the controls that belong to the chosen mode (a stacked panel): *Create in software* shows pattern and colours; *Use an image* shows the file chooser and fit options.
- Add labels: "Pattern", "Background colour".
- Show front and back side by side, and larger. In glue mode add a **wrap preview** (back | spine | front) with the spine width in millimetres from the page count.
- Do not draw a caption over the preview.
- Show the print settings (binding mode, paper, gutter) beside or under the cover, so the layout is not one very long scrolling page.

### UI-09 — Layout tab

**Seen:** a long form (page size, font profile, fonts, language fonts, type sizes, and more below) that needs a lot of scrolling at 1366 × 768. The drop-downs are very wide.

**Fix:**
- Split it into sub-tabs: *Page and fonts*, *Type sizes*, *Margins*, *Headers and footers*, *Page numbers*.
- Add a small live preview of one sample page with the chosen fonts and margins.
- Keep **Save layout** always visible. Show a clear "unsaved changes" marker.

### UI-10 — Journal and issue selectors on the Book tab

**Seen:** the journal name and the **Issue** drop-down with **New issue…** stay at the top while the Book Publishing tab is open, although they have nothing to do with books.

**Fix:** either make Book Publishing a separate mode (a switch at the top: *Journal | Book*, each with its own tabs), or hide the issue controls on the Book tab. Show the current book's name in the header instead.

### UI-11 — Small screens, display scaling and themes

The owner's screen is 1366 × 768, which is small.

- Reduce the vertical padding of the header and the tab bar.
- Every tab must be usable at 1366 × 768, at display scaling of 100, 125 and 150 percent, with large text turned on in the system, and in the dark theme.
- Add an automatic test that opens each tab at these sizes, grabs a screenshot (`QWidget.grab()` or similar), and fails if a widget is shorter than the height it needs or if text is clipped (**VERIFY** a workable check in the code). Keep the screenshots as build files, not in the repository.

### UI-12 — Wording and polish

- Be consistent about "Cover and print" and "Offprints" naming, and use plain labels ("Confidence", "Starts on").
- Tab order and keyboard access for every dialog. Enter saves and Escape cancels.
- The status bar should say what just happened ("Saved", "Export finished in 42 s"), not only "Ready".
- Long actions need a progress bar and a Cancel button.
- Replace sample data (journal name, ISSN, publisher) with obvious placeholders in new projects, and make sure no sample publisher details can leak into a real export unnoticed (show a warning while sample values remain).

---

## 4. Please send these screens next (owner)

- Journal tab, scrolled to the bottom (editors, editorial board, licence)
- Layout tab, scrolled to the bottom (type sizes, margins, headers and footers)
- Cover and print tab, scrolled to the bottom (binding mode, paper, gutter, spine)
- Book Publishing with a book open: Book details, Chapters, Front and back matter
- Any error message window, and the Export tab after clicking Run checks
