"""Reva CLI — interactive terminal interface for chatting with Reva."""

from __future__ import annotations

import asyncio
import sys

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

app = typer.Typer(
    name="reva",
    help="Reva — Your AI Operating System for Life",
    no_args_is_help=True,
)
console = Console()


def print_banner():
    """Print the Reva welcome banner."""
    banner = Text()
    banner.append("  ____                  \n", style="bold cyan")
    banner.append(" |  _ \\ _____   ____ _ \n", style="bold cyan")
    banner.append(" | |_) / _ \\ \\ / / _` |\n", style="bold cyan")
    banner.append(" |  _ <  __/\\ V / (_| |\n", style="bold cyan")
    banner.append(" |_| \\_\\___| \\_/ \\__,_|\n", style="bold cyan")
    banner.append("\n Your AI Operating System for Life\n", style="dim")

    console.print(Panel(banner, border_style="cyan", padding=(0, 2)))


async def chat_loop():
    """Main chat loop — initialize services and converse."""
    from reva.config import settings

    settings.ensure_directories()

    # Initialize services
    from reva.memory.service import MemoryService
    from reva.personality.service import PersonalityService
    from reva.brain.service import BrainService

    console.print("\n[dim]Initializing Reva...[/dim]")

    memory = MemoryService()
    await memory.initialize()

    personality = PersonalityService()
    brain = BrainService(memory_service=memory, personality_service=personality)

    mode_info = personality.get_mode_info()
    console.print(
        f"[green]✓[/green] Ready! Mode: {mode_info.emoji} {mode_info.display_name}"
    )
    console.print(
        f"[dim]Model: {settings.ollama_model} | "
        f"Type /help for commands | Ctrl+C to exit[/dim]\n"
    )

    while True:
        try:
            # Get user input
            user_input = console.input("[bold cyan]You:[/bold cyan] ").strip()

            if not user_input:
                continue

            # ── Handle commands ──────────────────
            if user_input.startswith("/"):
                handled = await handle_command(
                    user_input, memory, personality, brain
                )
                if handled:
                    continue

            # ── Chat with Reva ───────────────────
            console.print()

            with console.status("[dim]Thinking...[/dim]", spinner="dots"):
                response = await brain.chat(user_input)

            # Display response as markdown
            console.print(
                f"[bold magenta]Reva ({response.personality_mode}):[/bold magenta]"
            )
            console.print(Markdown(response.response))
            console.print()

        except KeyboardInterrupt:
            console.print("\n\n[dim]👋 Goodbye! Reva will remember this conversation.[/dim]\n")
            await memory.close()
            break
        except Exception as e:
            console.print(f"\n[red]Error: {e}[/red]\n")


