export default function References({ title = 'References', items = [] }) {
  if (!items.length) return null

  return (
    <section className="panel p-5" aria-labelledby="references-heading">
      <h2 id="references-heading" className="text-xl font-semibold">{title}</h2>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2">
        {items.map((item, index) => (
          <li key={`${item.url}-${index}`} className="min-w-0 text-sm">
            {item.topic && <p className="font-medium">{item.topic}</p>}
            <a className="break-words text-brand underline" href={item.url} target="_blank" rel="noreferrer">
              {item.title || item.url}
            </a>
          </li>
        ))}
      </ul>
    </section>
  )
}
