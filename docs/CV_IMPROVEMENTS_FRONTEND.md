# CV & Cover Letter — Frontend Improvements

## Current state (from code review of `ApplicationMaterialsModal.tsx`)

- Left panel: Cover letter — 4 editable sections with per-section regenerate
- Right panel: Tailored resume in an `<iframe>` + match score + skill chips
- Cover letter download: `.txt` file
- Resume download: Opens HTML in new window → calls `window.print()` → but **popups are blocked** in most browsers, so users see "Popup blocked while opening resume print preview" and nothing downloads

---

## Bug 1 — Cover letter downloads as `.txt`

**File:** `frontend/components/dashboard/ApplicationMaterialsModal.tsx:249`

**Current code:**
```typescript
const handleDownload = () => {
  const blob = new Blob([preview], { type: 'text/plain;charset=utf-8' });
  anchor.download = `${fileNameBase}.txt`;  // ← hardcoded .txt
  ...
};
```

**Fix — generate a proper `.docx` using the `docx` npm package:**

Install:
```bash
npm install docx
```

Replace `handleDownload`:
```typescript
import { Document, Paragraph, TextRun, Packer } from 'docx';

const handleDownload = async () => {
  const fileNameBase = `${companyName || 'company'}-${jobTitle || 'job'}-cover-letter`
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

  const paragraphs = preview
    .split('\n\n')
    .filter(Boolean)
    .map(
      (text) =>
        new Paragraph({
          children: [new TextRun({ text: text.trim(), size: 24, font: 'Calibri' })],
          spacing: { after: 200 },
        })
    );

  const doc = new Document({ sections: [{ children: paragraphs }] });
  const blob = await Packer.toBlob(doc);
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = `${fileNameBase || 'cover-letter'}.docx`;
  anchor.click();
  URL.revokeObjectURL(url);

  // tracking call stays the same
  apiClient('/api/tracking/activities', { ... });
};
```

---

## Bug 2 — Resume "Download PDF" uses popup + `window.print()` which gets blocked

**File:** `frontend/components/dashboard/ApplicationMaterialsModal.tsx:289`

**Current code:**
```typescript
const handleDownloadResumePdf = () => {
  const blob = new Blob([resumeData.rendered_html], { type: 'text/html;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const win = window.open(url, '_blank', ...);  // ← blocked by most browsers
  if (!win) {
    setResumeError('Popup blocked while opening resume print preview.');
    return;
  }
  win.print();
};
```

**Fix — use `html2pdf.js` to generate PDF directly in-page (no popup):**

Install:
```bash
npm install html2pdf.js
npm install -D @types/html2pdf.js
```

Replace `handleDownloadResumePdf`:
```typescript
const handleDownloadResumePdf = async () => {
  if (!resumeData?.rendered_html) return;

  const fileNameBase = `${companyName || 'company'}-${jobTitle || 'job'}-resume`
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

  // Parse the backend HTML safely using DOMParser (same pattern used elsewhere in this file)
  const parser = new DOMParser();
  const parsed = parser.parseFromString(resumeData.rendered_html, 'text/html');

  // Mount in a hidden off-screen div so html2pdf can measure it
  const container = document.createElement('div');
  container.style.cssText = 'position:absolute;left:-9999px;top:0;width:860px';
  container.appendChild(parsed.documentElement.cloneNode(true));
  document.body.appendChild(container);

  try {
    const html2pdf = (await import('html2pdf.js')).default;
    await html2pdf()
      .set({
        margin: [10, 10, 10, 10],
        filename: `${fileNameBase || 'resume'}.pdf`,
        html2canvas: { scale: 2, useCORS: true },
        jsPDF: { unit: 'mm', format: 'a4', orientation: 'portrait' },
      })
      .from(container)
      .save();
  } finally {
    document.body.removeChild(container);
  }
};
```

This generates a proper A4 PDF directly in the browser with no popup.

---

## Improvement 1 — Make resume summary editable (Ritesh Priority 4)

**File:** `frontend/components/dashboard/ApplicationMaterialsModal.tsx:572`

**Current:**
The resume is rendered in a sandboxed `<iframe>` — read-only.

Making the whole resume editable inside an iframe is a large effort.
The practical fix is to extract just the summary and show it as an editable textarea above the iframe.

**Step 1 — add state:**
```typescript
const [editedSummary, setEditedSummary] = useState<string | null>(null);
```

**Step 2 — extract summary text when resumeData loads:**
```typescript
useEffect(() => {
  if (!resumeData?.rendered_html) return;
  const parser = new DOMParser();
  const doc = parser.parseFromString(resumeData.rendered_html, 'text/html');
  const summaryEl = doc.querySelector('.summary');
  setEditedSummary(summaryEl?.textContent?.trim() ?? '');
}, [resumeData]);
```

**Step 3 — helper to produce final HTML with edited summary:**
```typescript
function getHtmlWithEditedSummary(): string {
  if (!resumeData?.rendered_html || editedSummary === null) {
    return resumeData?.rendered_html ?? '';
  }
  const parser = new DOMParser();
  const doc = parser.parseFromString(resumeData.rendered_html, 'text/html');
  const summaryEl = doc.querySelector('.summary');
  if (summaryEl) {
    summaryEl.textContent = editedSummary; // textContent — no XSS risk
  }
  return doc.documentElement.outerHTML;
}
```

**Step 4 — add textarea above the iframe (inside the resume card):**
```tsx
{editedSummary !== null && (
  <div className="space-y-1">
    <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
      Summary (editable)
    </p>
    <Textarea
      value={editedSummary}
      onChange={(e) => setEditedSummary(e.target.value)}
      rows={4}
      className="w-full resize-y rounded-sm border border-border bg-card px-3 py-2 text-sm"
    />
  </div>
)}
```

**Step 5 — use `getHtmlWithEditedSummary()` in copy and download:**
```typescript
// In handleCopyResume — replace resumeData.rendered_html with:
const finalHtml = getHtmlWithEditedSummary();
const doc = parser.parseFromString(finalHtml, 'text/html');
await navigator.clipboard.writeText((doc.body.textContent || '').trim());

// In handleDownloadResumePdf — parse getHtmlWithEditedSummary() instead of rendered_html
```

---

## Summary

| # | Issue | File | Effort |
|---|-------|------|--------|
| Bug 1 | Cover letter downloads as `.txt` | `ApplicationMaterialsModal.tsx:249` | Small — install `docx`, replace handler |
| Bug 2 | Resume PDF uses blocked popup | `ApplicationMaterialsModal.tsx:289` | Small — install `html2pdf.js`, replace handler |
| P4 | Summary editable | `ApplicationMaterialsModal.tsx:572` | Medium — state + extraction + textarea |

## Libraries needed

```bash
npm install docx html2pdf.js
npm install -D @types/html2pdf.js
```
