import {
  Card,
  CardContent,
  CardHeader,
  PageHeading,
} from "@/components/ui";
import { dashboardEngines } from "@/lib/dashboard";

/**
 * Welcome block: product positioning, an honest build-status line, and the
 * responsibilities of the four engines. No engine is implied to be running.
 */
export function WelcomeSection() {
  return (
    <section aria-label="Welcome" className="space-y-6">
      <div>
        <PageHeading
          eyebrow="Overview"
          title="Financial Intelligence, with Evidence."
          description="Niveshaksh helps Indian retail investors trace a financial claim to its source, understand the risk behind a number, and see clearly what the evidence does and does not support."
        />

        <p className="mt-4 inline-flex max-w-full items-start gap-2 rounded-md border border-warning-200 bg-warning-50 px-3 py-2 text-xs leading-5 text-warning-800">
          <span
            aria-hidden="true"
            className="mt-1.5 size-1.5 shrink-0 rounded-full bg-warning-600"
          />
          <span>
            Development preview — analysis engines are not connected yet.
          </span>
        </p>
      </div>

      <Card>
        <CardHeader className="gap-1 border-b border-border pb-4">
          <p className="text-[10px] font-semibold tracking-[0.16em] text-subtle uppercase">
            Four engines, one evidence trail
          </p>
          <h2 className="text-base font-semibold tracking-tight text-foreground">
            What Niveshaksh is built to check
          </h2>
        </CardHeader>
        <CardContent className="pt-5">
          <ul className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
            {dashboardEngines.map((engine) => (
              <li key={engine.id} className="flex min-w-0 gap-3">
                <span
                  aria-hidden="true"
                  className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded border border-brand-100 bg-brand-50 text-[11px] font-semibold text-brand-800"
                >
                  {engine.id}
                </span>
                <div className="min-w-0">
                  <h3 className="text-sm font-semibold text-foreground">
                    {engine.name}
                  </h3>
                  <p className="mt-0.5 text-sm leading-6 text-muted">
                    {engine.summary}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </section>
  );
}
