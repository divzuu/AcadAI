// Centered card used by the password reset pages (the sign-in page has its own two-column layout).
export default function AuthCard({ title, children }) {
  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-sm space-y-4">
        <p className="font-display text-2xl font-bold">AcadAI</p>
        <div className="panel space-y-4 p-6">
          <h1 className="text-2xl font-semibold">{title}</h1>
          {children}
        </div>
      </div>
    </div>
  )
}
