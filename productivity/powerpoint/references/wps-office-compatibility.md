# PPTX WPS/Office Cross-Compatibility Reference

## Common Problems

### 1. Invalid MIME Types in `[Content_Types].xml`

**Symptom:** Windows Office refuses to open; macOS Office works fine.

**Cause:** WPS writes malformed ContentType values.

**Example:**
```xml
<Default Extension="JPG" ContentType="image/.jpg"/>
```
Should be `image/jpeg`, NOT `image/.jpg`.

**Fix:** Patch the Content_Types.xml, replacing `image/.jpg` with `image/jpeg`.

---

### 2. Orphaned Part References (File Missing, ContentType Declared)

**Symptom:** Windows Office rejects file; macOS Office opens it.

**Cause:** `[Content_Types].xml` declares content types for parts (files) that don't exist in the ZIP archive. WPS sometimes references `ppt/tags/tag*.xml` files that are never written to the package.

**Example:**
```
[Content_Types].xml has: /ppt/tags/tag1.xml ~ tag81.xml
ZIP archive has: NO ppt/tags/ directory
.slideLayout?.xml.rels references: ../tags/tag1.xml, ../tags/tag2.xml, etc.
```

Windows Office OPC parser strictly enforces referential integrity — every `Target` in every `.rels` file must resolve to an existing Part. macOS Office is tolerant of dangling references.

**Fix:** Remove the orphaned Override entries from `[Content_Types].xml` and remove the corresponding Relationship entries from all `.rels` files.

---

### 3. WPS-Specific Extensions

WPS-created files may include:
- `ppt/tags/tag*.xml` — WPS custom tag data (proprietary)
- `ppt/presProps.xml`, `ppt/viewProps.xml` — WPS extended properties
- `KSOProductBuildVer` in `docProps/custom.xml` — WPS build version

These are valid OPC but not supported by Microsoft Office. Usually harmless, but combined with issues #1 or #2, they trigger the Windows Office rejection.

---

## Diagnostic Commands

```python
import zipfile, re

def diagnose_pptx(path):
    with zipfile.ZipFile(path, 'r') as z:
        names = z.namelist()
        ct = z.read('[Content_Types].xml').decode('utf-8')
        
        issues = []
        
        # 1. Bad MIME types
        bad_mime = re.findall(r'Extension="[^"]+"\s+ContentType="image/\.[^"]+"', ct)
        if bad_mime:
            issues.append(('BAD_MIME', bad_mime))
        
        # 2. Orphaned parts
        ct_parts = set(re.findall(r'PartName="(/[^"]+)"', ct))
        zip_parts = set(names)
        missing = ct_parts - zip_parts
        if missing:
            issues.append(('ORPHANED_PARTS', list(missing)[:10]))
        
        # 3. WPS tags
        tag_refs = set()
        for rf in [n for n in names if n.endswith('.rels')]:
            content = z.read(rf).decode('utf-8', errors='ignore')
            refs = re.findall(r'Target="\.\./tags/(tag\d+\.xml)"', content)
            tag_refs.update(refs)
        if tag_refs:
            missing_tags = [f"ppt/tags/{t}" for t in tag_refs if f"ppt/tags/{t}" not in zip_parts]
            if missing_tags:
                issues.append(('MISSING_TAG_FILES', len(missing_tags)))
        
        return issues
```

## Key Distinction

| Behavior | Cause |
|----------|-------|
| Windows Office fails, macOS works | OPC violations Windows is strict about |
| WPS opens fine, Office fails | WPS uses loose OPC parser |
| Build succeeds but preview fails | Usually font loading or network-dependent resources |