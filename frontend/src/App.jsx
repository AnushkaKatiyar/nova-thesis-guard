import { useEffect, useMemo, useState } from 'react'
import { TagCloud } from 'react-tagcloud'
import { BarChart, Bar, CartesianGrid, Cell, ResponsiveContainer, Tooltip, Treemap, XAxis, YAxis } from 'recharts'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const emptyEntry = { title: '', name: '', source: '', url: '', notes: '' }
const maturityModes = ['topic_idea', 'proposal', 'mid_research', 'final_writeup']
const refineActions = ['more technical', 'more concise', 'focus methodology', 'improve clarity']
const INSIGHT_STOP_WORDS = new Set([
  'the', 'and', 'for', 'with', 'from', 'using', 'use', 'into', 'based', 'study',
  'review', 'analysis', 'approach', 'method', 'methods', 'model', 'models', 'data',
  'this', 'that', 'are', 'was', 'were', 'have', 'has', 'their', 'through', 'across',
  'how', 'can', 'what', 'which', 'when', 'where', 'why', 'should', 'would', 'could',
  'paper', 'papers', 'research', 'results', 'result', 'problem', 'problems', 'work',
  'works', 'preprint', 'indexed', 'index', 'citations', 'citation', 'openalex',
  'arxiv', 'semantic', 'scholar', 'conference', 'journal', 'venue', 'unknown',
  'retrieved', 'relevant', 'online', 'available', 'showing', 'related', 'comparison',
  'benchmark', 'benchmarks', 'task', 'tasks',
])
const TECHNOLOGY_CATALOG = [
  { label: 'Autonomous Agents', family: 'Agent Systems', color: '#0f766e', patterns: [/autonomous agents?/i, /ai agents?/i, /agentic/i] },
  { label: 'Multi-Agent Systems', family: 'Agent Systems', color: '#0d9488', patterns: [/multi-agent/i, /multi agent/i] },
  { label: 'Tool Use', family: 'Agent Systems', color: '#14b8a6', patterns: [/tool use/i, /tool-using/i, /api use/i, /function calling/i] },
  { label: 'Planning', family: 'Reasoning', color: '#2563eb', patterns: [/planning/i, /planner/i, /plan-and-execute/i] },
  { label: 'Reasoning', family: 'Reasoning', color: '#3b82f6', patterns: [/reasoning/i, /chain of thought/i, /deliberation/i] },
  { label: 'Large Language Models', family: 'Foundation Models', color: '#7c3aed', patterns: [/\bllm\b/i, /large language model/i, /\bgpt\b/i, /\bbert\b/i, /transformer/i] },
  { label: 'Retrieval-Augmented Generation', family: 'Foundation Models', color: '#8b5cf6', patterns: [/\brag\b/i, /retrieval-augmented/i, /retrieval augmented/i] },
  { label: 'Knowledge Graphs', family: 'Representation', color: '#9333ea', patterns: [/knowledge graph/i, /\bkg\b/i] },
  { label: 'Graph Neural Networks', family: 'Representation', color: '#6d28d9', patterns: [/\bgnn\b/i, /graph neural/i] },
  { label: 'Reinforcement Learning', family: 'Learning', color: '#ea580c', patterns: [/reinforcement learning/i, /\brl\b/i, /policy optimization/i] },
  { label: 'Computer Vision', family: 'Perception', color: '#f97316', patterns: [/computer vision/i, /image/i, /visual/i, /vision transformer/i] },
  { label: 'Simulation Environments', family: 'Evaluation', color: '#d97706', patterns: [/simulation/i, /simulator/i, /environment/i] },
  { label: 'Benchmark Suites', family: 'Evaluation', color: '#ca8a04', patterns: [/benchmark suite/i, /agentbench/i, /evaluation benchmark/i] },
  { label: 'Optimization', family: 'Learning', color: '#b45309', patterns: [/optimization/i, /optimizer/i, /search/i] },
]

function collectInsightDocuments(evidence) {
  const docs = []
  if (evidence?.topic) docs.push(String(evidence.topic))
  ;(evidence?.papers || []).forEach((paper) => {
    docs.push([paper.title || '', paper.summary || paper.notes || ''].join(' '))
  })
  return docs.filter(Boolean)
}

function extractTechnologySignals(evidence) {
  const docs = collectInsightDocuments(evidence)
  const signals = TECHNOLOGY_CATALOG.map((tech) => {
    let count = 0
    docs.forEach((doc) => {
      if (tech.patterns.some((pattern) => pattern.test(doc))) count += 1
    })
    return { ...tech, count }
  }).filter((tech) => tech.count > 0)

  return signals.sort((a, b) => b.count - a.count).slice(0, 14)
}

function summarizeTechnologyFamilies(signals) {
  const grouped = new Map()
  signals.forEach((signal) => {
    grouped.set(signal.family, (grouped.get(signal.family) || 0) + signal.count)
  })
  return Array.from(grouped.entries())
    .map(([name, size]) => ({ name, size }))
    .sort((a, b) => b.size - a.size)
}

function EntryEditor({ label, entries, onAdd, onRemove }) {
  const [draft, setDraft] = useState(emptyEntry)

  const add = () => {
    const title = draft.title.trim() || draft.name.trim()
    if (!title) return
    onAdd({
      ...draft,
      title,
      name: draft.name.trim() || title,
      source: draft.source.trim() || 'User Added',
    })
    setDraft(emptyEntry)
  }

  return (
    <div className="panel">
      <h3>{label}</h3>
      <div className="form-grid">
        <input
          placeholder="Title/Name"
          value={draft.title}
          onChange={(e) => setDraft((s) => ({ ...s, title: e.target.value }))}
        />
        <input
          placeholder="Source"
          value={draft.source}
          onChange={(e) => setDraft((s) => ({ ...s, source: e.target.value }))}
        />
        <input
          placeholder="URL"
          value={draft.url}
          onChange={(e) => setDraft((s) => ({ ...s, url: e.target.value }))}
        />
      </div>
      <textarea
        placeholder="Notes"
        rows={2}
        value={draft.notes}
        onChange={(e) => setDraft((s) => ({ ...s, notes: e.target.value }))}
      />
      <button onClick={add}>Add</button>
      <div className="chips">
        {entries.map((entry, idx) => (
          <div key={`${entry.title}-${idx}`} className="chip">
            <span>{entry.title || entry.name}</span>
            <button onClick={() => onRemove(idx)}>x</button>
          </div>
        ))}
      </div>
    </div>
  )
}

function parseExecutionPlan(planText) {
  if (!planText) return []
  const cleaned = planText
    .replace(/\*\*/g, '')
    .replace(/###/g, '')
    .replace(/\r/g, '')
    .trim()

  const parts = cleaned
    .split(/(?:\n|^)\s*(?:step\s*\d+\s*:|\d+\)|\d+\.)\s*/gi)
    .map((p) => p.trim())
    .filter(Boolean)

  if (parts.length <= 1) {
    return cleaned
      .split('\n')
      .map((p) => p.trim())
      .filter((p) => p.length > 20)
      .slice(0, 8)
  }

  return parts.slice(0, 8)
}

