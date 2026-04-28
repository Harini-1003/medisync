"""
MediSync — Main Entry Point
================================================
MODES:
  python main.py demo       → Full demo with sample data (no real API needed)
  python main.py api        → Start FastAPI server on :8000
  python main.py patient    → Check single patient interactively
  python main.py test       → Run built-in quick tests
================================================
"""
import sys
import os
import json
sys.path.insert(0, os.path.dirname(__file__))

from loguru import logger
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import box

console = Console()


# ══════════════════════════════════════════════
# DEMO MODE
# ══════════════════════════════════════════════
def run_demo():
    console.print(Panel.fit(
        "[bold purple]MediSync — Real-Time Clinical Trial Intelligence[/bold purple]\n"
        "[dim]8 Agents | LlamaIndex RAG | MCP Connectors | Stateful Memory[/dim]",
        border_style="purple", padding=(1, 4)
    ))

    # ── Load sample data ──────────────────────
    console.print("\n[bold cyan]► Step 1:[/bold cyan] Loading sample patient + trial data...")
    from data.sample_data import (
        EHR_DOCUMENTS, LITERATURE_DOCUMENTS, PROTOCOL_DOCUMENTS,
        SAMPLE_LAB_RESULTS, SAMPLE_VISIT_LOGS, SAMPLE_CRF,
        SAMPLE_PATIENTS, TRIAL_SCHEDULE,
    )
    console.print(f"  [green]✓[/green] {len(EHR_DOCUMENTS)} EHR documents loaded")
    console.print(f"  [green]✓[/green] {len(LITERATURE_DOCUMENTS)} PubMed documents loaded")
    console.print(f"  [green]✓[/green] {len(PROTOCOL_DOCUMENTS)} Protocol documents loaded")
    console.print(f"  [green]✓[/green] {len(SAMPLE_PATIENTS)} patients: {list(SAMPLE_PATIENTS.keys())}")

    # ── Build RAG engine ──────────────────────
    console.print("\n[bold cyan]► Step 2:[/bold cyan] Building RAG indexes (HyDE + RAPTOR + Sentence-Window)...")
    rag = _build_rag(EHR_DOCUMENTS, LITERATURE_DOCUMENTS, PROTOCOL_DOCUMENTS)

    # ── Init orchestrator ─────────────────────
    console.print("\n[bold cyan]► Step 3:[/bold cyan] Initializing 8 specialized agents...")
    from agents.orchestrator import OrchestratorAgent
    orchestrator = OrchestratorAgent(rag)
    console.print("  [green]✓[/green] All 8 agents ready\n")

    # ══════════════════════════════════════════
    # SCENARIO 1 — P07 critical kidney signal
    # ══════════════════════════════════════════
    console.print(Panel(
        "[bold]Scenario 1 — Patient P07 | Day 12[/bold]\n\n"
        "New lab results uploaded:\n"
        "  • Creatinine: [red bold]2.4 mg/dL[/red bold] (normal: 0.7–1.2) ← DANGEROUSLY HIGH\n"
        "  • eGFR: [red bold]45 mL/min[/red bold] (normal: >60) ← LOW\n"
        "  • Visit 2 was [yellow]4 days late[/yellow] (protocol allows ±2 days)\n\n"
        "Coordinator asks: [italic]'Is patient P07 safe to continue the trial?'[/italic]",
        title="[bold red]Live Alert Scenario[/bold red]", border_style="red"
    ))

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
                  console=console) as progress:
        task = progress.add_task("Running 8 agents...", total=None)
        result1 = orchestrator.run(
            query="Is patient P07 safe to continue the trial?",
            patient_id="P07",
            context={
                "lab_results": SAMPLE_LAB_RESULTS["P07"],
                "visit_log": SAMPLE_VISIT_LOGS["P07"],
                "trial_id": "NCT99001234",
                "current_day": 12,
                "trial_schedule": TRIAL_SCHEDULE,
                "event_type": "serious_adverse_event",
                "crf_data": SAMPLE_CRF.get("P07", {}),
            }
        )
        progress.update(task, completed=True)

    _print_result(result1, "Scenario 1 Result — Patient P07")

    # ══════════════════════════════════════════
    # SCENARIO 2 — Multi-patient status check
    # ══════════════════════════════════════════
    console.print(Panel(
        "[bold]Scenario 2 — Patient P23 | Day 20[/bold]\n\n"
        "Creatinine 1.8, eGFR 52, BP 158/92.\n"
        "Visit 3 was [yellow]5 days late[/yellow].\n\n"
        "Coordinator asks: [italic]'What does recent literature say about "
        "Metformin with borderline eGFR?'[/italic]",
        title="[bold yellow]Literature + Multi-Flag Scenario[/bold yellow]", border_style="yellow"
    ))

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
                  console=console) as progress:
        task = progress.add_task("Running literature + protocol agents...", total=None)
        result2 = orchestrator.run(
            query="What does recent literature say about Metformin safety with borderline eGFR? "
                  "And is patient P23 safe to continue?",
            patient_id="P23",
            context={
                "lab_results": SAMPLE_LAB_RESULTS["P23"],
                "visit_log": SAMPLE_VISIT_LOGS["P23"],
                "trial_id": "NCT99001234",
                "current_day": 20,
                "trial_schedule": TRIAL_SCHEDULE,
                "event_type": "serious_adverse_event",
            }
        )
        progress.update(task, completed=True)

    _print_result(result2, "Scenario 2 Result — Patient P23")

    # ── Summary table ──────────────────────────
    console.print("\n")
    t = Table(title="Trial Dashboard Summary", box=box.ROUNDED, show_lines=True)
    t.add_column("Patient", style="cyan bold")
    t.add_column("Trial Day", justify="center")
    t.add_column("Creatinine", justify="center")
    t.add_column("eGFR", justify="center")
    t.add_column("Status", justify="center")
    t.add_row("P07", "12", "[red]2.4 ↑[/red]", "[red]45 ↓[/red]", "[red bold]HOLD[/red bold]")
    t.add_row("P12", "8",  "[green]0.9 ✓[/green]", "[green]72 ✓[/green]", "[green bold]CONTINUE[/green bold]")
    t.add_row("P23", "20", "[yellow]1.8 ↑[/yellow]", "[yellow]52 ↓[/yellow]", "[yellow bold]REVIEW[/yellow bold]")
    console.print(t)

    console.print(Panel.fit(
        "[green bold]Demo complete![/green bold]\n"
        "Next: [cyan]python main.py api[/cyan] → start REST server\n"
        "Docs: [cyan]http://localhost:8000/docs[/cyan]",
        border_style="green"
    ))