async def handle_command(
    command: str,
    memory,
    personality,
    brain,
) -> bool:
    """Handle slash commands. Returns True if command was handled."""
    parts = command.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    if cmd == "/help":
        console.print(Panel(
            "[bold]Available Commands:[/bold]\n\n"
            "  [cyan]/mode <name>[/cyan]    — Switch personality (friend, teacher, coach, etc.)\n"
            "  [cyan]/modes[/cyan]          — List all personality modes\n"
            "  [cyan]/remember <fact>[/cyan] — Store a fact about yourself\n"
            "  [cyan]/recall <query>[/cyan]  — Search your memories\n"
            "  [cyan]/plan <goal>[/cyan]     — Decompose a goal into a multi-step plan\n"
            "  [cyan]/plans[/cyan]           — List all active plans\n"
            "  [cyan]/browse <url>[/cyan]    — Browse and summarize a web page\n"
            "  [cyan]/ingest <file/url>[/cyan]— Ingest PDF or URL into knowledge base\n"
            "  [cyan]/screen <prompt>[/cyan] — Capture screen and analyze with Vision LLM\n"
            "  [cyan]/ocr <file>[/cyan]       — Extract text from image using OCR\n"
            "  [cyan]/git[/cyan]             — Show repository git status and diff\n"
            "  [cyan]/commit <msg>[/cyan]    — Stage all files and commit to git\n"
            "  [cyan]/devices[/cyan]         — List connected devices & telemetry\n"
            "  [cyan]/notify <msg>[/cyan]     — Send OS desktop toast notification\n"
            "  [cyan]/health[/cyan]          — View 7-day health dashboard\n"
            "  [cyan]/water <ml>[/cyan]       — Quick-log water intake\n"
            "  [cyan]/sleep <hours>[/cyan]    — Quick-log sleep hours\n"
            "  [cyan]/exercise <min>[/cyan]   — Quick-log exercise time\n"
            "  [cyan]/learn[/cyan]           — Show what Reva has learned about you\n"
            "  [cyan]/security[/cyan]        — Show security status & permissions\n"
            "  [cyan]/agent[/cyan]           — View proactive agent status & routines\n"
            "  [cyan]/routine <name>[/cyan]   — Trigger a proactive routine immediately\n"
            "  [cyan]/glasses [prompt][/cyan]— Simulate smart glasses frame capture\n"
            "  [cyan]/context[/cyan]         — View real-time unified context snapshot\n"
            "  [cyan]/facts[/cyan]           — Show all stored facts\n"
            "  [cyan]/goals[/cyan]           — Show your active goals\n"
            "  [cyan]/clear[/cyan]           — Clear conversation history\n"
            "  [cyan]/help[/cyan]            — Show this help\n"
            "  [cyan]Ctrl+C[/cyan]           — Exit",
            title="Reva Commands",
            border_style="cyan",
        ))
        return True

    elif cmd == "/devices":
        from reva.devices.service import DeviceService
        ds = DeviceService()
        await ds.initialize()
        devs = await ds.list_devices()
        if devs:
            console.print("\n[bold]Registered Devices:[/bold]")
            for d in devs:
                status_icon = "🟢" if d.connection_status == "online" else "🔴"
                console.print(f"  {status_icon} [cyan]{d.name}[/cyan] ({d.device_type.value}) — OS: {d.os_name} | Battery: {d.battery_level:.0f}%")
        else:
            console.print("[dim]No registered devices found.[/dim]")
        console.print()
        await ds.close()
        return True

    elif cmd == "/notify":
        if not arg:
            console.print("[yellow]Usage: /notify <message>[/yellow]")
            return True
        from reva.notifications.service import NotificationService
        ns = NotificationService()
        ns.send_notification(title="Reva Alert", message=arg)
        console.print(f"[green]✓[/green] Desktop notification sent: '{arg}'\n")
        return True

    elif cmd == "/screen":
        prompt = arg or "What error or content is on my screen?"
        from reva.vision.service import VisionService
        vs = VisionService()
        with console.status("[dim]Capturing screen and analyzing...[/dim]", spinner="dots"):
            res = await vs.analyze_current_screen(prompt=prompt)
        console.print(f"\n[bold green]🖥️ Screen Analysis:[/bold green]")
        console.print(Markdown(res.get("analysis", "")))
        console.print()
        return True

    elif cmd == "/ocr":
        if not arg:
            console.print("[yellow]Usage: /ocr <image_file_path>[/yellow]")
            return True
        from pathlib import Path
        from reva.vision.service import VisionService
        p = Path(arg).resolve()
        if not p.exists():
            console.print(f"[red]Image file not found: {arg}[/red]\n")
            return True
        vs = VisionService()
        text = vs.extract_ocr(p.read_bytes())
        console.print(f"\n[bold]Extracted OCR Text:[/bold]\n{text}\n")
        return True

    elif cmd == "/git":
        from reva.coder.service import CodingAssistantService
        coder = CodingAssistantService()
        coder.initialize()
        status = coder.get_git_status()
        diff = coder.get_git_diff()
        console.print(f"\n[bold]Git Branch:[/bold] {status.get('branch', 'unknown')}")
        console.print(f"[bold]Modified Files:[/bold] {status.get('modified_files', [])}")
        console.print(f"[bold]Untracked Files:[/bold] {status.get('untracked_files', [])}")
        if diff and diff != "No modified or staged changes.":
            console.print(f"\n[bold]Git Diff:[/bold]\n{diff[:1500]}")
        console.print()
        return True

    elif cmd == "/commit":
        if not arg:
            console.print("[yellow]Usage: /commit <commit_message>[/yellow]")
            return True
        from reva.coder.service import CodingAssistantService
        coder = CodingAssistantService()
        coder.initialize()
        res = coder.commit(message=arg, stage_all=True)
        if res.get("status") == "success":
            console.print(f"[green]✓[/green] {res.get('message')}\n")
        else:
            console.print(f"[red]Commit error: {res.get('message')}[/red]\n")
        return True

    elif cmd == "/plan":
        if not arg:
            console.print("[yellow]Usage: /plan <your goal>[/yellow]")
            return True
        from reva.planner.service import PlannerService
        planner = PlannerService()
        await planner.initialize()
        with console.status("[dim]Decomposing goal into steps...[/dim]", spinner="dots"):
            plan = await planner.create_plan(goal=arg, brain_service=brain)
        console.print(f"\n[bold green]🎯 Plan Created:[/bold green] {plan.goal}")
        for s in plan.steps:
            console.print(f"  [{s.order_index + 1}] [cyan]{s.title}[/cyan] — {s.description}")
        console.print()
        await planner.close()
        return True

    elif cmd == "/plans":
        from reva.planner.service import PlannerService
        planner = PlannerService()
        await planner.initialize()
        plans = await planner.get_active_plans()
        if plans:
            console.print("\n[bold]Active Plans:[/bold]")
            for p in plans:
                console.print(f"  🎯 [cyan]{p.goal}[/cyan] ({p.progress:.0f}% completed)")
                for s in p.steps:
                    icon = "✓" if s.status == "completed" else "○"
                    console.print(f"     {icon} {s.title}")
        else:
            console.print("[dim]No active plans found. Use /plan <goal> to create one.[/dim]")
        console.print()
        await planner.close()
        return True

    elif cmd == "/browse":
        if not arg:
            console.print("[yellow]Usage: /browse <url>[/yellow]")
            return True
        from reva.automation.browser import BrowserService
        browser = BrowserService()
        await browser.initialize()
        with console.status(f"[dim]Browsing {arg}...[/dim]", spinner="dots"):
            data = await browser.navigate_and_extract(arg)
        console.print(f"\n[bold]Title:[/bold] {data.get('title')}")
        console.print(Markdown(data.get('content', '')[:2000]))
        console.print()
        await browser.close()
        return True

    elif cmd == "/ingest":
        if not arg:
            console.print("[yellow]Usage: /ingest <filepath.pdf or http://...>[/yellow]")
            return True
        from reva.knowledge.service import KnowledgeService
        ks = KnowledgeService()
        ks.initialize()
        if arg.startswith("http://") or arg.startswith("https://"):
            if "youtube.com" in arg or "youtu.be" in arg:
                res = ks.ingest_youtube(arg)
            else:
                res = await ks.ingest_url(arg)
        else:
            res = ks.ingest_pdf(arg)
        console.print(f"[green]✓[/green] Ingested successfully ({res.get('chunks_added', 0)} chunks added to Knowledge Base)\n")
        return True

    elif cmd == "/mode":
        if not arg:
            console.print("[yellow]Usage: /mode <name>[/yellow]")
            return True
        try:
            result = personality.switch_mode(arg)
            console.print(f"[green]✓[/green] {result['message']}\n")
        except ValueError as e:
            console.print(f"[red]{e}[/red]\n")
        return True

    elif cmd == "/modes":
        modes = personality.list_modes()
        console.print("\n[bold]Personality Modes:[/bold]")
        for m in modes:
            active = " [green](active)[/green]" if m.is_active else ""
            console.print(f"  {m.emoji} [cyan]{m.name}[/cyan] — {m.description}{active}")
        console.print()
        return True

    elif cmd == "/remember":
        if not arg:
            console.print("[yellow]Usage: /remember <fact about yourself>[/yellow]")
            return True
        from reva.memory.schemas import MemoryType
        await memory.store(content=arg, memory_type=MemoryType.FACT, importance=0.8)
        console.print(f"[green]✓[/green] Remembered: {arg}\n")
        return True

    elif cmd == "/recall":
        if not arg:
            console.print("[yellow]Usage: /recall <search query>[/yellow]")
            return True
        results = memory.search(query=arg, k=5)
        if results.results:
            console.print(f"\n[bold]Memories matching '{arg}':[/bold]")
            for r in results.results:
                console.print(f"  [{r.memory_type.value}] {r.content}")
        else:
            console.print("[dim]No matching memories found.[/dim]")
        console.print()
        return True

    elif cmd == "/health":
        from reva.health.service import HealthService
        hs = HealthService()
        await hs.initialize()
        dashboard = await hs.get_dashboard(days=7)
        console.print("\n[bold]🏥 Health Dashboard (7 days):[/bold]")
        if dashboard.metrics:
            for m in dashboard.metrics:
                trend_icon = "📈" if m.trend == "up" else ("📉" if m.trend == "down" else "➡️")
                goal_str = ""
                if m.goal_progress_pct is not None:
                    goal_str = f" | Goal: {m.goal_progress_pct:.0f}%"
                console.print(
                    f"  {trend_icon} [cyan]{m.metric_type.value.title()}[/cyan]: "
                    f"avg {m.average:.1f} {m.unit} ({m.count} logs){goal_str}"
                )
        else:
            console.print("  [dim]No health data logged yet. Use /water, /sleep, /exercise.[/dim]")
        console.print()
        await hs.close()
        return True

    elif cmd == "/water":
        if not arg:
            console.print("[yellow]Usage: /water <ml>[/yellow]")
            return True
        from reva.health.service import HealthService
        from reva.health.schemas import HealthMetricType, LogHealthRequest
        hs = HealthService()
        await hs.initialize()
        log = await hs.log_metric(LogHealthRequest(metric_type=HealthMetricType.WATER, value=float(arg)))
        console.print(f"[green]✓[/green] Logged {log.value:.0f} {log.unit} of water\n")
        await hs.close()
        return True

    elif cmd == "/sleep":
        if not arg:
            console.print("[yellow]Usage: /sleep <hours>[/yellow]")
            return True
        from reva.health.service import HealthService
        from reva.health.schemas import HealthMetricType, LogHealthRequest
        hs = HealthService()
        await hs.initialize()
        log = await hs.log_metric(LogHealthRequest(metric_type=HealthMetricType.SLEEP, value=float(arg)))
        console.print(f"[green]✓[/green] Logged {log.value:.1f} {log.unit} of sleep\n")
        await hs.close()
        return True

    elif cmd == "/exercise":
        if not arg:
            console.print("[yellow]Usage: /exercise <minutes>[/yellow]")
            return True
        from reva.health.service import HealthService
        from reva.health.schemas import HealthMetricType, LogHealthRequest
        hs = HealthService()
        await hs.initialize()
        log = await hs.log_metric(LogHealthRequest(metric_type=HealthMetricType.EXERCISE, value=float(arg)))
        console.print(f"[green]✓[/green] Logged {log.value:.0f} {log.unit} of exercise\n")
        await hs.close()
        return True

    elif cmd == "/learn":
        from reva.learning.service import LearningService
        ls = LearningService()
        await ls.initialize()
        insights = await ls.get_insights()
        if insights:
            console.print("\n[bold]🧠 What Reva Has Learned About You:[/bold]")
            for i in insights:
                conf_bar = "●" * int(i.confidence * 5) + "○" * (5 - int(i.confidence * 5))
                console.print(f"  [{i.category}] {i.insight}  [dim]({conf_bar})[/dim]")
        else:
            console.print("[dim]Not enough data yet. Keep chatting with Reva![/dim]")
        console.print()
        await ls.close()
        return True

    elif cmd == "/security":
        from reva.security.service import SecurityService
        ss = SecurityService()
        await ss.initialize()
        status = await ss.get_security_status()
        console.print("\n[bold]🔒 Security Status:[/bold]")
        key_icon = "🟢" if status.encryption_key_loaded else "🔴"
        console.print(f"  {key_icon} Encryption Key: {'Loaded' if status.encryption_key_loaded else 'Not loaded'}")
        console.print(f"  🔑 Active Permissions: {status.active_permissions}")
        console.print(f"  📋 Total Audit Entries: {status.total_audit_entries}")
        console.print(f"  ⚠️  Recent Denials (24h): {status.recent_denials}")
        perms = await ss.list_permissions()
        if perms:
            console.print("\n  [bold]Granted Permissions:[/bold]")
            for p in perms:
                console.print(f"    ✓ {p.action_category.value}")
        console.print()
        await ss.close()
        return True

    elif cmd == "/agent":
        from reva.agent.router import get_agent_service
        agent = get_agent_service()
        status = agent.get_status()
        status_icon = "🟢 Active" if status.running else "🔴 Idle"
        console.print(f"\n[bold]🤖 Proactive Agent Loop:[/bold] {status_icon}")
        console.print(f"  Total Runs: {status.total_runs}")
        console.print(f"  Active Routines ({len(status.routines)}):")
        for r in status.routines:
            console.print(f"    • [cyan]{r.name}[/cyan] ({r.routine_type.value}) — interval: {r.interval_seconds}s | runs: {r.run_count}")
        console.print()
        return True

    elif cmd == "/routine":
        if not arg:
            console.print("[yellow]Usage: /routine <routine_name>[/yellow]")
            return True
        from reva.agent.router import get_agent_service
        agent = get_agent_service()
        with console.status(f"[dim]Running proactive routine '{arg}'...[/dim]", spinner="dots"):
            res = await agent.run_routine(arg)
        if res.status == "success":
            console.print(f"[green]✓[/green] Routine '{arg}' finished: {res.message}\n")
        else:
            console.print(f"[yellow]⚠️  Routine '{arg}' ({res.status}): {res.message}[/yellow]\n")
        return True

    elif cmd == "/glasses":
        prompt = arg or "What do I see through my glasses?"
        from reva.glasses.simulator import simulate_glasses_frame
        with console.status("[dim]Capturing frame and sending to Glasses Gateway...[/dim]", spinner="dots"):
            try:
                res = await simulate_glasses_frame(prompt=prompt)
                console.print(f"\n[bold green]🕶️ Glasses Gateway Response:[/bold green]")
                console.print(res.get("text_response", str(res)))
                if res.get("overlay"):
                    console.print(f"[dim]HUD Overlay: {res['overlay'].get('title')} — {res['overlay'].get('text')}[/dim]")
            except Exception as e:
                console.print(f"[red]Glasses simulator failed: {e}[/red]")
        console.print()
        return True

    elif cmd == "/context":
        from reva.context.service import ContextOrchestrator
        orchestrator = ContextOrchestrator(memory_service=memory, personality_service=personality)
        with console.status("[dim]Aggregating unified context across 12 systems...[/dim]", spinner="dots"):
            ctx = await orchestrator.build_context()
        console.print(f"\n[bold]🌐 Unified System Context Snapshot:[/bold]")
        console.print(f"  Mode: [cyan]{ctx.active_personality_mode}[/cyan]")
        console.print(f"  Facts: {len(ctx.memory_facts)} | Goals: {len(ctx.memory_goals)} | Active Plans: {len(ctx.active_plans)}")
        console.print(f"  Health Metrics Tracked: {ctx.health_summary.get('metrics_tracked', [])}")
        console.print(f"  Learning Insights: {len(ctx.learning_insights)}")
        console.print(f"  Connected Devices: {len(ctx.device_status)}")
        formatted = orchestrator.format_for_brain(ctx)
        if formatted:
            console.print(f"\n[dim]Formatted Brain Context:\n{formatted}[/dim]")
        console.print()
        return True

    elif cmd == "/facts":
        facts = await memory.get_facts()
        if facts:
            console.print("\n[bold]Known Facts:[/bold]")
            for f in facts:
                console.print(f"  • {f.content}")
        else:
            console.print("[dim]No facts stored yet. Use /remember to add some.[/dim]")
        console.print()
        return True

    elif cmd == "/goals":
        goals = await memory.get_goals()
        if goals:
            console.print("\n[bold]Active Goals:[/bold]")
            for g in goals:
                console.print(f"  🎯 {g.content}")
        else:
            console.print("[dim]No goals set yet. Tell Reva about your goals![/dim]")
        console.print()
        return True

    elif cmd == "/clear":
        memory.clear_conversation()
        console.print("[green]✓[/green] Conversation cleared.\n")
        return True

    return False


