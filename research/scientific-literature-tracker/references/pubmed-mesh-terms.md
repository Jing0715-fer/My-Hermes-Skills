# PubMed MeSH Search Terms

## Structural Biology Core Terms

```
("Crystallography, X-Ray"[mh] OR "Cryoelectron Microscopy"[mh] OR 
"Nuclear Magnetic Resonance, Biomolecular"[mh] OR "Protein Conformation"[mh] OR 
"Molecular Structure"[mh] OR "Models, Molecular"[mh])
```

## Disease Areas (examples)

### Cancer
```
Oncogene OR Tumor OR Carcinoma OR "cell proliferation"[mh] OR "apoptosis"[mh]
```

### Neuroscience  
```
Neurons[mh] OR Synapses[mh] OR "glutamate receptor" OR "GABA receptor" OR "dopamine receptor"
```

### Drug Discovery
```
"drug discovery"[mh] OR "small molecule" OR "compound" OR "inhibitor" OR "agonist" OR "antagonist"
```

## Method-Specific Filters

### Cryo-EM
```
"Cryoelectron Microscopy"[mh] OR cryo-em OR cryoem
```

### X-ray Crystallography
```
"Crystallography, X-Ray"[mh] OR "x-ray" OR crystal structure
```

### NMR
```
"Nuclear Magnetic Resonance, Biomolecular"[mh] OR NMR
```

### AlphaFold/AI predictions
```
AlphaFold OR alphafold OR "predicted structure" OR "computational protein"
```

## NCBI E-utilities Endpoints

| Endpoint | URL | Purpose |
|----------|-----|---------|
| esearch | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi` | Search PMIDs |
| efetch | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi` | Get article details |
| eutils | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/` | Base URL |

## Rate Limits

- **PubMed E-utilities**: ~3 requests/second per IP
- **bioRxiv**: No documented limit, be reasonable

## esearch Parameters

| Param | Description | Example |
|-------|-------------|---------|
| db | Database | `pubmed` |
| term | Query (URL-encoded) | `%22Cryo-EM%22%5Bmh%5D` |
| retmax | Max results | `50` |
| retmode | Return format | `json` |
| datetype | Date type to filter | `pdat` (publication) |
| reldate | Relative date range | `1` (last 24h) |
| sort | Sort field | **Not supported, ignored** |
