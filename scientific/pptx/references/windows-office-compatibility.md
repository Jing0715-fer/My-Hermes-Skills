# Windows Office vs macOS Office PPTX Compatibility

## Key Diagnostic Command

```python
import zipfile, re

path = '/path/to/file.pptx'
with zipfile.ZipFile(path, 'r') as z:
    names = z.namelist()
    
    # 1. Check [Content_Types].xml for invalid MIME types
    with z.open('[Content_Types].xml') as f:
        ct = f.read().decode('utf-8')
    bad_mime = re.findall(r'Extension="[^"]+"\s+ContentType="image/\.[^"]+"', ct)
    # ^ finds "image/.jpg" (invalid) vs "image/jpeg" (correct)
    
    # 2. Check application creator
    with z.open('docProps/app.xml') as f:
        app = f.read().decode('utf-8')
    creator = re.search(r'<Application>([^<]+)</Application>', app).group(1)
    # "WPS 演示" = created by WPS (金山文档)
    
    # 3. Find broken .rels references (files declared in .rels but missing from archive)
    broken = []
    for rels_file in [n for n in names if n.endswith('.rels')]:
        with z.open(rels_file) as f:
            content = f.read().decode('utf-8')
        refs = re.findall(r'Target="\.\./(tags/[^"]+\.xml)"', content)
        for ref in refs:
            if ref not in names:
                broken.append((rels_file, ref))
    
    # 4. Check for WPS-specific extensions
    wps_parts = [n for n in names if 'tags/' in n or 'viewProps' in n or 'presProps' in n]
    
    # 5. Check custom.xml for WPS properties
    with z.open('docProps/custom.xml') as f:
        custom = f.read().decode('utf-8')
    # KSOProductBuildVer = WPS build version
```

## Three Common Failure Modes

### 1. Invalid MIME Type in [Content_Types].xml
```
Extension="JPG" ContentType="image/.jpg"
                               ^^^ extra dot
```
**Effect:** Windows Office OPC parser rejects entire file. macOS is lenient.
**Fix:** Change `image/.jpg` → `image/jpeg` in `[Content_Types].xml`.

### 2. Broken Relationship References
Files are declared in `.rels` and `[Content_Types].xml` but **physically absent** from the ZIP.
```
ppt/slideLayouts/_rels/slideLayout1.xml.rels → ../tags/tag1.xml  [MISSING]
[ppt/tags/tag1.xml] defined in [Content_Types].xml           [BUT NO FILE]
```
**Effect:** Windows Office strict OPC validation fails on missing Part. macOS silently ignores.
**Fix:** Remove the tag Override entries from `[Content_Types].xml` and remove the relationship references from all `.rels` files.

### 3. WPS-Specific Extensions
WPS (金山文档) creates non-standard OPC extensions:
- `ppt/tags/tag*.xml` — WPS tag metadata (81 files in one case)
- `ppt/viewProps.xml`, `ppt/presProps.xml` — WPS view/presentation properties
- `KSOProductBuildVer` in `docProps/custom.xml` — WPS version stamp
- `Application: WPS 演示` in `docProps/app.xml`

**Effect:** WPS can open its own files fine. Microsoft Office may reject or misrender elements it doesn't understand.
**Fix:** Remove `ppt/tags/`, `ppt/viewProps.xml`, `ppt/presProps.xml` and their Content_Types entries, and remove WPS custom properties.

## Why macOS Office is More Forgiving

- Apple's implementation handles missing Parts gracefully (just doesn't render them)
- Microsoft's OPC parser strictly validates the entire package before rendering
- WPS's own parser is the most lenient — it loads even severely malformed OPC packages

## Repair Strategy

To fix a WPS-produced file for Office compatibility:

1. Unpack: `python scripts/office/unpack.py broken.pptx unpacked/`
2. Remove from `[Content_Types].xml`: all `<Override PartName="/ppt/tags/...">` entries
3. Remove from all `.rels` files: all `<Relationship Target="../tags/tag*.xml" ...>` entries
4. Delete: `ppt/tags/` directory, `ppt/viewProps.xml`, `ppt/presProps.xml` (if present)
5. Remove from `docProps/custom.xml`: `<property ... name="KSOProductBuildVer">` entries
6. Fix invalid MIME: `image/.jpg` → `image/jpeg` in `[Content_Types].xml`
7. Repack: `python scripts/office/pack.py unpacked/ fixed.pptx`

## Archive Health Checks

```python
# Check ZIP structure
with zipfile.ZipFile(path) as z:
    for info in z.infolist():
        if info.file_size == 0 and not info.filename.endswith('/'):
            print(f"WARNING: {info.filename} is empty file (not a directory)")
```