async def voice_loop():
    """Main voice loop — continuous hands-free voice assistant."""
    from reva.config import settings
    from reva.memory.service import MemoryService
    from reva.personality.service import PersonalityService
    from reva.brain.service import BrainService
    from reva.voice.service import VoiceService

    settings.ensure_directories()
    console.print("\n[dim]Initializing Reva Voice Engine (Bilingual Hindi + English)...[/dim]")

    memory = MemoryService()
    await memory.initialize()

    personality = PersonalityService()
    brain = BrainService(memory_service=memory, personality_service=personality)
    voice_svc = VoiceService(brain_service=brain)
    voice_svc.initialize()

    mode_info = personality.get_mode_info()
    console.print(
        f"[green]✓[/green] Voice Assistant Active! Mode: {mode_info.emoji} {mode_info.display_name}"
    )
    console.print(
        "[bold cyan]🎙️ Speak into your microphone in English, Hindi, or Hinglish.[/bold cyan]\n"
        "[dim]Reva is listening... Press Ctrl+C to exit hands-free voice mode.[/dim]\n"
    )

    while True:
        try:
            # 1. Listen on microphone via VAD
            with console.status("[bold green]🎙️ Listening...[/bold green]", spinner="dots"):
                audio_np = voice_svc.listen_for_speech()

            if audio_np is None or len(audio_np) == 0:
                continue

            # 2. Transcribe speech via Whisper STT (auto English + Hindi)
            with console.status("[dim]Transcribing speech...[/dim]", spinner="dots"):
                user_text = voice_svc._stt.transcribe(audio_np)

            if not user_text:
                continue

            console.print(f"[bold cyan]You (Voice):[/bold cyan] {user_text}")

            # Check for voice exit / close command
            lower_text = user_text.lower().strip()
            EXIT_PHRASES = ["stop", "exit", "goodbye", "bye", "close reva", "close", "band karo", "alvida", "quit", "shutdown"]
            if any(phrase in lower_text for phrase in EXIT_PHRASES):
                console.print("\n[bold yellow]👋 Voice exit command detected! Closing Reva...[/bold yellow]\n")
                if voice_svc._tts.is_ready:
                    voice_svc._tts.synthesize("Goodbye! Closing Reva hands-free voice assistant.")
                await memory.close()
                break

            # 3. Brain LLM conversation turn
            with console.status("[dim]Thinking...[/dim]", spinner="dots"):
                response = await brain.chat(user_text)

            # 4. Display response & synthesize TTS
            console.print(f"[bold magenta]Reva ({response.personality_mode}):[/bold magenta]")
            console.print(Markdown(response.response))
            console.print()

            if voice_svc._tts.is_ready:
                voice_svc._tts.synthesize(response.response[:200])

        except KeyboardInterrupt:
            console.print("\n\n[dim]👋 Hands-free voice assistant stopped.[/dim]\n")
            await memory.close()
            break
        except Exception as e:
            console.print(f"\n[red]Voice Error: {e}[/red]\n")


@app.command()
def voice():
    """Start continuous hands-free voice assistant mode (No typing required)."""
    print_banner()
    asyncio.run(voice_loop())


@app.command()
def chat():
    """Start an interactive chat session with Reva."""
    print_banner()
    asyncio.run(chat_loop())


@app.command()
def server():
    """Start the Reva API server."""
    import uvicorn
    from reva.config import settings

    console.print(f"\n🚀 Starting Reva server on {settings.host}:{settings.port}\n")
    uvicorn.run(
        "reva.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )


@app.command()
def version():
    """Show Reva version."""
    from reva import __version__
    console.print(f"Reva v{__version__}")


if __name__ == "__main__":
    app()
