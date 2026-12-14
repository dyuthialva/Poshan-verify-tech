export function MainLayout({ children }) {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <main className="mx-auto flex min-h-screen max-w-3xl flex-col justify-center px-6 py-12">
        {children}
      </main>
    </div>
  );
}