# ══════════════════════════════════════════════
# PATIENT INTERACTIVE MODE
# ══════════════════════════════════════════════
def run_patient_check():
    console.print(Panel.fit("[bold cyan]MediSync — Interactive Patient Check[/bold cyan]"))
    patient_id = console.input("\nEnter patient ID (e.g. P07): ").strip() or "P07"
    query = console.input("Enter your question: ").strip() or "Is this patient safe to continue?"

    from data.sample_data import (
        EHR_DOCUMENTS, LITERATURE_DOCUMENTS, PROTOCOL_DOCUMENTS,
        SAMPLE_LAB_RESULTS, SAMPLE_VISIT_LOGS, TRIAL_SCHEDULE,
    )
    rag = _build_rag(EHR_DOCUMENTS, LITERATURE_DOCUMENTS, PROTOCOL_DOCUMENTS)
    from agents.orchestrator import OrchestratorAgent
    orch = OrchestratorAgent(rag)

    console.print("\n[bold]Running agents...[/bold]")
    result = orch.run(
        query=query,
        patient_id=patient_id,
        context={
            "lab_results": SAMPLE_LAB_RESULTS.get(patient_id, []),
            "visit_log": SAMPLE_VISIT_LOGS.get(patient_id, []),
            "trial_schedule": TRIAL_SCHEDULE,
            "trial_id": "NCT99001234",
        }
    )
    _print_result(result, f"Result for {patient_id}")


# ══════════════════════════════════════════════
# QUICK TEST MODE
# ══════════════════════════════════════════════
def run_quick_tests():
    console.print(Panel.fit("[bold]MediSync — Quick Tests[/bold]"))
    import subprocess
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short"],
        capture_output=False
    )
    sys.exit(result.returncode)


# ══════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════
def _build_rag(ehr_docs, lit_docs, proto_docs):
    """Build RAG engine — falls back to mock if API keys missing."""
    try:
        from rag.rag_engine import MediSyncRAGEngine
        rag = MediSyncRAGEngine(ehr_docs, lit_docs, proto_docs)
        console.print("  [green]✓[/green] RAG Engine built (HyDE + RAPTOR + Sentence-Window)")
        return rag
    except Exception as e:
        console.print(f"  [yellow]⚠ RAG using mock mode: {e}[/yellow]")
        return _MockRAGEngine()


def _print_result(result: dict, title: str):
    """Pretty-print orchestrator result."""
    # Agents called
    agents_called = result.get("agents_called", [])
    console.print(f"\n  [dim]Agents called: {', '.join(agents_called)}[/dim]")

    # Agent findings table
    findings = result.get("agent_findings", {})
    if findings:
        t = Table(title="Agent Findings", box=box.SIMPLE, show_lines=True)
        t.add_column("Agent", style="cyan", min_width=18)
        t.add_column("Key Finding", style="white")
        for agent, finding in findings.items():
            summary = json.dumps(finding, default=str)[:150]
            t.add_row(agent, summary)
        console.print(t)

    # Final answer
    final = result.get("final_answer", "No answer generated")
    console.print(Panel(
        final,
        title=f"[bold red]{title}[/bold red]",
        border_style="red", padding=(1, 2)
    ))


class _MockRAGEngine:
    """Used when LlamaIndex API keys not set up."""
    def query(self, q: str) -> str:
        q_lower = q.lower()
        if "eligib" in q_lower:
            return ("Mock RAG: Patient with creatinine > 1.5 mg/dL does NOT meet "
                    "NCT99001234 inclusion criteria. Exclusion criterion violated.")
        if "literature" in q_lower or "metformin" in q_lower or "egfr" in q_lower:
            return ("Mock RAG: Literature shows Metformin contraindicated at eGFR < 45. "
                    "Switch to DPP-4 inhibitor recommended. FDA Black Box Warning applies.")
        if "protocol" in q_lower or "visit" in q_lower:
            return ("Mock RAG: Protocol v2.1 — visits must occur within ±2 days window. "
                    "Any deviation must be documented. Grade 3 AE requires 15-day FDA report.")
        return (f"Mock RAG response for: {q[:80]}. "
                "Creatinine > 2.0 mg/dL = mandatory trial hold per protocol v2.1.")


# ══════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════
if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "demo"

    if mode == "demo":
        run_demo()
    elif mode == "api":
        import uvicorn
        from api import app
        from config.settings import settings
        uvicorn.run(app, host=settings.APP_HOST, port=settings.APP_PORT, reload=False)
    elif mode == "patient":
        run_patient_check()
    elif mode == "test":
        run_quick_tests()
    else:
        console.print(f"[red]Unknown mode: {mode}[/red]")
        console.print("Usage: python main.py [demo|api|patient|test]")
        sys.exit(1)
