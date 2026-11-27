import { Layers } from "lucide-react";

interface ModuleStatusPageProps {
  title: string;
  phase: string;
  description: string;
}

export function ModuleStatusPage({ title, phase, description }: ModuleStatusPageProps) {
  return (
    <div className="mx-auto max-w-4xl">
      <div className="nexus-card p-8">
        <div className="inline-flex items-center gap-2 rounded-full border border-nexus-emerald/30 bg-nexus-emerald/10 px-3 py-1 font-mono text-xs text-nexus-emeraldBright">
          <Layers className="h-3.5 w-3.5" />
          Programado para {phase}
        </div>
        <h1 className="mt-4 text-2xl font-bold text-white">{title}</h1>
        <p className="mt-2 text-sm leading-relaxed text-zinc-400">{description}</p>
      </div>
    </div>
  );
}