function MetricTile({ label, value }) {
  return (
    <div className="metric-tile">
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
    </div>
  )
}

function buildLinePath(points, width, height, padding) {
  if (!points.length) return ''
  const maxValue = Math.max(...points.map((point) => point.value || 0), 1)
  const innerWidth = width - padding * 2
  const innerHeight = height - padding * 2

  return points
    .map((point, idx) => {
      const x = padding + (points.length === 1 ? innerWidth / 2 : (idx / (points.length - 1)) * innerWidth)
      const y = height - padding - ((point.value || 0) / maxValue) * innerHeight
      return `${idx === 0 ? 'M' : 'L'} ${x.toFixed(2)} ${y.toFixed(2)}`
    })
    .join(' ')
}

function WordCloud({ technologies }) {
  if (!technologies.length) return <p className="muted">No technology signals detected yet.</p>
  const tags = technologies.map((tech) => ({
    value: tech.label,
    count: tech.count,
    key: tech.label,
    color: tech.color,
  }))
  return (
    <div className="viz-shell tag-cloud-panel">
      <TagCloud
        minSize={18}
        maxSize={42}
        tags={tags}
        shuffle={false}
        disableRandomColor
        renderer={(tag, size, color) => (
          <span
            key={tag.key}
            className="tech-tag"
            style={{ fontSize: `${size}px`, color, borderColor: `${color}33` }}
          >
            {tag.value}
          </span>
        )}
      />
    </div>
  )
}

