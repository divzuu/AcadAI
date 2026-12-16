import { useEffect, useRef, useState } from 'react'
import { SendHorizontal, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { fmtSubtaskDuration } from '../lib/time'
import { ErrorNote, Spinner } from '../components/ui'
import References from '../components/References'

const DATASET_REFERENCES = [
  { title: 'SAGE Journals article (1529100612453266)', url: 'https://journals.sagepub.com/doi/10.1177/1529100612453266' },
  { title: 'PLOS ONE article (10.1371/journal.pone.0245066)', url: 'https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0245066' },
  { title: 'SAGE Journals article (10.1111/j.1467-9280.2006.01693.x)', url: 'https://journals.sagepub.com/doi/10.1111/j.1467-9280.2006.01693.x' },
  { title: 'APA PsycNet article (10.1037/0033-2909.132.3.354)', url: 'https://psycnet.apa.org/doiLanding?doi=10.1037%2F0033-2909.132.3.354' },
  { title: 'ACL Anthology paper (2023.acl-long.754)', url: 'https://aclanthology.org/2023.acl-long.754/' },
  { title: 'Taylor & Francis article (s15430421tip4102_2)', url: 'https://www.tandfonline.com/doi/abs/10.1207/s15430421tip4102_2' },
  { title: 'Oxford Academic article (Sleep, 38(6), 843)', url: 'https://academic.oup.com/sleep/article-abstract/38/6/843/2416939?redirectedFrom=fulltext' },
  { title: 'Philippine Information Agency: DOH mental health programs and crisis hotlines', url: 'https://pia.gov.ph/news/doh-mental-health-programs-crisis-hotlines-available-this-undas/' },
  { title: 'Philippine Government eHotlines', url: 'https://ehotlines.e.gov.ph/' },
  { title: 'CHED Regional Office I: Mental health', url: 'https://region1.ched.gov.ph/page/mentalhealth' },
]

const SUGGESTIONS = [
  'What should I work on first today?',
  'Do I have free time on Thursday afternoon?',
  'Which deadlines are most at risk?',
  'Help me plan my study week.',
  'What does research say about study tracking?',
]

function Breakdown() {
  const [tasks, setTasks] = useState([])
  const [taskId, setTaskId] = useState('')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    api.tasks
      .list()
      .then((all) => {
        const open = all.filter((t) => t.status !== 'done').sort((a, b) => b.priority_score - a.priority_score)
        setTasks(open)
        setTaskId(open[0]?.id ?? '')
      })
      .catch((e) => setError(e.message))
  }, [])

  async function run() {
    setBusy(true)
    setError(null)
    setSaved(false)
    try {
      setResult(await api.ai.breakdown(taskId, false))
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  async function save() {
    setBusy(true)
    try {
      await api.subtasks.add(result.task_id, result.subtasks.map((s) => ({ title: s.title, estimated_hours: s.estimated_hours })))
      setSaved(true)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel space-y-3 p-4" aria-labelledby="bd-heading">
      <h2 id="bd-heading" className="text-lg font-semibold">Break down a project</h2>
      {tasks.length === 0 ? (
        <p className="text-sm text-ink-soft">Add an open task first, then split it into smaller steps here.</p>
      ) : (
        <>
          <label className="label" htmlFor="bd-task">Task</label>
          <select id="bd-task" className="field" value={taskId} onChange={(e) => { setTaskId(e.target.value); setResult(null) }}>
            {tasks.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
          </select>
          <button type="button" className="btn-primary w-full" onClick={run} disabled={busy || !taskId}>
            <Sparkles className="h-4 w-4" aria-hidden="true" /> {busy && !result ? 'Thinking...' : 'Suggest subtasks'}
          </button>
        </>
      )}
      <ErrorNote message={error} />
      {result && (
        <div className="space-y-2">
          <ul className="space-y-1.5 text-sm">
            {result.subtasks.map((s, i) => (
              <li key={i} className="flex justify-between gap-2 rounded bg-paper px-2.5 py-1.5">
                <span>{s.title}</span>
                <span className="shrink-0 text-ink-mute">{fmtSubtaskDuration(s.estimated_hours)}</span>
              </li>
            ))}
          </ul>
          {result.tip && <p className="text-sm text-ink-soft">{result.tip}</p>}
          {saved ? (
            <p role="status" className="text-sm text-pine">Saved to the task's subtasks.</p>
          ) : (
            <button type="button" className="btn-ghost w-full" onClick={save} disabled={busy}>Save as subtasks</button>
          )}
        </div>
      )}
    </section>
  )
}

export default function Assistant() {
  const [messages, setMessages] = useState(null)
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState(null)
  const endRef = useRef(null)

  useEffect(() => {
    api.ai.history().then(setMessages).catch((e) => { setError(e.message); setMessages([]) })
  }, [])
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'end' })
  }, [messages, sending])

  async function send(text) {
    const message = text.trim()
    if (!message || sending || !messages) return
    setError(null)
    setSending(true)
    setInput('')
    setMessages((m) => [...m, { id: `local-${Date.now()}`, role: 'user', content: message }])
    try {
      const { reply, references } = await api.ai.chat(message)
      setMessages((m) => [...m, { id: `reply-${Date.now()}`, role: 'assistant', content: reply, references }])
    } catch (e) {
      setMessages((m) => m.slice(0, -1))
      setInput(message)
      setError(e.message)
    } finally {
      setSending(false)
    }
  }

  async function clear() {
    if (!window.confirm('Clear this conversation?')) return
    try {
      await api.ai.clearHistory()
      setMessages([])
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-bold">Assistant</h1>
        {messages?.length > 0 && (
          <button type="button" className="btn-ghost" onClick={clear}><Trash2 className="h-4 w-4" aria-hidden="true" /> Clear chat</button>
        )}
      </header>

      <div className="grid gap-5 lg:grid-cols-3">
        <section className="panel flex h-[70vh] flex-col lg:col-span-2" aria-label="Conversation">
          <div className="flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
            {!messages ? (
              <Spinner label="Loading conversation" />
            ) : messages.length === 0 ? (
              <div>
                <p className="font-display text-lg font-semibold">Ask about your schedule</p>
                <p className="mt-1 text-sm text-ink-soft">Answers use your real tasks, classes and free time.</p>
              </div>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-[85%] break-words rounded-lg px-3 py-2 text-sm leading-relaxed ${m.role === 'user' ? 'bg-brand text-white' : 'bg-paper text-ink'}`}>
                    <p className="whitespace-pre-wrap">{m.content}</p>
                    {m.references?.length > 0 && (
                      <div className="mt-2 border-t border-paper-line pt-2">
                        <p className="font-medium">Sources</p>
                        <ul className="space-y-1">
                          {m.references.map((ref) => (
                            <li key={ref.number}>
                              <a className="text-brand underline" href={ref.url} target="_blank" rel="noreferrer">
                                [{ref.number}] {ref.title}
                              </a>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
            {sending && <p className="text-sm text-ink-mute" role="status">Thinking...</p>}
            <div ref={endRef} />
          </div>
          <div className="border-t border-paper-line p-3">
            <div className="mb-3">
              <p className="mb-2 text-xs font-medium text-ink-mute">Suggested prompts</p>
              <div className="flex flex-wrap gap-2">
                {SUGGESTIONS.map((s) => (
                  <button key={s} type="button" className="btn-ghost text-left text-xs" onClick={() => send(s)} disabled={sending || !messages}>{s}</button>
                ))}
              </div>
            </div>
            <ErrorNote message={error} />
            <form
              onSubmit={(e) => { e.preventDefault(); send(input) }}
              className="mt-2 flex gap-2"
            >
              <input
                className="field"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                maxLength={2000}
                placeholder="Ask about deadlines, free time, or study plans"
                aria-label="Message"
              />
              <button type="submit" className="btn-primary" disabled={sending || !input.trim()} aria-label="Send message">
                <SendHorizontal className="h-4 w-4" />
              </button>
            </form>
          </div>
        </section>

        <Breakdown />
      </div>

      <References title="References" items={DATASET_REFERENCES} />
    </div>
  )
}
