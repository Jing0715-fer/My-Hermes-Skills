# Researcher Discovery via arXiv + GitHub + Semantic Scholar

When asked to look up a person by name (especially Chinese names or ambiguous names), the three-source triangulation strategy works reliably:

## The Pattern

1. **arXiv author search** — best for academic researchers; returns papers, affiliations from author fields, and metadata
2. **GitHub user search** — best for open-source researchers; returns code, org affiliations, followers, pinned repos
3. **Semantic Scholar** — best for citation metrics, h-index, and academic impact data

## Search Commands

```bash
# 1. arXiv author search (handles Chinese names well)
curl -s "https://export.arxiv.org/api/query?search_query=au:Yao+Shunyu&max_results=50" | python3 -c "..."

# 2. GitHub user search
# https://github.com/search?q=Yao+Shunyu&type=users

# 3. Semantic Scholar author profile
curl -s "https://api.semanticscholar.org/graph/v1/author/search?query=Yao+Shunyu&fields=name,hIndex,citationCount,paperCount" | python3 -m json.tool
```

## Notes on Chinese Names

- Chinese name order: family name first. "姚顺雨" = family name 姚 (Yao), given name 顺雨 (Shunyu)
- English search: try both `Yao Shunyu` and `Shunyu Yao` (various transliteration orders in the wild)
- Some Chinese researchers use pinyin in paper author fields; others use native script

## Case Study: Shunyu Yao (姚顺雨)

Discovered 2026-05-11 via this workflow:

### arXiv
- 99 papers as author (search `author:Yao Shunyu` on arXiv)
- Affiliation appearing in author fields: Princeton University
- Active in: cs.CL (NLP/CL), cs.AI, cs.CV

### GitHub
- Profile: github.com/ysymyth
- Followers: 3.8k
- Organization: Princeton NLP
- Notable pinned repos:
  - SWE-agent (19.2k stars, NeurIPS 2024) — automated GitHub issue fixing
  - Tree of Thoughts (5.9k stars, NeurIPS 2023) — LLM deliberate problem solving
  - ReAct (3.8k stars, ICLR 2023) — reasoning + acting in LLMs
  - awesome-language-agents (1.2k stars)
  - WebShop (533 stars, NeurIPS 2022) — web interaction with language agents

### Research Topics
- Language Agents / AI Agents
- ReAct (reasoning + acting)
- Tree of Thoughts
- SWE-agent (software engineering agents)
- Web Agent

### Key Papers (high-impact)
| Paper | Venue | Year | Stars |
|-------|-------|------|-------|
| ReAct: Synergizing Reasoning and Acting in Language Models | ICLR | 2023 | 3.8k |
| Tree of Thoughts: Deliberate Problem Solving with LLMs | NeurIPS | 2023 | 5.9k |
| SWE-agent | NeurIPS | 2024 | 19.2k |

## Workflow When Given a Name to Research

1. Try arXiv author search first — most efficient, returns papers + affiliation
2. If the person appears to be an open-source researcher, also check GitHub
3. For citation metrics / academic impact, query Semantic Scholar
4. Compile findings: affiliation, top papers, research area, GitHub presence
5. If nothing found on arXiv, try broader web search (but note Google is often blocked)

## Google Blocked — Alternatives

- **Bing**: bing.com/search?q=NAME — often works but can be slow to load results
- **arXiv**: best for academic names
- **GitHub**: best for developer/researcher identity
- **Semantic Scholar**: scholar.semanticscholar.org — can also be blocked by Google CAPTCHA