function TechnologyBars({ technologies }) {
  if (!technologies.length) return <p className="muted">No technology evidence chart available.</p>
  return (
    <div className="viz-shell insight-chart">
      <ResponsiveContainer width="100%" height={320}>
        <BarChart data={[...technologies].reverse()} layout="vertical" margin={{ top: 10, right: 18, bottom: 10, left: 24 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.25)" />
          <XAxis type="number" allowDecimals={false} />
          <YAxis dataKey="label" type="category" width={150} tick={{ fontSize: 12 }} />
          <Tooltip />
          <Bar dataKey="count" radius={[0, 8, 8, 0]}>
            {technologies.map((entry) => (
              <Cell key={entry.label} fill={entry.color} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function TechnologyTreemap({ families }) {
  if (!families.length) return <p className="muted">No technology family map available.</p>
  const colors = ['#0f766e', '#b45309', '#7c3aed', '#be123c', '#1d4ed8', '#0f766e']
  return (
    <div className="viz-shell insight-chart">
      <ResponsiveContainer width="100%" height={340}>
        <Treemap data={families} dataKey="size" stroke="#ffffff" colorPanel={colors} />
      </ResponsiveContainer>
      <div className="chips">
        {families.map((family, idx) => (
          <div
            key={family.name}
            className="chip"
            style={{
              borderColor: `${colors[idx % colors.length]}55`,
              background: `${colors[idx % colors.length]}18`,
            }}
          >
            {family.name}: {family.size}
          </div>
        ))}
      </div>
    </div>
  )
}


function YearTrend({ papers }) {
  const counts = {}
  ;(papers || []).forEach((p) => {
    const y = Number.parseInt(String(p.year || '').slice(0, 4), 10)
    if (!Number.isNaN(y) && y > 1990 && y < 2100) counts[y] = (counts[y] || 0) + 1
  })

  const points = Object.entries(counts)
    .sort((a, b) => Number(a[0]) - Number(b[0]))
    .slice(-12)
    .map(([year, count]) => ({ year, count }))

  if (!points.length) return <p className="muted">Year trend unavailable for current papers.</p>

  const width = 620
  const height = 240
  const padding = 26
  const linePath = buildLinePath(points.map((p) => ({ value: p.count })), width, height, padding)
  const baseline = height - padding
  const firstX = padding
  const lastX = width - padding
  const areaPath = `${linePath} L ${lastX} ${baseline} L ${firstX} ${baseline} Z`
  return (
    <div className="viz-shell">
      <svg className="trend-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Year trend">
        <defs>
          <linearGradient id="trendArea" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#22c55e" stopOpacity="0.38" />
            <stop offset="100%" stopColor="#22c55e" stopOpacity="0.04" />
          </linearGradient>
        </defs>
        <rect x="0" y="0" width={width} height={height} rx="24" className="trend-chart-bg" />
        <path d={areaPath} className="trend-area" />
        <path d={linePath} className="trend-line" />
        {points.map((point, idx) => {
          const x = padding + (points.length === 1 ? (width - padding * 2) / 2 : (idx / (points.length - 1)) * (width - padding * 2))
          const y = height - padding - (point.count / Math.max(...points.map((p) => p.count), 1)) * (height - padding * 2)
          return (
            <g key={point.year}>
              <circle cx={x} cy={y} r="5.5" className="trend-dot" />
              <text x={x} y={height - 8} className="trend-axis-label">{point.year}</text>
              <text x={x} y={Math.max(18, y - 10)} className="trend-value-label">{point.count}</text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}

function toYear(value) {
  const y = Number.parseInt(String(value || '').slice(0, 4), 10)
  return Number.isNaN(y) ? null : y
}

function toCitation(value) {
  const n = Number.parseInt(String(value || '0'), 10)
  return Number.isNaN(n) ? 0 : n
}

function extractTopicKey(text) {
  const tokens = String(text || '')
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, ' ')
    .split(/\s+/)
    .filter((token) => token.length > 3 && !INSIGHT_STOP_WORDS.has(token))
  return tokens.slice(0, 4).join(' ')
}

function detectConflicts(papers) {
  const positive = ['improve', 'outperform', 'better', 'gain', 'robust', 'effective', 'strong']
  const negative = ['limited', 'fails', 'worse', 'weak', 'unstable', 'unclear', 'inconsistent']
  const groups = new Map()

  ;(papers || []).forEach((paper, idx) => {
    const key = extractTopicKey(paper.title || '')
    if (!key) return
    const summary = `${paper.title || ''} ${paper.summary || paper.notes || ''}`.toLowerCase()
    const hasPos = positive.some((w) => summary.includes(w))
    const hasNeg = negative.some((w) => summary.includes(w))
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push({
      idx,
      title: paper.title || `Paper ${idx + 1}`,
      year: paper.year || 'N/A',
      source: paper.source || 'unknown',
      hasPos,
      hasNeg,
    })
  })

  const conflicts = []
  for (const [topic, items] of groups.entries()) {
    if (items.length < 2) continue
    const posItems = items.filter((x) => x.hasPos)
    const negItems = items.filter((x) => x.hasNeg)
    if (!posItems.length || !negItems.length) continue
    conflicts.push({
      topic,
      reason: 'Outcome disagreement in summaries',
      supporting: posItems.slice(0, 2),
      opposing: negItems.slice(0, 2),
      confidence: Math.min(0.95, 0.5 + items.length * 0.07).toFixed(2),
    })
  }
  return conflicts.slice(0, 8)
}

function buildEvidenceGaps({ papers, datasets, standards, filteredPapers, conflicts, evaluationAssistant }) {
  const nowYear = new Date().getFullYear()
  const years = (papers || []).map((p) => toYear(p.year)).filter((y) => y !== null)
  const recentCount = years.filter((y) => y >= nowYear - 2).length
  const medianCitation = (() => {
    const values = (papers || []).map((p) => toCitation(p.citation_count)).sort((a, b) => a - b)
    if (!values.length) return 0
    const m = Math.floor(values.length / 2)
    return values.length % 2 ? values[m] : Math.round((values[m - 1] + values[m]) / 2)
  })()

  const gaps = []
  if ((papers || []).length < 15) {
    gaps.push({ severity: 'High', title: 'Low literature coverage', detail: `Only ${(papers || []).length} papers retrieved; target is 15-20.` })
  }
  if (recentCount < 3) {
    gaps.push({ severity: 'High', title: 'Insufficient recent evidence', detail: `Only ${recentCount} papers from ${nowYear - 2}-${nowYear}.` })
  }
  if ((datasets || []).length < 3) {
    gaps.push({ severity: 'Medium', title: 'Dataset evidence is thin', detail: `Only ${(datasets || []).length} datasets found.` })
  }
  if ((standards || []).length < 1) {
    gaps.push({ severity: 'Medium', title: 'No standards/regulations linked', detail: 'Add at least one standard, benchmark, or protocol source.' })
  }
  if (medianCitation < 15) {
    gaps.push({ severity: 'Medium', title: 'Weak citation strength', detail: `Median citation count is ${medianCitation}.` })
  }
  if ((filteredPapers || []).length === 0) {
    gaps.push({ severity: 'Low', title: 'Filter too restrictive', detail: 'Current filter returns 0 papers; relax constraints to inspect evidence.' })
  }
  if ((conflicts || []).length > 0) {
    gaps.push({ severity: 'High', title: 'Conflicting outcomes detected', detail: `${conflicts.length} contradiction cluster(s) need reconciliation in the thesis.` })
  }
  if (!(evaluationAssistant?.significance_tests || []).length) {
    gaps.push({ severity: 'High', title: 'No significance testing plan', detail: 'Add statistical testing to validate result differences.' })
  }

  return gaps
}

function buildLatexTemplateLink(targetVenue) {
  const query = encodeURIComponent(`${targetVenue || 'conference paper'} latex template overleaf`)
  return `https://www.overleaf.com/latex/templates?search=${query}`
}

function PublicationTimeline({ targets }) {
  const datedTargets = (targets || [])
    .filter((target) => typeof target.days_remaining === 'number')
    .sort((a, b) => a.days_remaining - b.days_remaining)

  if (!datedTargets.length) return <p className="muted">No fixed-deadline publication targets available.</p>

  const maxDays = Math.max(...datedTargets.map((target) => target.days_remaining || 0), 1)

  return (
    <div className="publication-timeline-shell">
      <div className="publication-timeline-axis-wrap">
        <div className="publication-axis" />
        {datedTargets.map((target, idx) => {
          const left = `${datedTargets.length === 1 ? 50 : 8 + (idx / Math.max(1, datedTargets.length - 1)) * 84}%`
          const urgent = (target.days_remaining || 0) <= 120
          return (
            <div
              key={`${target.name}-${idx}`}
              className={`timeline-marker ${urgent ? 'timeline-node-urgent' : ''}`.trim()}
              style={{ left }}
            >
              <div className="timeline-pin" />
              <div className="timeline-stem" />
              <div className="timeline-deadline">{target.days_remaining}d</div>
            </div>
          )
        })}
      </div>

      <div className="publication-card-grid">
        {datedTargets.map((target, idx) => {
          const urgent = (target.days_remaining || 0) <= 120
          return (
            <article key={`${target.name}-${idx}`} className={`timeline-card ${urgent ? 'timeline-card-urgent' : ''}`.trim()}>
              <div className="timeline-meta">
                <span className="timeline-type">{target.type}</span>
                <span className="timeline-days">{target.days_remaining} days</span>
              </div>
              <h4>{target.name}</h4>
              <p className="muted">Deadline {target.deadline} · cycle {target.target_cycle}</p>
              <p>{target.status}</p>
              <div className="row-wrap">
                {target.url && <a href={target.url} target="_blank" rel="noreferrer">Official page</a>}
              </div>
            </article>
          )
        })}
      </div>
    </div>
  )
}

export default function App() {
  const [thesisText, setThesisText] = useState('Machine learning techniques for indoor wifi localisation')
  const [useMock, setUseMock] = useState(true)
  const [maturityMode, setMaturityMode] = useState('proposal')
  const [strictEvidenceMode, setStrictEvidenceMode] = useState(false)
  const [focus, setFocus] = useState('')
  const [targetVenue, setTargetVenue] = useState('')
  const [runName, setRunName] = useState('Run')

  const [papers, setPapers] = useState([])
  const [datasets, setDatasets] = useState([])
  const [standards, setStandards] = useState([])
  const [pinnedSources, setPinnedSources] = useState([])

  const [result, setResult] = useState(null)
  const [projectId, setProjectId] = useState('')
  const [runId, setRunId] = useState('')
  const [projects, setProjects] = useState([])
  const [projectDetail, setProjectDetail] = useState(null)

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState('overview')

  const [refinedSections, setRefinedSections] = useState({})
  const [commentText, setCommentText] = useState('')
  const [commentSection, setCommentSection] = useState('overview')
  const [paperFilterText, setPaperFilterText] = useState('')
  const [paperFilterSource, setPaperFilterSource] = useState('all')
  const [paperFilterYearMin, setPaperFilterYearMin] = useState('')
  const [paperFilterYearMax, setPaperFilterYearMax] = useState('')
  const [paperFilterMinCitations, setPaperFilterMinCitations] = useState(0)
  const [paperFilterMinRelevance, setPaperFilterMinRelevance] = useState(0)
  const [paperFilterPinnedOnly, setPaperFilterPinnedOnly] = useState(false)
  const [actionOutput, setActionOutput] = useState('')

  useEffect(() => {
    fetch(`${API_BASE}/api/projects`)
      .then((r) => r.json())
      .then((data) => setProjects(data.projects || []))
      .catch(() => {})
  }, [])

  const fetchProjectDetail = async (pid) => {
    if (!pid) return
    try {
      const response = await fetch(`${API_BASE}/api/projects/${pid}`)
      if (!response.ok) throw new Error('project fetch failed')
      const data = await response.json()
      setProjectDetail(data)
    } catch {}
  }

  const payload = useMemo(
    () => ({
      thesis_text: thesisText,
      use_mock_nova: useMock,
      maturity_mode: maturityMode,
      strict_evidence_mode: strictEvidenceMode,
      pinned_sources: pinnedSources,
      focus,
      run_name: runName,
      project_id: projectId || null,
      target_venue: targetVenue,
      user_inputs: { papers, datasets, standards },
    }),
    [
      thesisText,
      useMock,
      maturityMode,
      strictEvidenceMode,
      pinnedSources,
      focus,
      runName,
      projectId,
      targetVenue,
      papers,
      datasets,
      standards,
    ]
  )

  const runAnalyze = async () => {
    setLoading(true)
    setError('')
    try {
      const response = await fetch(`${API_BASE}/api/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (!response.ok) throw new Error(`API error ${response.status}`)
      const data = await response.json()
      setResult(data.result)
      setProjectId(data.project_id)
      setRunId(data.run_id)
      setRefinedSections({})
      setActiveTab('overview')
      await fetchProjectDetail(data.project_id)

      const projectsResp = await fetch(`${API_BASE}/api/projects`)
      const projectsData = await projectsResp.json()
      setProjects(projectsData.projects || [])
    } catch (e) {
      setError(e.message || 'Failed to analyze')
    } finally {
      setLoading(false)
    }
  }

  const refine = async (section, action, currentText) => {
    try {
      const response = await fetch(`${API_BASE}/api/refine`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          section,
          action,
          instruction: focus,
          current_text: currentText,
          thesis_text: thesisText,
          use_mock_nova: useMock,
        }),
      })
      if (!response.ok) throw new Error('refine failed')
      const data = await response.json()
      setRefinedSections((s) => ({ ...s, [section]: data.refined_text }))
    } catch {
      setError('Refinement failed')
    }
  }

  const updatePins = async (next) => {
    setPinnedSources(next)
    if (!projectId) return
    try {
      await fetch(`${API_BASE}/api/pins`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ project_id: projectId, pinned_sources: next }),
      })
      await fetchProjectDetail(projectId)
    } catch {}
  }

  const togglePin = async (sourceId) => {
    const next = pinnedSources.includes(sourceId)
      ? pinnedSources.filter((s) => s !== sourceId)
      : [...pinnedSources, sourceId]
    await updatePins(next)
  }

  const addComment = async () => {
    if (!projectId || !commentText.trim()) return
    try {
      await fetch(`${API_BASE}/api/comments`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: projectId,
          run_id: runId || null,
          section: commentSection,
          text: commentText,
          author: 'user',
        }),
      })
      setCommentText('')
      await fetchProjectDetail(projectId)
    } catch {
      setError('Failed to add comment')
    }
  }

  const loadRun = (run) => {
    if (!run?.result) return
    setResult(run.result)
    setRunId(run.id || '')
    setRunName(run.name || 'Run')
    setThesisText(run.payload?.thesis_text || thesisText)
    setMaturityMode(run.payload?.maturity_mode || 'proposal')
    setStrictEvidenceMode(Boolean(run.payload?.strict_evidence_mode))
    setTargetVenue(run.payload?.target_venue || '')
    setFocus(run.payload?.focus || '')
    setPinnedSources(run.payload?.pinned_sources || [])
    setActiveTab('overview')
  }

  const createAnotherRun = async () => {
    if (!projectId) {
      setError('Select a project first')
      return
    }
    await runAnalyze()
  }

  const formatTimestamp = (value) => {
    if (!value) return 'unknown time'
    const d = new Date(value)
    return Number.isNaN(d.getTime()) ? value : d.toLocaleString()
  }

  const sortedRuns = [...(projectDetail?.runs || [])].sort((a, b) => {
    const at = new Date(a.created_at || 0).getTime()
    const bt = new Date(b.created_at || 0).getTime()
    return bt - at
  })
  const latestSavedRun = sortedRuns[0] || null
  const strongestRun = sortedRuns.reduce((best, run) => {
    const score = Number(run?.result?.trust?.overall_confidence)
    const bestScore = Number(best?.result?.trust?.overall_confidence)
    if (!best || (!Number.isNaN(score) && (Number.isNaN(bestScore) || score > bestScore))) return run
    return best
  }, null)

  const planSteps = useMemo(() => parseExecutionPlan(result?.planner?.plan || ''), [result?.planner?.plan])
  const technologySignals = useMemo(() => extractTechnologySignals(result?.evidence), [result?.evidence])
  const technologyFamilies = useMemo(() => summarizeTechnologyFamilies(technologySignals), [technologySignals])

  const publicationTargets = result?.publication?.targets || []
  const conferences = publicationTargets.filter((t) => t.type === 'conference').length
  const workshops = publicationTargets.filter((t) => t.type === 'workshop').length
  const journals = publicationTargets.filter((t) => t.type === 'journal').length
  const selectedPublicationTarget =
    publicationTargets.find((target) => target.name === result?.publication_strategy?.target_venue) ||
    publicationTargets[0] ||
    null

  const latestPapers = (result?.evidence?.papers || []).slice(0, 20)
  const latestDatasets = (result?.evidence?.datasets || []).slice(0, 12)
  const datasetHubs = (result?.evidence?.dataset_hubs || []).slice(0, 12)
  const concreteDatasets = latestDatasets.filter((dataset) => String(dataset.source || '').toLowerCase() !== 'fallback')
  const fallbackDatasetSites = latestDatasets.filter((dataset) => String(dataset.source || '').toLowerCase() === 'fallback')
  const hasConcreteDatasets = concreteDatasets.length > 0
  const datasetSearchSites = useMemo(() => {
    const rows = hasConcreteDatasets ? datasetHubs : fallbackDatasetSites
    const deduped = []
    const seen = new Set()
    rows.forEach((row) => {
      const url = String(row.url || '').trim()
      if (!url || seen.has(url)) return
      seen.add(url)
      deduped.push({
        name: row.name || row.title || row.source || 'Dataset site',
        source: row.source || '',
        url,
      })
    })
    return deduped.slice(0, 10)
  }, [datasetHubs, fallbackDatasetSites, hasConcreteDatasets])
  const sourceOptions = useMemo(() => {
    const sources = new Set()
    ;(latestPapers || []).forEach((p) => {
      const source = String(p.source || '').trim()
      if (source) sources.add(source)
    })
    return Array.from(sources).sort((a, b) => a.localeCompare(b))
  }, [latestPapers])

  const filteredPapers = useMemo(() => {
    const q = paperFilterText.trim().toLowerCase()
    const minYear = Number.parseInt(String(paperFilterYearMin || ''), 10)
    const maxYear = Number.parseInt(String(paperFilterYearMax || ''), 10)
    return latestPapers.filter((paper, idx) => {
      const title = String(paper.title || '')
      const summary = String(paper.summary || paper.notes || '')
      const source = String(paper.source || 'unknown')
      const key = title.toLowerCase() || `paper-${idx}`
      const year = toYear(paper.year)
      const citations = toCitation(paper.citation_count)
      const relevance = Number(paper.relevance_score || 0)

      if (q && !`${title} ${summary}`.toLowerCase().includes(q)) return false
      if (paperFilterSource !== 'all' && source !== paperFilterSource) return false
      if (!Number.isNaN(minYear) && year !== null && year < minYear) return false
      if (!Number.isNaN(maxYear) && year !== null && year > maxYear) return false
      if (citations < paperFilterMinCitations) return false
      if (relevance < paperFilterMinRelevance) return false
      if (paperFilterPinnedOnly && !pinnedSources.includes(key)) return false
      return true
    })
  }, [
    latestPapers,
    paperFilterText,
    paperFilterSource,
    paperFilterYearMin,
    paperFilterYearMax,
    paperFilterMinCitations,
    paperFilterMinRelevance,
    paperFilterPinnedOnly,
    pinnedSources,
  ])

  const contradictionClusters = useMemo(() => detectConflicts(filteredPapers), [filteredPapers])
  const evidenceGaps = useMemo(
    () =>
      buildEvidenceGaps({
        papers: latestPapers,
        datasets: result?.evidence?.datasets || [],
        standards: result?.evidence?.standards || [],
        filteredPapers,
        conflicts: contradictionClusters,
        evaluationAssistant: result?.evaluation_assistant,
      }),
    [latestPapers, result?.evidence?.datasets, result?.evidence?.standards, filteredPapers, contradictionClusters, result?.evaluation_assistant]
  )

  const autoPinTopEvidence = async () => {
    const ranked = [...filteredPapers]
      .sort((a, b) => {
        const ar = Number(a.relevance_score || 0)
        const br = Number(b.relevance_score || 0)
        const ac = toCitation(a.citation_count)
        const bc = toCitation(b.citation_count)
        if (br !== ar) return br - ar
        return bc - ac
      })
      .slice(0, 10)
      .map((p) => String(p.title || '').toLowerCase())
      .filter(Boolean)
    await updatePins(Array.from(new Set([...pinnedSources, ...ranked])))
    setActionOutput(`Pinned ${ranked.length} high-confidence sources from current filtered evidence.`)
  }

  const generateEvidenceParagraph = () => {
    const top = filteredPapers.slice(0, 4)
    if (!top.length) {
      setActionOutput('No filtered papers available to generate an evidence-backed paragraph.')
      return
    }
    const sentence = top
      .map((paper, i) => `${paper.title || `Paper ${i + 1}`} (${paper.year || 'n.d.'})`)
      .join('; ')
    setActionOutput(
      `Evidence-backed draft:\nRecent work highlights consistent movement in this area, including ${sentence}. ` +
      `Across these studies, evaluation protocols and data settings vary, so the thesis should explicitly justify benchmark choice and report statistical confidence.`
    )
  }

  const buildEvaluationChecklist = () => {
    const checklist = [
      ...((result?.evaluation_assistant?.baselines || []).slice(0, 2).map((x) => `- Baseline: ${x}`)),
      ...((result?.evaluation_assistant?.metrics || []).slice(0, 2).map((x) => `- Metric: ${x}`)),
      ...((result?.evaluation_assistant?.significance_tests || []).slice(0, 2).map((x) => `- Significance test: ${x}`)),
      ...((evidenceGaps || []).slice(0, 3).map((g) => `- Gap to close: ${g.title}`)),
    ]
    setActionOutput(`Evaluation checklist:\n${checklist.join('\n')}`)
  }

  return (
    <main className="app">
      <header className="hero">
        <h1>Thesis Guard</h1>
        <p>Interactive research copilot with refinement, evidence controls, collaboration, and trust checks.</p>
      </header>

      <section className="panel">
        <h3>Research Input</h3>
        <textarea rows={4} value={thesisText} onChange={(e) => setThesisText(e.target.value)} />
        <div className="control-grid">
          <label className="check"><input type="checkbox" checked={useMock} onChange={(e) => setUseMock(e.target.checked)} />Use Mock Nova</label>
          <label className="check"><input type="checkbox" checked={strictEvidenceMode} onChange={(e) => setStrictEvidenceMode(e.target.checked)} />Strict Evidence Mode</label>
          <label>
            Maturity Mode
            <select value={maturityMode} onChange={(e) => setMaturityMode(e.target.value)}>
              {maturityModes.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </label>
          <label>
            Run Name
            <input value={runName} onChange={(e) => setRunName(e.target.value)} />
          </label>
          <label>
            Focus Instruction
            <input value={focus} onChange={(e) => setFocus(e.target.value)} placeholder="e.g. emphasize statistical testing" />
          </label>
          <label>
            Target Venue (Simulator)
            <input value={targetVenue} onChange={(e) => setTargetVenue(e.target.value)} placeholder="optional exact venue name" />
          </label>
        </div>
        <button className="primary" onClick={runAnalyze} disabled={loading}>{loading ? 'Analyzing...' : 'Analyze'}</button>
      </section>

      <section className="grid-3">
        <EntryEditor label="Add Your Papers" entries={papers} onAdd={(e) => setPapers((s) => [...s, e])} onRemove={(idx) => setPapers((s) => s.filter((_, i) => i !== idx))} />
        <EntryEditor label="Add Your Datasets" entries={datasets} onAdd={(e) => setDatasets((s) => [...s, e])} onRemove={(idx) => setDatasets((s) => s.filter((_, i) => i !== idx))} />
        <EntryEditor label="Add Your Standards" entries={standards} onAdd={(e) => setStandards((s) => [...s, e])} onRemove={(idx) => setStandards((s) => s.filter((_, i) => i !== idx))} />
      </section>

      {error && <p className="error">{error}</p>}

      {result && (
        <section className="results">
          <section className="metrics-row">
            <MetricTile label="Papers" value={result.evidence?.papers?.length || 0} />
            <MetricTile label="Datasets" value={result.evidence?.datasets?.length || 0} />
            <MetricTile label="Conferences" value={conferences} />
            <MetricTile label="Journals" value={journals} />
            <MetricTile label="Workshops" value={workshops} />
            <MetricTile label="Confidence" value={result.trust?.overall_confidence ?? 0} />
          </section>

          <section className="tabs">
            {[
              ['overview', 'Overview'],
              ['evidence', 'Evidence'],
              ['publish', 'Publish'],
              ['citations', 'Citations'],
              ['insights', 'Insights'],
              ['collab', 'Collaboration'],
            ].map(([key, label]) => (
              <button key={key} className={activeTab === key ? 'tab active' : 'tab'} onClick={() => setActiveTab(key)}>{label}</button>
            ))}
          </section>

          {activeTab === 'overview' && (
            <>
              <section className="grid-2">
                <div className="panel">
                  <h3>Structured Output</h3>
                  <p><strong>Mode:</strong> {result.structured?.maturity_mode}</p>
                  <p>{result.structured?.mode_guidance}</p>
                  <h4>Problem Framing</h4>
                  <p>{result.structured?.problem_framing?.summary}</p>
                  <h4>Contribution Statement</h4>
                  <p>{refinedSections.contribution_statement || result.structured?.contribution_statement?.draft}</p>
                  <div className="row-wrap">
                    {refineActions.map((action) => (
                      <button key={action} onClick={() => refine('contribution_statement', action, result.structured?.contribution_statement?.draft || '')}>{action}</button>
                    ))}
                  </div>
                </div>
                <div className="panel">
                  <h3>Execution Plan</h3>
                  <div className="plan-grid">
                    {planSteps.map((step, i) => (
                      <article className="plan-step" key={`${step.slice(0, 30)}-${i}`}>
                        <div className="plan-step-number">Step {i + 1}</div>
                        <p>{step}</p>
                      </article>
                    ))}
                  </div>
                  <div className="row-wrap">
                    {refineActions.map((action) => (
                      <button key={action} onClick={() => refine('execution_plan', action, result.planner?.plan || '')}>{action}</button>
                    ))}
                  </div>
                  {refinedSections.execution_plan && <p className="refined-block">{refinedSections.execution_plan}</p>}
                </div>
              </section>

              <section className="grid-2">
                <div className="panel">
                  <h3>Research Questions</h3>
                  <ul>{(result.structured?.research_questions || []).map((q, i) => <li key={`${q}-${i}`}>{q}</li>)}</ul>
                  <h3>Evidence-Backed Opportunities</h3>
                  <ul>{(result.structured?.evidence_opportunities || []).map((x, i) => <li key={`${x}-${i}`}>{x}</li>)}</ul>
                </div>
                <div className="panel">
                  <h3>Candidate Directions</h3>
                  {(result.structured?.candidate_directions || []).map((direction, i) => (
                    <div className="card" key={`${direction.name}-${i}`}>
                      <h4>{direction.name}</h4>
                      <p>{direction.idea}</p>
                      <p className="muted">{direction.why_it_matters}</p>
                    </div>
                  ))}
                </div>
              </section>

              <section className="grid-2">
                <div className="panel">
                  <h3>Diagnostics</h3>
                  <ul>{(result.diagnostician?.gaps || []).map((g, i) => <li key={`${g}-${i}`}>{g}</li>)}</ul>
                  <h3>Methodology</h3>
                  <ul>{(result.methodology?.notes || []).map((m, i) => <li key={`${m}-${i}`}>{m}</li>)}</ul>
                  <h3>Dataset Coverage</h3>
                  <p><strong>Total datasets:</strong> {result.evidence?.datasets?.length || 0}</p>
                  <ul>
                    {(result.evidence?.datasets || []).slice(0, 6).map((d, i) => (
                      <li key={`${d.name || d.title || 'dataset'}-${i}`}>
                        {d.name || d.title || `Dataset ${i + 1}`} ({d.source || 'unknown'})
                      </li>
                    ))}
                  </ul>
                  <p><strong>Discovery hubs:</strong> {result.evidence?.dataset_hubs?.length || 0}</p>
                </div>
                <div className="panel">
                  <h3>Ethics + Gaps</h3>
                  <ul>{(result.ethics?.concerns || []).map((e, i) => <li key={`${e}-${i}`}>{e}</li>)}</ul>
                  <h3>Claim Attribution</h3>
                  <ul>
                    {(result.citation_writer?.claims || []).map((c, i) => (
                      <li key={`${c.claim}-${i}`}>{c.claim} ({c.source_title})</li>
                    ))}
                  </ul>
                </div>
              </section>

              <section className="grid-2">
                <div className="panel">
                  <h3>Experiment Blueprint</h3>
                  <h4>Baselines</h4>
                  <ul>{(result.structured?.experiment_blueprint?.baselines || result.evaluation_assistant?.baselines || []).map((x, i) => <li key={`${x}-${i}`}>{x}</li>)}</ul>
                  <h4>Ablations</h4>
                  <ul>{(result.structured?.experiment_blueprint?.ablations || result.evaluation_assistant?.ablations || []).map((x, i) => <li key={`${x}-${i}`}>{x}</li>)}</ul>
                  <h4>Threat To Validity</h4>
                  <p>{result.structured?.experiment_blueprint?.threat_to_validity}</p>
                </div>
                <div className="panel">
                  <h4>Metrics</h4>
                  <ul>{(result.structured?.experiment_blueprint?.metrics || result.evaluation_assistant?.metrics || []).map((x, i) => <li key={`${x}-${i}`}>{x}</li>)}</ul>
                  <h4>Significance Tests</h4>
                  <ul>{(result.structured?.experiment_blueprint?.tests || result.evaluation_assistant?.significance_tests || []).map((x, i) => <li key={`${x}-${i}`}>{x}</li>)}</ul>
                  <h4>Publishability Gate</h4>
                  <p>{result.structured?.experiment_blueprint?.publishability_gate}</p>
                </div>
              </section>
            </>
          )}

          {activeTab === 'evidence' && (
            <section className="grid-2">
              <div className="panel">
                <h3>Most Relevant Papers (Up to 20)</h3>
                <p className="muted">{result.evidence?.retrieval_note}</p>
                {result.evidence?.paper_retrieval_stats && (
                  <p className="muted">
                    Candidates: {result.evidence.paper_retrieval_stats.total_candidates || 0} | Selected: {result.evidence.paper_retrieval_stats.selected_count || 0} | Avg relevance: {result.evidence.paper_retrieval_stats.average_relevance || 0}
                  </p>
                )}
                {(result.literature_survey?.coverage?.paper_count || 0) > 0 && (
                  <p className="muted">
                    Coverage: {result.literature_survey?.coverage?.paper_count} papers | Years: {result.literature_survey?.coverage?.year_range}
                  </p>
                )}
                <div className="panel soft">
                  <h4>Evidence Filters</h4>
                  <div className="filter-grid">
                    <label>
                      Search text
                      <input value={paperFilterText} onChange={(e) => setPaperFilterText(e.target.value)} placeholder="title, summary, method" />
                    </label>
                    <label>
                      Source
                      <select value={paperFilterSource} onChange={(e) => setPaperFilterSource(e.target.value)}>
                        <option value="all">all sources</option>
                        {sourceOptions.map((s) => <option key={s} value={s}>{s}</option>)}
                      </select>
                    </label>
                    <label>
                      Min year
                      <input type="number" value={paperFilterYearMin} onChange={(e) => setPaperFilterYearMin(e.target.value)} placeholder="2018" />
                    </label>
                    <label>
                      Max year
                      <input type="number" value={paperFilterYearMax} onChange={(e) => setPaperFilterYearMax(e.target.value)} placeholder="2026" />
                    </label>
                    <label>
                      Min citations
                      <input type="number" min="0" value={paperFilterMinCitations} onChange={(e) => setPaperFilterMinCitations(Number(e.target.value || 0))} />
                    </label>
                    <label>
                      Min relevance
                      <input type="number" min="0" max="1" step="0.05" value={paperFilterMinRelevance} onChange={(e) => setPaperFilterMinRelevance(Number(e.target.value || 0))} />
                    </label>
                  </div>
                  <label className="check">
                    <input type="checkbox" checked={paperFilterPinnedOnly} onChange={(e) => setPaperFilterPinnedOnly(e.target.checked)} />
                    Show pinned only
                  </label>
                  <p className="muted">Filtered papers: {filteredPapers.length} / {latestPapers.length}</p>
                </div>

                {filteredPapers.map((paper, idx) => {
                  const key = (paper.title || `paper-${idx}`).toLowerCase()
                  const pinned = pinnedSources.includes(key)
                  const rel = Number(paper.relevance_score || 0)
                  return (
                    <div key={`${key}-${idx}`} className="card">
                      <div className="row-wrap">
                        <h4>{idx + 1}. {paper.title}</h4>
                        <span className="pill">{paper.year || 'N/A'}</span>
                        <span className="pill">rel {rel.toFixed(2)}</span>
                      </div>
                      <p className="muted">
                        {paper.source || 'unknown'}
                        {paper.citation_count ? ` | citations: ${paper.citation_count}` : ''}
                      </p>
                      <p>{paper.summary}</p>
                      <div className="row-wrap">
                        <button onClick={() => togglePin(key)}>{pinned ? 'Unpin' : 'Pin source'}</button>
                        {paper.url && <a href={paper.url} target="_blank" rel="noreferrer">Open paper</a>}
                      </div>
                    </div>
                  )
                })}
              </div>
              <div className="panel">
                <h3>Action Bar</h3>
                <div className="row-wrap">
                  <button onClick={autoPinTopEvidence}>Auto-pin top 10</button>
                  <button onClick={generateEvidenceParagraph}>Generate evidence paragraph</button>
                  <button onClick={buildEvaluationChecklist}>Create evaluation checklist</button>
                </div>
                {actionOutput && <textarea rows={7} readOnly value={actionOutput} />}

                <h3>Conflict & Contradiction Detector</h3>
                {!contradictionClusters.length && <p className="muted">No contradiction clusters detected in current filtered set.</p>}
                {contradictionClusters.map((cluster, i) => (
                  <div className="card" key={`${cluster.topic}-${i}`}>
                    <h4>{cluster.topic}</h4>
                    <p className="muted">{cluster.reason} | confidence {cluster.confidence}</p>
                    <p><strong>Supporting:</strong> {cluster.supporting.map((x) => `${x.title} (${x.year})`).join('; ')}</p>
                    <p><strong>Opposing:</strong> {cluster.opposing.map((x) => `${x.title} (${x.year})`).join('; ')}</p>
                  </div>
                ))}

                <h3>Evidence Gaps Panel</h3>
                {!evidenceGaps.length && <p className="muted">No major evidence gaps detected.</p>}
                {evidenceGaps.map((gap, i) => (
                  <div key={`${gap.title}-${i}`} className="gap-row">
                    <span className={`gap-severity gap-${gap.severity.toLowerCase()}`}>{gap.severity}</span>
                    <div>
                      <div><strong>{gap.title}</strong></div>
                      <div className="muted">{gap.detail}</div>
                    </div>
                  </div>
                ))}

                <h3>Datasets Found</h3>
                <p className="muted">
                  {hasConcreteDatasets
                    ? 'Showing concrete dataset entries with direct links.'
                    : 'No concrete datasets were found for this run. Showing dataset sites you can search manually.'}
                </p>
                {result.evidence?.dataset_interpretation?.summary && (
                  <p className="muted">{result.evidence.dataset_interpretation.summary}</p>
                )}
                {(result.evidence?.dataset_queries || []).length > 0 && (
                  <p className="muted">
                    Query examples: {(result.evidence?.dataset_queries || []).slice(0, 3).join(' | ')}
                  </p>
                )}
                {!latestDatasets.length && <p className="muted">No datasets returned yet for this run.</p>}
                {!!datasetSearchSites.length && (
                  <>
                    <h4>Search Dataset Sites</h4>
                    <p className="muted">Open these in new tabs to search manually.</p>
                    <div className="site-tabs">
                      {datasetSearchSites.map((site, i) => (
                        <a
                          key={`${site.url}-${i}`}
                          className="site-tab"
                          href={site.url}
                          target="_blank"
                          rel="noreferrer"
                          title={site.source || site.name}
                        >
                          {site.name}
                        </a>
                      ))}
                    </div>
                  </>
                )}
                {(hasConcreteDatasets ? concreteDatasets : fallbackDatasetSites).map((dataset, i) => (
                  <div className="card" key={`${dataset.name || dataset.title || 'dataset'}-${i}`}>
                    <div className="row-wrap">
                      <h4>{dataset.name || dataset.title || `Dataset ${i + 1}`}</h4>
                      <span className={dataset.url_verified === false ? 'pill pill-warn' : 'pill pill-ok'}>
                        {dataset.url_verified === false ? 'unverified' : 'verified'}
                      </span>
                    </div>
                    <p className="muted">{dataset.source || 'unknown source'}</p>
                    {(dataset.notes || dataset.summary) && <p>{dataset.notes || dataset.summary}</p>}
                    {dataset.url && (
                      <a href={dataset.url} target="_blank" rel="noreferrer">
                        {hasConcreteDatasets ? 'Open dataset' : 'Open dataset site'}
                      </a>
                    )}
                  </div>
                ))}

                <h3>Mini Literature Survey</h3>
                <p>{result.literature_survey?.summary}</p>
                <h4>Themes</h4>
                <ul>
                  {(result.literature_survey?.themes || []).map((x, i) => <li key={`${x}-${i}`}>{x}</li>)}
                </ul>
                <h4>Notable Findings</h4>
                <ul>
                  {(result.literature_survey?.notable_findings || []).map((x, i) => <li key={`${x}-${i}`}>{x}</li>)}
                </ul>
                <h4>Open Questions</h4>
                <ul>
                  {(result.literature_survey?.open_questions || []).map((x, i) => <li key={`${x}-${i}`}>{x}</li>)}
                </ul>

                <h3>Timeline & Trend View</h3>
                <h4>Year-wise Paper Trend (all)</h4>
                <YearTrend papers={result.evidence?.papers || []} />

                <h3>Trust and Source Quality</h3>
                <p><strong>Overall confidence:</strong> {result.trust?.overall_confidence}</p>
                <p>{result.trust?.explainability}</p>
                <h4>Source Quality Average</h4>
                <p>{result.trust?.source_quality?.average ?? result.evidence_controls?.source_quality?.average ?? 'N/A'}</p>
              </div>
            </section>
          )}

          {activeTab === 'publish' && (
            <section className="grid-2">
              <div className="panel">
                <h3>Publication Targets</h3>
                <p className="muted">Reference date: {result.publication?.reference_date}</p>
                <PublicationTimeline targets={result.publication?.targets || []} />
              </div>
              <div className="panel">
                <h3>Venue Strategy Simulator</h3>
                <article className="paper-brief">
                  <div className="paper-kicker">Submission Brief</div>
                  <h4>{result.publication_strategy?.target_venue || 'Target venue not selected'}</h4>
                  <p className="paper-subhead">
                    Deadline: {result.publication_strategy?.deadline || 'N/A'}
                    {result.publication_strategy?.days_remaining !== undefined && result.publication_strategy?.days_remaining !== null
                      ? ` · ${result.publication_strategy?.days_remaining} days left`
                      : ''}
                  </p>
                  <p>{result.publication_strategy?.brief_summary || 'Verify the official call for papers before planning against it.'}</p>
                  <p className="muted">{result.publication_strategy?.status || 'Status unavailable.'}</p>
                  {result.publication_strategy?.urgency_note && <p className="muted">{result.publication_strategy.urgency_note}</p>}
                  <div className="site-tabs">
                    {selectedPublicationTarget?.url && (
                      <a className="site-tab" href={selectedPublicationTarget.url} target="_blank" rel="noreferrer">Official CFP</a>
                    )}
                    <a
                      className="site-tab"
                      href={buildLatexTemplateLink(result.publication_strategy?.target_venue)}
                      target="_blank"
                      rel="noreferrer"
                    >
                      LaTeX Template
                    </a>
                  </div>
                  {result.publication_strategy?.evaluation_focus && (
                    <>
                      <h4>Evaluation Focus</h4>
                      <p>{result.publication_strategy.evaluation_focus}</p>
                    </>
                  )}
                  {!!(result.publication_strategy?.submission_assets || []).length && (
                    <>
                      <h4>Submission Package</h4>
                      <div className="chips">
                        {(result.publication_strategy?.submission_assets || []).map((asset, i) => (
                          <div className="chip" key={`${asset}-${i}`}>{asset}</div>
                        ))}
                      </div>
                    </>
                  )}
                  <div className="paper-timeline">
                    {(result.publication_strategy?.backward_plan || []).map((step, i) => (
                      <div className="paper-step" key={`${step}-${i}`}>
                        <div className="paper-step-index">{String(i + 1).padStart(2, '0')}</div>
                        <div>{step}</div>
                      </div>
                    ))}
                  </div>
                </article>
              </div>
            </section>
          )}

          {activeTab === 'citations' && (
            <section className="grid-2">
              <div className="panel">
                <h3>Citation-aware Paragraph</h3>
                <p>{result.citation_writer?.paragraph}</p>
                <h4>Inline References</h4>
                <ul>
                  {(result.citation_writer?.inline_references || []).map((r, i) => (
                    <li key={`${r.id}-${i}`}>{r.id}: {r.title}</li>
                  ))}
                </ul>
              </div>
              <div className="panel">
                <h3>BibTeX Export</h3>
                <textarea rows={14} readOnly value={result.citation_writer?.bibtex || ''} />
              </div>
            </section>
          )}

          {activeTab === 'insights' && (
            <section className="grid-2">
              <div className="panel">
                <h3>Technology Cloud</h3>
                <p className="muted">Derived from the topic, paper titles, and summaries, filtered toward methods and systems.</p>
                <WordCloud technologies={technologySignals} />
              </div>
              <div className="panel">
                <h3>Detected Technologies</h3>
                <p className="muted">Counts show how often each method or system appears across the retrieved evidence.</p>
                <TechnologyBars technologies={technologySignals.slice(0, 10)} />
              </div>
              <div className="panel span-2">
                <h3>Research Stack Map</h3>
                <p className="muted">Technology families grouped to show where the current literature is concentrated.</p>
                <TechnologyTreemap families={technologyFamilies} />
              </div>
            </section>
          )}

          {activeTab === 'collab' && (
            <section className="grid-2">
              <div className="panel">
                <h3>Project History</h3>
                <label>
                  Project
                  <select value={projectId} onChange={(e) => { setProjectId(e.target.value); fetchProjectDetail(e.target.value) }}>
                    <option value="">Select project</option>
                    {projects.map((p) => <option key={p.id} value={p.id}>{p.title} ({p.run_count})</option>)}
                  </select>
                </label>
                <h4>Runs</h4>
                {!(projectDetail?.runs || []).length && <p className="muted">Run `Analyze` at least once to create a saved run in this project.</p>}
                {!!latestSavedRun && (
                  <div className="panel soft">
                    <h4>Latest Saved Run</h4>
                    <p><strong>{latestSavedRun.name}</strong></p>
                    <p className="muted">{formatTimestamp(latestSavedRun.created_at)}</p>
                    <p className="muted">Topic: {latestSavedRun.result?.evidence?.topic || latestSavedRun.payload?.thesis_text || 'N/A'}</p>
                  </div>
                )}
                {!!strongestRun && (
                  <div className="panel soft">
                    <h4>Strongest Current Run</h4>
                    <p><strong>{strongestRun.name}</strong></p>
                    <p className="muted">
                      Confidence: {strongestRun.result?.trust?.overall_confidence ?? 'N/A'} | Venue: {strongestRun.result?.publication_strategy?.target_venue || 'N/A'}
                    </p>
                  </div>
                )}
                {sortedRuns.map((r) => (
                  <div className="card" key={r.id}>
                    <div className="row-wrap">
                      <h4>{r.name}</h4>
                      <span className="pill">{r.id}</span>
                    </div>
                    <p className="muted">{formatTimestamp(r.created_at)}</p>
                    <p className="muted">
                      Topic: {r.result?.evidence?.topic || r.payload?.thesis_text || 'N/A'}
                    </p>
                    <p className="muted">
                      Confidence: {r.result?.trust?.overall_confidence ?? 'N/A'} | Papers: {r.result?.evidence?.papers?.length || 0} | Datasets: {r.result?.evidence?.datasets?.length || 0}
                    </p>
                    <div className="row-wrap">
                      <button onClick={() => loadRun(r)}>Load this run</button>
                    </div>
                  </div>
                ))}
                {(projectDetail?.runs || []).length < 2 && (
                  <div className="card">
                    <p><strong>Only one run exists right now.</strong></p>
                    <p className="muted">
                      Set a new `Run Name` above if needed, then click this button to save another run into the same project.
                    </p>
                    <button onClick={createAnotherRun} disabled={loading || !projectId}>
                      {loading ? 'Creating run...' : 'Create another run'}
                    </button>
                  </div>
                )}
              </div>

              <div className="panel">
                <h3>Section Comments</h3>
                <label>
                  Section
                  <select value={commentSection} onChange={(e) => setCommentSection(e.target.value)}>
                    <option value="overview">overview</option>
                    <option value="evidence">evidence</option>
                    <option value="publish">publish</option>
                    <option value="citations">citations</option>
                    <option value="insights">insights</option>
                    <option value="collaboration">collaboration</option>
                  </select>
                </label>
                <textarea rows={3} value={commentText} onChange={(e) => setCommentText(e.target.value)} placeholder="Add feedback for collaborators" />
                <button onClick={addComment} disabled={!projectId || !commentText.trim()}>Add Comment</button>
                <ul>
                  {(projectDetail?.comments || []).map((c) => (
                    <li key={c.id}>
                      <strong>{c.section}</strong>: {c.text}
                      <span className="muted"> ({formatTimestamp(c.created_at)})</span>
                    </li>
                  ))}
                </ul>
              </div>
            </section>
          )}
        </section>
      )}
    </main>
  )
}
